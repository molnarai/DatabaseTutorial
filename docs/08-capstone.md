---
title: "8. Capstone"
description: "A curriculum analysis from loading to indexing, done in all three systems, and a guide for choosing one."
weight: 9
---

# 8. Capstone: one question, three systems

**Notebooks:** `python/08-capstone.ipynb`, `julia/08-capstone.ipynb`

The dean asks: *Which courses are bottlenecks?* A bottleneck is a course that
many other courses depend on and in which students do poorly. You will answer
in five steps, the same in each language: load, update, query, aggregate,
index.

Start from the original data with `tools/load-data.sh`.

## 8.1 🟦 SQL core

**Step 1: check the load.**

```sql
SELECT (SELECT count(*) FROM student)      AS students,
       (SELECT count(*) FROM course)       AS courses,
       (SELECT count(*) FROM prerequisite) AS prerequisites,
       (SELECT count(*) FROM enrollment)   AS enrollments;
```
```output
students | courses | prerequisites | enrollments
---------+---------+---------------+------------
       8 |      10 |            12 |          26
```

**Step 2: update.** The grades for spring 2025 arrive. They go into a
temporary table first and then into the real one, in a single transaction:

```sql
BEGIN;
CREATE TEMP TABLE new_grade (student_id int, course_id text, grade numeric);
INSERT INTO new_grade VALUES
    (1, 'CS340', 3.0), (2, 'CS450', 3.0), (3, 'CS201', 3.7),
    (4, 'STAT200', 2.3), (5, 'CS201', 1.7), (8, 'CS450', 3.7);
UPDATE enrollment e SET grade = n.grade
FROM new_grade n
WHERE e.student_id = n.student_id AND e.course_id = n.course_id AND e.term = '2025-01';
COMMIT;
SELECT count(*) AS still_open FROM enrollment WHERE grade IS NULL;
```
```output
still_open
----------
         0
```

**Step 3: query.** Which courses depend on each course, directly or
indirectly?

```sql
CREATE VIEW depends_on AS
WITH RECURSIVE d (course_id, prereq_id) AS (
    SELECT course_id, prereq_id FROM prerequisite
    UNION
    SELECT d.course_id, p.prereq_id
    FROM d JOIN prerequisite p ON p.course_id = d.prereq_id
)
SELECT * FROM d;

SELECT prereq_id AS course, string_agg(course_id, ', ' ORDER BY course_id) AS needed_by
FROM depends_on WHERE prereq_id LIKE 'CS%'
GROUP BY prereq_id ORDER BY count(*) DESC, course;
```
```output
course | needed_by
-------+----------------------------------
CS101  | CS201, CS301, CS340, CS450, CS490
CS201  | CS301, CS340, CS450, CS490
CS301  | CS450, CS490
CS340  | CS490
CS450  | CS490
```

**Step 4: aggregate.** Combine both parts. The score is the number of
dependent courses times the distance of the mean grade from 4.0:

```sql
SELECT c.course_id AS course, d.dependents, g.n, round(g.mean, 2) AS mean,
       round(d.dependents * (4 - g.mean), 1) AS score
FROM course c
JOIN (SELECT prereq_id, count(*) AS dependents
      FROM depends_on GROUP BY prereq_id) d ON d.prereq_id = c.course_id
JOIN (SELECT course_id, count(*) AS n, avg(grade) AS mean
      FROM enrollment WHERE grade IS NOT NULL GROUP BY course_id) g USING (course_id)
ORDER BY score DESC, course;
```
```output
course  | dependents | n | mean | score
--------+------------+---+------+------
CS101   |          5 | 5 | 3.20 |   4.0
CS201   |          4 | 5 | 3.08 |   3.7
MATH101 |          5 | 5 | 3.26 |   3.7
STAT200 |          3 | 3 | 3.33 |   2.0
CS340   |          1 | 1 | 3.00 |   1.0
MATH210 |          3 | 1 | 3.70 |   0.9
CS301   |          2 | 3 | 3.67 |   0.7
CS450   |          1 | 2 | 3.35 |   0.7
```

**Step 5: index.** The recursion looks up `prerequisite` by `course_id`, which
the primary key covers. The way back, by `prereq_id`, and the grades per
course need their own indexes:

```sql
CREATE INDEX ON prerequisite (prereq_id);
CREATE INDEX ON enrollment (course_id) INCLUDE (grade);
```

With 26 rows the planner will rightly ignore them. They pay off with real
data.

## 8.2 🟩 SPARQL core

