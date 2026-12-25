---
title: "B. Solutions"
description: "Solutions to the exercises of chapters 1 to 8 in SQL, SPARQL and Cypher."
weight: 11
---

# B. Solutions to the exercises

Try the exercises first. There is often more than one good answer. Before the
solutions of a chapter, restore the data with `tools/load-data.sh`.

## B.1 Structure and loading

**1 and 2. Rooms with a unique name.**

```sql fresh
CREATE TABLE room (
  room_id  integer PRIMARY KEY,
  name     text NOT NULL UNIQUE,
  capacity integer CHECK (capacity > 0));
INSERT INTO room VALUES (1, 'A101', 40);
ALTER TABLE course
  ADD COLUMN room_id integer REFERENCES room;
UPDATE course SET room_id = 1
WHERE course_id = 'CS301';
SELECT c.course_id, r.name, r.capacity
FROM course c JOIN room r USING (room_id);
```
```output
course_id | name | capacity
----------+------+---------
CS301     | A101 |       40
```
```sparql fresh
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :roomA101 a :Room ;
    :name "A101" ; :capacity 40 .
  :CS301 :meetsIn :roomA101 .
  # a mistake: a second room named A101
  :roomX a :Room ; :name "A101" .
}
```
```output
Update succeeded
```
```cypher fresh
CREATE CONSTRAINT room_name
FOR (r:Room) REQUIRE r.name IS UNIQUE;
MATCH (c:Course {id: 'CS301'})
CREATE (r:Room {name: 'A101', capacity: 40})
CREATE (c)-[:MEETS_IN]->(r);
MATCH (c)-[:MEETS_IN]->(r:Room)
RETURN c.id AS id, r.name AS room,
       r.capacity AS capacity;
```
```output
id    | room | capacity
------+------+---------
CS301 | A101 |       40
```

SQL and Cypher refuse a second room. RDF accepts it, so you search for
violations:

```sql error
INSERT INTO room VALUES (2, 'A101', 25);
```
```output
ERROR: duplicate key value violates unique constraint "room_name_key"
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name (COUNT(?r) AS ?rooms)
WHERE { ?r a :Room ; :name ?name }
GROUP BY ?name
HAVING (COUNT(?r) > 1)
```
```output
name | rooms
-----+------
A101 |     2
```
```cypher error volatile
CREATE (:Room {name: 'A101'});
```
```output
ERROR: Node(68) already exists with label `Room` and property `name` = 'A101'
```

**3. Load another file.** SQL and Cypher read the JSON file, SPARQL reads the
Turtle file:

```sql
CREATE TEMP TABLE doc (j jsonb);
INSERT INTO doc
SELECT pg_read_file('/data/courses.json')::jsonb;
SELECT e->>'id' AS id,
       e->'tags' AS tags
FROM doc, jsonb_array_elements(j) AS e;
```
```output
id    | tags
------+----------------------
CS101 | [python, beginner]
CS201 | [algorithms]
CS301 | [sql, sparql, cypher]
CS340 | [python, statistics]
```
```bash run
curl -fsS -X PUT -H 'Content-Type: text/turtle' \
     --data-binary @data/careers.ttl \
     'http://localhost:3030/uni/data?graph=http://example.org/uni%23careers'
```
```sparql
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT DISTINCT ?c WHERE {
  GRAPH :careers { ?j job:usesCourse ?c }
} ORDER BY ?c
```
```output
c
--------
:CS201
:CS301
:CS340
:CS450
:MATH210
:STAT200
:STAT310
```
```cypher
CALL apoc.load.json('file:///courses.json')
YIELD value
RETURN value.id AS id, value.tags AS tags;
```
```output
id    | tags
------+----------------------
CS101 | [python, beginner]
CS201 | [algorithms]
CS301 | [sql, sparql, cypher]
CS340 | [python, statistics]
```

## B.2 Changing data

**1. Add yourself and enroll.**

