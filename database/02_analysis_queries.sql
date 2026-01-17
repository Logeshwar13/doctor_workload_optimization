-- ================================================
-- SQL QUERIES FOR DOCTOR WORKLOAD ANALYSIS
-- ================================================

-- QUERY 1: Doctor-wise Patient Count (Daily)
SELECT 
    d.doctor_name,
    d.specialization,
    a.appointment_date,
    COUNT(*) as total_patients,
    AVG(a.consultation_duration) as avg_consultation_mins,
    SUM(a.consultation_duration) / 60.0 as total_hours_worked,
    AVG(a.waiting_time) as avg_waiting_time
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.status = 'Completed'
GROUP BY d.doctor_id, a.appointment_date
ORDER BY total_patients DESC
LIMIT 20;

-- QUERY 2: Overloaded vs Underutilized Doctors
SELECT 
    d.doctor_name,
    d.specialization,
    d.max_patients_per_day,
    COUNT(*) as patients_today,
    CASE 
        WHEN COUNT(*) > d.max_patients_per_day THEN 'Overloaded'
        WHEN COUNT(*) < d.max_patients_per_day * 0.5 THEN 'Underutilized'
        ELSE 'Normal'
    END as workload_status
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date = CURDATE()
  AND a.status != 'Cancelled'
GROUP BY d.doctor_id
ORDER BY patients_today DESC;

-- QUERY 3: Peak Hours Analysis
SELECT 
    HOUR(appointment_time) as hour_of_day,
    COUNT(*) as total_appointments,
    COUNT(DISTINCT doctor_id) as doctors_available,
    AVG(waiting_time) as avg_waiting_time,
    AVG(consultation_duration) as avg_consultation_mins
FROM appointments
WHERE appointment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY HOUR(appointment_time)
ORDER BY hour_of_day;

-- QUERY 4: Specialization-wise Workload
SELECT 
    d.specialization,
    COUNT(DISTINCT d.doctor_id) as total_doctors,
    COUNT(*) as total_appointments,
    ROUND(COUNT(*) / COUNT(DISTINCT d.doctor_id), 2) as avg_patients_per_doctor,
    AVG(a.consultation_duration) as avg_consultation_mins,
    SUM(CASE WHEN a.appointment_type = 'Emergency' THEN 1 ELSE 0 END) as emergency_cases
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
GROUP BY d.specialization
ORDER BY total_appointments DESC;

-- QUERY 5: Doctor Performance Metrics
SELECT 
    d.doctor_id,
    d.doctor_name,
    d.specialization,
    COUNT(*) as total_patients_last_30_days,
    AVG(a.consultation_duration) as avg_consultation_mins,
    AVG(a.waiting_time) as avg_waiting_time,
    SUM(a.consultation_duration) / 60.0 as total_hours_worked,
    MAX(DATE(a.appointment_date)) as last_appointment_date
FROM doctors d
LEFT JOIN appointments a ON d.doctor_id = a.doctor_id 
    AND a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
WHERE d.is_active = 1
GROUP BY d.doctor_id
ORDER BY total_patients_last_30_days DESC;

-- QUERY 6: Burnout Risk Analysis
SELECT 
    d.doctor_name,
    d.specialization,
    w.log_date,
    w.total_patients,
    w.total_hours_worked,
    w.workload_level,
    w.burnout_risk_score,
    CASE 
        WHEN w.burnout_risk_score >= 0.8 THEN 'High Risk'
        WHEN w.burnout_risk_score >= 0.5 THEN 'Medium Risk'
        ELSE 'Low Risk'
    END as risk_category
FROM workload_log w
JOIN doctors d ON w.doctor_id = d.doctor_id
WHERE w.log_date >= DATE_SUB(CURDATE(), INTERVAL 14 DAY)
ORDER BY w.burnout_risk_score DESC, w.log_date DESC;

-- QUERY 7: Weekly Workload Trend
SELECT 
    d.doctor_name,
    d.specialization,
    WEEK(a.appointment_date) as week_number,
    COUNT(*) as total_patients,
    AVG(a.consultation_duration) as avg_consultation_mins,
    SUM(a.consultation_duration) / 60.0 as total_hours
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 8 WEEK)
  AND a.status = 'Completed'
GROUP BY d.doctor_id, WEEK(a.appointment_date)
ORDER BY week_number DESC, total_patients DESC;

-- QUERY 8: Shift-wise Distribution
SELECT 
    s.shift_name,
    COUNT(DISTINCT ds.doctor_id) as doctors_assigned,
    COUNT(a.appointment_id) as total_appointments,
    AVG(a.waiting_time) as avg_waiting_time
FROM shifts s
JOIN doctor_shifts ds ON s.shift_id = ds.shift_id
LEFT JOIN appointments a ON ds.doctor_id = a.doctor_id 
    AND ds.assignment_date = a.appointment_date
WHERE ds.assignment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY s.shift_id
ORDER BY total_appointments DESC;

-- QUERY 9: Patient Wait Time Analysis
SELECT 
    d.doctor_name,
    d.specialization,
    COUNT(*) as total_appointments,
    MIN(a.waiting_time) as min_wait_mins,
    AVG(a.waiting_time) as avg_wait_mins,
    MAX(a.waiting_time) as max_wait_mins,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY a.waiting_time) as median_wait_mins
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY d.doctor_id
HAVING COUNT(*) > 10
ORDER BY avg_wait_mins DESC;

-- QUERY 10: Department Load Distribution
SELECT 
    dept.department_name,
    COUNT(DISTINCT d.doctor_id) as total_doctors,
    COUNT(a.appointment_id) as total_appointments,
    ROUND(COUNT(a.appointment_id) / COUNT(DISTINCT d.doctor_id), 2) as appointments_per_doctor
FROM departments dept
JOIN doctors d ON dept.department_name = d.specialization
LEFT JOIN appointments a ON d.doctor_id = a.doctor_id 
    AND a.appointment_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
GROUP BY dept.department_id
ORDER BY total_appointments DESC;

-- QUERY 11: Create View for Dashboard
CREATE OR REPLACE VIEW vw_doctor_daily_metrics AS
SELECT 
    d.doctor_id,
    d.doctor_name,
    d.specialization,
    a.appointment_date,
    COUNT(*) as patient_count,
    SUM(a.consultation_duration) / 60.0 as hours_worked,
    AVG(a.waiting_time) as avg_waiting_time,
    CASE 
        WHEN COUNT(*) > d.max_patients_per_day THEN 'Overloaded'
        WHEN COUNT(*) < d.max_patients_per_day * 0.5 THEN 'Underutilized'
        ELSE 'Normal'
    END as status
FROM doctors d
LEFT JOIN appointments a ON d.doctor_id = a.doctor_id
WHERE d.is_active = 1
GROUP BY d.doctor_id, a.appointment_date;

-- QUERY 12: Optimization Recommendations
SELECT 
    d.doctor_name,
    d.specialization,
    COUNT(*) as current_patients,
    d.max_patients_per_day as capacity,
    d.max_patients_per_day - COUNT(*) as available_slots,
    CASE 
        WHEN COUNT(*) > d.max_patients_per_day THEN 
            CONCAT('Reassign ', COUNT(*) - d.max_patients_per_day, ' patients')
        WHEN COUNT(*) < d.max_patients_per_day * 0.5 THEN 
            CONCAT('Can accept ', FLOOR(d.max_patients_per_day * 0.5 - COUNT(*)), ' more patients')
        ELSE 'Optimally utilized'
    END as recommendation
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date = CURDATE()
  AND a.status != 'Cancelled'
GROUP BY d.doctor_id
ORDER BY current_patients DESC;