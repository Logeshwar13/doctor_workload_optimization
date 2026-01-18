"""
SYNTHETIC DATA GENERATOR FOR PROJECT DEMONSTRATION
Generates realistic appointment data with two scenarios:
1. Balanced - Normal workload distribution
2. Overloaded - Some doctors overloaded to demonstrate optimization
"""

import pymysql
from datetime import datetime, timedelta
import random

# Database configuration
DB_CONFIG = {
    "host": "switchyard.proxy.rlwy.net",
    "port": 34356,
    "user": "root",
    "password": "tgDLzuLigMCkuEVqPndULQUQsrdntmYV",
    "database": "railway"
}

def get_connection():
    return pymysql.connect(**DB_CONFIG)

def clear_appointments():
    """Clear all existing appointments"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM appointments")
    cursor.execute("DELETE FROM workload_log")
    conn.commit()
    cursor.close()
    conn.close()
    print("✅ Cleared all existing appointments")

def clear_today_appointments():
    """Clear only today's appointments"""
    conn = get_connection()
    cursor = conn.cursor()
    today = datetime.now().date()
    cursor.execute("DELETE FROM appointments WHERE appointment_date = %s", (today,))
    deleted = cursor.rowcount
    conn.commit()
    cursor.close()
    conn.close()
    print(f"✅ Cleared {deleted} appointments for today ({today})")

def update_past_appointments_status():
    """Mark all past appointments as Completed"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE appointments 
        SET status = 'Completed' 
        WHERE appointment_date < CURDATE() 
        AND status = 'Scheduled'
    """)
    updated = cursor.rowcount
    conn.commit()
    cursor.close()
    conn.close()
    if updated > 0:
        print(f"✅ Marked {updated} past appointments as Completed")

def get_doctors():
    """Get all active doctors"""
    conn = get_connection()
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute("SELECT * FROM doctors WHERE is_active = 1")
    doctors = cursor.fetchall()
    cursor.close()
    conn.close()
    return doctors

def get_patients():
    """Get all patients"""
    conn = get_connection()
    cursor = conn.cursor(pymysql.cursors.DictCursor)
    cursor.execute("SELECT * FROM patients")
    patients = cursor.fetchall()
    cursor.close()
    conn.close()
    return patients

def generate_time_slots():
    """Generate appointment time slots (8 AM to 6 PM, every 30 minutes)"""
    slots = []
    start_hour = 8
    end_hour = 18
    
    for hour in range(start_hour, end_hour):
        slots.append(f"{hour:02d}:00:00")
        slots.append(f"{hour:02d}:30:00")
    
    return slots

def generate_balanced_scenario(target_date=None):
    """
    Generate balanced appointment distribution
    Each doctor gets 30-50% of their capacity
    """
    if target_date is None:
        target_date = datetime.now().date()
    
    doctors = get_doctors()
    patients = get_patients()
    time_slots = generate_time_slots()
    
    appointments = []
    appointment_types = ["OPD", "Follow-up", "Emergency"]
    
    conn = get_connection()
    cursor = conn.cursor()
    
    print(f"\n📊 Generating BALANCED scenario for {target_date}")
    print("=" * 60)
    
    for doctor in doctors:
        # Each doctor gets 30-50% of capacity
        target_patients = int(doctor['max_patients_per_day'] * random.uniform(0.3, 0.5))
        
        # Randomly select time slots for this doctor
        doctor_slots = random.sample(time_slots, min(target_patients, len(time_slots)))
        
        for slot in doctor_slots:
            patient = random.choice(patients)
            appt_type = random.choice(appointment_types)
            waiting_time = random.randint(5, 30)
            
            cursor.execute("""
                INSERT IGNORE INTO appointments 
                (patient_id, doctor_id, appointment_date, appointment_time, 
                 appointment_type, status, waiting_time)
                VALUES (%s, %s, %s, %s, %s, 'Scheduled', %s)
            """, (
                patient['patient_id'],
                doctor['doctor_id'],
                target_date,
                slot,
                appt_type,
                waiting_time
            ))
            
            appointments.append({
                'doctor': doctor['doctor_name'],
                'time': slot,
                'patient': patient['patient_name']
            })
        
        utilization = (target_patients / doctor['max_patients_per_day']) * 100
        print(f"✅ {doctor['doctor_name']:20s} | {target_patients:2d}/{doctor['max_patients_per_day']:2d} patients | {utilization:5.1f}% utilization")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"\n✅ Generated {len(appointments)} balanced appointments")
    return appointments