```sql fresh
INSERT INTO student (student_id, name,
                     program, start_year)
VALUES (50, 'Me', 'Data Science', 2025);
INSERT INTO enrollment VALUES
  (50, 'CS101', '2025-08'),
  (50, 'MATH101', '2025-08');
UPDATE enrollment SET term = '2026-01'
WHERE student_id = 50
  AND course_id = 'MATH101';
SELECT course_id, term FROM enrollment
WHERE student_id = 50 ORDER BY term;
```
```output
course_id | term
----------+--------
CS101     | 2025-08
MATH101   | 2026-01
```
```sparql fresh
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :s50 a :Student ; :name "Me" ;
    :program "Data Science" ;
    :startYear 2025 .
  :e50a a :Enrollment ; :student :s50 ;
    :course :CS101 ; :term "2025-08" .
  :e50b a :Enrollment ; :student :s50 ;
    :course :MATH101 ; :term "2025-08" .
} ;
DELETE DATA { :e50b :term "2025-08" } ;
INSERT DATA { :e50b :term "2026-01" }
```
```output
Update succeeded
```
```cypher fresh
CREATE (s:Student {id: 50, name: 'Me',
  program: 'Data Science',
  startYear: 2025})
WITH s
MATCH (c:Course)
WHERE c.id IN ['CS101', 'MATH101']
CREATE (s)-[:ENROLLED_IN
            {term: '2025-08'}]->(c);
MATCH (:Student {id: 50})
      -[e:ENROLLED_IN]->
      (c:Course {id: 'MATH101'})
SET e.term = '2026-01'
RETURN c.id AS course, e.term AS term;
```
```output
course  | term
--------+--------
MATH101 | 2026-01
```

**2. More credits for CS courses.**

```sql
UPDATE course SET credits = 4
WHERE dept = 'CS' AND credits = 3
RETURNING course_id;
```
```output
course_id
---------
CS301
CS340
CS450
```
```sparql
PREFIX : <http://example.org/uni#>
DELETE { ?c :credits 3 }
INSERT { ?c :credits 4 ; :changed true }
WHERE  { ?c :dept "CS" ; :credits 3 }
```
```output
Update succeeded
```
```cypher
MATCH (c:Course {dept: 'CS', credits: 3})
SET c.credits = 4
RETURN c.id AS changed ORDER BY changed;
```
```output
changed
-------
CS301
CS340
CS450
```

🟩 SPARQL Update does not say how many triples changed. Mark them, as above
with `:changed`, or count before and after.

**3. Delete CS490.**

```sql
DELETE FROM enrollment
WHERE course_id = 'CS490';
DELETE FROM course
WHERE course_id = 'CS490';
SELECT count(*) AS left_over
FROM prerequisite
WHERE 'CS490' IN (course_id, prereq_id);
```
```output
left_over
---------
        0
```
```sparql
PREFIX : <http://example.org/uni#>
DELETE { ?e ?p ?o }
WHERE { ?e :course :CS490 ; ?p ?o } ;
DELETE WHERE { :CS490 ?p ?o } ;
DELETE WHERE { ?s ?p :CS490 }
```
```output
Update succeeded
```
```cypher
MATCH (c:Course {id: 'CS490'})
DETACH DELETE c;
```
```output
nodes deleted: 1, relationships deleted: 2
```

**4. Upsert an instructor.**

```sql
INSERT INTO instructor
VALUES (2, 'Jonas Weber', 'MATH')
ON CONFLICT (instructor_id)
DO UPDATE SET dept = EXCLUDED.dept
RETURNING *;
```
```output
instructor_id | name        | dept
--------------+-------------+-----
            2 | Jonas Weber | MATH
```
```sparql
PREFIX : <http://example.org/uni#>
DELETE { :i2 :dept ?old }
INSERT { :i2 a :Instructor ;
           :name "Jonas Weber" ;
           :dept "MATH" }
WHERE { OPTIONAL { :i2 :dept ?old } }
```
```output
Update succeeded
```
```cypher
MERGE (i:Instructor {id: 2})
ON CREATE SET i.name = 'Jonas Weber'
SET i.dept = 'MATH'
RETURN i.id AS id, i.name AS name,
       i.dept AS dept;
```
```output
id | name        | dept
---+-------------+-----
 2 | Jonas Weber | MATH
```

## B.3 Querying basics

**1. Computer Science students who started before 2024.**

```sql fresh
SELECT name FROM student
WHERE program = 'Computer Science'
  AND start_year < 2024 ORDER BY name;
```
```output
name
----------
Ben Carter
Hana Sato
```
```sparql fresh
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?s :program "Computer Science" ;
     :startYear ?y ; :name ?name .
  FILTER (?y < 2024)
} ORDER BY ?name
```
```output
name
----------
Ben Carter
Hana Sato
```
```cypher fresh
MATCH (s:Student)
WHERE s.program = 'Computer Science'
  AND s.startYear < 2024
RETURN s.name AS name ORDER BY name;
```
```output
name
----------
Ben Carter
Hana Sato
```

