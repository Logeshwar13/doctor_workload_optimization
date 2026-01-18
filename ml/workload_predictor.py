"""
ADVANCED ML WORKLOAD PREDICTOR
Predicts future appointment demand and doctor requirements
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestRegressor
import joblib
from sqlalchemy import create_engine
import warnings

warnings.filterwarnings("ignore")

# ============================
# DATABASE CONFIG
# ============================

DB_CONFIG = {
    "host": "switchyard.proxy.rlwy.net",
    "port": 34356,
    "user": "root",
    "password": "tgDLzuLigMCkuEVqPndULQUQsrdntmYV",
    "database": "railway",
}

# ============================
# DB CONNECTION
# ============================

def get_engine():
    return create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
        f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )

# ============================
# 1️⃣ NEXT 7 DAYS DEMAND PREDICTION
# ============================

def predict_next_week_demand():
    """
    Predict appointment demand for the next 7 days
    """

    engine = get_engine()

    # ✅ Get average doctor capacity
    capacity_query = """
    SELECT AVG(max_patients_per_day) as avg_capacity
    FROM doctors
    WHERE is_active = 1
    """
    avg_capacity_df = pd.read_sql(capacity_query, engine)
    avg_capacity = avg_capacity_df['avg_capacity'].iloc[0] if not avg_capacity_df.empty else 20

    # ✅ SAFE SQL (ONLY_FULL_GROUP_BY COMPLIANT)
    query = """
    SELECT 
        DATE(appointment_date) AS date,
        COUNT(*) AS total_appointments,
        COUNT(DISTINCT doctor_id) AS doctors_needed,
        AVG(waiting_time) AS avg_wait_time
    FROM appointments
    WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 90 DAY)
    GROUP BY DATE(appointment_date)
    ORDER BY date
    """

    df = pd.read_sql(query, engine)

    if df.empty:
        raise ValueError("Not enough historical appointment data for prediction")

    # ============================
    # FEATURE ENGINEERING (IN PYTHON)
    # ============================

    df["date"] = pd.to_datetime(df["date"])
    df["day_of_week"] = df["date"].dt.dayofweek + 1   # 1=Mon, 7=Sun
    df["week_num"] = df["date"].dt.isocalendar().week.astype(int)
    df["month"] = df["date"].dt.month
    df["day_of_month"] = df["date"].dt.day
    df["is_weekend"] = df["day_of_week"].isin([6, 7]).astype(int)

    # Rolling features
    df["appointments_7day_avg"] = (
        df["total_appointments"].rolling(7, min_periods=1).mean()
    )
    df["appointments_trend"] = df["total_appointments"].diff().fillna(0)

    feature_cols = [
        "day_of_week",
        "week_num",
        "month",
        "is_weekend",
        "day_of_month",
        "appointments_7day_avg",
        "appointments_trend",
    ]

    X = df[feature_cols]
    y = df["total_appointments"]

    # ============================
    # TRAIN MODEL
    # ============================

    model = RandomForestRegressor(
        n_estimators=200,
        random_state=42,
        max_depth=8
    )
    model.fit(X, y)

    # ============================
    # FUTURE PREDICTIONS
    # ============================

    predictions = []
    today = datetime.now()

    recent_avg = df["total_appointments"].tail(7).mean()
    recent_trend = df["appointments_trend"].iloc[-1]

    for i in range(1, 8):
        future_date = today + timedelta(days=i)

        future_features = pd.DataFrame([{
            "day_of_week": future_date.weekday() + 1,
            "week_num": future_date.isocalendar().week,
            "month": future_date.month,
            "is_weekend": 1 if future_date.weekday() >= 5 else 0,
            "day_of_month": future_date.day,
            "appointments_7day_avg": recent_avg,
            "appointments_trend": recent_trend,
        }])

        predicted_appointments = max(0, int(model.predict(future_features)[0]))
        # ✅ Use actual average doctor capacity instead of hardcoded 20
        doctors_needed = max(1, int(np.ceil(predicted_appointments / avg_capacity)))

        predictions.append({
            "date": future_date.strftime("%Y-%m-%d"),
            "day_name": future_date.strftime("%A"),
            "predicted_appointments": predicted_appointments,
            "doctors_needed": doctors_needed,
            "confidence": "Medium" if future_date.weekday() >= 5 else "High",
        })

    # Save model
    joblib.dump(model, "models/demand_predictor.pkl")

    return predictions

# ============================
# 2️⃣ SPECIALIZATION DEMAND
# ============================

def predict_by_specialization():
    engine = get_engine()

    query = """
    SELECT 
        d.specialization,
        DATE(a.appointment_date) AS date,
        COUNT(*) AS appointments
    FROM appointments a
    JOIN doctors d ON a.doctor_id = d.doctor_id
    WHERE a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 60 DAY)
    GROUP BY d.specialization, DATE(a.appointment_date)
    """

    df = pd.read_sql(query, engine)

    stats = df.groupby("specialization")["appointments"].agg(
        avg_daily="mean",
        std_dev="std",
        days_count="count"
    ).reset_index()

    stats["predicted_tomorrow"] = (stats["avg_daily"] * 1.1).round(0)
    stats["doctors_needed"] = np.ceil(stats["predicted_tomorrow"] / 15)

    return stats.to_dict("records")

# ============================
# 3️⃣ PEAK PERIOD ANALYSIS
# ============================

def identify_peak_periods():
    engine = get_engine()

    query = """
    SELECT 
        HOUR(appointment_time) AS hour,
        DAYOFWEEK(appointment_date) AS day_of_week,
        COUNT(*) AS appointments
    FROM appointments
    WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
    GROUP BY HOUR(appointment_time), DAYOFWEEK(appointment_date)
    """

    df = pd.read_sql(query, engine)

    threshold = df["appointments"].quantile(0.75)
    peak = df[df["appointments"] >= threshold]

    day_map = {
        1: "Sunday", 2: "Monday", 3: "Tuesday", 4: "Wednesday",
        5: "Thursday", 6: "Friday", 7: "Saturday"
    }

    peak["day_name"] = peak["day_of_week"].map(day_map)
    peak["recommendation"] = peak.apply(
        lambda r: f"Schedule {int(np.ceil(r['appointments']/15))} doctors at {r['hour']}:00",
        axis=1
    )

    return peak[["day_name", "hour", "appointments", "recommendation"]].to_dict("records")

# ============================
# 4️⃣ SEASONAL ANALYSIS
# ============================

def seasonal_variation_analysis():
    engine = get_engine()

    query = """
    SELECT 
        MONTH(appointment_date) AS month,
        COUNT(*) AS appointments
    FROM appointments
    WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 365 DAY)
    GROUP BY MONTH(appointment_date)
    """

    df = pd.read_sql(query, engine)

    avg = df["appointments"].mean()

    month_names = {
        1: "January", 2: "February", 3: "March", 4: "April",
        5: "May", 6: "June", 7: "July", 8: "August",
        9: "September", 10: "October", 11: "November", 12: "December"
    }

    df["month_name"] = df["month"].map(month_names)
    df["category"] = df["appointments"].apply(
        lambda x: "High Demand" if x > avg * 1.2 else
                  "Low Demand" if x < avg * 0.8 else
                  "Normal Demand"
    )

    return df[["month_name", "appointments", "category"]].to_dict("records")

# ============================
# 5️⃣ OVERLOADED DOCTOR PREDICTIONS
# ============================

def predict_overloaded_doctors():
    """
    Predict which doctors will be overloaded in the next 7 days
    Returns risk scores and recommendations
    """
    engine = get_engine()
    
    # Get current doctor workload and capacity
    query = """
    SELECT 
        d.doctor_id,
        d.doctor_name,
        d.specialization,
        d.max_patients_per_day,
        d.experience_years,
        COALESCE(current.patients_today, 0) AS current_patients,
        COALESCE(avg_week.avg_daily, 0) AS avg_daily_patients,
        COALESCE(burnout.burnout_risk_score, 0.3) AS burnout_risk
    FROM doctors d
    LEFT JOIN (
        SELECT doctor_id, COUNT(*) AS patients_today
        FROM appointments
        WHERE appointment_date = CURDATE()
        GROUP BY doctor_id
    ) current ON d.doctor_id = current.doctor_id
    LEFT JOIN (
        SELECT doctor_id, AVG(daily_count) AS avg_daily
        FROM (
            SELECT doctor_id, DATE(appointment_date) AS date, COUNT(*) AS daily_count
            FROM appointments
            WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
            GROUP BY doctor_id, DATE(appointment_date)
        ) daily_stats
        GROUP BY doctor_id
    ) avg_week ON d.doctor_id = avg_week.doctor_id
    LEFT JOIN (
        SELECT doctor_id, AVG(burnout_risk_score) AS burnout_risk_score
        FROM workload_log
        WHERE log_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        GROUP BY doctor_id
    ) burnout ON d.doctor_id = burnout.doctor_id
    WHERE d.is_active = 1
    """
    
    df = pd.read_sql(query, engine)
    
    if df.empty:
        return []
    
    # Get specialization demand predictions
    spec_predictions = predict_by_specialization()
    spec_dict = {s['specialization']: s['predicted_tomorrow'] for s in spec_predictions}
    
    predictions = []
    today = datetime.now()
    
    for _, doctor in df.iterrows():
        # Get predicted demand for this specialization
        spec_demand = spec_dict.get(doctor['specialization'], doctor['avg_daily_patients'])
        
        # Count doctors in same specialization
        same_spec_count = len(df[df['specialization'] == doctor['specialization']])
        
        # Estimate this doctor's share of demand
        if same_spec_count > 0:
            estimated_daily = spec_demand / same_spec_count
        else:
            estimated_daily = doctor['avg_daily_patients']
        
        # Calculate overload risk for next 7 days
        for i in range(1, 8):
            future_date = today + timedelta(days=i)
            day_name = future_date.strftime("%A")
            
            # Weekend adjustment (typically 30% less demand)
            if future_date.weekday() >= 5:
                estimated_daily *= 0.7
            
            # Calculate risk score
            utilization = estimated_daily / doctor['max_patients_per_day']
            overload_risk = min(1.0, utilization * (1 + doctor['burnout_risk']))
            
            # Only include if there's significant risk
            if overload_risk > 0.7:
                predictions.append({
                    "doctor_id": int(doctor['doctor_id']),
                    "doctor_name": doctor['doctor_name'],
                    "specialization": doctor['specialization'],
                    "date": future_date.strftime("%Y-%m-%d"),
                    "day_name": day_name,
                    "predicted_patients": int(estimated_daily),
                    "capacity": int(doctor['max_patients_per_day']),
                    "overload_risk": round(overload_risk, 2),
                    "risk_level": "Critical" if overload_risk > 0.9 else "High" if overload_risk > 0.8 else "Moderate",
                    "recommendation": f"Consider redistributing {int(estimated_daily - doctor['max_patients_per_day'])} patients" 
                                     if estimated_daily > doctor['max_patients_per_day'] 
                                     else "Monitor closely"
                })
    
    # Sort by risk level and date
    predictions.sort(key=lambda x: (x['overload_risk'], x['date']), reverse=True)
    
    return predictions


# ============================
# MAIN (CLI TEST)
# ============================

if __name__ == "__main__":
    print("🔮 ADVANCED WORKLOAD PREDICTION SYSTEM")
    print("=" * 60)

    print("\n📅 NEXT 7 DAYS DEMAND FORECAST")
    for p in predict_next_week_demand():
        print(
            f"{p['date']} ({p['day_name']}): "
            f"{p['predicted_appointments']} appts | "
            f"{p['doctors_needed']} doctors | "
            f"Confidence: {p['confidence']}"
        )

    print("\n🏥 SPECIALIZATION DEMAND")
    for s in predict_by_specialization():
        print(
            f"{s['specialization']}: "
            f"Avg {s['avg_daily']:.1f} | "
            f"Doctors Needed {int(s['doctors_needed'])}"
        )

    print("\n⏰ PEAK PERIODS")
    for p in identify_peak_periods()[:5]:
        print(f"{p['day_name']} {p['hour']}:00 → {p['recommendation']}")

    print("\n🌍 SEASONAL ANALYSIS")
    for s in seasonal_variation_analysis():
        print(f"{s['month_name']}: {s['category']}")

    print("\n✅ All predictions completed successfully!")
