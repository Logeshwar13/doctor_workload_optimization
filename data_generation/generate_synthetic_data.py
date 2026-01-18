"""
SYNTHETIC DATA GENERATOR FOR HOSPITAL WORKLOAD OPTIMIZATION
Generates realistic appointment and workload data
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import pymysql
from sqlalchemy import create_engine

# Database connection
DB_CONFIG = {
    'host': 'switchyard.proxy.rlwy.net',
    'port': 34356,
    'user': 'root',
    'password': 'tgDLzuLigMCkuEVqPndULQUQsrdntmYV',
    'database': 'railway'
}

def create_connection():
    """Create database connection"""
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    return engine

def generate_appointments(num_days=90):
    """Generate synthetic appointment data for last 90 days"""
    
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    
    # Load doctors and patients
    doctors_df = pd.read_sql("SELECT * FROM doctors WHERE is_active = 1", engine)
    patients_df = pd.read_sql("SELECT patient_id FROM patients", engine)
    
    appointments = []
    
    # Generate appointments for last 90 days
    start_date = datetime.now() - timedelta(days=num_days)
    
    for day in range(num_days):
        current_date = start_date + timedelta(days=day)
        
        # Weekend reduction (30% fewer appointments)
        is_weekend = current_date.weekday() >= 5
        daily_appointments = random.randint(40, 80) if not is_weekend else random.randint(20, 40)
        
        for _ in range(daily_appointments):
            doctor = doctors_df.sample(1).iloc[0]
            patient_id = random.choice(patients_df['patient_id'].tolist())
            
            # Appointment times between 8 AM to 8 PM
            hour = random.randint(8, 19)
            minute = random.choice([0, 15, 30, 45])
            
            appointment_types = ['OPD', 'Emergency', 'Follow-up']
            weights = [0.6, 0.2, 0.2]  # OPD most common
            app_type = random.choices(appointment_types, weights=weights)[0]
            
            # Consultation duration (varies by type)
            if app_type == 'Emergency':
                duration = random.randint(30, 90)
            elif app_type == 'Follow-up':
                duration = random.randint(10, 20)
            else:
                duration = random.randint(15, 30)
            
            # Waiting time (realistic distribution)
            waiting_time = max(0, int(np.random.normal(15, 10)))
            
            appointments.append({
                'patient_id': patient_id,
                'doctor_id': doctor['doctor_id'],
                'appointment_date': current_date.date(),
                'appointment_time': f"{hour:02d}:{minute:02d}:00",
                'appointment_type': app_type,
                'status': 'Completed',
                'consultation_duration': duration,
                'waiting_time': waiting_time
            })
    
    # Create DataFrame and insert
    appointments_df = pd.DataFrame(appointments)
    appointments_df.to_sql('appointments', engine, if_exists='append', index=False)
    
    print(f"✅ Generated {len(appointments)} appointments")
    return appointments_df

def generate_doctor_shifts(num_days=90):
    """Generate doctor shift assignments"""
    
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    
    doctors_df = pd.read_sql("SELECT * FROM doctors WHERE is_active = 1", engine)
    shifts_df = pd.read_sql("SELECT * FROM shifts", engine)
    
    assignments = []
    start_date = datetime.now() - timedelta(days=num_days)
    
    for day in range(num_days):
        current_date = start_date + timedelta(days=day)
        
        for _, doctor in doctors_df.iterrows():
            # 90% attendance probability
            if random.random() < 0.9:
                # Assign preferred shift mostly
                if random.random() < 0.8:
                    shift = shifts_df[shifts_df['shift_name'] == doctor['shift_preference']].iloc[0]
                else:
                    shift = shifts_df.sample(1).iloc[0]
                
                assignments.append({
                    'doctor_id': doctor['doctor_id'],
                    'shift_id': shift['shift_id'],
                    'assignment_date': current_date.date(),
                    'status': 'Completed'
                })
    
    assignments_df = pd.DataFrame(assignments)
    assignments_df.to_sql('doctor_shifts', engine, if_exists='append', index=False)
    
    print(f"✅ Generated {len(assignments)} shift assignments")
    return assignments_df

def calculate_workload_logs():
    """Calculate and store workload metrics"""
    
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    
    query = """
    SELECT 
        a.doctor_id,
        a.appointment_date as log_date,
        COUNT(*) as total_patients,
        SUM(a.consultation_duration) / 60.0 as total_hours_worked
    FROM appointments a
    WHERE a.status = 'Completed'
    GROUP BY a.doctor_id, a.appointment_date
    """
    
    workload_df = pd.read_sql(query, engine)
    
    # Calculate workload level
    def classify_workload(row):
        patients = row['total_patients']
        hours = row['total_hours_worked']
        
        if patients > 25 or hours > 7:
            return 'Critical', 0.85 + random.random() * 0.15
        elif patients > 18 or hours > 5:
            return 'High', 0.60 + random.random() * 0.25
        elif patients > 12 or hours > 3:
            return 'Medium', 0.30 + random.random() * 0.30
        else:
            return 'Low', 0.10 + random.random() * 0.20
    
    workload_df[['workload_level', 'burnout_risk_score']] = workload_df.apply(
        lambda row: pd.Series(classify_workload(row)), axis=1
    )
    
    workload_df.to_sql('workload_log', engine, if_exists='append', index=False)
    
    print(f"✅ Generated {len(workload_df)} workload log entries")
    return workload_df

def generate_additional_patients(num_patients=200):
    """Generate more patient records"""
    
    engine = create_engine(
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    
    first_names = ['Raj', 'Priya', 'Amit', 'Sneha', 'Vikram', 'Anita', 'Suresh', 'Kavita', 'Ravi', 'Meera',
                   'Kiran', 'Neha', 'Arun', 'Divya', 'Rahul', 'Pooja', 'Sanjay', 'Nisha', 'Arjun', 'Swati']
    last_names = ['Kumar', 'Sharma', 'Patel', 'Gupta', 'Singh', 'Desai', 'Reddy', 'Nair', 'Verma', 'Iyer',
                  'Rao', 'Joshi', 'Mehta', 'Khan', 'Mishra', 'Pandey', 'Chopra', 'Shetty', 'Malhotra', 'Kapoor']
    
    medical_conditions = ['Hypertension', 'Diabetes', 'Asthma', 'No major issues', 'Heart disease',
                          'Migraine', 'Back pain', 'Thyroid', 'Arthritis', 'Common cold']
    
    patients = []
    for _ in range(num_patients):
        patients.append({
            'patient_name': f"{random.choice(first_names)} {random.choice(last_names)}",
            'age': random.randint(1, 85),
            'gender': random.choice(['Male', 'Female']),
            'contact_number': f"9{random.randint(100000000, 999999999)}",
            'medical_history': random.choice(medical_conditions)
        })
    
    patients_df = pd.DataFrame(patients)
    patients_df.to_sql('patients', engine, if_exists='append', index=False)
    
    print(f"✅ Generated {num_patients} patient records")

if __name__ == "__main__":
    print("🏥 Starting Data Generation...")
    print("=" * 50)
    
    # Step 1: Generate more patients
    generate_additional_patients(200)
    
    # Step 2: Generate appointments
    generate_appointments(90)
    
    # Step 3: Generate shift assignments
    generate_doctor_shifts(90)
    
    # Step 4: Calculate workload logs
    calculate_workload_logs()
    
    print("=" * 50)
    print("✅ All synthetic data generated successfully!")
    print("\nNext Steps:")
    print("1. Run SQL queries for analysis")
    print("2. Execute ML model training")
    print("3. Build Power BI dashboard")