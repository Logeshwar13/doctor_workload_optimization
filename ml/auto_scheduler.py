"""
AUTOMATIC DOCTOR SCHEDULING SYSTEM
Uses optimization algorithms to schedule doctors efficiently
(SQLAlchemy 2.x compatible)
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
import json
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
# SCHEDULER CLASS
# ============================

class DoctorScheduler:
    """Auto-scheduler for optimal doctor assignment"""

    def __init__(self):
        self.engine = create_engine(
            f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
            f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
        )

    # ============================
    # DOCTOR AVAILABILITY
    # ============================

    def get_doctor_availability(self, date):
        query = text("""
        SELECT 
            d.doctor_id,
            d.doctor_name,
            d.specialization,
            d.max_patients_per_day,
            d.shift_preference,
            d.experience_years,
            COALESCE(daily.patients_today, 0) AS current_patients,
            COALESCE(burnout.burnout_risk_score, 0) AS burnout_risk
        FROM doctors d
        LEFT JOIN (
            SELECT doctor_id, COUNT(*) AS patients_today
            FROM appointments
            WHERE appointment_date = :date
            GROUP BY doctor_id
        ) daily ON d.doctor_id = daily.doctor_id
        LEFT JOIN (
            SELECT doctor_id, AVG(burnout_risk_score) AS burnout_risk_score
            FROM workload_log
            WHERE log_date >= DATE_SUB(:date, INTERVAL 7 DAY)
            GROUP BY doctor_id
        ) burnout ON d.doctor_id = burnout.doctor_id
        WHERE d.is_active = 1
        ORDER BY d.specialization, current_patients
        """)

        return pd.read_sql(query, self.engine, params={"date": date})

    # ============================
    # SCORING LOGIC
    # ============================

    def calculate_doctor_score(self, row):
        utilization = row["current_patients"] / row["max_patients_per_day"]
        burnout_penalty = row["burnout_risk"] * 50
        experience_bonus = row["experience_years"] * 2
        return (utilization * 100) + burnout_penalty - experience_bonus

    # ============================
    # APPOINTMENT ASSIGNMENT
    # ============================

    def assign_appointment(
        self,
        patient_id,
        specialization,
        appointment_date,
        appointment_time,
        appointment_type="OPD",
    ):
        doctors = self.get_doctor_availability(appointment_date)
        available = doctors[doctors["specialization"] == specialization].copy()

        if available.empty:
            return {
                "success": False,
                "message": f"No doctors available for {specialization}",
            }

        available = available[
            available["current_patients"] < available["max_patients_per_day"]
        ]

        if available.empty:
            return {
                "success": False,
                "message": f"All {specialization} doctors are at capacity",
            }

        # Sort by score to try best doctors first
        available["score"] = available.apply(self.calculate_doctor_score, axis=1)
        available = available.sort_values("score")

        # ✅ CHECK FOR DUPLICATE APPOINTMENT
        check_duplicate_sql = text("""
        SELECT COUNT(*) as count
        FROM appointments
        WHERE doctor_id = :doctor_id
        AND appointment_date = :date
        AND appointment_time = :time
        """)

        insert_sql = text("""
        INSERT INTO appointments
        (patient_id, doctor_id, appointment_date, appointment_time, appointment_type, status)
        VALUES
        (:patient_id, :doctor_id, :date, :time, :type, 'Scheduled')
        """)

        # ✅ TRY EACH AVAILABLE DOCTOR UNTIL ONE IS FREE AT THIS TIME
        tried_doctors = []
        
        for _, doctor in available.iterrows():
            try:
                with self.engine.connect() as conn:
                    # Check if this doctor is free at this time
                    result = conn.execute(
                        check_duplicate_sql,
                        {
                            "doctor_id": int(doctor["doctor_id"]),
                            "date": appointment_date,
                            "time": appointment_time,
                        },
                    ).fetchone()
                    
                    if result[0] > 0:
                        # This doctor is busy, try next one
                        tried_doctors.append(doctor["doctor_name"])
                        continue
                    
                    # This doctor is free! Book the appointment
                    conn.execute(
                        insert_sql,
                        {
                            "patient_id": patient_id,
                            "doctor_id": int(doctor["doctor_id"]),
                            "date": appointment_date,
                            "time": appointment_time,
                            "type": appointment_type,
                        },
                    )
                    conn.commit()

                # Success!
                message = f"Appointment scheduled with {doctor['doctor_name']}"
                if tried_doctors:
                    message += f" (Note: {', '.join(tried_doctors)} busy at this time)"
                
                return {
                    "success": True,
                    "doctor_id": int(doctor["doctor_id"]),
                    "doctor_name": doctor["doctor_name"],
                    "current_load": int(doctor["current_patients"] + 1),
                    "capacity": int(doctor["max_patients_per_day"]),
                    "utilization": f"{((doctor['current_patients'] + 1) / doctor['max_patients_per_day'] * 100):.1f}%",
                    "message": message,
                }

            except Exception as e:
                if "unique_doctor_appointment" in str(e).lower():
                    # Constraint violation, try next doctor
                    tried_doctors.append(doctor["doctor_name"])
                    continue
                else:
                    # Other error, return it
                    return {"success": False, "message": f"Database error: {str(e)}"}
        
        # If we get here, all doctors are busy at this time
        return {
            "success": False,
            "message": f"All {specialization} doctors are busy at {appointment_time} on {appointment_date}. Tried: {', '.join(tried_doctors)}",
        }

    # ============================
    # WEEKLY SHIFT SCHEDULING
    # ============================

    def schedule_weekly_shifts(self, start_date):
        doctors = pd.read_sql(
            "SELECT * FROM doctors WHERE is_active = 1", self.engine
        )
        shifts = pd.read_sql("SELECT * FROM shifts", self.engine)

        schedule = []
        
        # Clear existing schedule for this week to avoid duplicates if re-run
        end_date = (datetime.strptime(start_date, "%Y-%m-%d") + timedelta(days=6)).strftime("%Y-%m-%d")
        with self.engine.connect() as conn:
            conn.execute(text("DELETE FROM doctor_shifts WHERE assignment_date BETWEEN :start AND :end"), 
                         {"start": start_date, "end": end_date})
            conn.commit()

        for i in range(7):
            date_obj = datetime.strptime(start_date, "%Y-%m-%d") + timedelta(days=i)
            date_str = date_obj.strftime("%Y-%m-%d")

            is_weekend = date_obj.weekday() >= 5
            doctors_per_shift = 2 if is_weekend else 3
            
            # Track doctors already assigned today
            assigned_today = set()

            for _, shift in shifts.iterrows():
                # Filter out doctors already assigned today
                available = doctors[~doctors["doctor_id"].isin(assigned_today)].copy()
                
                if available.empty:
                    continue

                # Simple scoring: prefer doctors with less experience for more shifts (rotation-like)
                # or just randomize to distribute load
                available["score"] = available["experience_years"] + np.random.rand(len(available)) * 5
                
                selected = available.nsmallest(min(doctors_per_shift, len(available)), "score")

                for _, d in selected.iterrows():
                    doc_id = int(d["doctor_id"])
                    schedule.append(
                        {
                            "doctor_id": doc_id,
                            "shift_id": int(shift["shift_id"]),
                            "assignment_date": date_str,
                            "status": "Scheduled",
                        }
                    )
                    assigned_today.add(doc_id)

        if schedule:
            pd.DataFrame(schedule).to_sql(
                "doctor_shifts", self.engine, if_exists="append", index=False
            )

        return schedule

    def get_weekly_schedule(self, start_date):
        """Fetch the weekly schedule starting from a specific date"""
        end_date = (datetime.strptime(start_date, "%Y-%m-%d") + timedelta(days=6)).strftime("%Y-%m-%d")
        query = text("""
            SELECT 
                ds.assignment_date,
                s.shift_name,
                s.start_time,
                s.end_time,
                d.doctor_name,
                d.specialization
            FROM doctor_shifts ds
            JOIN doctors d ON ds.doctor_id = d.doctor_id
            JOIN shifts s ON ds.shift_id = s.shift_id
            WHERE ds.assignment_date BETWEEN :start AND :end
            ORDER BY ds.assignment_date, s.start_time
        """)
        df = pd.read_sql(query, self.engine, params={"start": start_date, "end": end_date})
        
        # Format times for JSON to avoid "0 days HH:MM:SS" issue
        def format_time(t):
            if pd.isna(t): return ""
            if isinstance(t, timedelta):
                total_seconds = int(t.total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                return f"{hours:02d}:{minutes:02d}"
            return str(t)

        df['start_time'] = df['start_time'].apply(format_time)
        df['end_time'] = df['end_time'].apply(format_time)
        df['assignment_date'] = df['assignment_date'].astype(str)
        
        return df.to_dict("records")

    # ============================
    # WORKLOAD OPTIMIZATION
    # ============================

    def optimize_current_workload(self):
        """Actually redistribute appointments from highly loaded to underutilized doctors"""
        today = datetime.now().strftime("%Y-%m-%d")

        # Find doctors at or above 70% utilization
        overloaded_query = text("""
        SELECT 
            d.doctor_id,
            d.doctor_name,
            d.specialization,
            d.max_patients_per_day,
            COUNT(*) AS current_patients
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.appointment_date = :today AND a.status = 'Scheduled'
        GROUP BY d.doctor_id
        HAVING current_patients >= d.max_patients_per_day * 0.7
        """)

        overloaded = pd.read_sql(overloaded_query, self.engine, params={"today": today})

        if overloaded.empty:
            return {
                "success": True,
                "message": "No optimization needed - all doctors within capacity",
                "redistributed": 0,
                "details": []
            }

        # Find underutilized doctors (<60% capacity)
        underutilized_query = text("""
        SELECT 
            d.doctor_id,
            d.doctor_name,
            d.specialization,
            d.max_patients_per_day,
            COALESCE(COUNT(a.appointment_id), 0) AS current_patients
        FROM doctors d
        LEFT JOIN appointments a ON d.doctor_id = a.doctor_id 
            AND a.appointment_date = :today 
            AND a.status = 'Scheduled'
        WHERE d.is_active = 1
        GROUP BY d.doctor_id
        HAVING current_patients < d.max_patients_per_day * 0.6
        """)

        underutilized = pd.read_sql(underutilized_query, self.engine, params={"today": today})

        redistributed_count = 0
        redistribution_log = []
        unmovable_appointments = []  # Track appointments that couldn't be moved

        # Redistribute appointments
        for _, overloaded_doc in overloaded.iterrows():
            # Calculate how many to move to reach ~50% utilization (well below 70% limit)
            target_load = int(overloaded_doc['max_patients_per_day'] * 0.5)
            excess = max(1, int(overloaded_doc['current_patients'] - target_load))
            
            # Find underutilized doctors in same specialization
            available = underutilized[
                underutilized['specialization'] == overloaded_doc['specialization']
            ].copy()
            
            if available.empty:
                # No underutilized doctors in this specialization
                # Fetch this doctor's appointments to include their IDs
                appointments_query = text("""
                SELECT appointment_id, patient_id, appointment_time
                FROM appointments
                WHERE doctor_id = :doctor_id 
                AND appointment_date = :today
                AND status = 'Scheduled'
                ORDER BY appointment_time
                """)
                
                doctor_appointments = pd.read_sql(
                    appointments_query, 
                    self.engine, 
                    params={
                        "doctor_id": int(overloaded_doc['doctor_id']),
                        "today": today
                    }
                )
                
                # Add each appointment individually with its ID
                for _, appt in doctor_appointments.iterrows():
                    appt_time = appt['appointment_time']
                    if hasattr(appt_time, 'strftime'):
                        appt_time_str = appt_time.strftime('%H:%M:%S')
                    else:
                        appt_time_str = str(appt_time)
                    
                    unmovable_appointments.append({
                        "doctor": overloaded_doc['doctor_name'],
                        "appointment_id": int(appt['appointment_id']),
                        "patient_id": int(appt['patient_id']),
                        "appointment_time": appt_time_str,
                        "reason": "no_available_doctors",
                        "message": f"No underutilized {overloaded_doc['specialization']} doctors available"
                    })
                continue
            
            # Get appointments to move
            appointments_query = text("""
            SELECT appointment_id, patient_id, appointment_time
            FROM appointments
            WHERE doctor_id = :doctor_id 
            AND appointment_date = :today
            AND status = 'Scheduled'
            ORDER BY appointment_time DESC
            LIMIT :limit
            """)
            
            appointments_to_move = pd.read_sql(
                appointments_query, 
                self.engine, 
                params={
                    "doctor_id": int(overloaded_doc['doctor_id']),
                    "today": today,
                    "limit": excess
                }
            )
            
            # Move appointments
            for _, appt in appointments_to_move.iterrows():
                if available.empty:
                    # Ran out of available doctors
                    appt_time = appt['appointment_time']
                    if hasattr(appt_time, 'strftime'):
                        appt_time_str = appt_time.strftime('%H:%M:%S')
                    else:
                        appt_time_str = str(appt_time)
                    
                    unmovable_appointments.append({
                        "doctor": overloaded_doc['doctor_name'],
                        "appointment_id": int(appt['appointment_id']),
                        "patient_id": int(appt['patient_id']),
                        "appointment_time": appt_time_str,
                        "reason": "all_doctors_busy",
                        "message": f"All {overloaded_doc['specialization']} doctors busy at {appt_time_str}"
                    })
                    break
                
                # Try to find an available doctor for this appointment time
                moved = False
                attempts = 0
                max_attempts = len(available)
                
                while not moved and attempts < max_attempts and not available.empty:
                    # Pick doctor with lowest current load
                    target_doc = available.nsmallest(1, 'current_patients').iloc[0]
                    
                    # Convert appointment time to proper format
                    appt_time = appt['appointment_time']
                    if hasattr(appt_time, 'strftime'):
                        # It's a time object
                        appt_time_str = appt_time.strftime('%H:%M:%S')
                    else:
                        # It's already a string or timedelta
                        appt_time_str = str(appt_time)
                    
                    try:
                        with self.engine.connect() as conn:
                            # Check if target doctor is available at this time
                            check_availability_sql = text("""
                            SELECT COUNT(*) as count
                            FROM appointments
                            WHERE doctor_id = :doctor_id
                            AND appointment_date = :today
                            AND appointment_time = :time
                            """)
                            
                            availability_check = conn.execute(
                                check_availability_sql,
                                {
                                    "doctor_id": int(target_doc['doctor_id']),
                                    "today": today,
                                    "time": appt_time_str
                                }
                            ).fetchone()
                            
                            # If doctor is busy at this time, try next doctor
                            if availability_check[0] > 0:
                                available = available[available['doctor_id'] != target_doc['doctor_id']]
                                attempts += 1
                                continue
                            
                            # Doctor is available! Update the appointment
                            update_sql = text("""
                            UPDATE appointments
                            SET doctor_id = :new_doctor_id
                            WHERE appointment_id = :appointment_id
                            """)
                            
                            conn.execute(
                                update_sql,
                                {
                                    "new_doctor_id": int(target_doc['doctor_id']),
                                    "appointment_id": int(appt['appointment_id'])
                                }
                            )
                            conn.commit()
                        
                        # Success!
                        redistributed_count += 1
                        redistribution_log.append({
                            "from_doctor": overloaded_doc['doctor_name'],
                            "to_doctor": target_doc['doctor_name'],
                            "appointment_time": appt_time_str,
                            "patient_id": int(appt['patient_id'])
                        })
                        
                        # Update available doctor's count
                        available.loc[
                            available['doctor_id'] == target_doc['doctor_id'], 
                            'current_patients'
                        ] += 1
                        
                        moved = True
                        
                    except Exception as e:
                        print(f"Error redistributing appointment: {e}")
                        available = available[available['doctor_id'] != target_doc['doctor_id']]
                        attempts += 1
                
                # If we couldn't move this appointment, track it
                if not moved:
                    unmovable_appointments.append({
                        "doctor": overloaded_doc['doctor_name'],
                        "appointment_id": int(appt['appointment_id']),
                        "patient_id": int(appt['patient_id']),
                        "appointment_time": appt_time_str,
                        "reason": "time_conflict",
                        "message": f"All {overloaded_doc['specialization']} doctors busy at {appt_time_str}"
                    })
        
        # Build response message
        if redistributed_count > 0 and len(unmovable_appointments) == 0:
            message = f"✅ Fully optimized - {redistributed_count} appointments redistributed"
            needs_rescheduling = False
        elif redistributed_count > 0 and len(unmovable_appointments) > 0:
            message = f"⚠️ Partially optimized - {redistributed_count} moved, {len(unmovable_appointments)} need rescheduling"
            needs_rescheduling = True
        elif len(unmovable_appointments) > 0:
            message = f"⚠️ Cannot optimize - {len(unmovable_appointments)} appointments need rescheduling or additional doctors"
            needs_rescheduling = True
        else:
            message = "No optimization performed"
            needs_rescheduling = False
        
        return {
            "success": True,
            "message": message,
            "redistributed": redistributed_count,
            "needs_rescheduling": needs_rescheduling,
            "unmovable_count": len(unmovable_appointments),
            "unmovable_appointments": unmovable_appointments,
            "details": redistribution_log
        }

    # ============================
    # AUTO-RESCHEDULE CONFLICTS
    # ============================

    def auto_reschedule_appointments(self, appointment_ids):
        """Automatically find and reschedule appointments to free time slots"""
        today = datetime.now().strftime("%Y-%m-%d")
        rescheduled_count = 0
        rescheduled_log = []
        failed_reschedules = []
        
        for appt_id in appointment_ids:
            try:
                # Get appointment details
                appt_query = text("""
                SELECT a.appointment_id, a.patient_id, a.doctor_id, a.appointment_time,
                       d.doctor_name, d.specialization
                FROM appointments a
                JOIN doctors d ON a.doctor_id = d.doctor_id
                WHERE a.appointment_id = :appt_id
                AND a.appointment_date = :today
                """)
                
                with self.engine.connect() as conn:
                    result = conn.execute(appt_query, {"appt_id": appt_id, "today": today}).fetchone()
                    
                    if not result:
                        failed_reschedules.append({
                            "appointment_id": appt_id,
                            "reason": "Appointment not found"
                        })
                        continue
                    
                    appt_id, patient_id, doctor_id, old_time, doctor_name, specialization = result
                    
                    # Find available time slots for this doctor
                    available_slots_query = text("""
                    SELECT DISTINCT TIME_FORMAT(t.slot_time, '%H:%i:%s') as available_slot
                    FROM (
                        SELECT ADDTIME('08:00:00', SEC_TO_TIME(n * 1800)) as slot_time
                        FROM (
                            SELECT 0 as n UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
                            UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9
                            UNION SELECT 10 UNION SELECT 11 UNION SELECT 12 UNION SELECT 13 UNION SELECT 14
                            UNION SELECT 15 UNION SELECT 16 UNION SELECT 17 UNION SELECT 18 UNION SELECT 19
                        ) numbers
                    ) t
                    WHERE t.slot_time < '18:00:00'
                    AND NOT EXISTS (
                        SELECT 1 FROM appointments a
                        WHERE a.doctor_id = :doctor_id
                        AND a.appointment_date = :today
                        AND a.appointment_time = t.slot_time
                    )
                    ORDER BY t.slot_time
                    LIMIT 1
                    """)
                    
                    available_slot = conn.execute(
                        available_slots_query,
                        {"doctor_id": doctor_id, "today": today}
                    ).fetchone()
                    
                    if available_slot:
                        new_time = available_slot[0]
                        
                        # Update appointment to new time
                        update_query = text("""
                        UPDATE appointments
                        SET appointment_time = :new_time
                        WHERE appointment_id = :appt_id
                        """)
                        
                        conn.execute(update_query, {"new_time": new_time, "appt_id": appt_id})
                        conn.commit()
                        
                        rescheduled_count += 1
                        rescheduled_log.append({
                            "appointment_id": appt_id,
                            "doctor": doctor_name,
                            "old_time": str(old_time),
                            "new_time": new_time
                        })
                    else:
                        failed_reschedules.append({
                            "appointment_id": appt_id,
                            "doctor": doctor_name,
                            "reason": "No available time slots"
                        })
                        
            except Exception as e:
                failed_reschedules.append({
                    "appointment_id": appt_id,
                    "reason": f"Error: {str(e)}"
                })
        
        if rescheduled_count > 0:
            message = f"✅ Rescheduled {rescheduled_count} appointments to available time slots"
        else:
            message = "⚠️ Could not reschedule any appointments - no available time slots"
        
        return {
            "success": True,
            "message": message,
            "rescheduled": rescheduled_count,
            "rescheduled_appointments": rescheduled_log,
            "failed": failed_reschedules
        }

    # ============================
    # APPOINTMENT MANAGEMENT
    # ============================

    def cancel_appointment(self, appointment_id):
        """Cancel an appointment"""
        try:
            with self.engine.connect() as conn:
                sql = text("UPDATE appointments SET status = 'Cancelled' WHERE appointment_id = :id")
                conn.execute(sql, {"id": appointment_id})
                conn.commit()
            return {"success": True, "message": f"Appointment #{appointment_id} cancelled"}
        except Exception as e:
            return {"success": False, "message": str(e)}

    def update_appointment(self, appointment_id, new_date, new_time):
        """Update appointment date and time"""
        try:
            with self.engine.connect() as conn:
                sql = text("""
                    UPDATE appointments 
                    SET appointment_date = :date, appointment_time = :time 
                    WHERE appointment_id = :id
                """)
                conn.execute(sql, {"id": appointment_id, "date": new_date, "time": new_time})
                conn.commit()
            return {"success": True, "message": f"Appointment #{appointment_id} rescheduled to {new_date} {new_time}"}
        except Exception as e:
            return {"success": False, "message": str(e)}

    # ============================
    # DOCTOR MANAGEMENT
    # ============================

    def add_doctor(self, name, specialization, experience, max_patients=20, shift_pref='Morning'):
        """Add a new doctor to the system"""
        try:
            with self.engine.connect() as conn:
                sql = text("""
                    INSERT INTO doctors (doctor_name, specialization, experience_years, max_patients_per_day, shift_preference)
                    VALUES (:name, :spec, :exp, :max_p, :shift)
                """)
                conn.execute(sql, {
                    "name": name,
                    "spec": specialization,
                    "exp": experience,
                    "max_p": max_patients,
                    "shift": shift_pref
                })
                conn.commit()
            return {"success": True, "message": f"Doctor {name} added successfully"}
        except Exception as e:
            return {"success": False, "message": str(e)}

    # ============================
    # SMART RECOMMENDATIONS
    # ============================

    def get_scheduling_recommendations(self):
        today = datetime.now().strftime("%Y-%m-%d")

        query = text("""
        SELECT 
            d.specialization,
            COUNT(DISTINCT d.doctor_id) AS doctors_scheduled,
            COUNT(a.appointment_id) AS appointments_today
        FROM doctors d
        LEFT JOIN appointments a 
            ON d.doctor_id = a.doctor_id 
            AND a.appointment_date = :today
        WHERE d.is_active = 1
        GROUP BY d.specialization
        """)

        df = pd.read_sql(query, self.engine, params={"today": today})

        recommendations = []

        for _, r in df.iterrows():
            avg = r["appointments_today"] / max(r["doctors_scheduled"], 1)
            if avg > 18:
                recommendations.append(
                    {
                        "type": "critical",
                        "message": f"High demand in {r['specialization']}",
                    }
                )
            elif avg < 8:
                recommendations.append(
                    {
                        "type": "optimization",
                        "message": f"Low demand in {r['specialization']}",
                    }
                )

        return recommendations


# ============================
# CLI TEST
# ============================

if __name__ == "__main__":
    print("🤖 AUTO-SCHEDULING SYSTEM")
    print("=" * 60)

    scheduler = DoctorScheduler()

    print("\n📋 TEST: Auto-assign appointment")
    result = scheduler.assign_appointment(
        patient_id=1,
        specialization="Cardiology",
        appointment_date="2026-01-17",
        appointment_time="10:00:00",
    )
    print(json.dumps(result, indent=2))

    print("\n💡 SCHEDULING RECOMMENDATIONS:")
    for rec in scheduler.get_scheduling_recommendations():
        print(f"[{rec['type'].upper()}] {rec['message']}")

    print("\n✅ Scheduler ready for integration!")
