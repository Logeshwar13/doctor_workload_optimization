-- ================================================
-- DATABASE MIGRATION: ADD UNIQUE CONSTRAINT
-- Prevents duplicate appointments for same doctor
-- ================================================

USE hospital_workload;

-- STEP 1: Check for existing duplicates
SELECT 
    doctor_id, 
    appointment_date, 
    appointment_time, 
    COUNT(*) as duplicate_count
FROM appointments
GROUP BY doctor_id, appointment_date, appointment_time
HAVING COUNT(*) > 1;

-- STEP 2: Remove duplicates (keep only the earliest created)
-- This creates a backup first
CREATE TABLE IF NOT EXISTS appointments_backup_before_constraint 
SELECT * FROM appointments;

-- Delete duplicates, keeping only the first occurrence
DELETE a1 FROM appointments a1
INNER JOIN appointments a2 
WHERE 
    a1.appointment_id > a2.appointment_id
    AND a1.doctor_id = a2.doctor_id
    AND a1.appointment_date = a2.appointment_date
    AND a1.appointment_time = a2.appointment_time;

-- STEP 3: Add the unique constraint
ALTER TABLE appointments 
ADD CONSTRAINT unique_doctor_appointment 
UNIQUE (doctor_id, appointment_date, appointment_time);

-- STEP 4: Add additional helpful indexes
CREATE INDEX idx_appointments_datetime ON appointments(appointment_date, appointment_time);
CREATE INDEX idx_appointments_status ON appointments(status);

-- Verify constraint was added
SHOW CREATE TABLE appointments;

SELECT 'Migration completed successfully!' as status;
