-- Generated data set for PostgreSQL. Only primary keys, no other indexes (chapter 5 adds them).
DROP SCHEMA IF EXISTS big CASCADE;
CREATE SCHEMA big;
CREATE TABLE big.student (
    student_id integer PRIMARY KEY, name text NOT NULL, email text,
    program text NOT NULL, start_year integer NOT NULL);
CREATE TABLE big.course (
    course_id text PRIMARY KEY, title text NOT NULL, credits integer NOT NULL, dept text NOT NULL);
CREATE TABLE big.enrollment (
    student_id integer REFERENCES big.student, course_id text REFERENCES big.course,
    term text NOT NULL, grade numeric(2,1),
    PRIMARY KEY (student_id, course_id, term));
COPY big.student    FROM '/data/big/students.csv'    WITH (FORMAT csv, HEADER);
COPY big.course     FROM '/data/big/courses.csv'     WITH (FORMAT csv, HEADER);
COPY big.enrollment FROM '/data/big/enrollments.csv' WITH (FORMAT csv, HEADER);
ANALYZE;