**Step 1: check the load.**

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?class (COUNT(*) AS ?n) WHERE {
  VALUES ?class { :Student :Course :Enrollment }
  ?x a ?class .
}
GROUP BY ?class ORDER BY ?class
```
```output
class       |  n
------------+---
:Course     | 10
:Enrollment | 26
:Student    |  8
```

**Step 2: update.** The new grades form a small table in `VALUES`:

```sparql
PREFIX : <http://example.org/uni#>
INSERT { ?e :grade ?g }
WHERE {
  VALUES (?s ?c ?g) {
    (:s1 :CS340 3.0) (:s2 :CS450 3.0) (:s3 :CS201 3.7)
    (:s4 :STAT200 2.3) (:s5 :CS201 1.7) (:s8 :CS450 3.7)
  }
  ?e :student ?s ; :course ?c ; :term "2025-01" .
  FILTER NOT EXISTS { ?e :grade ?old }
}
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?still_open) WHERE {
  ?e a :Enrollment . FILTER NOT EXISTS { ?e :grade ?g }
}
```
```output
still_open
----------
         0
```

**Step 3: query.** Which courses depend on each course?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course (GROUP_CONCAT(?id; separator=", ") AS ?needed_by) WHERE {
  { SELECT ?course ?id WHERE {
      ?course :dept "CS" . ?later :requires+ ?course .
      BIND (STRAFTER(STR(?later), "#") AS ?id)
    } ORDER BY ?id }
}
GROUP BY ?course ORDER BY DESC(COUNT(*)) ?course
```
```output
course | needed_by
-------+----------------------------------
:CS101 | CS201, CS301, CS340, CS450, CS490
:CS201 | CS301, CS340, CS450, CS490
:CS301 | CS450, CS490
:CS340 | CS490
:CS450 | CS490
```

**Step 4: aggregate.** Each subquery computes one number per course. Doing
both in a single group would multiply the rows and give wrong counts:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course ?dependents ?n (ROUND(?m * 100) / 100 AS ?mean)
       (ROUND(?dependents * (4 - ?m) * 10) / 10 AS ?score)
WHERE {
  { SELECT ?course (COUNT(?later) AS ?dependents)
    WHERE { ?later :requires+ ?course } GROUP BY ?course }
  { SELECT ?course (COUNT(*) AS ?n) (AVG(?g) AS ?m)
    WHERE { ?e :course ?course ; :grade ?g } GROUP BY ?course }
}
ORDER BY DESC(?score) ?course
```
```output
course   | dependents | n | mean | score
---------+------------+---+------+------
:CS101   |          5 | 5 |  3.2 |   4.0
:CS201   |          4 | 5 | 3.08 |   3.7
:MATH101 |          5 | 5 | 3.26 |   3.7
:STAT200 |          3 | 3 | 3.33 |   2.0
:CS340   |          1 | 1 |  3.0 |   1.0
:MATH210 |          3 | 1 |  3.7 |   0.9
:CS301   |          2 | 3 | 3.67 |   0.7
:CS450   |          1 | 2 | 3.35 |   0.7
```

**Step 5: index.** The triple indexes exist already. What you can store is the
expensive part, the closure of `:requires`:

```sparql
PREFIX : <http://example.org/uni#>
INSERT { GRAPH :derived { ?later :dependsOn ?course } }
WHERE  { ?later :requires+ ?course }
```

It lives in its own graph, so you can drop and rebuild it when the
prerequisites change.

## 8.3 🟧 Cypher core

**Step 1: check the load.**

```cypher
RETURN COUNT { (:Student) } AS students, COUNT { (:Course) } AS courses,
       COUNT { ()-[:REQUIRES]->() } AS prerequisites,
       COUNT { ()-[:ENROLLED_IN]->() } AS enrollments;
```
```output
students | courses | prerequisites | enrollments
---------+---------+---------------+------------
       8 |      10 |            12 |          26
```

**Step 2: update.** From a program, the list would be a parameter:

```cypher
UNWIND [[1, 'CS340', 3.0], [2, 'CS450', 3.0], [3, 'CS201', 3.7],
        [4, 'STAT200', 2.3], [5, 'CS201', 1.7], [8, 'CS450', 3.7]] AS row
MATCH (:Student {id: row[0]})-[e:ENROLLED_IN {term: '2025-01'}]->(:Course {id: row[1]})
SET e.grade = row[2];
MATCH ()-[e:ENROLLED_IN]->() WHERE e.grade IS NULL
RETURN count(e) AS still_open;
```
```output
still_open
----------
         0
