# Student Management: requirements

Upload this file in TextQL chat (paperclip) and ask: **"Design a database for the attached requirements."**
It is small on purpose. See "Gaps to fill later" at the bottom for what to add afterwards.

## About us
A small school. We keep student, class and marks data in spreadsheets and want one database.

## What we need to store
1. **Students**: full name, date of birth, email, phone, joined date, class.
2. **Teachers**: full name, email, subject they teach.
3. **Classes**: name (e.g. "Grade 8-A"), class teacher, academic year.
4. **Subjects**: name (Maths, Science, ...).
5. **Marks**: student, subject, exam name (Midterm, Final), score out of 100, exam date.
6. **Attendance**: student, date, status (present, absent, late).

## Rules
- A student belongs to exactly one class.
- A student has one mark per subject per exam.
- Deleting a student must not delete their marks (block the delete).

## Reports we want on day one
- Average score per subject per class.
- Students with attendance below 75%.
- Top 5 students per exam.

## Gaps to fill later (intentionally missing)
Try adding these through the SSH terminal after the database exists. Suggested names are exact.

| Add | Where | Type | Why |
|---|---|---|---|
| `guardian_name` | `students` column | TEXT | Who to contact |
| `guardian_phone` | `students` column | TEXT | Who to call |
| `gender` | `students` column | TEXT | Reports by group |
| `is_active` | `students` column | INTEGER (0/1) | Hide students who left |
| `grade` | `marks` column | TEXT (A, B, C...) | Letter grade from the score |
| `remarks` | `attendance` column | TEXT | Reason for absence |
| `fees` | new table | `student_id`, `amount_cents`, `due_date`, `status` | Track fee payment |
| `timetable` | new table | `class_id`, `subject_id`, `teacher_id`, `weekday`, `period` | Weekly schedule |

## How to add them with SSH
Open the **Terminal** tab on this workspace. Every change asks for `yes` first.
```
ask add a column guardian_name to students
ask add a column guardian_phone to students
ask add an is_active column to students, default 1
ask add a grade column to marks
ask create a fees table with student_id, amount_cents, due_date and status
```
Or type SQL yourself:
```
ALTER TABLE students ADD COLUMN guardian_name TEXT;
UPDATE marks SET grade = CASE WHEN score >= 90 THEN 'A' WHEN score >= 75 THEN 'B' ELSE 'C' END;
```
Check the result with `\d students` and `.tables`.