**2. Kavya's courses with 3 credits.**

```sql
SELECT c.course_id
FROM course c
JOIN instructor i USING (instructor_id)
WHERE i.name = 'Kavya Rao'
  AND c.credits = 3 ORDER BY 1;
```
```output
course_id
---------
CS301
CS340
CS450
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c WHERE {
  ?c :credits 3 ;
     :taughtBy/:name "Kavya Rao" .
} ORDER BY ?c
```
```output
c
------
:CS301
:CS340
:CS450
```
```cypher
MATCH (:Instructor {name: 'Kavya Rao'})
      -[:TEACHES]->(c {credits: 3})
RETURN c.id AS id ORDER BY id;
```
```output
id
-----
CS301
CS340
CS450
```

**3. CS201 but not CS301.**

```sql
SELECT s.name FROM student s
WHERE EXISTS (
  SELECT 1 FROM enrollment e
  WHERE e.student_id = s.student_id
    AND e.course_id = 'CS201')
AND NOT EXISTS (
  SELECT 1 FROM enrollment e
  WHERE e.student_id = s.student_id
    AND e.course_id = 'CS301')
ORDER BY s.name;
```
```output
name
---------
Chen Li
Elif Kaya
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?e :course :CS201 ; :student ?s .
  ?s :name ?name .
  FILTER NOT EXISTS {
    ?f :course :CS301 ; :student ?s }
} ORDER BY ?name
```
```output
name
---------
Chen Li
Elif Kaya
```
```cypher
MATCH (s:Student)-[:ENROLLED_IN]->
      (:Course {id: 'CS201'})
WHERE NOT (s)-[:ENROLLED_IN]->
          (:Course {id: 'CS301'})
RETURN s.name AS name ORDER BY name;
```
```output
name
---------
Chen Li
Elif Kaya
```

**4. All instructors with their courses.**

```sql
INSERT INTO instructor
VALUES (5, 'Nora Lind', 'STAT');
SELECT i.name,
  string_agg(c.course_id, ', '
    ORDER BY c.course_id) AS courses
FROM instructor i
LEFT JOIN course c USING (instructor_id)
GROUP BY i.name ORDER BY i.name;
```
```output
name        | courses
------------+--------------------
Ines Moreau | CS101, CS201
Jonas Weber | STAT200, STAT310
Kavya Rao   | CS301, CS340, CS450
Liam Byrne  | MATH101, MATH210
Nora Lind   |
```
```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :i5 a :Instructor ;
      :name "Nora Lind" ; :dept "STAT" }
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?c WHERE {
  ?i a :Instructor ; :name ?name .
  OPTIONAL { ?c :taughtBy ?i }
} ORDER BY ?name ?c
```
```output
name        | c
------------+---------
Ines Moreau | :CS101
Ines Moreau | :CS201
Jonas Weber | :STAT200
Jonas Weber | :STAT310
Kavya Rao   | :CS301
Kavya Rao   | :CS340
Kavya Rao   | :CS450
Liam Byrne  | :MATH101
Liam Byrne  | :MATH210
Nora Lind   |
```
```cypher
CREATE (:Instructor {id: 5,
  name: 'Nora Lind', dept: 'STAT'});
MATCH (i:Instructor)
OPTIONAL MATCH (i)-[:TEACHES]->(c)
WITH i, c ORDER BY c.id
RETURN i.name AS name,
       collect(c.id) AS courses
ORDER BY name;
```
```output
name        | courses
------------+----------------------
Ines Moreau | [CS101, CS201]
Jonas Weber | [STAT200, STAT310]
Kavya Rao   | [CS301, CS340, CS450]
Liam Byrne  | [MATH101, MATH210]
Nora Lind   | []
```

## B.4 Aggregation

**1. Finished courses and mean per student.**

