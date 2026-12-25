---
title: "1. Structure and loading"
description: "Create tables, RDF graphs and property graphs, and load data from files."
weight: 2
---

# 1. Defining structure and loading data

**Notebooks:** `python/01-structure-and-loading.ipynb`, `julia/01-structure-and-loading.ipynb`

This chapter starts with empty databases and builds the data set by hand. When
you are done, `tools/load-data.sh` restores the complete version.

## 1.1 🟦 SQL core

**Goal.** Declare tables with keys and rules, then fill them from a file.

In SQL the structure comes first. A table lists its columns, a type for each
column, and *constraints* that every row must satisfy.

```sql
CREATE TABLE instructor (
    instructor_id integer PRIMARY KEY,
    name          text NOT NULL,
    dept          text NOT NULL
);
CREATE TABLE student (
    student_id integer PRIMARY KEY,
    name       text NOT NULL,
    email      text UNIQUE,
    program    text NOT NULL,
    start_year integer NOT NULL CHECK (start_year >= 2000)
);
CREATE TABLE course (
    course_id     text PRIMARY KEY,
    title         text NOT NULL,
    credits       integer NOT NULL CHECK (credits BETWEEN 1 AND 6),
    dept          text NOT NULL,
    instructor_id integer REFERENCES instructor
);
```

| Constraint | Meaning |
|------------|---------|
| `PRIMARY KEY` | Identifies the row; unique and never null |
| `REFERENCES` | Foreign key: the value must exist in the other table |
| `NOT NULL` | A value is required |
| `UNIQUE` | No two rows share the value; several nulls are allowed |
| `CHECK (...)` | Any condition on the row |

A table for a many-to-many relationship uses a key of several columns. A
student may repeat a course, so the term is part of the key:

```sql
CREATE TABLE enrollment (
    student_id integer REFERENCES student ON DELETE CASCADE,
    course_id  text    REFERENCES course,
    term       text NOT NULL,
    grade      numeric(2,1) CHECK (grade BETWEEN 0 AND 4),
    PRIMARY KEY (student_id, course_id, term)
);
CREATE TABLE prerequisite (
    course_id text REFERENCES course ON DELETE CASCADE,
    prereq_id text REFERENCES course ON DELETE CASCADE,
    PRIMARY KEY (course_id, prereq_id),
    CHECK (course_id <> prereq_id)
);
```

### Insert rows

```sql
INSERT INTO instructor (instructor_id, name, dept) VALUES
    (1, 'Ines Moreau', 'CS'),
    (3, 'Kavya Rao', 'CS');
```
```output
INSERT 0 2
```

The database rejects a row that breaks a rule. Here instructor 99 does not
exist:

```sql error
INSERT INTO course VALUES ('CS999', 'Ghost Course', 3, 'CS', 99);
```
```output
ERROR: insert or update on table "course" violates foreign key constraint "course_instructor_id_fkey"
```

### Load a CSV file

`COPY` reads a file on the *server* and is much faster than single inserts.
The compose file makes the `data` folder of the repository visible as `/data`.

```sql
DELETE FROM instructor;
COPY instructor FROM '/data/instructors.csv' WITH (FORMAT csv, HEADER);
COPY student    FROM '/data/students.csv'    WITH (FORMAT csv, HEADER);
COPY course     FROM '/data/courses.csv'     WITH (FORMAT csv, HEADER);
COPY enrollment FROM '/data/enrollments.csv' WITH (FORMAT csv, HEADER);
COPY prerequisite FROM '/data/prerequisites.csv' WITH (FORMAT csv, HEADER);
```

Load the tables in this order, because a foreign key needs its target first.
An empty field in the CSV file becomes `NULL`.

If the file is on *your* computer and the server is elsewhere, use the `psql`
command `\copy`. It has the same options and sends the file over the
connection:

```sql no-test
\copy student FROM 'data/students.csv' WITH (FORMAT csv, HEADER)
```

> **Portable or specific?** `CREATE TABLE` and `INSERT` are standard SQL.
> `COPY` belongs to PostgreSQL; other systems have their own bulk loader. For
> numbers assigned by the database, write
> `id integer GENERATED ALWAYS AS IDENTITY`, which is standard. The older
> `SERIAL` works only in PostgreSQL. A *schema* in PostgreSQL is a namespace
> for tables; this tutorial uses the schema `uni`.

## 1.2 🟩 SPARQL core

**Goal.** Write facts as triples and load them into a dataset.

RDF has no `CREATE TABLE`. You add triples, and the structure is whatever the
triples say. The usual file format is Turtle:

