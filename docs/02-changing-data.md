---
title: "2. Changing data"
description: "Insert, update and delete rows, triples, nodes and relationships; upserts and transactions."
weight: 3
---

# 2. Inserting, updating and deleting

**Notebooks:** `python/02-changing-data.ipynb`, `julia/02-changing-data.ipynb`

Run `tools/load-data.sh` before you start, and again when you want the original
data back.

## 2.1 🟦 SQL core

**Goal.** Change rows safely, and undo a change you do not want.

### Insert

Name the columns. The statement then still works when somebody adds a column.
`RETURNING` shows what was written, including defaults and generated values:

```sql
INSERT INTO student (student_id, name, program, start_year)
VALUES (9, 'Ivan Petrov', 'Data Science', 2025)
RETURNING student_id, name, email;
```
```output
student_id | name        | email
-----------+-------------+------
         9 | Ivan Petrov |
```

`INSERT` also accepts a query. This enrolls every student who started in 2025
in the first programming course:

```sql
INSERT INTO enrollment (student_id, course_id, term)
SELECT student_id, 'CS101', '2025-08'
FROM student WHERE start_year = 2025
RETURNING *;
```
```output
student_id | course_id | term    | grade
-----------+-----------+---------+------
         7 | CS101     | 2025-08 |
         9 | CS101     | 2025-08 |
```

### Update and delete

`UPDATE` and `DELETE` change every row that passes the `WHERE` condition.
Without `WHERE` they change the whole table.

```sql
UPDATE enrollment SET grade = 3.7
WHERE student_id = 1 AND course_id = 'CS340'
RETURNING student_id, course_id, grade;
```
```output
student_id | course_id | grade
-----------+-----------+------
         1 | CS340     |   3.7
```

```sql
DELETE FROM student WHERE name = 'Ivan Petrov';
SELECT count(*) AS left_over FROM enrollment WHERE student_id = 9;
```
```output
left_over
---------
        0
```

Ivan's enrollment disappeared too, because the foreign key says
`ON DELETE CASCADE`. The key from enrollment to course has no such rule, so a
course with enrollments cannot be deleted:

```sql error
DELETE FROM course WHERE course_id = 'CS101';
```
```output
ERROR: update or delete on table "course" violates foreign key constraint "enrollment_course_id_fkey" on table "enrollment"
```

| Rule on the foreign key | When the target row is deleted |
|-------------------------|--------------------------------|
| none (`NO ACTION`) | The delete fails |
| `ON DELETE CASCADE` | The referring rows are deleted as well |
| `ON DELETE SET NULL` | The reference becomes null |

### Transactions

A transaction groups statements: all of them take effect, or none. Try a
change, look at it, and undo it:

```sql
BEGIN;
DELETE FROM enrollment WHERE term < '2024-08';
SELECT count(*) AS inside FROM enrollment;
```
```output
inside
------
    15
```

```sql
ROLLBACK;
SELECT count(*) AS after_rollback FROM enrollment;
```
```output
after_rollback
--------------
            27
```

`COMMIT` instead of `ROLLBACK` makes the change permanent. Outside
`BEGIN ... COMMIT`, each statement is its own transaction.

> **Portable or specific?** `INSERT`, `UPDATE`, `DELETE`, `COMMIT` and
> `ROLLBACK` are standard. `RETURNING` is also found in SQLite, MariaDB and
> Oracle, with differences.

## 2.2 🟩 SPARQL core

**Goal.** Add, remove and replace triples.

SPARQL Update works with triples. There is no update of a value: you delete
the old triple and insert a new one.

### Insert and delete known triples

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :s9 a :Student ; :name "Ivan Petrov" ;
      :program "Data Science" ; :startYear 2025 .
} ;
DELETE DATA { :s9 :startYear 2025 } ;
INSERT DATA { :s9 :startYear 2024 }
```

A semicolon separates operations, and the whole request is sent to the
`/uni/update` endpoint. Inserting a triple that is already there changes
nothing, because a graph is a *set* of triples.

### Change what matches a pattern

`DELETE ... INSERT ... WHERE` first finds all matches of the `WHERE` pattern,
then deletes, then inserts. Amara finishes the machine learning course:

```sparql
PREFIX : <http://example.org/uni#>
DELETE { ?e :grade ?old }
INSERT { ?e :grade 3.7 }
WHERE {
  ?e :student :s1 ; :course :CS340 .
  OPTIONAL { ?e :grade ?old }
}
```

`OPTIONAL` matters here. Without it, an enrollment that has no grade yet
would not match and nothing would happen.

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?term ?grade
WHERE { ?e :student :s1 ; :course :CS340 ; :term ?term ; :grade ?grade }
```
```output
term    | grade
--------+------
2025-01 |   3.7
```