```sql fresh
SELECT s.name, count(*) AS n,
       round(avg(e.grade), 2) AS mean
FROM enrollment e
JOIN student s USING (student_id)
WHERE e.grade IS NOT NULL
GROUP BY s.name
ORDER BY mean DESC;
```
```output
name         | n | mean
-------------+---+-----
Chen Li      | 2 | 3.85
Farah Haddad | 4 | 3.75
Amara Osei   | 5 | 3.68
Hana Sato    | 3 | 3.53
Diego Ramos  | 1 | 3.00
Ben Carter   | 4 | 2.83
Elif Kaya    | 1 | 2.00
```
```sparql fresh
PREFIX : <http://example.org/uni#>
SELECT ?name (COUNT(*) AS ?n)
  (ROUND(AVG(?g) * 100) / 100 AS ?mean)
WHERE {
  ?e :student/:name ?name ; :grade ?g
}
GROUP BY ?name ORDER BY DESC(?mean)
```
```output
name         | n | mean
-------------+---+-----
Chen Li      | 2 | 3.85
Farah Haddad | 4 | 3.75
Amara Osei   | 5 | 3.68
Hana Sato    | 3 | 3.53
Diego Ramos  | 1 |  3.0
Ben Carter   | 4 | 2.83
Elif Kaya    | 1 |  2.0
```
```cypher fresh
MATCH (s:Student)-[e:ENROLLED_IN]->()
WHERE e.grade IS NOT NULL
RETURN s.name AS name, count(*) AS n,
       round(avg(e.grade), 2) AS mean
ORDER BY mean DESC;
```
```output
name         | n | mean
-------------+---+-----
Chen Li      | 2 | 3.85
Farah Haddad | 4 | 3.75
Amara Osei   | 5 | 3.68
Hana Sato    | 3 | 3.53
Diego Ramos  | 1 |    3
Ben Carter   | 4 | 2.83
Elif Kaya    | 1 |    2
```

**2. Credits earned.**

```sql
SELECT s.name, sum(c.credits) AS credits
FROM enrollment e
JOIN student s USING (student_id)
JOIN course c USING (course_id)
WHERE e.grade >= 2.0
GROUP BY s.name
ORDER BY credits DESC, s.name;
```
```output
name         | credits
-------------+--------
Amara Osei   |      18
Ben Carter   |      15
Farah Haddad |      13
Hana Sato    |      11
Chen Li      |       8
Diego Ramos  |       4
Elif Kaya    |       4
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name (SUM(?cr) AS ?credits)
WHERE {
  ?e :student/:name ?name ; :grade ?g ;
     :course/:credits ?cr .
  FILTER (?g >= 2.0)
}
GROUP BY ?name
ORDER BY DESC(?credits) ?name
```
```output
name         | credits
-------------+--------
Amara Osei   |      18
Ben Carter   |      15
Farah Haddad |      13
Hana Sato    |      11
Chen Li      |       8
Diego Ramos  |       4
Elif Kaya    |       4
```
```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c)
WHERE e.grade >= 2.0
RETURN s.name AS name,
       sum(c.credits) AS credits
ORDER BY credits DESC, name;
```
```output
name         | credits
-------------+--------
Amara Osei   |      18
Ben Carter   |      15
Farah Haddad |      13
Hana Sato    |      11
Chen Li      |       8
Diego Ramos  |       4
Elif Kaya    |       4
```

**3. Share of very good grades by department.**

```sql
SELECT c.dept,
  round(avg((e.grade >= 3.7)::int), 2)
    AS share
FROM enrollment e
JOIN course c USING (course_id)
WHERE e.grade IS NOT NULL
GROUP BY c.dept ORDER BY share DESC;
```
```output
dept | share
-----+------
STAT |  0.67
MATH |  0.50
CS   |  0.45
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?dept
  (ROUND(AVG(IF(?g >= 3.7, 1, 0)) * 100)
   / 100 AS ?share)
WHERE {
  ?e :grade ?g ; :course/:dept ?dept
}
GROUP BY ?dept ORDER BY DESC(?share)
```
```output
dept | share
-----+------
STAT |  0.67
MATH |   0.5
CS   |  0.45
```
```cypher
MATCH ()-[e:ENROLLED_IN]->(c:Course)
WHERE e.grade IS NOT NULL
RETURN c.dept AS dept, round(avg(
  CASE WHEN e.grade >= 3.7
       THEN 1.0 ELSE 0.0 END), 2) AS share
ORDER BY share DESC;
```
```output
dept | share
-----+------
STAT |  0.67
MATH |   0.5
CS   |  0.45
```

**4. Amara's grades compared with the mean of these grades.**