```turtle
@prefix : <http://example.org/uni#> .

:CS301 a :Course ;
    :title    "Databases" ;
    :credits  3 ;
    :requires :CS201 ;
    :taughtBy :i3 .
```

Read it aloud as five sentences about `:CS301`. A semicolon repeats the
subject, a comma repeats subject and predicate, and `a` is short for
`rdf:type`.

| Term | Example | Notes |
|------|---------|-------|
| IRI | `<http://example.org/uni#CS301>`, `:CS301` | A global name; the prefix makes it short |
| Literal | `"Databases"`, `3`, `3.7` | Has a datatype such as `xsd:string`, `xsd:integer`, `xsd:decimal` |
| Literal with language | `"Datenbanken"@de` | |
| Blank node | `[ :street "Main St" ]` | A thing without a name; it cannot be linked from outside |

### Insert triples

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :i3 a :Instructor ; :name "Kavya Rao" ; :dept "CS" .
  :CS301 a :Course ; :title "Databases" ;
         :credits 3 ; :dept "CS" ; :taughtBy :i3 .
}
```

Nothing stops you from writing a wrong value or a misspelled predicate. This
is accepted:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA { :CS301 :credit "three" }
```
```output
Update succeeded
```

Optional layers add rules: RDFS and OWL describe classes for inference, and
SHACL checks data against shapes ([section 1.6](01-structure-and-loading.md)).

### Load a file

Each Fuseki dataset has an address for whole graphs, the *Graph Store
Protocol*. `PUT` replaces the graph and `POST` adds to it:

```bash run
curl -fsS -X PUT -H 'Content-Type: text/turtle' \
     --data-binary @data/uni.ttl \
     'http://localhost:3030/uni/data?default'
```

You can also upload in the web interface (dataset `/uni`, *add data*). The
update `LOAD <http://...>` asks the server to fetch a web address itself.
Fuseki refuses `file:` addresses there, because otherwise anyone who can send
an update could read files on the server.

Check what arrived by counting the things of each class:

```sparql
SELECT ?class (COUNT(?x) AS ?n)
WHERE { ?x a ?class }
GROUP BY ?class
ORDER BY ?class
```
```output
class       |  n
------------+---
:Course     | 10
:Enrollment | 26
:Instructor |  4
:Student    |  8
```

### Named graphs

A dataset has one default graph and any number of *named graphs*. The name is
an IRI. Named graphs keep data from different sources apart:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  GRAPH :reviews2024 { :CS301 :rating 4.6 . :CS201 :rating 4.1 }
}
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?g ?course ?rating
WHERE { GRAPH ?g { ?course :rating ?rating } }
ORDER BY ?course
```
```output
g            | course | rating
-------------+--------+-------
:reviews2024 | :CS201 |    4.1
:reviews2024 | :CS301 |    4.6
```

> **Portable or specific?** Turtle, SPARQL Update and the Graph Store Protocol
> are W3C standards. How a dataset is created differs: Fuseki uses a
> configuration file (`docker/fuseki/config.ttl`), the web interface, or
> `fuseki-server --tdb2 --loc=DIR /name`. TDB2 stores data on disk; a dataset
> can also live in memory.

## 1.3 🟧 Cypher core

**Goal.** Create nodes and relationships, protect their keys, and load CSV
files.

A property graph needs no declared structure either. Labels, relationship
types and properties exist as soon as you use them:

```cypher
CREATE (i:Instructor {id: 3, name: 'Kavya Rao'})
CREATE (c:Course {id: 'CS301', title: 'Databases', credits: 3})
CREATE (i)-[:TEACHES]->(c);
```
```output
labels added: 2, relationships created: 1, nodes created: 2, properties set: 5
```

Round brackets are nodes, square brackets are relationships, and the arrow
gives the direction. `i` and `c` are variables that exist only inside the
statement.

### Protect the key

Running that statement twice creates two copies of the course. A uniqueness
constraint prevents this and also creates an index:

```cypher
CREATE CONSTRAINT course_id IF NOT EXISTS
FOR (c:Course) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT student_id IF NOT EXISTS
FOR (s:Student) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT instructor_id IF NOT EXISTS
FOR (i:Instructor) REQUIRE i.id IS UNIQUE;
```
```output
constraints added: 3
```

```cypher error volatile
CREATE (:Course {id: 'CS301', title: 'Databases again'});
```
```output
ERROR: Node(2061) already exists with label `Course` and property `id` = 'CS301'
```

### Load a CSV file

`LOAD CSV` turns each line of a file into a row. All values arrive as text, so
convert numbers yourself. `MERGE` finds a node or creates it, which makes the
script safe to run again:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///instructors.csv' AS row
MERGE (i:Instructor {id: toInteger(row.instructor_id)})
SET i.name = row.name, i.dept = row.dept;

LOAD CSV WITH HEADERS FROM 'file:///courses.csv' AS row
MERGE (c:Course {id: row.course_id})
SET c.title = row.title, c.dept = row.dept,
    c.credits = toInteger(row.credits)
WITH c, row
WHERE row.instructor_id IS NOT NULL
MATCH (i:Instructor {id: toInteger(row.instructor_id)})
MERGE (i)-[:TEACHES]->(c);
```
```output
labels added: 12, nodes created: 12, properties set: 50, relationships created: 8
```