```

**Step 3: query.** Which courses depend on each course?

```cypher
MATCH (c:Course {dept: 'CS'})<-[:REQUIRES]-+(later)
WITH DISTINCT c, later ORDER BY later.id
RETURN c.id AS course, collect(later.id) AS needed_by
ORDER BY size(needed_by) DESC, course;
```
```output
course | needed_by
-------+------------------------------------
CS101  | [CS201, CS301, CS340, CS450, CS490]
CS201  | [CS301, CS340, CS450, CS490]
CS301  | [CS450, CS490]
CS340  | [CS490]
CS450  | [CS490]
```

**Step 4: aggregate.** The two parts are separate subqueries, so they do not
multiply each other:

```cypher
MATCH (c:Course)
CALL (c) { MATCH (c)<-[:REQUIRES]-+(later) RETURN count(DISTINCT later) AS dependents }
CALL (c) { MATCH (c)<-[e:ENROLLED_IN]-() RETURN count(e.grade) AS n, avg(e.grade) AS mean }
WITH c, dependents, n, mean
WHERE dependents > 0 AND n > 0
RETURN c.id AS course, dependents, n, round(mean, 2) AS mean,
       round(dependents * (4 - mean), 1) AS score
ORDER BY score DESC, course;
```
```output
course  | dependents | n | mean | score
--------+------------+---+------+------
CS101   |          5 | 5 |  3.2 |     4
CS201   |          4 | 5 | 3.08 |   3.7
MATH101 |          5 | 5 | 3.26 |   3.7
STAT200 |          3 | 3 | 3.33 |     2
CS340   |          1 | 1 |    3 |     1
MATH210 |          3 | 1 |  3.7 |   0.9
CS301   |          2 | 3 | 3.67 |   0.7
CS450   |          1 | 2 | 3.35 |   0.6
```

**Step 5: index.** The constraint on `Course.id` covers the lookups. An index
on the term helps when each update touches one term only:

```cypher
CREATE INDEX enrolled_term IF NOT EXISTS FOR ()-[e:ENROLLED_IN]-() ON (e.term);
```

## 8.4 ⚖️ Similarities and differences

The three systems agree: **Introduction to Programming** is the main
bottleneck, followed by **Data Structures** and **Calculus I**. Improving them
helps the largest number of later courses. Treat the small numbers with care;
some courses here have only one or two grades.

Look closely at the last row: the score of CS450 is 0.7 in SQL and SPARQL and
0.6 in Cypher. The exact value is 0.65. PostgreSQL and Fuseki compute with
exact decimals, while Neo4j uses binary floating point numbers, where the
value is slightly smaller. For money or official grades, prefer exact decimals
or store whole numbers, such as cents.

How the work differed:

| Step | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Load | Declare tables, then `COPY` | Send a file | Write one `LOAD CSV` per file |
| Update | `UPDATE ... FROM` a table | `VALUES` and `INSERT ... WHERE` | `UNWIND` a list and `SET` |
| Dependencies | Recursive view | `:requires+` | `<-[:REQUIRES]-+` |
| Combine two measures | Join two grouped subqueries | Join two subqueries | Two `CALL` subqueries |
| Tuning | Add indexes | Store derived triples | Add an index |

### Which one should you choose?

| Your situation | SQL | SPARQL | Cypher |
|----------------|-----|--------|--------|
| Records of a fixed shape, many small transactions | **Best** | Weak | Good |
| Shape changes often, or differs per item | Fair, with `jsonb` | **Best** | **Best** |
| Combine data from several organizations | Fair | **Best**, global names and federation | Fair |
| Publish data for others to reuse | Weak | **Best**, linked data standards | Weak |
| Follow connections over many steps | Fair, recursion | Good, but no paths returned | **Best** |
| Shortest paths, centrality, communities | Weak | Weak | **Best**, with GDS |
| Totals, rankings, time series | **Best**, window functions | Fair | Fair |
| Strict rules on the data | **Best** | Good, SHACL on request | Fair; good in the Enterprise Edition |
| Choice of tools and people who know it | **Best** | Fair | Good |
| Scale out over several servers | Good, partitions and replicas | Depends on the product | Good, with the Enterprise Edition |

These ratings are a judgment for PostgreSQL, Fuseki and Neo4j, not a
measurement. Test your own queries on your own data before you decide.

You need not pick only one. A common design keeps the records in a relational
database and copies the connections into a graph for the questions that need
it.

## 8.5 🟦 Advanced SQL: a report over graph data

The registrar's reports are in SQL, but the dependency graph lives in Apache
AGE. A view hides the Cypher part, so every reporting tool can read it:

```sql
LOAD 'age';
SET search_path = uni, public, ag_catalog;
SELECT create_graph('curriculum');
DO $do$
DECLARE r record;
BEGIN
  FOR r IN SELECT course_id FROM course LOOP
    EXECUTE format('SELECT * FROM cypher(''curriculum'', $c$ CREATE (:Course {id: %s}) $c$) AS (x agtype)',
                   to_json(r.course_id));
  END LOOP;
  FOR r IN SELECT * FROM prerequisite LOOP
    EXECUTE format('SELECT * FROM cypher(''curriculum'', $c$
        MATCH (a:Course {id: %s}), (b:Course {id: %s}) CREATE (a)-[:REQUIRES]->(b) $c$) AS (x agtype)',
                   to_json(r.course_id), to_json(r.prereq_id));
  END LOOP;
