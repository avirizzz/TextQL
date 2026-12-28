-- =========================
-- STUDENT MANAGEMENT DATABASE
-- (CREATION + INSERT ONLY)
-- =========================

-- -------------------------
-- 1. CREATE TABLES
-- -------------------------

CREATE TABLE Students (
    student_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    age INTEGER,
    gender TEXT,
    email TEXT UNIQUE,
    phone TEXT
);

CREATE TABLE Courses (
    course_id INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL,
    credits INTEGER
);

CREATE TABLE Instructors (
    instructor_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department TEXT
);

CREATE TABLE Enrollments (
    enrollment_id INTEGER PRIMARY KEY,
    student_id INTEGER,
    course_id INTEGER,
    enrollment_date TEXT,
    FOREIGN KEY (student_id) REFERENCES Students(student_id),
    FOREIGN KEY (course_id) REFERENCES Courses(course_id)
);

-- Changed Grades → Marks (numerical)
CREATE TABLE Marks (
    mark_id INTEGER PRIMARY KEY,
    enrollment_id INTEGER,
    marks INTEGER CHECK (marks >= 0 AND marks <= 100),
    FOREIGN KEY (enrollment_id) REFERENCES Enrollments(enrollment_id)
);

CREATE TABLE Course_Instructor (
    id INTEGER PRIMARY KEY,
    course_id INTEGER,
    instructor_id INTEGER,
    FOREIGN KEY (course_id) REFERENCES Courses(course_id),
    FOREIGN KEY (instructor_id) REFERENCES Instructors(instructor_id)
);


-- -------------------------
-- 2. INSERT DATA
-- -------------------------

-- Students (6 rows)
INSERT INTO Students VALUES
(1, 'Aarav', 20, 'Male', 'aarav@gmail.com', '9876543210'),
(2, 'Diya', 19, 'Female', 'diya@gmail.com', '9876543211'),
(3, 'Rohan', 21, 'Male', 'rohan@gmail.com', '9876543212'),
(4, 'Sneha', 22, 'Female', 'sneha@gmail.com', '9876543213'),
(5, 'Karan', 20, 'Male', 'karan@gmail.com', '9876543214'),
(6, 'Meera', 19, 'Female', 'meera@gmail.com', '9876543215');


-- Courses (5 rows)
INSERT INTO Courses VALUES
(101, 'Database Systems', 4),
(102, 'Data Structures', 3),
(103, 'Operating Systems', 4),
(104, 'Computer Networks', 3),
(105, 'Machine Learning', 4);


-- Instructors (5 rows)
INSERT INTO Instructors VALUES
(1, 'Dr. Sharma', 'CSE'),
(2, 'Dr. Iyer', 'CSE'),
(3, 'Dr. Mehta', 'AI'),
(4, 'Dr. Rao', 'IT'),
(5, 'Dr. Gupta', 'CSE');


-- Course_Instructor Mapping (5 rows)
INSERT INTO Course_Instructor VALUES
(1, 101, 1),
(2, 102, 2),
(3, 103, 4),
(4, 104, 5),
(5, 105, 3);


-- Enrollments (7 rows)
INSERT INTO Enrollments VALUES
(1, 1, 101, '2026-01-10'),
(2, 1, 102, '2026-01-11'),
(3, 2, 101, '2026-01-12'),
(4, 3, 103, '2026-01-13'),
(5, 4, 104, '2026-01-14'),
(6, 5, 105, '2026-01-15'),
(7, 6, 101, '2026-01-16');


-- Marks (7 rows, numeric values)
INSERT INTO Marks VALUES
(1, 1, 85),
(2, 2, 72),
(3, 3, 91),
(4, 4, 64),
(5, 5, 78),
(6, 6, 88),
(7, 7, 81);

-- =========================
-- END
-- =========================