Load nodes first and relationships afterwards. Each line then looks up two
nodes, which is fast because of the constraints:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///students.csv' AS row
MERGE (s:Student {id: toInteger(row.student_id)})
SET s.name = row.name, s.email = row.email,
    s.program = row.program,
    s.startYear = toInteger(row.start_year);

LOAD CSV WITH HEADERS FROM 'file:///enrollments.csv' AS row
MATCH (s:Student {id: toInteger(row.student_id)})
MATCH (c:Course {id: row.course_id})
MERGE (s)-[e:ENROLLED_IN {term: row.term}]->(c)
SET e.grade = toFloat(row.grade);

LOAD CSV WITH HEADERS FROM 'file:///prerequisites.csv' AS row
MATCH (c:Course {id: row.course_id})
MATCH (p:Course {id: row.prereq_id})
MERGE (c)-[:REQUIRES]->(p);
```
```output
labels added: 8, nodes created: 8, properties set: 86, relationships created: 38
```

An empty field arrives as `null`, and setting a property to `null` leaves it
out. Chen Li therefore has no `email` property at all.

> **Portable or specific?** `CREATE`, `MERGE` and `MATCH` are part of
> openCypher. `LOAD CSV` and `CREATE CONSTRAINT` belong to Neo4j. For large
> files, let the server commit in batches with
> `CALL (row) { ... } IN TRANSACTIONS OF 1000 ROWS`. For the first import of
> many millions of records, `neo4j-admin database import` is faster still.

## 1.4 ⚖️ Similarities and differences

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| Must I declare structure first? | Yes, `CREATE TABLE` | No | No |
| What identifies a thing? | Primary key, unique in its table | IRI, unique in the world | A property you choose; Neo4j also has internal ids |
| How are things linked? | Equal values in two columns | A triple between two IRIs | A stored relationship |
| Where do facts about a link go? | Extra columns in the link table | A node for the link, or a triple annotation | Properties on the relationship |
| What rejects bad data? | Types and constraints, always | Nothing by default; SHACL on request | Constraints you add |
| What does a missing value look like? | `NULL` in the column | The triple is absent | The property is absent |
| Bulk load | `COPY` | `PUT` or `POST` a file, `LOAD` | `LOAD CSV` |

The same new course in each language:

```sql
INSERT INTO course
VALUES ('CS350', 'Data Ethics', 3, 'CS', 1);
INSERT INTO prerequisite
VALUES ('CS350', 'CS101');
```
```output
INSERT 0 1
INSERT 0 1
```
```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :CS350 a :Course ;
    :title "Data Ethics" ; :credits 3 ;
    :dept "CS" ; :taughtBy :i1 ;
    :requires :CS101 .
}
```
```output
Update succeeded
```
```cypher
MATCH (p:Course {id: 'CS101'}),
      (i:Instructor {id: 1})
CREATE (c:Course {id: 'CS350',
  title: 'Data Ethics',
  credits: 3, dept: 'CS'})
CREATE (c)-[:REQUIRES]->(p)
CREATE (i)-[:TEACHES]->(c);
```
```output
labels added: 1, relationships created: 2, nodes created: 1, properties set: 4
```

**The main idea.** A key is local to a table, so two databases can both have a
student 1. An IRI is global, so data about `:CS301` from two sources joins by
itself. In a property graph, identity is a convention that you should protect
with a constraint.

## 1.5 🟦 Advanced SQL

### Change a table that is in use

`ALTER TABLE` changes the structure and keeps the data. PostgreSQL can do this
inside a transaction, so a migration of several steps happens completely or
not at all:

```sql
BEGIN;
ALTER TABLE course ADD COLUMN level integer
    GENERATED ALWAYS AS (substring(course_id FROM '\d+')::int / 100) STORED;
