CREATE DATABASE IF NOT EXISTS smart_campus CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_campus;

CREATE TABLE departments (
 department_id INT AUTO_INCREMENT PRIMARY KEY,
 department_name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE users (
 user_id INT AUTO_INCREMENT PRIMARY KEY,
 name VARCHAR(100) NOT NULL,
 email VARCHAR(120) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 role ENUM('student','faculty','admin') NOT NULL DEFAULT 'student',
 department_id INT NULL,
 usn VARCHAR(30) UNIQUE NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (department_id) REFERENCES departments(department_id)
);

CREATE TABLE events (
 event_id INT AUTO_INCREMENT PRIMARY KEY,
 title VARCHAR(150) NOT NULL,
 description TEXT,
 event_date DATE NOT NULL,
 start_time TIME NULL,
 venue VARCHAR(150) NOT NULL,
 max_participants INT NOT NULL,
 registration_deadline DATE NOT NULL,
 status ENUM('pending','approved','rejected','completed','cancelled') DEFAULT 'pending',
 created_by INT NOT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (created_by) REFERENCES users(user_id)
);

CREATE TABLE registrations (
 registration_id INT AUTO_INCREMENT PRIMARY KEY,
 student_id INT NOT NULL,
 event_id INT NOT NULL,
 registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 qr_token VARCHAR(100) NOT NULL UNIQUE,
 status ENUM('registered','cancelled') DEFAULT 'registered',
 UNIQUE KEY unique_student_event(student_id,event_id),
 FOREIGN KEY (student_id) REFERENCES users(user_id),
 FOREIGN KEY (event_id) REFERENCES events(event_id)
);

CREATE TABLE attendance (
 attendance_id INT AUTO_INCREMENT PRIMARY KEY,
 registration_id INT NOT NULL UNIQUE,
 attendance_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 attendance_status ENUM('present','absent') DEFAULT 'present',
 FOREIGN KEY (registration_id) REFERENCES registrations(registration_id)
);

CREATE TABLE certificates (
 certificate_id INT AUTO_INCREMENT PRIMARY KEY,
 registration_id INT NOT NULL UNIQUE,
 certificate_path VARCHAR(255),
 issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (registration_id) REFERENCES registrations(registration_id)
);

CREATE TABLE feedback (
 feedback_id INT AUTO_INCREMENT PRIMARY KEY,
 student_id INT NOT NULL,
 event_id INT NOT NULL,
 rating INT NOT NULL,
 comments TEXT,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 UNIQUE KEY unique_student_feedback(student_id,event_id),
 CHECK (rating BETWEEN 1 AND 5),
 FOREIGN KEY (student_id) REFERENCES users(user_id),
 FOREIGN KEY (event_id) REFERENCES events(event_id)
);

CREATE TABLE notifications (
 notification_id INT AUTO_INCREMENT PRIMARY KEY,
 user_id INT NOT NULL,
 message TEXT NOT NULL,
 is_read BOOLEAN DEFAULT FALSE,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE event_organizers (
 event_id INT NOT NULL,
 organizer_id INT NOT NULL,
 PRIMARY KEY(event_id,organizer_id),
 FOREIGN KEY (event_id) REFERENCES events(event_id),
 FOREIGN KEY (organizer_id) REFERENCES users(user_id)
);

INSERT INTO departments(department_name) VALUES
('Computer Science'),('Information Science'),('Electronics'),('Mechanical'),('Civil');