```sql
SELECT term, course_id, grade,
  round(grade - avg(grade) OVER (), 2)
    AS diff
FROM enrollment
WHERE student_id = 1
  AND grade IS NOT NULL
ORDER BY term, course_id;
```
```output
term    | course_id | grade |  diff
--------+-----------+-------+------
2023-08 | CS101     |   3.7 |  0.02
2023-08 | MATH101   |   3.3 | -0.38
2024-01 | CS201     |   4.0 |  0.32
2024-01 | STAT200   |   3.7 |  0.02
2024-08 | CS301     |   3.7 |  0.02
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?term ?c ?g (?g - ?mean AS ?diff)
WHERE {
  { SELECT (AVG(?x) AS ?mean) WHERE {
      ?f :student :s1 ; :grade ?x } }
  ?e :student :s1 ; :term ?term ;
     :course ?c ; :grade ?g .
} ORDER BY ?term ?c
```
```output
term    | c        |   g |  diff
--------+----------+-----+------
2023-08 | :CS101   | 3.7 |  0.02
2023-08 | :MATH101 | 3.3 | -0.38
2024-01 | :CS201   | 4.0 |  0.32
2024-01 | :STAT200 | 3.7 |  0.02
2024-08 | :CS301   | 3.7 |  0.02
```
```cypher
MATCH (:Student {id: 1})
      -[e:ENROLLED_IN]->(c)
WHERE e.grade IS NOT NULL
WITH e, c ORDER BY e.term, c.id
WITH collect({t: e.term, c: c.id,
              g: e.grade}) AS rows,
     avg(e.grade) AS mean
UNWIND rows AS r
RETURN r.t AS term, r.c AS course,
       r.g AS grade,
       round(r.g - mean, 2) AS diff;
```
```output
term    | course  | grade |  diff
--------+---------+-------+------
2023-08 | CS101   |   3.7 |  0.02
2023-08 | MATH101 |   3.3 | -0.38
2024-01 | CS201   |     4 |  0.32
2024-01 | STAT200 |   3.7 |  0.02
2024-08 | CS301   |   3.7 |  0.02
```

## B.5 Indexes and plans

**1. One term of the big data set.** The filter reads every enrollment and
keeps about one in eight:

```sql volatile
EXPLAIN (ANALYZE, COSTS off,
         TIMING off, BUFFERS off)
SELECT * FROM big.enrollment
WHERE term = '2023-01';
```
```output
Seq Scan on enrollment (actual rows=2568.00 loops=1)
  Filter: (term = '2023-01'::text)
  Rows Removed by Filter: 17369
Planning Time: 0.044 ms
Execution Time: 0.888 ms
```
```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?n)
WHERE { ?e :term "2023-01" }
```
```output
   n
----
2568
```
```cypher volatile
PROFILE
MATCH ()-[e:TOOK {term: '2023-01'}]->()
RETURN count(e);
```
```output
ProduceResults  rows=1 dbHits=0   `count(e)`
  EagerAggregation  rows=1 dbHits=0   count(e) AS `count(e)`
    Filter  rows=2568 dbHits=19937   e.term = $autostring_0
      DirectedRelationshipTypeScan  rows=19937 dbHits=19938   ()-[e:TOOK]->()
```

🟩 The POS index of TDB2 goes straight to the matching triples, so SPARQL needs
no extra index.

**2. Names that start with Ada.** A B-tree helps with a prefix only if it
sorts by character codes, hence `text_pattern_ops`. Neo4j uses a range index
for `STARTS WITH`. In SPARQL, `STRSTARTS` tests every name; the text index of
chapter 5 is the remedy:

```sql
CREATE INDEX student_name
ON big.student (name text_pattern_ops);
SELECT count(*) AS n FROM big.student
WHERE name LIKE 'Ada %';
```
```output
 n
--
84
```
```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?n) WHERE {
  ?s a :Student ; :name ?name .
  FILTER STRSTARTS(?name, "Ada ")
}
```
```output
 n
--
84
```
```cypher
CREATE INDEX big_student_name
FOR (s:BigStudent) ON (s.name);
CALL db.awaitIndexes();
MATCH (s:BigStudent)
WHERE s.name STARTS WITH 'Ada '
RETURN count(s) AS n;
```
```output
 n
--
84
```