### Delete a thing completely

A student is a set of triples, so remove every triple that has the student as
subject. Triples that point *to* the student need their own pattern:

```sparql
PREFIX : <http://example.org/uni#>
DELETE WHERE { :s9 ?p ?o } ;
DELETE WHERE { ?x ?q :s9 }
```

```sparql
PREFIX : <http://example.org/uni#>
ASK { { :s9 ?p ?o } UNION { ?x ?q :s9 } }
```
```output
false
```

### Named graphs

`GRAPH` selects the graph inside a pattern. `WITH` sets it for the whole
operation:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA { GRAPH :staging { :CS301 :credits 4 } } ;

WITH :staging
DELETE { ?c :credits ?old }
INSERT { ?c :credits 3 }
WHERE  { ?c :credits ?old } ;

DROP GRAPH :staging
```

`CLEAR GRAPH` empties a graph, `DROP GRAPH` removes it, and both accept
`DEFAULT`, `NAMED` or `ALL` in place of a graph name.

> **Portable or specific?** All of this is standard SPARQL 1.1 Update. In
> Fuseki, one request is one transaction: if any operation fails, none takes
> effect. The standard asks for this, but does not demand it.

## 2.3 🟧 Cypher core

**Goal.** Change properties, nodes and relationships, and avoid duplicates.

### Create and set

```cypher
CREATE (s:Student {id: 9, name: 'Ivan Petrov'})
SET s.program = 'Data Science', s.startYear = 2025
RETURN s.id AS id, s.name AS name, s.program AS program;
```
```output
id | name        | program
---+-------------+-------------
 9 | Ivan Petrov | Data Science