def generate_overload_scenario(target_date=None):
    """
    Generate overloaded scenario for demonstration
    - Some doctors get 120-150% of capacity (OVERLOADED)
    - Some doctors get 20-40% of capacity (UNDERUTILIZED)
    - Perfect for demonstrating the optimize button!
    """
    if target_date is None:
        target_date = datetime.now().date()
    
    doctors = get_doctors()
    patients = get_patients()
    time_slots = generate_time_slots()
    
    conn = get_connection()
    cursor = conn.cursor()
    
    print(f"\n📊 Generating OVERLOAD scenario for {target_date}")
    print("=" * 60)
    
    # Group doctors by specialization
    specializations = {}
    for doctor in doctors:
        spec = doctor['specialization']
        if spec not in specializations:
            specializations[spec] = []
        specializations[spec].append(doctor)
    
    appointments = []
    appointment_types = ["OPD", "Follow-up", "Emergency"]
    
    for spec, spec_doctors in specializations.items():
        if len(spec_doctors) < 2:
            # If only one doctor, make them moderately loaded
            doctor = spec_doctors[0]
            target_patients = int(doctor['max_patients_per_day'] * 0.7)
        else:
            # Make first doctor OVERLOADED, rest UNDERUTILIZED
            for idx, doctor in enumerate(spec_doctors):
                if idx == 0:
                    # OVERLOAD first doctor (120-150% capacity)
                    target_patients = int(doctor['max_patients_per_day'] * random.uniform(1.2, 1.5))
                else:
                    # UNDERUTILIZE others (20-40% capacity)
                    target_patients = int(doctor['max_patients_per_day'] * random.uniform(0.2, 0.4))
                
                # Generate appointments
                used_slots = set()
                attempts = 0
                scheduled = 0
                
                while scheduled < target_patients and attempts < target_patients * 3:
                    slot = random.choice(time_slots)
                    
                    # Avoid duplicate slots for same doctor
                    if slot in used_slots:
                        attempts += 1
                        continue
                    
                    used_slots.add(slot)
                    patient = random.choice(patients)
                    appt_type = random.choice(appointment_types)
                    waiting_time = random.randint(5, 30)
                    
                    try:
                        cursor.execute("""
                            INSERT IGNORE INTO appointments 
                            (patient_id, doctor_id, appointment_date, appointment_time, 
                             appointment_type, status, waiting_time)
                            VALUES (%s, %s, %s, %s, %s, 'Scheduled', %s)
                        """, (
                            patient['patient_id'],
                            doctor['doctor_id'],
                            target_date,
                            slot,
                            appt_type,
                            waiting_time
                        ))
                        scheduled += 1
                        appointments.append({
                            'doctor': doctor['doctor_name'],
                            'time': slot,
                            'patient': patient['patient_name']
                        })
                    except mysql.connector.IntegrityError:
                        # Duplicate time slot, skip
                        pass
                    
                    attempts += 1
                
                utilization = (scheduled / doctor['max_patients_per_day']) * 100
                status = "🔴 OVERLOADED" if utilization > 100 else "🟡 UNDERUTILIZED" if utilization < 50 else "🟢 NORMAL"
                print(f"{status} | {doctor['doctor_name']:20s} | {scheduled:2d}/{doctor['max_patients_per_day']:2d} patients | {utilization:5.1f}%")
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"\n✅ Generated {len(appointments)} appointments (OVERLOAD scenario)")
    print("\n💡 Now you can click 'Optimize Now' to see the redistribution!")
    return appointments

def generate_weekly_appointments():
    """Generate appointments for next 7 days (starting from tomorrow)"""
    tomorrow = datetime.now().date() + timedelta(days=1)
    
    print(f"\n📅 Generating appointments for next 7 days (starting tomorrow)")
    print("=" * 60)
    
    for i in range(7):
        date = tomorrow + timedelta(days=i)
        day_name = date.strftime("%A")
        
        # Weekend has lower demand
        if date.weekday() >= 5:  # Saturday, Sunday
            print(f"\n{day_name} {date} - Weekend (Low demand)")
            generate_balanced_scenario(date)
        else:
            print(f"\n{day_name} {date} - Weekday (Normal demand)")
            generate_balanced_scenario(date)

def main():
    """Main menu for data generation"""
    # Auto-update past appointments to Completed
    update_past_appointments_status()
    
    print("=" * 60)
    print("🏥 SYNTHETIC DATA GENERATOR FOR DEMO")
    print("=" * 60)
    print("\nChoose a scenario:")
    print("1. Balanced Scenario (Today) - Normal workload distribution")
    print("2. Overload Scenario (Today) - Demonstrate optimization")
    print("3. Weekly Appointments - Next 7 days (from tomorrow)")
    print("4. Clear Today's Appointments Only")
    print("5. Exit")
    
    choice = input("\nEnter choice (1-5): ")
    
    if choice == "1":
        clear_today_appointments()
        generate_balanced_scenario()
        print("\n✅ Balanced scenario created! Refresh your dashboard.")
        
    elif choice == "2":
        clear_today_appointments()
        generate_overload_scenario()
        print("\n✅ Overload scenario created!")
        print("💡 Go to dashboard and click 'Optimize Now' to see magic!")
        
    elif choice == "3":
        generate_weekly_appointments()
        print("\n✅ Weekly appointments created (tomorrow onwards)!")
        print("💡 Check 'Predictions' tab to see 7-day forecast")
        
    elif choice == "4":
        clear_today_appointments()
        print("\n✅ Today's appointments cleared!")
        
    elif choice == "5":
        print("\n👋 Goodbye!")
        return
    
    else:
        print("\n❌ Invalid choice!")

if __name__ == "__main__":
    main()