**3. An accidental cartesian product.** The link between students and
enrollments is missing, so each of 8 students meets each of 26 enrollments:

```sql
SELECT count(*) AS n
FROM student s, enrollment e;
```
```output
  n
---
208
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?n) WHERE {
  ?s a :Student . ?e a :Enrollment }
```
```output
  n
---
208
```
```cypher
MATCH (s:Student),
      ()-[e:ENROLLED_IN]->()
RETURN count(*) AS n;
```
```output
  n
---
208
```

Look for `Nested Loop` without a condition in PostgreSQL and
`CartesianProduct` in Neo4j.

## B.6 Recursion and paths

**1. What follows after Calculus?**

```sql fresh
WITH RECURSIVE later AS (
  SELECT course_id FROM prerequisite
  WHERE prereq_id = 'MATH101'
  UNION
  SELECT p.course_id FROM later l
  JOIN prerequisite p
    ON p.prereq_id = l.course_id)
SELECT course_id FROM later
ORDER BY course_id;
```
```output
course_id
---------
CS340
CS490
MATH210
STAT200
STAT310
```
```sparql fresh
PREFIX : <http://example.org/uni#>
SELECT ?c WHERE {
  ?c :requires+ :MATH101
} ORDER BY ?c
```
```output
c
--------
:CS340
:CS490
:MATH210
:STAT200
:STAT310
```
```cypher fresh
MATCH (c)-[:REQUIRES]->+
      (:Course {id: 'MATH101'})
RETURN DISTINCT c.id AS id ORDER BY id;
```
```output
id
-------
CS340
CS490
MATH210
STAT200
STAT310
```

**2. Shared prerequisites of CS490 and STAT310.**

```sql
WITH RECURSIVE need AS (
  SELECT course_id AS root, prereq_id
  FROM prerequisite
  WHERE course_id IN ('CS490', 'STAT310')
  UNION
  SELECT n.root, p.prereq_id FROM need n
  JOIN prerequisite p
    ON p.course_id = n.prereq_id)
SELECT prereq_id FROM need
GROUP BY prereq_id
HAVING count(*) = 2 ORDER BY 1;
```
```output
prereq_id
---------
MATH101
MATH210
STAT200
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?p WHERE {
  :CS490   :requires+ ?p .
  :STAT310 :requires+ ?p .
} ORDER BY ?p
```
```output
p
--------
:MATH101
:MATH210
:STAT200
```
```cypher
MATCH (p:Course)
WHERE EXISTS { (:Course {id: 'CS490'})
               -[:REQUIRES]->+(p) }
  AND EXISTS { (:Course {id: 'STAT310'})
               -[:REQUIRES]->+(p) }
RETURN p.id AS id ORDER BY id;
```
```output
id
-------
MATH101
MATH210
STAT200
```

**3. The longest chain.**

```sql
WITH RECURSIVE chain AS (
  SELECT prereq_id, 1 AS steps
  FROM prerequisite
  WHERE course_id = 'CS490'
  UNION
  SELECT p.prereq_id, c.steps + 1
  FROM chain c JOIN prerequisite p
    ON p.course_id = c.prereq_id)
SELECT max(steps) AS longest FROM chain;
```
```output
longest
-------
      4
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?from ?to WHERE {
  :CS490 :requires* ?from .
  ?from :requires ?to .
} ORDER BY ?from ?to
```
```output
from     | to
---------+---------
:CS201   | :CS101
:CS301   | :CS201
:CS340   | :CS201
:CS340   | :MATH210
:CS340   | :STAT200
:CS450   | :CS301
:CS490   | :CS340
:CS490   | :CS450
:MATH210 | :MATH101
:STAT200 | :MATH101
```
```cypher
MATCH p = (:Course {id: 'CS490'})
          -[:REQUIRES]->+()
RETURN max(length(p)) AS longest;
```
```output
longest
-------
      4
```

🟩 A property path gives no length. The query returns the edges, and a program
finds the longest chain among them. The notebooks show how.

**4. What can Chen take next?** Every prerequisite must have a grade, and a
course without prerequisites always qualifies:

