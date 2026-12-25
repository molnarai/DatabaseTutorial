# 2. Inserting, updating and deleting

This notebook goes with chapter 2. Beyond the statements themselves, you will
see how a *program* groups changes into transactions and what happens when one
of them fails.

## Setup

```setup
```

```python
reset()
```

```julia
reset()
```

## 🟦 SQL

`RETURNING` makes a change visible. Without it you only get a row count.

```sql
INSERT INTO student (student_id, name, program, start_year)
VALUES (9, 'Ivan Petrov', 'Data Science', 2025), (10, 'Jia Wen', 'Statistics', 2025)
RETURNING *;
```

Before an `UPDATE` or `DELETE`, run a `SELECT` with the same `WHERE`. It shows
which rows you are about to change:

```sql
SELECT student_id, course_id, term FROM enrollment WHERE term = '2025-01' AND grade IS NULL;
```

```sql
UPDATE enrollment SET grade = 3.0
WHERE term = '2025-01' AND grade IS NULL
RETURNING student_id, course_id, grade;
```

### A transaction in a program

A transfer of an enrollment has two steps: delete the old one, insert the new
one. If the second step fails, the first must not remain. A transaction block
handles this: it commits at the end and rolls back when an error occurs.

```python
def move(student, old, new, term):
    with pg().transaction():
        pg().execute("DELETE FROM enrollment WHERE student_id = %s AND course_id = %s AND term = %s",
                     (student, old, term))
        pg().execute("INSERT INTO enrollment (student_id, course_id, term) VALUES (%s, %s, %s)",
                     (student, new, term))

if selected("sql"):
    try:
        move(3, "CS201", "CS999", "2025-01")      # CS999 does not exist
    except Exception as e:
        print(type(e).__name__, "-", str(e).splitlines()[0])
sql("SELECT * FROM enrollment WHERE student_id = 3 AND term = '2025-01'")
```

```julia
using LibPQ

function transaction(f, conn)
    LibPQ.execute(conn, "BEGIN")
    try
        result = f(conn)
        LibPQ.execute(conn, "COMMIT")
        return result
    catch
        LibPQ.execute(conn, "ROLLBACK")
        rethrow()
    end
end

move(student, old, new, term) = transaction(pg()) do c
    LibPQ.execute(c, raw"DELETE FROM enrollment WHERE student_id = $1 AND course_id = $2 AND term = $3", [student, old, term])
    LibPQ.execute(c, raw"INSERT INTO enrollment (student_id, course_id, term) VALUES ($1, $2, $3)", [student, new, term])
end

if selected("sql")
    try
        move(3, "CS201", "CS999", "2025-01")      # CS999 does not exist
    catch e
        println(first(split(sprint(showerror, e), '\n')))
    end
end
sql"SELECT * FROM enrollment WHERE student_id = 3 AND term = '2025-01'"
```

The old enrollment is still there. Without the transaction, Chen would have
lost the course.

### Insert or update

`ON CONFLICT` handles the row that already exists. `EXCLUDED` is the row you
tried to insert:

```sql
INSERT INTO enrollment VALUES (3, 'CS201', '2025-01', 3.7), (7, 'MATH101', '2025-01', 3.0)
ON CONFLICT (student_id, course_id, term) DO UPDATE SET grade = EXCLUDED.grade
RETURNING *;
```

## 🟩 SPARQL

A graph is a set, so inserting a known triple has no effect. Count before and
after:

```sparql
SELECT (COUNT(*) AS ?triples) WHERE { ?s ?p ?o }
```

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA { :CS301 :title "Databases" }
```

```sparql
SELECT (COUNT(*) AS ?triples) WHERE { ?s ?p ?o }
```

This has a consequence that surprises many people. Inserting a *different*
title does not replace the old one. The course now has two:

```sparql
PREFIX : <http://example.org/uni#>
INSERT DATA { :CS301 :title "Database Systems" }
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title WHERE { :CS301 :title ?title } ORDER BY ?title
```

To replace a value, delete whatever is there and insert the new one, in one
operation:

```sparql
PREFIX : <http://example.org/uni#>
DELETE { :CS301 :title ?old }
INSERT { :CS301 :title "Databases" }
WHERE  { :CS301 :title ?old }
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title WHERE { :CS301 :title ?title }
```

### A safe update from a program

SPARQL over HTTP has no parameters. A helper that writes each value as a
proper RDF literal prevents broken queries and injection. The key is checked
against a pattern, and the text is escaped:

```python
import json, re

def set_title(course, title):
    if not re.fullmatch(r"[A-Z]+[0-9]+", course):
        raise ValueError(f"not a course id: {course!r}")
    return sparql(f"""
        PREFIX : <http://example.org/uni#>
        DELETE {{ :{course} :title ?old }}
        INSERT {{ :{course} :title {json.dumps(title)} }}
        WHERE  {{ OPTIONAL {{ :{course} :title ?old }} }}""")