```

To add a relationship, find both ends first and then create it. If a `MATCH`
finds nothing, the rest of the statement does nothing and reports no error:

```cypher
MATCH (s:Student {id: 9}), (c:Course {id: 'CS101'})
CREATE (s)-[:ENROLLED_IN {term: '2025-08'}]->(c);
```
```output
relationships created: 1, properties set: 1
```

```cypher
MATCH (:Student {id: 1})-[e:ENROLLED_IN]->(:Course {id: 'CS340'})
SET e.grade = 3.7
RETURN e.term AS term, e.grade AS grade;
```
```output
term    | grade
--------+------
2025-01 |   3.7
```

| Statement | Effect |
|-----------|--------|
| `SET n.x = 1` | Set one property |
| `SET n += {x: 1, y: 2}` | Add or change several properties, keep the others |
| `SET n = {x: 1}` | Replace all properties |
| `SET n:Alumni` | Add a label |
| `REMOVE n.x`, `REMOVE n:Alumni` | Remove a property or label |

### Delete

A node that still has relationships cannot be deleted:

```cypher error volatile
MATCH (s:Student {id: 9}) DELETE s;
```
```output
ERROR: Cannot delete node<2130>, because it still has relationships. To delete this node, you must first delete its relationships.
```

`DETACH DELETE` removes the node together with its relationships:

```cypher
MATCH (s:Student {id: 9}) DETACH DELETE s;
```
```output
nodes deleted: 1, relationships deleted: 1
```

### Find or create with MERGE

`MERGE` matches a pattern, or creates it if there is no match. `ON CREATE`
and `ON MATCH` handle the two cases:

```cypher
MERGE (s:Student {id: 10})
ON CREATE SET s.name = 'Jia Wen', s.visits = 1
ON MATCH  SET s.visits = s.visits + 1;
MERGE (s:Student {id: 10})
ON CREATE SET s.name = 'Jia Wen', s.visits = 1
ON MATCH  SET s.visits = s.visits + 1;
MATCH (s:Student {id: 10})
RETURN s.name AS name, s.visits AS visits;
```
```output
name    | visits
--------+-------
Jia Wen |      2
```

> **Portable or specific?** `CREATE`, `SET`, `REMOVE`, `DELETE` and `MERGE`
> are openCypher. Every statement is a transaction of its own. To group
> statements, type `:begin` and `:commit` in `cypher-shell`, or open a
> transaction in a driver.

## 2.4 ⚖️ Similarities and differences

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| What is changed? | Rows that pass `WHERE` | Triples built from pattern matches | Nodes and relationships bound by `MATCH` |
| Change one value | `UPDATE ... SET` | Delete the old triple, insert the new one | `SET` |
| Insert the same thing twice | Key violation | No effect; a graph is a set | A duplicate, unless a constraint forbids it |
| Insert or update | `ON CONFLICT`, `MERGE` | `DELETE`/`INSERT` with `OPTIONAL` | `MERGE` |
| Delete a thing that others refer to | Error or cascade | Allowed; dangling references remain | Error, or `DETACH DELETE` |
| Several statements as one unit | `BEGIN ... COMMIT` | One request with `;` | Transaction in the shell or driver |

*Set Chen's email, whether or not one exists:*

```sql
UPDATE student
SET email = 'chen@uni.example'
WHERE student_id = 3;
```
```output
UPDATE 1
```
```sparql
PREFIX : <http://example.org/uni#>
DELETE { :s3 :email ?old }
INSERT { :s3 :email "chen@uni.example" }
WHERE  { OPTIONAL { :s3 :email ?old } }
```
```output
Update succeeded
```
```cypher
MATCH (s:Student {id: 3})
SET s.email = 'chen@uni.example';
```
```output
properties set: 1
```

*Record a grade; add the enrollment if it is missing:*

```sql
INSERT INTO enrollment
VALUES (7, 'MATH101', '2025-01', 3.0)
ON CONFLICT (student_id, course_id, term)
DO UPDATE SET grade = EXCLUDED.grade;
```
```output
INSERT 0 1
```
```sparql
PREFIX : <http://example.org/uni#>
DELETE { ?e :grade ?old }
INSERT {
  ?e a :Enrollment ; :student :s7 ;
     :course :MATH101 ;
     :term "2025-01" ; :grade 3.0 .
}
WHERE {
  BIND(:e7-MATH101-2025-01 AS ?e)
  OPTIONAL { ?e :grade ?old }
}
```
```output
Update succeeded
```
```cypher
MATCH (s:Student {id: 7}),
      (c:Course {id: 'MATH101'})
MERGE (s)-[e:ENROLLED_IN
          {term: '2025-01'}]->(c)
SET e.grade = 3.0;
```
```output
relationships created: 1, properties set: 2
```

🟩 The SPARQL version works only because the enrollment has a predictable IRI.
Choose IRIs that you can compute from the data.

## 2.5 🟦 Advanced SQL

### Synchronize a table with MERGE

`MERGE` compares a source with a target and handles each case. It is the
standard form of an upsert and can also delete:

```sql
CREATE TEMP TABLE incoming (student_id int, name text, program text, start_year int);
INSERT INTO incoming VALUES (7, 'George Novak', 'Data Science', 2025),
                            (11, 'Kofi Mensah', 'Statistics', 2025);
MERGE INTO student s
USING incoming i ON s.student_id = i.student_id
WHEN MATCHED THEN UPDATE SET program = i.program
WHEN NOT MATCHED THEN INSERT (student_id, name, program, start_year)
     VALUES (i.student_id, i.name, i.program, i.start_year)
RETURNING merge_action(), s.student_id, s.program;
```
```output
merge_action | student_id | program
-------------+------------+-------------
UPDATE       |          7 | Data Science
INSERT       |         11 | Statistics
```

Use `ON CONFLICT` when several clients may insert the same key at the same
moment. `MERGE` can then fail with a duplicate key error.

### Update from another table

```sql
UPDATE course c SET credits = c.credits + 1
FROM instructor i
WHERE c.instructor_id = i.instructor_id AND i.name = 'Jonas Weber'
RETURNING c.course_id, old.credits AS before, new.credits AS after;
```
```output
course_id | before | after
----------+--------+------
STAT200   |      3 |     4
STAT310   |      3 |     4
```

`old` and `new` in `RETURNING` exist since PostgreSQL 18.

### Isolation and locks

Two transactions that run at the same time can disturb each other. The
*isolation level* says how much one may see of the other:

| Level | What you may still observe |
|-------|----------------------------|
| `READ COMMITTED` (default) | Two reads in one transaction can return different data |
| `REPEATABLE READ` | One stable snapshot; a conflicting update fails |
| `SERIALIZABLE` | As if transactions ran one after another; some fail and must be retried |

To read a row, decide, and then change it, lock it first. Another transaction
that wants the same row waits:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT grade FROM enrollment
WHERE student_id = 2 AND course_id = 'CS450' FOR UPDATE;
UPDATE enrollment SET grade = 3.3 WHERE student_id = 2 AND course_id = 'CS450';
COMMIT;
```

