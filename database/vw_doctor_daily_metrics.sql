USE hospital_workload;

CREATE OR REPLACE VIEW vw_doctor_daily_metrics AS
SELECT 
    d.doctor_id,
    d.doctor_name,
    d.specialization,
    a.appointment_date,
    COUNT(a.appointment_id) AS patient_count,
    ROUND(SUM(a.consultation_duration) / 60, 2) AS hours_worked,
    ROUND(AVG(a.waiting_time), 2) AS avg_waiting_time
FROM doctors d
JOIN appointments a 
    ON d.doctor_id = a.doctor_id
WHERE a.status = 'Completed'
GROUP BY 
    d.doctor_id,
    d.doctor_name,
    d.specialization,
    a.appointment_date;
