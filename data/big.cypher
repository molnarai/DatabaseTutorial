// Generated data set for Neo4j. Community Edition has one user database, so it has its own labels.
CREATE CONSTRAINT big_student_id IF NOT EXISTS FOR (s:BigStudent) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT big_course_id IF NOT EXISTS FOR (c:BigCourse) REQUIRE c.id IS UNIQUE;

LOAD CSV WITH HEADERS FROM 'file:///big/students.csv' AS row
MERGE (s:BigStudent {id: toInteger(row.student_id)})
SET s.name = row.name, s.email = row.email, s.program = row.program,
    s.startYear = toInteger(row.start_year);

LOAD CSV WITH HEADERS FROM 'file:///big/courses.csv' AS row
MERGE (c:BigCourse {id: row.course_id})
SET c.title = row.title, c.credits = toInteger(row.credits), c.dept = row.dept;

LOAD CSV WITH HEADERS FROM 'file:///big/enrollments.csv' AS row
MATCH (s:BigStudent {id: toInteger(row.student_id)})
MATCH (c:BigCourse {id: row.course_id})
MERGE (s)-[e:TOOK {term: row.term}]->(c)
SET e.grade = toFloat(row.grade);