`FOR UPDATE SKIP LOCKED` skips locked rows instead of waiting, which is a
simple way to build a work queue.

### Triggers

A trigger runs a function when a table changes. This one keeps a history of
grades:

```sql
CREATE TABLE grade_history (student_id int, course_id text, old_grade numeric,
                            new_grade numeric, changed_at timestamptz DEFAULT now());
CREATE FUNCTION log_grade() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO grade_history VALUES (NEW.student_id, NEW.course_id, OLD.grade, NEW.grade);
  RETURN NEW;
END $$;
CREATE TRIGGER grade_changed AFTER UPDATE OF grade ON enrollment
FOR EACH ROW WHEN (OLD.grade IS DISTINCT FROM NEW.grade)
EXECUTE FUNCTION log_grade();

UPDATE enrollment SET grade = 2.3 WHERE student_id = 5 AND course_id = 'CS101';
SELECT student_id, course_id, old_grade, new_grade FROM grade_history;
```
```output
student_id | course_id | old_grade | new_grade
-----------+-----------+-----------+----------
         5 | CS101     |       2.0 |       2.3
```

## 2.6 🟩 Advanced SPARQL

### Conditional updates

`WHERE` is a full query, so a condition can be anything you can ask. Raise a
grade only if the course is finished and the grade is below 2.5:

```sparql
PREFIX : <http://example.org/uni#>
DELETE { ?e :grade ?g }
INSERT { ?e :grade ?new }
WHERE {
  ?e :course :CS101 ; :grade ?g .
  FILTER (?g < 2.5)
  BIND (?g + 0.3 AS ?new)
}
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?student ?grade WHERE {
  ?e :course :CS101 ; :grade ?grade ; :student/:name ?student .
}
ORDER BY ?grade LIMIT 3
```
```output
student    | grade
-----------+------
Elif Kaya  |   2.3
Ben Carter |   3.0
Hana Sato  |   3.3
```

### Versions and provenance with named graphs

Put each batch of facts into its own graph and describe the graph itself. You
can then ask where a fact came from, and withdraw a whole batch:

```sparql
PREFIX : <http://example.org/uni#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
INSERT DATA {
  GRAPH :batch1 { :CS301 :capacity 40 }
  GRAPH :batch2 { :CS301 :capacity 60 }
  :batch1 prov:generatedAtTime "2024-08-01T09:00:00Z"^^xsd:dateTime .
  :batch2 prov:generatedAtTime "2025-01-10T09:00:00Z"^^xsd:dateTime .
}
```

The latest known capacity:

```sparql
PREFIX : <http://example.org/uni#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?capacity ?time WHERE {
  GRAPH ?g { :CS301 :capacity ?capacity }
  ?g prov:generatedAtTime ?time .
}
ORDER BY DESC(?time) LIMIT 1
```
```output
capacity | time
---------+---------------------
      60 | 2025-01-10T09:00:00Z
```

### Statements about statements

