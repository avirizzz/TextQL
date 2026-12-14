CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    year_level INTEGER NOT NULL CHECK (year_level BETWEEN 1 AND 4)
);
CREATE TABLE instructors (
    instructor_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department TEXT NOT NULL
);
CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    credits INTEGER NOT NULL,
    instructor_id INTEGER NOT NULL REFERENCES instructors
);
CREATE TABLE enrollments (
    enrollment_id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students,
    course_id INTEGER NOT NULL REFERENCES courses,
    term TEXT NOT NULL,
    UNIQUE (student_id, course_id, term)
);
CREATE TABLE marks (
    enrollment_id INTEGER REFERENCES enrollments,
    assessment TEXT NOT NULL,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    PRIMARY KEY (enrollment_id, assessment)
);

INSERT INTO students VALUES
    (1, 'Mina Roy', 1), (2, 'Theo Brooks', 2), (3, 'Nora Chen', 2), (4, 'Luca Silva', 3),
    (5, 'Farah Ali', 1), (6, 'Maya Park', 3);
INSERT INTO instructors VALUES
    (1, 'Dr. Mira Anand', 'Computer Science'), (2, 'Dr. Evan Holt', 'Mathematics'),
    (3, 'Prof. Luisa Vega', 'Humanities');
INSERT INTO courses VALUES
    (1, 'CS210', 'Database Design', 4, 1), (2, 'MA160', 'Applied Statistics', 4, 2),
    (3, 'HU105', 'Writing Seminar', 3, 3), (4, 'CS240', 'Data Visualization', 3, 1);
INSERT INTO enrollments VALUES
    (1, 1, 3, '2025-Fall'), (2, 5, 3, '2025-Fall'), (3, 2, 1, '2026-Spring'),
    (4, 3, 1, '2026-Spring'), (5, 3, 2, '2026-Spring'), (6, 4, 4, '2026-Spring'),
    (7, 6, 4, '2026-Spring'), (8, 5, 2, '2026-Spring');
INSERT INTO marks VALUES
    (1, 'Essay', 92), (2, 'Essay', 84), (3, 'Midterm', 76), (3, 'Project', 89),
    (4, 'Midterm', 85), (4, 'Project', 93), (5, 'Midterm', 79), (6, 'Project', 96), (7, 'Project', 88);
