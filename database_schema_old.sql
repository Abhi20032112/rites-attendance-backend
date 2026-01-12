-- Create Database
CREATE DATABASE IF NOT EXISTS attendance_system;
USE attendance_system;

-- 1. Users Table
-- Stores all user information including registration status and base location
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    employee_id VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    mobile_number VARCHAR(20) NOT NULL,
    password VARCHAR(255) NOT NULL,
    registration_status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending',
    base_location_lat DECIMAL(10, 8) NULL,
    base_location_lon DECIMAL(11, 8) NULL,
    base_location_name VARCHAR(255) NULL,
    role ENUM('user', 'admin') DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    approved_at TIMESTAMP NULL,
    approved_by INT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    INDEX idx_employee_id (employee_id),
    INDEX idx_email (email),
    INDEX idx_registration_status (registration_status),
    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Face Encodings Table
-- Stores face encodings extracted from registration video
CREATE TABLE face_encodings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    encoding BLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Documents Table
-- Stores employee documents uploaded during registration
CREATE TABLE documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    document_name VARCHAR(255) NOT NULL,
    document_data LONGBLOB NOT NULL,
    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Attendance Table
-- Main attendance tracking table with check-in/check-out and verification status
CREATE TABLE attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    check_in_time TIMESTAMP NOT NULL,
    check_out_time TIMESTAMP NULL,
    check_in_lat DECIMAL(10, 8) NOT NULL,
    check_in_lon DECIMAL(11, 8) NOT NULL,
    check_out_lat DECIMAL(10, 8) NULL,
    check_out_lon DECIMAL(11, 8) NULL,
    shift ENUM('A', 'B', 'C', 'general') NOT NULL,
    work_hours DECIMAL(5, 2) NULL,
    system_status ENUM('approved', 'pending', 'flagged', 'rejected') DEFAULT 'pending',
    admin_status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending',
    warning_message TEXT NULL,
    admin_remarks TEXT NULL,
    reviewed_by INT NULL,
    reviewed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_check_in_time (check_in_time),
    INDEX idx_shift (shift),
    INDEX idx_system_status (system_status),
    INDEX idx_admin_status (admin_status),
    INDEX idx_date (DATE(check_in_time)),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Warnings Table
-- Track user warnings for policy violations
CREATE TABLE warnings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    warning_type ENUM('late_entry', 'early_exit', 'incomplete_shift', 'location_violation', 'face_mismatch') NOT NULL,
    warning_level ENUM('minor', 'warning', 'serious') NOT NULL,
    attendance_id INT NULL,
    description TEXT NOT NULL,
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    issued_by INT NULL,
    acknowledged BOOLEAN DEFAULT FALSE,
    acknowledged_at TIMESTAMP NULL,
    INDEX idx_user_id (user_id),
    INDEX idx_warning_type (warning_type),
    INDEX idx_issued_at (issued_at),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (attendance_id) REFERENCES attendance(id) ON DELETE SET NULL,
    FOREIGN KEY (issued_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Shift Configuration Table
-- Configurable shift timings
CREATE TABLE shift_config (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shift_code ENUM('A', 'B', 'C', 'general') UNIQUE NOT NULL,
    shift_name VARCHAR(100) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    duration_hours DECIMAL(4, 2) NOT NULL,
    grace_period_minutes INT DEFAULT 15,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_shift_code (shift_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Audit Log Table
-- Track all critical system actions
CREATE TABLE audit_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    action_type VARCHAR(100) NOT NULL,
    action_description TEXT NOT NULL,
    target_user_id INT NULL,
    ip_address VARCHAR(45) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_action_type (action_type),
    INDEX idx_created_at (created_at),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (target_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. System Settings Table
-- Configurable system parameters
CREATE TABLE system_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    setting_key VARCHAR(100) UNIQUE NOT NULL,
    setting_value TEXT NOT NULL,
    description TEXT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    updated_by INT NULL,
    INDEX idx_setting_key (setting_key),
    FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Insert default shift configurations
INSERT INTO shift_config (shift_code, shift_name, start_time, end_time, duration_hours, grace_period_minutes) VALUES
('A', 'Morning Shift', '06:00:00', '14:00:00', 8.00, 15),
('B', 'Afternoon Shift', '14:00:00', '22:00:00', 8.00, 15),
('C', 'Night Shift', '22:00:00', '06:00:00', 8.00, 15),
('general', 'General Shift', '09:00:00', '17:00:00', 8.00, 15);

-- Insert default system settings
INSERT INTO system_settings (setting_key, setting_value, description) VALUES
('base_location_radius', '500', 'Maximum distance from base location in meters'),
('allowed_time_buffer', '15', 'Grace period for late entry/early exit in minutes'),
('warning_threshold', '3', 'Number of violations before serious warning'),
('face_recognition_tolerance', '0.6', 'Face recognition match tolerance (0.0-1.0)'),
('minimum_work_hours', '8.0', 'Minimum work hours required per shift');

-- Create default admin user (password: Admin@123)
-- Note: In production, you should change this password immediately
INSERT INTO users (name, employee_id, email, mobile_number, password, registration_status, role) VALUES
('System Admin', 'ADMIN001', 'admin@company.com', '1234567890', 
'$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU7rN.nk3jqS', 'approved', 'admin');

-- Create views for easier reporting

-- View: Daily Attendance Summary
CREATE VIEW daily_attendance_summary AS
SELECT 
    DATE(a.check_in_time) AS attendance_date,
    u.employee_id,
    u.name,
    a.shift,
    TIME(a.check_in_time) AS check_in,
    TIME(a.check_out_time) AS check_out,
    a.work_hours,
    a.system_status,
    a.admin_status,
    a.warning_message
FROM attendance a
JOIN users u ON a.user_id = u.id;

-- View: User Warning Summary
CREATE VIEW user_warning_summary AS
SELECT 
    u.employee_id,
    u.name,
    COUNT(CASE WHEN w.warning_level = 'minor' THEN 1 END) AS minor_warnings,
    COUNT(CASE WHEN w.warning_level = 'warning' THEN 1 END) AS warnings,
    COUNT(CASE WHEN w.warning_level = 'serious' THEN 1 END) AS serious_warnings,
    COUNT(*) AS total_warnings
FROM users u
LEFT JOIN warnings w ON u.id = w.user_id
GROUP BY u.id, u.employee_id, u.name;

-- View: Pending Approvals Dashboard
CREATE VIEW pending_approvals AS
SELECT 
    'user_registration' AS approval_type,
    u.id AS record_id,
    u.employee_id,
    u.name,
    u.created_at AS request_time,
    NULL AS shift
FROM users u
WHERE u.registration_status = 'pending'
UNION ALL
SELECT 
    'attendance' AS approval_type,
    a.id AS record_id,
    u.employee_id,
    u.name,
    a.check_in_time AS request_time,
    a.shift
FROM attendance a
JOIN users u ON a.user_id = u.id
WHERE a.admin_status = 'pending';