RDF 1.2, known earlier as *RDF-star*, lets you annotate a single triple. The
annotation follows the triple in `{| ... |}`:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :CS450 :requires :CS340 {| :decidedBy :i3 ; :since 2025 |} .
}
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course ?prereq ?who ?since WHERE {
  << ?course :requires ?prereq >> :decidedBy ?who ; :since ?since .
}
```
```output
course | prereq | who | since
-------+--------+-----+------
:CS450 | :CS340 | :i3 |  2025
```

> **Check your version.** RDF 1.2 and SPARQL 1.2 are supported by Jena since
> version 6. Jena 4 and 5 implemented the earlier RDF-star proposal, where
> `<< ... >>` had a slightly different meaning. Other stores vary.

### Large updates

Send many triples in one request instead of one request per triple; each
request is a transaction that must reach the disk. For more than a few
thousand triples, send a file to the Graph Store Protocol. For an empty
database, `tdb2.tdbloader` (or `tdb2.xloader` for billions of triples) loads
offline and is the fastest.

## 2.7 🟧 Advanced Cypher

### Where MERGE surprises

`MERGE` looks for the *whole* pattern. If one part is missing, it creates all
unbound parts. The course below exists, but the pattern has a different
instructor, so without care you get a second node:

```cypher
MERGE (:Tutor {name: 'Mia'})-[:HELPS_IN]->(:Room {name: 'A1'});
MERGE (:Tutor {name: 'Mia'})-[:HELPS_IN]->(:Room {name: 'B2'});
MATCH (t:Tutor {name: 'Mia'}) RETURN count(t) AS tutors_named_mia;
```
```output
tutors_named_mia
----------------
               2
```

Merge each node on its key first, then merge the relationship between the
bound variables:

```cypher
MATCH (n:Tutor|Room) DETACH DELETE n;
MERGE (t:Tutor {name: 'Mia'}) MERGE (r:Room {name: 'A1'}) MERGE (t)-[:HELPS_IN]->(r);
MERGE (t:Tutor {name: 'Mia'}) MERGE (r:Room {name: 'B2'}) MERGE (t)-[:HELPS_IN]->(r);
MATCH (t:Tutor {name: 'Mia'}) RETURN count(t) AS tutors_named_mia;
```
```output
tutors_named_mia
----------------
               1
```

Two clients that run the same `MERGE` at the same moment can still both create
the node. Only a uniqueness constraint prevents this.

### Locks

A transaction locks each node and relationship it changes until it ends. Two
transactions that lock the same nodes in different order can deadlock; Neo4j
then stops one of them with a transient error. Drivers retry such errors when
you use their managed transactions (`execute_write`,
`execute_query`).

A read followed by a write is safe only if the lock comes first. A common
trick is to write a property before reading:

```cypher
MATCH (c:Course {id: 'CS450'})
SET c.lock = true
WITH c
OPTIONAL MATCH (c)<-[e:ENROLLED_IN {term: '2025-01'}]-()
WITH c, count(e) AS seats
SET c.seatsTaken = seats
REMOVE c.lock
RETURN c.id AS course, c.seatsTaken AS seats_taken;
```
```output
course | seats_taken
-------+------------
CS450  |           2
```

### Change every item of a list

`FOREACH` runs updates for each list element. `UNWIND` turns the list into
rows and is more flexible, because you can use `MATCH` and `RETURN` after it:

```cypher
MATCH p = (:Course {id: 'CS301'})-[:REQUIRES*]->(:Course {id: 'CS101'})
FOREACH (n IN nodes(p) | SET n.track = 'databases');
UNWIND ['CS340', 'STAT310'] AS id
MATCH (c:Course {id: id})
SET c.track = 'statistics';
MATCH (c:Course) WHERE c.track IS NOT NULL
WITH c ORDER BY c.id
RETURN c.track AS track, collect(c.id) AS courses ORDER BY track;
```
```output
track      | courses
-----------+----------------------
databases  | [CS101, CS201, CS301]
statistics | [CS340, STAT310]
```

### Large updates

Change many nodes in batches, so that no transaction grows too large. Neo4j
runs this form only outside an explicit transaction:

```cypher
MATCH (n) WHERE n.track IS NOT NULL
CALL (n) { REMOVE n.track } IN TRANSACTIONS OF 1000 ROWS;
```
```output
properties set: 5
```

`apoc.periodic.iterate` offers the same with parallel batches. Use
`parallel: true` only if batches do not touch the same nodes.

## Exercises

1. Add yourself as a student and enroll in two courses for `2025-08`. Then
   change the term of one enrollment to `2026-01`.
2. All CS courses with 3 credits get 4 credits. Do it in one statement, and
   check how many courses changed.
3. Delete the course CS490 and everything that refers to it.
4. Write an upsert for an instructor: create the person if the id is new,
   otherwise update the department.

Solutions are in [appendix B](10-solutions.md).
