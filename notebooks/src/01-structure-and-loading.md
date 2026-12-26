# 1. Defining structure and loading data

This notebook goes with chapter 1 of the tutorial. You will create the
university data set from nothing, watch each database react to bad data, and
load rows that come from a data frame in your program.

Start the servers first: `docker compose up -d --wait` in the repository
folder.

## Setup

`sql`, `sparql` and `cypher` send a query and return a data frame. Change the
last line of the next cell if you want only some of the languages.

```setup
```

`reset` with the option *empty* removes the small data set, so that you start
with empty databases.

```python
reset(empty=True)
```

```julia
reset(empty = true)
```

## 🟦 SQL: declare first, then insert

A table is a promise about its rows. Each constraint below rules out one kind
of mistake.

```sql
CREATE TABLE instructor (
    instructor_id integer PRIMARY KEY,
    name          text NOT NULL,
    dept          text NOT NULL
);
CREATE TABLE course (
    course_id     text PRIMARY KEY,
    title         text NOT NULL,
    credits       integer NOT NULL CHECK (credits BETWEEN 1 AND 6),
    dept          text NOT NULL,
    instructor_id integer REFERENCES instructor
);
```

```sql
INSERT INTO instructor VALUES (1, 'Ines Moreau', 'CS'), (3, 'Kavya Rao', 'CS');
INSERT INTO course VALUES ('CS301', 'Databases', 3, 'CS', 3);
SELECT * FROM course;
```

Now break the rules on purpose. Read the error messages: they name the
constraint, which tells you what to fix. A course with nine credits:

```sql error
INSERT INTO course VALUES ('CS302', 'Too Much Work', 9, 'CS', 3);
```

An instructor who does not exist:

```sql error
INSERT INTO course VALUES ('CS303', 'Ghost Course', 3, 'CS', 99);
```

The catalog of the database is itself a set of tables. You can ask which
constraints exist:

```sql
SELECT conrelid::regclass::text AS table_name, conname AS name, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE connamespace = 'uni'::regnamespace AND contype IN ('p', 'f', 'c')
ORDER BY 1, 2;
```

### Load rows from a data frame

In practice the data are often in your program already. Never paste values into
the SQL text. Send them as parameters.

@python `executemany` sends one statement with many rows. The placeholders are written `%s`.
@julia `LibPQ.load!` sends one prepared statement for each row of a table. The placeholders are written `$1`, `$2` and so on. A transaction around it makes the load fast and all-or-nothing.

```python
import pandas as pd

new_courses = pd.DataFrame({
    "course_id": ["CS101", "CS201"],
    "title": ["Introduction to Programming", "Data Structures"],
    "credits": [4, 4], "dept": ["CS", "CS"], "instructor_id": [1, 1]})

if selected("sql"):
    with pg().cursor() as cur:
        cur.executemany("INSERT INTO course VALUES (%s, %s, %s, %s, %s)",
                        new_courses.values.tolist())
sql("SELECT * FROM course ORDER BY course_id")
```

```julia
using DataFrames, LibPQ

new_courses = DataFrame(course_id = ["CS101", "CS201"],
    title = ["Introduction to Programming", "Data Structures"],
    credits = [4, 4], dept = ["CS", "CS"], instructor_id = [1, 1])

if selected("sql")
    LibPQ.execute(pg(), "BEGIN")
    LibPQ.load!(new_courses, pg(), raw"INSERT INTO course VALUES ($1, $2, $3, $4, $5)")
    LibPQ.execute(pg(), "COMMIT")
end
sql"SELECT * FROM course ORDER BY course_id"
```

For large tables, `COPY` is the fastest way. The file `data/students.csv` is
visible on the server as `/data/students.csv`:

```sql
CREATE TABLE student (
    student_id integer PRIMARY KEY, name text NOT NULL, email text UNIQUE,
    program text NOT NULL, start_year integer NOT NULL);
COPY student FROM '/data/students.csv' WITH (FORMAT csv, HEADER);
SELECT * FROM student ORDER BY student_id;
```

Chen and Farah have an empty email field in the file. It became a missing
value, not an empty text.

## 🟩 SPARQL: add triples, no declaration

There is nothing to declare. You insert facts, and each fact is one triple.

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA {
  :i3 a :Instructor ; :name "Kavya Rao" ; :dept "CS" .
  :CS301 a :Course ; :title "Databases" ; :credits 3 ;
         :dept "CS" ; :taughtBy :i3 .
}
```

Ask for everything. The variables `?s ?p ?o` match every triple:

```sparql
SELECT ?s ?p ?o WHERE { ?s ?p ?o } ORDER BY ?s ?p
```

The database accepts nonsense just as happily. The next update has two
mistakes, a text where a number belongs and a misspelled predicate:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA { :CS302 a :Course ; :titel "Operating Systems" ; :credits "three" . }
```

So you look for problems with queries. This one finds courses without a title
or with credits that are not whole numbers:

```sparql
PREFIX : <http://example.org/uni#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?course ?problem WHERE {
  ?course a :Course .
  { FILTER NOT EXISTS { ?course :title ?t } BIND ("no title" AS ?problem) }
  UNION
  { ?course :credits ?c . FILTER (DATATYPE(?c) != xsd:integer) BIND ("credits is not a number" AS ?problem) }
}
ORDER BY ?problem
```

SHACL does the same with a standard vocabulary. The server has an endpoint
that takes the shapes and returns a report:

```python
import requests

if selected("sparql"):
    shapes = open("../../data/shapes.ttl").read()
    r = requests.post("http://localhost:3030/uni/shacl?graph=default", data=shapes,
                      headers={"Content-Type": "text/turtle", "Accept": "text/turtle"})
    print("\n".join(l for l in r.text.splitlines() if "resultMessage" in l or "conforms" in l))
```

```julia
using HTTP

if selected("sparql")
    shapes = read("../../data/shapes.ttl", String)
    r = HTTP.post("http://localhost:3030/uni/shacl?graph=default",
                  ["Content-Type" => "text/turtle", "Accept" => "text/turtle"], shapes)
    foreach(println, filter(contains(r"resultMessage|conforms"), split(String(r.body), '\n')))
end
```

### Load triples from a data frame

Turn each row into a few lines of Turtle and send them to the Graph Store
Protocol. `POST` adds to the graph, `PUT` replaces it. Text values need
escaping; a JSON encoder produces a valid Turtle string.

```python
import json

rows = pd.DataFrame({"id": ["CS101", "CS201"], "credits": [4, 4],
                     "title": ["Introduction to Programming", 'Data "Structures"']})
turtle = "@prefix : <http://example.org/uni#> .\n" + "\n".join(
    f":{r.id} a :Course ; :title {json.dumps(r.title)} ; :credits {r.credits} ." for r in rows.itertuples())
print(turtle)
if selected("sparql"):
    requests.post("http://localhost:3030/uni/data?default", data=turtle.encode(),
                  headers={"Content-Type": "text/turtle"}).raise_for_status()
```

```julia
using JSON3

rows = DataFrame(id = ["CS101", "CS201"], credits = [4, 4],
                 title = ["Introduction to Programming", "Data \"Structures\""])
turtle = "@prefix : <http://example.org/uni#> .\n" *
    join([":$(r.id) a :Course ; :title $(JSON3.write(r.title)) ; :credits $(r.credits) ." for r in eachrow(rows)], "\n")
println(turtle)
if selected("sparql")
    HTTP.post("http://localhost:3030/uni/data?default", ["Content-Type" => "text/turtle"], turtle)
end;
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?title ?credits WHERE { ?c :title ?title ; :credits ?credits } ORDER BY ?c
```

## 🟧 Cypher: draw nodes and relationships

```cypher
CREATE (i:Instructor {id: 3, name: 'Kavya Rao', dept: 'CS'})
CREATE (c:Course {id: 'CS301', title: 'Databases', credits: 3})
CREATE (i)-[:TEACHES]->(c);
```

Run the cell above twice and you have two instructors named Kavya Rao. Guard the key before you
load more:

```cypher
CREATE CONSTRAINT course_id IF NOT EXISTS FOR (c:Course) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT instructor_id IF NOT EXISTS FOR (i:Instructor) REQUIRE i.id IS UNIQUE;
```

```cypher error
CREATE (:Course {id: 'CS301', title: 'A second CS301'});
```

### Load rows from a data frame

Send the whole table as one parameter, a list of maps. `UNWIND` turns it into
rows, and `MERGE` makes the load repeatable:

```python
rows = [{"id": "CS101", "title": "Introduction to Programming", "teacher": 1, "name": "Ines Moreau"},
        {"id": "CS201", "title": "Data Structures", "teacher": 1, "name": "Ines Moreau"}]
load = """
    UNWIND $rows AS row
    MERGE (c:Course {id: row.id}) SET c.title = row.title
    MERGE (i:Instructor {id: row.teacher}) SET i.name = row.name
    MERGE (i)-[:TEACHES]->(c)"""
cypher(load, rows=rows)
cypher(load, rows=rows)      # the second run creates nothing new
```

```julia
rows = [(id = "CS101", title = "Introduction to Programming", teacher = 1, name = "Ines Moreau"),
        (id = "CS201", title = "Data Structures", teacher = 1, name = "Ines Moreau")]
load = raw"""
    UNWIND $rows AS row
    MERGE (c:Course {id: row.id}) SET c.title = row.title
    MERGE (i:Instructor {id: row.teacher}) SET i.name = row.name
    MERGE (i)-[:TEACHES]->(c)"""
cypher(load; rows)
cypher(load; rows)           # the second run creates nothing new
```

```cypher
MATCH (i:Instructor)-[:TEACHES]->(c:Course)
WITH i, c ORDER BY c.id
RETURN i.name AS instructor, collect(c.id) AS courses
ORDER BY instructor;
```

There is no table of columns to look up, but you can ask which properties
actually occur:

```cypher
MATCH (n:Course|Instructor)
UNWIND keys(n) AS key
RETURN labels(n)[0] AS label, key, count(*) AS nodes, collect(DISTINCT valueType(n[key]))[0] AS type
ORDER BY label, key;
```

## ⚖️ What did you notice?

- A wrong value was refused by PostgreSQL, accepted by Fuseki, and accepted by
  Neo4j unless it broke the constraint you had added.
- Loading twice failed in SQL, changed nothing in SPARQL, and was safe in
  Cypher thanks to `MERGE`.

Finish by loading the complete data set:

```python
reset()
```

```julia
reset()
```

## Exercises

Solutions are in appendix B of the tutorial.

```exercise
1. Add a structure for rooms (name, capacity). CS301 meets in room A101 with 40 seats.
```

```exercise
2. Make sure that no two rooms have the same name, or write a query that finds violations.
```

```exercise
3. Load data/courses.json from your program into the database of your choice.
```