```sql
SELECT c.course_id FROM course c
WHERE NOT EXISTS (
  SELECT 1 FROM enrollment e
  WHERE e.student_id = 3
    AND e.course_id = c.course_id)
AND NOT EXISTS (
  SELECT 1 FROM prerequisite p
  WHERE p.course_id = c.course_id
    AND NOT EXISTS (
      SELECT 1 FROM enrollment e
      WHERE e.student_id = 3
        AND e.course_id = p.prereq_id
        AND e.grade IS NOT NULL))
ORDER BY 1;
```
```output
course_id
---------
MATH210
STAT200
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c WHERE {
  ?c a :Course .
  FILTER NOT EXISTS {
    ?e :student :s3 ; :course ?c }
  FILTER NOT EXISTS {
    ?c :requires ?p .
    FILTER NOT EXISTS {
      ?f :student :s3 ; :course ?p ;
         :grade ?g } }
} ORDER BY ?c
```
```output
c
--------
:MATH210
:STAT200
```
```cypher
MATCH (me:Student {id: 3}), (c:Course)
WHERE NOT (me)-[:ENROLLED_IN]->(c)
  AND ALL(p IN COLLECT {
    MATCH (c)-[:REQUIRES]->(q) RETURN q }
  WHERE EXISTS {
    MATCH (me)-[e:ENROLLED_IN]->(p)
    WHERE e.grade IS NOT NULL })
RETURN c.id AS id ORDER BY id;
```
```output
id
-------
MATH210
STAT200
```

## B.7 Extensions

**1. A safe program.** Pass the text as a parameter. The strange input is then
only an unknown course id, and the result is empty. The Python version for
SQL:

```python
course = input("Course: ")          # CS301' OR '1'='1
rows = conn.execute(
    """SELECT s.name FROM student s JOIN enrollment e USING (student_id)
       WHERE e.course_id = %s""", (course,)).fetchall()
```

For Cypher use `$course`. For SPARQL check the input against a pattern such as
`[A-Z]+[0-9]+` before you build the IRI, because the protocol has no
parameters.

**2. Similar titles.**

```sql fresh
CREATE EXTENSION IF NOT EXISTS pg_trgm
  SCHEMA public;
SELECT title, round(similarity(title,
  'statistical learning')::numeric, 2)
  AS sim
FROM course ORDER BY sim DESC LIMIT 2;
```
```output
title                      |  sim
---------------------------+-----
Machine Learning           | 0.31
Probability and Statistics | 0.23
```
```sparql
# dataset: text
PREFIX : <http://example.org/uni#>
PREFIX text: <http://jena.apache.org/text#>
SELECT ?title WHERE {
  ?c text:query
     (:title "statistic* OR learning") ;
     :title ?title .
} ORDER BY ?title
```
```output
title
--------------------------
Machine Learning
Probability and Statistics
```
```cypher fresh
MATCH (c:Course)
RETURN c.title AS title, round(
  apoc.text.sorensenDiceSimilarity(
    c.title, 'statistical learning'), 2)
  AS sim
ORDER BY sim DESC LIMIT 2;
```
```output
title                      |  sim
---------------------------+-----
Machine Learning           | 0.47
Probability and Statistics | 0.42
```

🟩 Load the dataset `/text` first, as shown in
[chapter 5](05-indexes-and-plans.md).

**3. Occupations for Farah.**

```sql
CREATE TABLE occupation_course (
  occupation text, course_id text);
INSERT INTO occupation_course VALUES
  ('Data scientist', 'CS340'),
  ('Data scientist', 'STAT200'),
  ('Data scientist', 'STAT310'),
  ('Statistician', 'STAT200'),
  ('Statistician', 'STAT310'),
  ('Statistician', 'MATH210');
SELECT occupation, count(*) AS matches
FROM occupation_course
JOIN enrollment e USING (course_id)
WHERE e.student_id = 6
  AND e.grade IS NOT NULL
GROUP BY occupation
ORDER BY matches DESC;
```
```output
occupation     | matches
---------------+--------
Statistician   |       3
Data scientist |       2
```
```sparql fresh
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT ?occupation (COUNT(*) AS ?matches)
WHERE {
  ?e :student :s6 ; :course ?c ; :grade ?g .
  SERVICE <http://localhost:3030/careers/sparql> {
    ?j job:usesCourse ?c ;
       job:label ?occupation }
}
GROUP BY ?occupation
ORDER BY DESC(?matches)
```
```output
occupation     | matches
---------------+--------
Statistician   |       3
Data scientist |       2
```
```cypher
UNWIND [
  ['Data scientist',
   ['CS340', 'STAT200', 'STAT310']],
  ['Statistician',
   ['STAT200', 'STAT310', 'MATH210']]
] AS row
MERGE (o:Occupation {label: row[0]})
WITH o, row UNWIND row[1] AS id
MATCH (c:Course {id: id})
MERGE (o)-[:USES]->(c);
MATCH (:Student {id: 6})
      -[e:ENROLLED_IN]->(c)
      <-[:USES]-(o:Occupation)
WHERE e.grade IS NOT NULL
RETURN o.label AS occupation,
       count(*) AS matches
ORDER BY matches DESC;
```
```output
occupation     | matches
---------------+--------
Statistician   |       3
Data scientist |       2
```