ALTER TABLE course ADD COLUMN extra jsonb NOT NULL DEFAULT '{}';
COMMIT;
SELECT course_id, level FROM course ORDER BY level DESC, course_id LIMIT 3;
```
```output
course_id | level
----------+------
CS450     |     4
CS490     |     4
CS301     |     3
```

`level` is a *generated column*: the database computes it and keeps it
correct.

### Semi-structured data with JSONB

A `jsonb` column holds data whose shape varies. `->>` reads a field as text
and `@>` tests containment:

```sql
UPDATE course SET extra = '{"tags": ["sql", "graphs"], "lab": true}'
WHERE course_id = 'CS301';
SELECT course_id, extra->>'lab' AS lab, extra->'tags'->>0 AS first_tag
FROM course WHERE extra @> '{"tags": ["sql"]}';
```
```output
course_id | lab  | first_tag
----------+------+----------
CS301     | true | sql
```

### Partitioned tables

A partitioned table is split into parts by a column. Queries on that column
read only the parts they need, and an old part can be dropped at once:

```sql
CREATE TABLE access_log (at date NOT NULL, student_id integer, page text)
    PARTITION BY RANGE (at);
CREATE TABLE access_log_2024 PARTITION OF access_log
    FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
CREATE TABLE access_log_2025 PARTITION OF access_log
    FOR VALUES FROM ('2025-01-01') TO ('2026-01-01');
INSERT INTO access_log VALUES ('2024-10-01', 1, '/cs301'), ('2025-02-03', 2, '/cs450');
EXPLAIN (COSTS off) SELECT * FROM access_log WHERE at >= '2025-01-01';
```
```output
Seq Scan on access_log_2025 access_log
  Filter: (at >= '2025-01-01'::date)
```

The plan touches only the 2025 part.

### Query a file as a table

A *foreign data wrapper* makes outside data look like a table. `file_fdw`
reads files, so you can filter and convert while loading:

```sql
CREATE EXTENSION IF NOT EXISTS file_fdw SCHEMA public;
CREATE SERVER IF NOT EXISTS files FOREIGN DATA WRAPPER file_fdw;
CREATE FOREIGN TABLE students_file (id text, name text, email text, program text, start_year text)
    SERVER files OPTIONS (filename '/data/students.csv', format 'csv', header 'true');
SELECT program, count(*) FROM students_file GROUP BY program ORDER BY program;
```
```output
program          | count
-----------------+------
Computer Science |     3
Data Science     |     3
Statistics       |     2
```

`COPY ... FROM PROGRAM 'gunzip -c file.csv.gz'` loads the output of a command.
It runs on the server and needs a privileged role.

## 1.6 🟩 Advanced SPARQL

### Validate with SHACL

A SHACL shape says what a well-formed thing looks like. This one asks every
course for exactly one title and a whole number of credits between 1 and 6:

```turtle
@prefix :    <http://example.org/uni#> .
@prefix sh:  <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

:CourseShape a sh:NodeShape ;
    sh:targetClass :Course ;
    sh:property [ sh:path :title ; sh:minCount 1 ; sh:maxCount 1 ] ;
    sh:property [ sh:path :credits ; sh:minCount 1 ; sh:datatype xsd:integer ;
                  sh:minInclusive 1 ; sh:maxInclusive 6 ] .
```

The file `data/shapes.ttl` contains this shape. Check a file before loading
it with the Jena command line tool:

```bash
docker compose exec fuseki shacl validate --text --shapes /data/shapes.ttl --data /data/uni.ttl
```

The answer is `Conforms`. A running dataset can offer the same check over
HTTP; `/uni` has an endpoint named `shacl`:

```bash
curl -X POST -H 'Content-Type: text/turtle' --data-binary @data/shapes.ttl \
     'http://localhost:3030/uni/shacl?graph=default'
```

SHACL reports problems. It does not stop an update by itself, so run it in
your loading script before the data goes live.

### Several named graphs

Give each source its own named graph. The Graph Store Protocol addresses a
graph by its IRI, with `#` written as `%23`. Replacing a source is then one
operation:

```bash run
curl -fsS -X PUT -H 'Content-Type: text/turtle' \
     --data-binary @data/careers.ttl \
     'http://localhost:3030/uni/data?graph=http://example.org/uni%23careers'
```