set_title("CS201", 'Data Structures } ; DROP ALL #"')
try:
    set_title("CS201 } ; DROP ALL #", "x")
except ValueError as e:
    print("refused:", e)
```

```julia
using JSON3

function set_title(course, title)
    occursin(r"^[A-Z]+[0-9]+$", course) || error("not a course id: $course")
    sparql("""
        PREFIX : <http://example.org/uni#>
        DELETE { :$course :title ?old }
        INSERT { :$course :title $(JSON3.write(title)) }
        WHERE  { OPTIONAL { :$course :title ?old } }""")
end

set_title("CS201", "Data Structures } ; DROP ALL #\"")
try
    set_title("CS201 } ; DROP ALL #", "x")
catch e
    println("refused: ", e.msg)
end
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title WHERE { :CS201 :title ?title }
```

The strange title is stored as plain text, and nothing was dropped.

## 🟧 Cypher

`SET` changes or adds a property. The result can be returned at once:

```cypher
MATCH (:Student)-[e:ENROLLED_IN]->(c:Course)
WHERE e.term = '2025-01' AND e.grade IS NULL
SET e.grade = 3.0
RETURN c.id AS course, count(*) AS graded
ORDER BY course;
```

### MERGE matches the whole pattern

`MERGE` with a second property that differs does not find the existing node.
It creates another one. With a constraint on `id`, this ends in an error:

```cypher error
MERGE (s:Student {id: 1, name: 'Amara O.'}) RETURN s;
```

Use only the key inside the brackets, and `SET` for the rest:

```cypher
MERGE (s:Student {id: 1})
ON CREATE SET s.created = true
SET s.nickname = 'Amara O.'
RETURN s.name AS name, s.nickname AS nickname, s.created AS created;
```

### A transaction in a program

@python The driver runs a function as one transaction. It commits at the end, rolls back after an error, and repeats the function when the server reports a temporary problem such as a deadlock.
@julia The Query API of Neo4j runs each request as one transaction. Put all changes that belong together into one statement. If a part fails, the whole statement has no effect.

```python
def move(tx, student, old, new, term):
    tx.run("""MATCH (:Student {id: $s})-[e:ENROLLED_IN {term: $t}]->(:Course {id: $old}) DELETE e""",
           s=student, old=old, t=term)
    n = tx.run("""MATCH (s:Student {id: $s}), (c:Course {id: $new})
                  CREATE (s)-[:ENROLLED_IN {term: $t}]->(c) RETURN count(*) AS n""",
               s=student, new=new, t=term).single()["n"]
    if n == 0:
        raise ValueError(f"no course {new}")       # MATCH found nothing: undo the delete

if selected("cypher"):
    with neo().session() as session:
        try:
            session.execute_write(move, 3, "CS201", "CS999", "2025-01")
        except ValueError as e:
            print("rolled back:", e)
cypher("MATCH (:Student {id: 3})-[e:ENROLLED_IN]->(c) RETURN c.id AS course, e.term AS term ORDER BY course")
```

```julia
move(student, old, new, term) = cypher(raw"""
    MATCH (s:Student {id: $s})-[e:ENROLLED_IN {term: $t}]->(:Course {id: $old})
    MATCH (c:Course {id: $new})            // no such course: no row, and nothing is deleted
    DELETE e
    CREATE (s)-[:ENROLLED_IN {term: $t}]->(c)"""; s = student, t = term, old, new)

move(3, "CS201", "CS999", "2025-01")
cypher"MATCH (:Student {id: 3})-[e:ENROLLED_IN]->(c) RETURN c.id AS course, e.term AS term ORDER BY course"
```

A `MATCH` that finds nothing is not an error. Your program must check for it,
or the statement must be written so that nothing else happens.

### Delete

```cypher
CREATE (:Student {id: 99, name: 'Test'})-[:ENROLLED_IN {term: '2025-08'}]->(:Course {id: 'TMP1'});
MATCH (n:Student|Course) WHERE n.id IN [99, 'TMP1'] DETACH DELETE n;
```

## ⚖️ Compare

Insert the same fact twice, and what happens?

| | SQL | SPARQL | Cypher |
|---|---|---|---|
| Same key, same values | Error, or `ON CONFLICT` | No effect | `CREATE`: duplicate or error; `MERGE`: no effect |
| Same key, new value | Error, or `ON CONFLICT` | Two values side by side | `SET` replaces |

```python
reset()
```

```julia
reset()
```

## Exercises

```exercise
1. Add yourself as a student, enroll in two courses for 2025-08, and move one to 2026-01.
```

```exercise
2. Give all CS courses with 3 credits 4 credits instead. How many changed?
```

```exercise
3. Delete CS490 and everything that refers to it.
```

```exercise
4. Write a function upsert_instructor(id, name, dept) with parameters.
```
