"""
FINAL INTEGRATED FLASK BACKEND
Doctor Workload Optimization & Smart Scheduling
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from datetime import datetime
import joblib

# ==========================
# APP SETUP
# ==========================

app = Flask(__name__)
CORS(app)

# ==========================
# DATABASE CONFIG
# ==========================

DB_CONFIG = {
    "host": "switchyard.proxy.rlwy.net",
    "port": 34356,
    "user": "root",
    "password": "tgDLzuLigMCkuEVqPndULQUQsrdntmYV",
    "database": "railway"
}

engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

# ==========================
# IMPORT ML MODULES (REAL)
# ==========================

from ml.auto_scheduler import DoctorScheduler
from ml.workload_predictor import (
    predict_next_week_demand,
    predict_by_specialization,
    identify_peak_periods,
    predict_overloaded_doctors
)

scheduler = DoctorScheduler()

# ==========================
# DASHBOARD APIs
# ==========================

@app.route("/api/dashboard/summary")
def dashboard_summary():
    total_doctors = pd.read_sql(
        "SELECT COUNT(*) c FROM doctors WHERE is_active=1", engine
    )["c"][0]

    today_appointments = pd.read_sql(
        "SELECT COUNT(*) c FROM appointments WHERE appointment_date=CURDATE()", engine
    )["c"][0]

    avg_wait = pd.read_sql(
        """
        SELECT AVG(waiting_time) w
        FROM appointments
        WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
        """, engine
    )["w"][0] or 0

    overloaded = pd.read_sql(
        """
        SELECT COUNT(*) c FROM (
            SELECT d.doctor_id, d.max_patients_per_day, COUNT(a.appointment_id) as current_patients
            FROM doctors d
            LEFT JOIN appointments a ON d.doctor_id = a.doctor_id 
                AND a.appointment_date = CURDATE()
            WHERE d.is_active = 1
            GROUP BY d.doctor_id, d.max_patients_per_day
            HAVING (current_patients / d.max_patients_per_day) >= 0.7
        ) x
        """, engine
    )["c"][0]

    return jsonify({
        "total_doctors": int(total_doctors),
        "today_appointments": int(today_appointments),
        "avg_waiting_time": round(float(avg_wait), 1),
        "overloaded_doctors": int(overloaded)
    })


@app.route("/api/doctors/workload")
def doctor_workload():
    query = """
    SELECT
        d.doctor_name,
        d.specialization,
        d.max_patients_per_day,
        COUNT(a.appointment_id) current_patients,
        ROUND(COUNT(a.appointment_id)/d.max_patients_per_day*100,1) utilization_pct,
        CASE
            WHEN COUNT(a.appointment_id) > d.max_patients_per_day THEN 'Overloaded'
            WHEN COUNT(a.appointment_id) < d.max_patients_per_day*0.5 THEN 'Underutilized'
            ELSE 'Normal'
        END status
    FROM doctors d
    LEFT JOIN appointments a
        ON d.doctor_id=a.doctor_id
        AND a.appointment_date=CURDATE()
    WHERE d.is_active=1
    GROUP BY d.doctor_id
    ORDER BY current_patients DESC
    """
    df = pd.read_sql(query, engine)
    return jsonify(df.to_dict("records"))

# ==========================
# ML PREDICTION APIs
# ==========================

@app.route("/api/predictions/weekly")
def weekly_predictions():
    return jsonify(predict_next_week_demand())


@app.route("/api/predictions/specialization")
def specialization_predictions():
    return jsonify(predict_by_specialization())


@app.route("/api/predictions/peak-hours")
def peak_hours_predictions():
    return jsonify(identify_peak_periods())

# ==========================
# SMART RECOMMENDATIONS
# ==========================

@app.route("/api/recommendations")
def recommendations():
    return jsonify(scheduler.get_scheduling_recommendations())

# ==========================
# AUTO SCHEDULING
# ==========================

@app.route("/api/schedule/appointment", methods=["POST"])
def schedule_appointment():
    data = request.json

    result = scheduler.assign_appointment(
        patient_id=data["patient_id"],
        specialization=data["specialization"],
        appointment_date=data["date"],
        appointment_time=data["time"],
        appointment_type=data.get("type", "OPD")
    )

    return jsonify(result)

# ==========================
# 30-DAY APPOINTMENTS VIEW
# ==========================

@app.route("/api/appointments/next-30-days")
def appointments_next_30_days():
    """Get all appointments for the next 30 days with doctor and patient details"""
    
    # Optional filters
    doctor_id = request.args.get("doctor_id")
    specialization = request.args.get("specialization")
    
    query = """
    SELECT 
        a.appointment_id,
        a.appointment_date,
        a.appointment_time,
        a.appointment_type,
        a.status,
        d.doctor_id,
        d.doctor_name,
        d.specialization,
        p.patient_id,
        p.patient_name,
        p.age,
        p.gender
    FROM appointments a
    JOIN doctors d ON a.doctor_id = d.doctor_id
    JOIN patients p ON a.patient_id = p.patient_id
    WHERE a.appointment_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 30 DAY)
    """
    
    params = {}
    
    if doctor_id:
        query += " AND d.doctor_id = :doctor_id"
        params["doctor_id"] = doctor_id
    
    if specialization:
        query += " AND d.specialization = :specialization"
        params["specialization"] = specialization
    
    query += " ORDER BY a.appointment_date, a.appointment_time"
    
    df = pd.read_sql(query, engine, params=params)
    
    # Convert datetime objects to strings
    df["appointment_date"] = df["appointment_date"].astype(str)
    df["appointment_time"] = df["appointment_time"].astype(str)
    
    return jsonify(df.to_dict("records"))

# ==========================
# OVERLOADED DOCTOR PREDICTIONS
# ==========================

@app.route("/api/predictions/overloaded-doctors")
def overloaded_doctor_predictions():
    """Predict which doctors will be overloaded in next 7 days"""
    return jsonify(predict_overloaded_doctors())

# ==========================
# WORKLOAD REDISTRIBUTION
# ==========================

@app.route("/api/optimize/redistribute", methods=["POST"])
def redistribute_workload():
    """Actually redistribute appointments from overloaded to underutilized doctors"""
    result = scheduler.optimize_current_workload()
    return jsonify(result)

@app.route("/api/optimize/reschedule-conflicts", methods=["POST"])
def reschedule_conflicts():
    """Automatically reschedule appointments that have time conflicts"""
    data = request.json
    appointment_ids = data.get("appointment_ids", [])
    
    if not appointment_ids:
        return jsonify({
            "success": False,
            "message": "No appointment IDs provided"
        })
    
    result = scheduler.auto_reschedule_appointments(appointment_ids)
    return jsonify(result)

# ==========================
# WEEKLY SCHEDULE GENERATION
# ==========================

@app.route("/api/schedule/generate-weekly", methods=["POST"])
def generate_weekly_schedule():
    """Generate weekly shift schedule for doctors"""
    data = request.json
    start_date = data.get("start_date", datetime.now().strftime("%Y-%m-%d"))
    
    try:
        schedule = scheduler.schedule_weekly_shifts(start_date)
        return jsonify({
            "success": True,
            "message": f"Generated {len(schedule)} shift assignments for week starting {start_date}",
            "schedule_count": len(schedule),
            "start_date": start_date
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Error generating schedule: {str(e)}"
        })

@app.route("/api/schedule/weekly")
def get_weekly_schedule():
    """Get weekly schedule for a specific start date"""
    start_date = request.args.get("start_date")
    if not start_date:
        return jsonify({"success": False, "message": "Missing start_date"})
    return jsonify(scheduler.get_weekly_schedule(start_date))

# ==========================
# APPOINTMENT & DOCTOR MANAGEMENT
# ==========================

@app.route("/api/appointments/cancel", methods=["POST"])
def cancel_appointment():
    data = request.json
    appointment_id = data.get("appointment_id")
    if not appointment_id:
        return jsonify({"success": False, "message": "Missing appointment_id"})
    return jsonify(scheduler.cancel_appointment(appointment_id))

@app.route("/api/appointments/update", methods=["POST"])
def update_appointment():
    data = request.json
    appointment_id = data.get("appointment_id")
    new_date = data.get("date")
    new_time = data.get("time")
    if not all([appointment_id, new_date, new_time]):
        return jsonify({"success": False, "message": "Missing required fields"})
    return jsonify(scheduler.update_appointment(appointment_id, new_date, new_time))

@app.route("/api/doctors/add", methods=["POST"])
def add_doctor():
    data = request.json
    name = data.get("name")
    spec = data.get("specialization")
    exp = data.get("experience")
    max_p = data.get("max_patients", 20)
    shift = data.get("shift_preference", "Morning")
    
    if not all([name, spec, exp]):
        return jsonify({"success": False, "message": "Missing required fields"})
    
    return jsonify(scheduler.add_doctor(name, spec, exp, max_p, shift))

# ==========================
# HEALTH CHECK
# ==========================

@app.route("/api/health")
def health():
    return jsonify({
        "status": "OK",
        "time": datetime.now().isoformat()
    })

# ==========================
# RUN SERVER
# ==========================

if __name__ == "__main__":
    print("🚀 Flask API running on http://localhost:5000")
    app.run(debug=True)