```sparql
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT ?title ?occupation WHERE {
  ?c :title ?title .
  GRAPH :careers { ?j job:usesCourse ?c ; job:label ?occupation }
}
ORDER BY ?title ?occupation LIMIT 5
```
```output
title            | occupation
-----------------+-------------------
Data Structures  | Data engineer
Databases        | Data engineer
Databases        | Knowledge engineer
Knowledge Graphs | Knowledge engineer
Linear Algebra   | Statistician
```

The course IRIs are the same in both files, so the join needs no mapping
table.

### Configure datasets

Fuseki reads its datasets from an *assembler* file written in Turtle. This is
the part of `docker/fuseki/config.ttl` that creates `/uni`:

```turtle
:uni a fuseki:Service ; fuseki:name "uni" ;
  fuseki:endpoint [ fuseki:operation fuseki:query  ; fuseki:name "sparql" ] ,
                  [ fuseki:operation fuseki:update ; fuseki:name "update" ] ,
                  [ fuseki:operation fuseki:gsp-rw ; fuseki:name "data" ] ;
  fuseki:dataset [ a tdb2:DatasetTDB2 ; tdb2:location "/fuseki/uni" ] .
```

A read-only service simply leaves out the update endpoint. Text and spatial
indexes are also declared here, before the data is loaded; see
[chapter 5](05-indexes-and-plans.md).

## 1.7 🟧 Advanced Cypher

### More kinds of constraints

| Constraint | Syntax after `REQUIRE` | Edition |
|------------|------------------------|---------|
| Unique | `c.id IS UNIQUE` | Community |
| Unique pair | `(s.name, s.email) IS UNIQUE` | Community |
| Property exists | `s.name IS NOT NULL` | Enterprise |
| Property type | `s.name IS :: STRING` | Enterprise |
| Node key (exists and unique) | `s.id IS NODE KEY` | Enterprise |

The Community Edition in this tutorial refuses the last three:

```cypher error
CREATE CONSTRAINT student_name FOR (s:Student) REQUIRE s.name IS NOT NULL;
```
```output
ERROR: Unable to create Constraint( type='NODE PROPERTY EXISTENCE', schema=(:Student {name}), graphTypeDependence='INDEPENDENT' ):
```

### Load in batches

One huge transaction needs a lot of memory. `IN TRANSACTIONS` commits after
every batch:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///big/students.csv' AS row
CALL (row) {
  MERGE (s:Applicant {id: toInteger(row.student_id)})
  SET s.name = row.name
} IN TRANSACTIONS OF 500 ROWS;
MATCH (a:Applicant) RETURN count(a) AS applicants;
```
```output
applicants
----------
      2000
```

### Load JSON with APOC

APOC is a library of extra procedures. `apoc.load.json` reads JSON from a file
or web address, and `UNWIND` opens the nested list:

```cypher
CALL apoc.load.json('file:///courses.json') YIELD value
MATCH (c:Course {id: value.id})
UNWIND value.tags AS tag
MERGE (t:Tag {name: tag})
MERGE (c)-[:HAS_TAG]->(t);
MATCH (c:Course)-[:HAS_TAG]->(t:Tag)
WITH t, c ORDER BY c.id
RETURN t.name AS tag, collect(c.id) AS courses
ORDER BY tag;
```
```output
tag        | courses
-----------+---------------
algorithms | [CS201]
beginner   | [CS101]
cypher     | [CS301]
python     | [CS101, CS340]
sparql     | [CS301]
sql        | [CS301]
statistics | [CS340]
```

`apoc.load.jdbc` does the same with a query to a relational database (it needs
the database driver in the plugins folder). `apoc.periodic.iterate` runs an
update in batches, also in parallel:

```cypher
CALL apoc.periodic.iterate(
  'MATCH (a:Applicant) RETURN a',
  'DETACH DELETE a',
  {batchSize: 500})
YIELD batches, total, errorMessages
RETURN batches, total, errorMessages;
```
```output
batches | total | errorMessages
--------+-------+--------------
      4 |  2000 | {}
```

### Import offline

For a new, very large database, `neo4j-admin database import full` writes the
storage files directly while the database is stopped. It expects CSV files
with typed headers such as `id:ID(Course),title,credits:int`.

## Exercises

1. Add a structure for *rooms* (name, capacity) and record that CS301 meets in
   room `A101`, which has 40 seats.
2. Make sure that no two rooms can have the same name. Show what happens when
   you try. In SPARQL, write a query that finds violations.
3. Load `data/careers.ttl` or `data/courses.json` in a form that suits your
   language, and list which courses it mentions.

Solutions are in [appendix B](10-solutions.md).