END $do$;
```

```sql
CREATE VIEW bottleneck_report AS
SELECT c.dept, c.title, g.dependents, round(avg(e.grade), 2) AS mean,
       rank() OVER (ORDER BY g.dependents * (4 - avg(e.grade)) DESC) AS place
FROM cypher('curriculum', $$
       MATCH (later:Course)-[:REQUIRES*]->(c:Course)
       RETURN c.id, count(DISTINCT later)
     $$) AS g(id text, dependents int)
JOIN course c ON c.course_id = g.id
JOIN enrollment e USING (course_id)
WHERE e.grade IS NOT NULL
GROUP BY c.dept, c.title, g.dependents;

SELECT place, title, dependents, mean FROM bottleneck_report ORDER BY place LIMIT 4;
```
```output
place | title                       | dependents | mean
------+-----------------------------+------------+-----
    1 | Introduction to Programming |          5 | 3.20
    2 | Calculus I                  |          5 | 3.26
    3 | Data Structures             |          4 | 3.08
    4 | Probability and Statistics  |          3 | 3.33
```

```sql
DROP VIEW bottleneck_report;
SELECT drop_graph('curriculum', true);
SET search_path = uni, public;
```

## 8.6 🟩 Advanced SPARQL: one query, two endpoints

Which bottleneck courses matter for well-paid work? The salaries belong to the
other organization, at the endpoint `/careers`:

```bash run
curl -fsS -X PUT -H 'Content-Type: text/turtle' \
     --data-binary @data/careers.ttl \
     'http://localhost:3030/careers/data?default'
```

```sparql
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT ?title ?dependents ?occupations ?best WHERE {
  { SELECT ?course (COUNT(?later) AS ?dependents)
    WHERE { ?later :requires+ ?course } GROUP BY ?course }
  ?course :title ?title .
  SERVICE <http://localhost:3030/careers/sparql> {
    SELECT ?course (COUNT(?j) AS ?occupations) (MAX(?salary) AS ?best)
    WHERE { ?j job:usesCourse ?course ; job:medianSalary ?salary }
    GROUP BY ?course
  }
}
ORDER BY DESC(?dependents) ?title
```
```output
title                      | dependents | occupations |   best
---------------------------+------------+-------------+-------
Data Structures            |          4 |           1 | 118000
Linear Algebra             |          3 |           1 | 104000
Probability and Statistics |          3 |           2 | 124000
Databases                  |          2 |           2 | 118000
Knowledge Graphs           |          1 |           1 | 111000
Machine Learning           |          1 |           1 | 124000
```

Courses that no occupation uses, such as CS101, drop out of the join; `OPTIONAL`
around the `SERVICE` block would keep them. The aggregation runs at the remote
server, so only one row per course travels
over the network.

## 8.7 🟧 Advanced Cypher: recommend a next course

Recommend courses to a student: courses that similar students took, for which
the student has all prerequisites. *Similar* means a shared course with a
similar grade:

```cypher
MATCH (me:Student {name: 'Chen Li'})-[a:ENROLLED_IN]->(c)<-[b:ENROLLED_IN]-(peer:Student)
WHERE abs(a.grade - b.grade) <= 0.5
WITH me, peer, count(c) AS overlap
MATCH (peer)-[e:ENROLLED_IN]->(next:Course)
WHERE e.grade >= 3.0
  AND NOT EXISTS { (me)-[:ENROLLED_IN]->(next) }
  AND NOT EXISTS {
    MATCH (next)-[:REQUIRES]->(p)
    WHERE NOT EXISTS { MATCH (me)-[x:ENROLLED_IN]->(p) WHERE x.grade >= 2.0 } }
WITH next, peer, overlap ORDER BY peer.name
RETURN next.title AS course, sum(overlap) AS score, collect(DISTINCT peer.name) AS because_of
ORDER BY score DESC, course;
```
```output
course                     | score | because_of
---------------------------+-------+---------------------------
Databases                  |     4 | [Amara Osei, Hana Sato]
Probability and Statistics |     4 | [Amara Osei, Farah Haddad]
Linear Algebra             |     1 | [Farah Haddad]
```

The query reads almost like the sentence above it, and each result carries its
own explanation.

## Exercises

1. Weight the bottleneck score by the number of students, so that a course
   with many weak students counts more. Does the order change?
2. Write a report of students at risk: a mean grade below 3.0, or any grade
   below 2.0.
3. Repeat the analysis with the big data set. Which step becomes slow first,
   and what helps?

Solutions are in [appendix B](10-solutions.md).
