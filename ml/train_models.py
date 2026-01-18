"""
MACHINE LEARNING MODEL FOR DOCTOR WORKLOAD PREDICTION
- Predicts workload level (Low/Medium/High/Critical)
- Identifies burnout risk
- Provides optimization recommendations
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.cluster import KMeans
import joblib
from sqlalchemy import create_engine
import warnings
warnings.filterwarnings('ignore')

# Database connection
DB_CONFIG = {
    'host': 'switchyard.proxy.rlwy.net',
    'port': 34356,
    'user': 'root',
    'password': 'tgDLzuLigMCkuEVqPndULQUQsrdntmYV',
    'database': 'railway'
}

def load_data():
    """Load data from database"""
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    
    query = """
    SELECT 
        w.doctor_id,
        d.specialization,
        d.experience_years,
        d.max_patients_per_day,
        w.log_date,
        DAYOFWEEK(w.log_date) as day_of_week,
        w.total_patients,
        w.total_hours_worked,
        w.workload_level,
        w.burnout_risk_score
    FROM workload_log w
    JOIN doctors d ON w.doctor_id = d.doctor_id
    """
    
    df = pd.read_sql(query, engine)
    print(f"✅ Loaded {len(df)} records")
    return df

def feature_engineering(df):
    """Create additional features"""
    
    # Encode categorical variables
    le_spec = LabelEncoder()
    df['specialization_encoded'] = le_spec.fit_transform(df['specialization'])
    
    # Time-based features
    df['is_weekend'] = df['day_of_week'].isin([1, 7]).astype(int)
    df['month'] = pd.to_datetime(df['log_date']).dt.month
    
    # Workload metrics
    df['utilization_rate'] = df['total_patients'] / df['max_patients_per_day']
    df['hours_per_patient'] = df['total_hours_worked'] / (df['total_patients'] + 1)
    
    # Rolling averages (7-day)
    df = df.sort_values('log_date')
    df['patients_7day_avg'] = df.groupby('doctor_id')['total_patients'].transform(
        lambda x: x.rolling(7, min_periods=1).mean()
    )
    
    print("✅ Feature engineering completed")
    return df, le_spec

def train_workload_classifier(df):
    """Train model to predict workload level"""
    
    # Features and target
    feature_cols = [
        'specialization_encoded', 'experience_years', 'max_patients_per_day',
        'day_of_week', 'is_weekend', 'month', 'total_patients', 
        'total_hours_worked', 'utilization_rate', 'patients_7day_avg'
    ]
    
    X = df[feature_cols]
    y = df['workload_level']
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train Random Forest
    rf_model = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        random_state=42,
        class_weight='balanced'
    )
    
    rf_model.fit(X_train_scaled, y_train)
    
    # Predictions
    y_pred = rf_model.predict(X_test_scaled)
    
    # Evaluation
    print("\n" + "="*50)
    print("WORKLOAD LEVEL CLASSIFICATION RESULTS")
    print("="*50)
    print(f"\nAccuracy: {accuracy_score(y_test, y_pred):.3f}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    
    # Feature importance
    feature_importance = pd.DataFrame({
        'feature': feature_cols,
        'importance': rf_model.feature_importances_
    }).sort_values('importance', ascending=False)
    
    print("\nTop 5 Important Features:")
    print(feature_importance.head())
    
    # Save model
    joblib.dump(rf_model, 'models/workload_classifier.pkl')
    joblib.dump(scaler, 'models/scaler.pkl')
    
    return rf_model, scaler, feature_importance

def train_burnout_predictor(df):
    """Train regression model to predict burnout risk"""
    
    feature_cols = [
        'specialization_encoded', 'experience_years', 'total_patients',
        'total_hours_worked', 'utilization_rate', 'patients_7day_avg'
    ]
    
    X = df[feature_cols]
    y = df['burnout_risk_score']
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    
    # Train Gradient Boosting
    gb_model = GradientBoostingRegressor(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=5,
        random_state=42
    )
    
    gb_model.fit(X_train, y_train)
    
    # Predictions
    y_pred = gb_model.predict(X_test)
    
    # Evaluation
    mse = np.mean((y_test - y_pred) ** 2)
    mae = np.mean(np.abs(y_test - y_pred))
    
    print("\n" + "="*50)
    print("BURNOUT RISK PREDICTION RESULTS")
    print("="*50)
    print(f"Mean Squared Error: {mse:.4f}")
    print(f"Mean Absolute Error: {mae:.4f}")
    
    # Save model
    joblib.dump(gb_model, 'models/burnout_predictor.pkl')
    
    return gb_model

def cluster_doctors(df):
    """Cluster doctors by workload patterns"""
    
    # Aggregate doctor-level metrics
    doctor_metrics = df.groupby('doctor_id').agg({
        'total_patients': 'mean',
        'total_hours_worked': 'mean',
        'utilization_rate': 'mean',
        'burnout_risk_score': 'mean'
    }).reset_index()
    
    # K-Means clustering
    X = doctor_metrics[['total_patients', 'total_hours_worked', 'utilization_rate']]
    
    kmeans = KMeans(n_clusters=3, random_state=42)
    doctor_metrics['cluster'] = kmeans.fit_predict(X)
    
    # Label clusters
    cluster_labels = {
        doctor_metrics.groupby('cluster')['total_patients'].mean().idxmin(): 'Low Workload',
        doctor_metrics.groupby('cluster')['total_patients'].mean().idxmax(): 'High Workload',
    }
    
    remaining = set(range(3)) - set(cluster_labels.keys())
    cluster_labels[list(remaining)[0]] = 'Medium Workload'
    
    doctor_metrics['cluster_label'] = doctor_metrics['cluster'].map(cluster_labels)
    
    print("\n" + "="*50)
    print("DOCTOR CLUSTERING RESULTS")
    print("="*50)
    print(doctor_metrics.groupby('cluster_label').agg({
        'total_patients': 'mean',
        'total_hours_worked': 'mean',
        'utilization_rate': 'mean'
    }).round(2))
    
    # Save model
    joblib.dump(kmeans, 'models/doctor_clusters.pkl')
    
    return doctor_metrics, kmeans

def generate_recommendations(df, doctor_id):
    """Generate personalized recommendations for a doctor"""
    
    doctor_data = df[df['doctor_id'] == doctor_id].tail(7)
    
    if len(doctor_data) == 0:
        return "No data available for this doctor"
    
    avg_patients = doctor_data['total_patients'].mean()
    avg_hours = doctor_data['total_hours_worked'].mean()
    avg_burnout = doctor_data['burnout_risk_score'].mean()
    
    recommendations = []
    
    if avg_patients > 20:
        recommendations.append("🔴 High patient load detected. Consider redistributing patients.")
    
    if avg_hours > 6:
        recommendations.append("🔴 Extended working hours. Reduce shift length or add breaks.")
    
    if avg_burnout > 0.7:
        recommendations.append("⚠️ High burnout risk. Immediate intervention needed.")
    elif avg_burnout > 0.5:
        recommendations.append("⚠️ Moderate burnout risk. Monitor closely.")
    
    if avg_patients < 10:
        recommendations.append("✅ Capacity available. Can accept more patients.")
    
    if len(recommendations) == 0:
        recommendations.append("✅ Doctor workload is optimal.")
    
    return "\n".join(recommendations)

def predict_tomorrow_workload(doctor_id, specialization, day_of_week):
    """Predict tomorrow's workload for a doctor"""
    
    # Load models
    rf_model = joblib.load('models/workload_classifier.pkl')
    scaler = joblib.load('models/scaler.pkl')
    
    # Create feature vector (sample)
    features = np.array([[
        1,  # specialization_encoded (simplified)
        10,  # experience_years
        20,  # max_patients_per_day
        day_of_week,
        1 if day_of_week in [1, 7] else 0,  # is_weekend
        pd.Timestamp.now().month,
        15,  # avg total_patients
        5.0,  # avg total_hours_worked
        0.75,  # utilization_rate
        15  # patients_7day_avg
    ]])
    
    features_scaled = scaler.transform(features)
    prediction = rf_model.predict(features_scaled)[0]
    
    return prediction

if __name__ == "__main__":
    print("🤖 Starting Machine Learning Pipeline...")
    print("="*50)
    
    # Create models directory
    import os
    os.makedirs('models', exist_ok=True)
    
    # Load and prepare data
    df = load_data()
    df, label_encoder = feature_engineering(df)
    
    # Train models
    print("\n🎯 Training Workload Classifier...")
    rf_model, scaler, feature_imp = train_workload_classifier(df)
    
    print("\n🎯 Training Burnout Predictor...")
    gb_model = train_burnout_predictor(df)
    
    print("\n🎯 Clustering Doctors...")
    clusters, kmeans = cluster_doctors(df)
    
    print("\n" + "="*50)
    print("✅ Machine Learning Pipeline Completed!")
    print("="*50)
    print("\nModels saved:")
    print("  - workload_classifier.pkl")
    print("  - burnout_predictor.pkl")
    print("  - doctor_clusters.pkl")
    print("  - scaler.pkl")