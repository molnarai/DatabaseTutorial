---
title: "0. Setup and data models"
description: "Start the servers with Docker, meet the data set, and compare tables, triples and property graphs."
weight: 1
---

# 0. Setup and data models

**Goal.** Your servers run, the data set is loaded, and you can send a first
query.

## 0.1 Start the servers

You need [Docker](https://docs.docker.com/get-docker/) and a copy of the
[repository](https://github.com/molnarai/DataBaseTutorial).

```bash
git clone https://github.com/molnarai/DataBaseTutorial.git
cd DataBaseTutorial
docker compose up -d --wait        # the first start builds two images
tools/load-data.sh                 # load the small data set
```

For one language, start one server and load one data set:

🟦 `docker compose up -d --wait postgres && tools/load-data.sh uni sql`

🟩 `docker compose up -d --wait fuseki && tools/load-data.sh uni sparql`

🟧 `docker compose up -d --wait neo4j && tools/load-data.sh uni cypher`

Run `tools/load-data.sh` again whenever you want the original data back.

| | SQL | SPARQL | Cypher |
|---|-----|--------|--------|
| Server | PostgreSQL 18.7 | Fuseki 6.4.0 | Neo4j 2026.11.0 |
| Address | `localhost:5432`, database `tutorial` | `http://localhost:3030/uni` | `http://localhost:7474`, `bolt://localhost:7687` |
| User | `tutor` | none | `neo4j` |
| Password | `tutorial-pw` | none | `tutorial-pw` |

The ports are open only to your own computer. The password is for practice, so
do not reuse it.

## 0.2 🟦 Connect with SQL

`psql` is the command line client of PostgreSQL. It is inside the container:

```bash
docker compose exec postgres psql -U tutor tutorial
```

Useful commands: `\dt` lists tables, `\d student` describes one, `\q` quits.

```sql
SELECT name, program FROM student WHERE start_year = 2024;
```
```output
name        | program
------------+-----------------
Chen Li     | Data Science
Diego Ramos | Statistics
Elif Kaya   | Computer Science
```

## 0.3 🟩 Connect with SPARQL

Open `http://localhost:3030` in a browser, choose the dataset `/uni`, and type
a query. The same works from a shell, because a SPARQL endpoint is an HTTP
service:

```bash
curl http://localhost:3030/uni/sparql \
  -H 'Accept: text/csv' \
  --data-urlencode 'query=SELECT * WHERE { ?s ?p ?o } LIMIT 5'
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?program WHERE {
  ?s a :Student ; :name ?name ;
     :program ?program ; :startYear 2024 .
}
ORDER BY ?name
```
```output
name        | program
------------+-----------------
Chen Li     | Data Science
Diego Ramos | Statistics
Elif Kaya   | Computer Science
```

## 0.4 🟧 Connect with Cypher

Open the Neo4j Browser at `http://localhost:7474`, or use the command line
client in the container:

```bash
docker compose exec neo4j cypher-shell -u neo4j -p tutorial-pw
```

End each statement with a semicolon in `cypher-shell`; type `:exit` to quit.

```cypher
MATCH (s:Student {startYear: 2024})
RETURN s.name AS name, s.program AS program
ORDER BY name;
```
```output
name        | program
------------+-----------------
Chen Li     | Data Science
Diego Ramos | Statistics
Elif Kaya   | Computer Science
```

## 0.5 The data set

A small university: 8 students, 4 instructors, 10 courses, the prerequisites
between courses, and 26 enrollments with a term and a grade. Terms are written
as year and start month, so `2024-08` is the fall term of 2024 and terms sort
by time. A missing grade means that the course is still in progress. Some
details are there on purpose: two students have no email, one has no
enrollment, and one course has no instructor.

### 🟦 As tables

```mermaid
erDiagram
    INSTRUCTOR |o--o{ COURSE : teaches
    STUDENT ||--o{ ENROLLMENT : has
    COURSE ||--o{ ENROLLMENT : has
    COURSE ||--o{ PREREQUISITE : needs
    COURSE ||--o{ PREREQUISITE : "is needed by"
    STUDENT {
        int student_id PK
        text name
        text email
        text program
        int start_year
    }
    COURSE {
        text course_id PK
        text title
        int credits
        text dept
        int instructor_id FK
    }
    INSTRUCTOR {
        int instructor_id PK
        text name
        text dept
    }
    ENROLLMENT {
        int student_id PK
        text course_id PK
        text term PK
        numeric grade
    }
    PREREQUISITE {
        text course_id PK
        text prereq_id PK
    }
```

A table holds rows with the same columns. A row points to another row by
repeating its key: `enrollment.student_id` refers to `student.student_id`. The
link exists as a value, and a query follows it with a join.

### 🟩 As RDF triples

```mermaid
flowchart LR
    e(["#58;e1-CS301-2024-08"]) -->|"#58;student"| s(["#58;s1"])
    e -->|"#58;course"| c(["#58;CS301"])
    e -->|"#58;grade"| g["3.7"]
    e -->|"#58;term"| t["2024-08"]
    s -->|"#58;name"| n["Amara Osei"]
    c -->|"#58;title"| ti["Databases"]
    c -->|"#58;requires"| p(["#58;CS201"])
    c -->|"#58;taughtBy"| i(["#58;i3"])
```

Every fact is a triple: subject, predicate, object. Things have global names
(IRIs) such as `http://example.org/uni#CS301`, written `:CS301` with a prefix.
A triple has no room for extra facts, so an enrollment with a term and a grade
becomes a thing of its own.

### 🟧 As a property graph

```mermaid
flowchart LR
    s(["Student<br/>id: 1<br/>name: Amara Osei"]) -->|"ENROLLED_IN<br/>term: 2024-08<br/>grade: 3.7"| c(["Course<br/>id: CS301<br/>title: Databases"])
    c -->|REQUIRES| p(["Course<br/>id: CS201"])
    i(["Instructor<br/>name: Kavya Rao"]) -->|TEACHES| c
```

Nodes carry labels and properties. Relationships have a type, a direction and
their own properties, so the term and grade sit directly on the enrollment
relationship.

## 0.6 What "declarative" means

In all these languages you describe the result you want. You do not say in
which order to read the data. A query planner in the server chooses the steps,
using statistics about the data, and it may choose different steps tomorrow
when the data has grown.

You can ask for the plan. This question needs three pieces of data: who took
the database course?

```sql volatile
EXPLAIN (COSTS off)
SELECT s.name
FROM student s
JOIN enrollment e USING (student_id)
WHERE e.course_id = 'CS301';
```
```output
Hash Join
  Hash Cond: (e.student_id = s.student_id)
  ->  Seq Scan on enrollment e
        Filter: (course_id = 'CS301'::text)
  ->  Hash
        ->  Seq Scan on student s
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?e :course :CS301 ; :student ?s .
  ?s :name ?name .
}
```
```output
name
----------
Amara Osei
Ben Carter
Hana Sato
```
```cypher volatile
EXPLAIN
MATCH (s:Student)
      -[:ENROLLED_IN]->
      (c:Course {id: 'CS301'})
RETURN s.name;
```
```output
ProduceResults  estimated rows=0   `s.name`
  Projection  estimated rows=0   s.name AS `s.name`
    Filter  estimated rows=0   s:Student
      Expand(All)  estimated rows=0   (c)<-[:ENROLLED_IN]-(s)
        NodeUniqueIndexSeek  estimated rows=0   UNIQUE c:Course(id) WHERE id = $autostring_0
```

🟩 SPARQL has no standard `EXPLAIN`, so the block above shows the answer.
[Chapter 5](05-indexes-and-plans.md) shows how Jena prints its plan.

You need not understand the plans yet. The point is that none of these steps
appear in the query.

## 0.7 Notebooks

Each chapter has a notebook for Python and one for Julia. They run the same
queries from a program, continue with data frames and plots, and end with
exercises.

```bash
# Python
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/jupyter lab notebooks/python

# Julia 1.10 or newer (for a version other than 1.11, delete notebooks/julia/Manifest.toml first)
julia --project=notebooks/julia -e 'using Pkg; Pkg.instantiate(); using IJulia; installkernel("Julia")'
jupyter lab notebooks/julia
```

The first cell of a notebook has a line `use("sql", "sparql", "cypher")`. Remove the
languages you do not want: their cells are skipped and their servers need not
run.