## B.8 Capstone

**1. A score weighted by students.** Multiply by the number of grades. With
the original grades, the three introductory courses still lead:

```sql fresh
WITH RECURSIVE d AS (
  SELECT course_id, prereq_id
  FROM prerequisite
  UNION
  SELECT d.course_id, p.prereq_id
  FROM d JOIN prerequisite p
    ON p.course_id = d.prereq_id),
dep AS (
  SELECT prereq_id AS course_id,
         count(*) AS dependents
  FROM d GROUP BY prereq_id)
SELECT course_id, round(dependents *
  sum(4 - grade), 1) AS score
FROM dep JOIN enrollment USING (course_id)
WHERE grade IS NOT NULL
GROUP BY course_id, dependents
ORDER BY score DESC LIMIT 3;
```
```output
course_id | score
----------+------
CS101     |  20.0
MATH101   |  18.5
CS201     |   8.0
```
```sparql fresh
PREFIX : <http://example.org/uni#>
SELECT ?c (?dependents * ?lost AS ?score)
WHERE {
  { SELECT ?c (COUNT(?l) AS ?dependents)
    WHERE { ?l :requires+ ?c }
    GROUP BY ?c }
  { SELECT ?c (SUM(4 - ?g) AS ?lost)
    WHERE { ?e :course ?c ; :grade ?g }
    GROUP BY ?c }
}
ORDER BY DESC(?score) LIMIT 3
```
```output
c        | score
---------+------
:CS101   |  20.0
:MATH101 |  18.5
:CS201   |   8.0
```
```cypher fresh
MATCH (c:Course)<-[e:ENROLLED_IN]-()
WHERE e.grade IS NOT NULL
WITH c, sum(4 - e.grade) AS lost
MATCH (c)<-[:REQUIRES]-+(l)
WITH c, lost, count(DISTINCT l) AS deps
RETURN c.id AS course,
       round(deps * lost, 1) AS score
ORDER BY score DESC LIMIT 3;
```
```output
course  | score
--------+------
CS101   |    20
MATH101 |  18.5
CS201   |     8
```

**2. Students at risk.**

```sql
SELECT s.name,
       round(avg(e.grade), 2) AS mean,
       min(e.grade) AS lowest
FROM student s
JOIN enrollment e USING (student_id)
GROUP BY s.name
HAVING avg(e.grade) < 3.0
    OR min(e.grade) < 2.0
ORDER BY mean;
```
```output
name       | mean | lowest
-----------+------+-------
Elif Kaya  | 2.00 |    2.0
Ben Carter | 2.83 |    2.3
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name (AVG(?g) AS ?mean)
       (MIN(?g) AS ?lowest)
WHERE { ?e :student/:name ?name ;
           :grade ?g }
GROUP BY ?name
HAVING (AVG(?g) < 3.0 || MIN(?g) < 2.0)
ORDER BY ?mean
```
```output
name       |  mean | lowest
-----------+-------+-------
Elif Kaya  |   2.0 |    2.0
Ben Carter | 2.825 |    2.3
```
```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->()
WITH s, avg(e.grade) AS mean,
     min(e.grade) AS lowest
WHERE mean < 3.0 OR lowest < 2.0
RETURN s.name AS name,
       round(mean, 2) AS mean, lowest
ORDER BY mean;
```
```output
name       | mean | lowest
-----------+------+-------
Elif Kaya  |    2 |      2
Ben Carter | 2.83 |    2.3
```

**3. The big data set.** Its prerequisites are simple chains, so the
dependencies stay cheap. The aggregation over 20,000 enrollments takes the
most time. A covering index on `(course_id) INCLUDE (grade)`, a materialized
view, or a stored count per course helps.
