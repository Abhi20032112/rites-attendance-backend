-- ============================================
-- GEO + FACE VERIFIED ATTENDANCE SYSTEM - DATABASE
-- MySQL Database Schema
-- ============================================

-- Create Database
CREATE DATABASE IF NOT EXISTS attendance_system;
USE attendance_system;

-- ============================================
-- 1. USERS TABLE (Employees and Admins)
-- ============================================
CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    employee_id VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    mobile_number VARCHAR(15) NOT NULL,
    password VARCHAR(255) NOT NULL,
    role ENUM('employee', 'admin') DEFAULT 'employee',
    registration_status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending',
    base_location_lat DECIMAL(10, 8),
    base_location_lon DECIMAL(11, 8),
    base_location_name VARCHAR(255),
    approved_at TIMESTAMP NULL,
    approved_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_employee_id (employee_id),
    INDEX idx_email (email),
    INDEX idx_role (role),
    INDEX idx_registration_status (registration_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Insert default admin user (password: Admin@123)
INSERT INTO users (employee_id, name, email, mobile_number, password, role, registration_status) VALUES
('ADMIN001', 'System Admin', 'admin@company.com', '9999999999', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LeCt1uAjhZzX8hBqO', 'admin', 'approved');

-- ============================================
-- 2. FACE_ENCODINGS TABLE
-- ============================================
CREATE TABLE face_encodings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    encoding LONGBLOB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================
-- 3. DOCUMENTS TABLE
-- ============================================
CREATE TABLE documents (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    document_name VARCHAR(255) NOT NULL,
    document_data LONGBLOB NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================
-- 4. ATTENDANCE TABLE
-- ============================================
CREATE TABLE attendance (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    check_in_time TIMESTAMP NULL,
    check_out_time TIMESTAMP NULL,
    check_in_lat DECIMAL(10, 8),
    check_in_lon DECIMAL(11, 8),
    check_out_lat DECIMAL(10, 8),
    check_out_lon DECIMAL(11, 8),
    check_in_image_path VARCHAR(500),
    check_out_image_path VARCHAR(500),
    daily_photo_path VARCHAR(500),
    shift VARCHAR(20) DEFAULT 'general',
    work_hours DECIMAL(5, 2) DEFAULT 0,
    system_status ENUM('approved', 'pending', 'flagged') DEFAULT 'approved',
    admin_status ENUM('pending', 'approved', 'rejected') DEFAULT 'pending',
    warning_message TEXT,
    admin_remarks TEXT,
    reviewed_by INT,
    reviewed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_user (user_id),
    INDEX idx_check_in (check_in_time),
    INDEX idx_system_status (system_status),
    INDEX idx_admin_status (admin_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================
-- VERIFICATION QUERIES
-- ============================================

-- Check all tables
SHOW TABLES;

-- Verify structure
DESCRIBE users;
DESCRIBE face_encodings;
DESCRIBE documents;
DESCRIBE attendance;

-- Test data
SELECT * FROM users WHERE role = 'admin';