-- ================================================
-- DOCTOR WORKLOAD OPTIMIZATION - DATABASE SCHEMA
-- ================================================

-- Create Database
CREATE DATABASE IF NOT EXISTS hospital_workload;
USE hospital_workload;

-- 1. DOCTORS TABLE
CREATE TABLE doctors (
    doctor_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_name VARCHAR(100) NOT NULL,
    specialization VARCHAR(50) NOT NULL,
    experience_years INT,
    max_patients_per_day INT DEFAULT 20,
    shift_preference VARCHAR(20), -- Morning, Evening, Night
    contact_number VARCHAR(15),
    email VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. PATIENTS TABLE
CREATE TABLE patients (
    patient_id INT PRIMARY KEY AUTO_INCREMENT,
    patient_name VARCHAR(100) NOT NULL,
    age INT,
    gender VARCHAR(10),
    contact_number VARCHAR(15),
    medical_history TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. DEPARTMENTS TABLE
CREATE TABLE departments (
    department_id INT PRIMARY KEY AUTO_INCREMENT,
    department_name VARCHAR(100) NOT NULL,
    floor_number INT,
    total_beds INT
);

-- 4. SHIFTS TABLE
CREATE TABLE shifts (
    shift_id INT PRIMARY KEY AUTO_INCREMENT,
    shift_name VARCHAR(20) NOT NULL, -- Morning, Evening, Night
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    shift_duration_hours DECIMAL(4,2)
);

-- 5. APPOINTMENTS TABLE
CREATE TABLE appointments (
    appointment_id INT PRIMARY KEY AUTO_INCREMENT,
    patient_id INT,
    doctor_id INT,
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    appointment_type VARCHAR(20), -- OPD, Emergency, Follow-up
    status VARCHAR(20) DEFAULT 'Scheduled', -- Scheduled, Completed, Cancelled
    consultation_duration INT, -- in minutes
    waiting_time INT, -- in minutes
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id)
);

-- 6. DOCTOR SHIFTS (Assignment)
CREATE TABLE doctor_shifts (
    assignment_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT,
    shift_id INT,
    assignment_date DATE NOT NULL,
    status VARCHAR(20) DEFAULT 'Active', -- Active, Completed, On-leave
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id),
    FOREIGN KEY (shift_id) REFERENCES shifts(shift_id)
);

-- 7. WORKLOAD LOG TABLE
CREATE TABLE workload_log (
    log_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT,
    log_date DATE NOT NULL,
    total_patients INT,
    total_hours_worked DECIMAL(5,2),
    workload_level VARCHAR(20), -- Low, Medium, High, Critical
    burnout_risk_score DECIMAL(3,2), -- 0.00 to 1.00
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id)
);

-- ================================================
-- SAMPLE DATA INSERTION
-- ================================================

-- Insert Departments
INSERT INTO departments (department_name, floor_number, total_beds) VALUES
('Cardiology', 3, 50),
('Neurology', 4, 40),
('Orthopedics', 2, 45),
('Pediatrics', 1, 60),
('General Medicine', 2, 80);

-- Insert Shifts
INSERT INTO shifts (shift_name, start_time, end_time, shift_duration_hours) VALUES
('Morning', '08:00:00', '16:00:00', 8.00),
('Evening', '16:00:00', '00:00:00', 8.00),
('Night', '00:00:00', '08:00:00', 8.00);

-- Insert Doctors
INSERT INTO doctors (doctor_name, specialization, experience_years, max_patients_per_day, shift_preference, contact_number, email) VALUES
('Dr. Rajesh Kumar', 'Cardiology', 15, 25, 'Morning', '9876543210', 'rajesh@hospital.com'),
('Dr. Priya Sharma', 'Neurology', 12, 20, 'Morning', '9876543211', 'priya@hospital.com'),
('Dr. Amit Patel', 'Orthopedics', 10, 22, 'Evening', '9876543212', 'amit@hospital.com'),
('Dr. Sneha Gupta', 'Pediatrics', 8, 30, 'Morning', '9876543213', 'sneha@hospital.com'),
('Dr. Vikram Singh', 'General Medicine', 20, 28, 'Evening', '9876543214', 'vikram@hospital.com'),
('Dr. Anita Desai', 'Cardiology', 7, 18, 'Night', '9876543215', 'anita@hospital.com'),
('Dr. Suresh Reddy', 'Neurology', 14, 20, 'Evening', '9876543216', 'suresh@hospital.com'),
('Dr. Kavita Nair', 'Orthopedics', 9, 20, 'Morning', '9876543217', 'kavita@hospital.com'),
('Dr. Ravi Verma', 'Pediatrics', 11, 25, 'Evening', '9876543218', 'ravi@hospital.com'),
('Dr. Meera Iyer', 'General Medicine', 6, 22, 'Night', '9876543219', 'meera@hospital.com');

-- Insert Patients (Sample 50 patients)
INSERT INTO patients (patient_name, age, gender, contact_number, medical_history) VALUES
('Ramesh Kumar', 45, 'Male', '9123456780', 'Hypertension'),
('Sunita Devi', 52, 'Female', '9123456781', 'Diabetes'),
('Arjun Reddy', 38, 'Male', '9123456782', 'No major issues'),
('Lakshmi Nair', 29, 'Female', '9123456783', 'Asthma'),
('Vijay Kumar', 61, 'Male', '9123456784', 'Heart disease'),
('Deepa Singh', 34, 'Female', '9123456785', 'Migraine'),
('Karthik Patel', 27, 'Male', '9123456786', 'Sports injury'),
('Anjali Sharma', 8, 'Female', '9123456787', 'Common cold'),
('Mohan Rao', 55, 'Male', '9123456788', 'Back pain'),
('Sita Verma', 42, 'Female', '9123456789', 'Thyroid');

-- Create indexes for performance
CREATE INDEX idx_appointments_doctor ON appointments(doctor_id);
CREATE INDEX idx_appointments_date ON appointments(appointment_date);
CREATE INDEX idx_workload_doctor ON workload_log(doctor_id);
CREATE INDEX idx_workload_date ON workload_log(log_date);