# 3. Querying basics: select, filter, sort

This notebook goes with chapter 3. Each question is answered step by step, so
that you can see how a query grows.

## Setup

```setup
```

```python
reset()
```

```julia
reset()
```

## 🟦 SQL: build a query in steps

*Which students took a course taught by Kavya Rao, and with which grade?*

**Step 1.** Start with the table in the middle. An enrollment knows the student
and the course:

```sql
SELECT * FROM enrollment ORDER BY student_id, term LIMIT 5;
```

**Step 2.** Add the course, to get at the instructor:

```sql
SELECT e.student_id, c.title, c.instructor_id, e.grade
FROM enrollment e
JOIN course c ON c.course_id = e.course_id
ORDER BY e.student_id, e.term LIMIT 5;
```

**Step 3.** Add the names and the condition:

```sql
SELECT s.name, c.title, e.grade
FROM enrollment e
JOIN course c     ON c.course_id = e.course_id
JOIN student s    ON s.student_id = e.student_id
JOIN instructor i ON i.instructor_id = c.instructor_id
WHERE i.name = 'Kavya Rao'
ORDER BY c.title, e.grade DESC NULLS LAST;
```

### When a join loses rows

Count the students per join type. George has no enrollment:

```sql
SELECT (SELECT count(DISTINCT s.student_id) FROM student s JOIN enrollment e USING (student_id))      AS inner_join,
       (SELECT count(DISTINCT s.student_id) FROM student s LEFT JOIN enrollment e USING (student_id)) AS left_join;
```

A condition in `WHERE` can turn a left join back into an inner join, because
the filled-in nulls do not pass it. Put the condition into `ON`:

```sql
SELECT s.name, e.course_id
FROM student s
LEFT JOIN enrollment e ON e.student_id = s.student_id AND e.term = '2025-01'
ORDER BY s.name;
```

### Parameters

```python
sql("SELECT name, start_year FROM student WHERE program = %(program)s AND start_year >= %(year)s",
    program="Data Science", year=2024)
```

```julia
sql(raw"SELECT name, start_year FROM student WHERE program = $1 AND start_year >= $2", ["Data Science", 2024])
```

## 🟩 SPARQL: build a pattern in steps

**Step 1.** One triple pattern. Which things have an instructor?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?i WHERE { ?c :taughtBy ?i } ORDER BY ?c
```

**Step 2.** Add the name of the instructor. The shared variable `?i` connects
the patterns:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c WHERE { ?c :taughtBy ?i . ?i :name "Kavya Rao" } ORDER BY ?c
```

**Step 3.** Add the enrollments and the students. The grade is optional,
because courses in progress have none:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?title ?grade WHERE {
  ?c :taughtBy/:name "Kavya Rao" ; :title ?title .
  ?e :course ?c ; :student/:name ?name .
  OPTIONAL { ?e :grade ?grade }
}
ORDER BY ?title DESC(?grade)
```

### Explore data you do not know

Three queries help with any new endpoint. Which classes are there?

```sparql
SELECT ?class (COUNT(*) AS ?n) WHERE { ?x a ?class } GROUP BY ?class ORDER BY DESC(?n)
```

Which predicates does a class use, and how often?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?p (COUNT(*) AS ?n) WHERE { ?x a :Course ; ?p ?o } GROUP BY ?p ORDER BY DESC(?n) ?p
```

What is known about one thing, in both directions?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?direction ?p ?other WHERE {
  { :CS450 ?p ?other . BIND ("out" AS ?direction) }
  UNION
  { ?other ?p :CS450 . BIND ("in" AS ?direction) }
}
ORDER BY ?direction ?p ?other
```

The last query is worth remembering. The predicates of the enrollments point
*to* the course, so you see them only with direction *in*.

### The scope of a filter

`FILTER` applies to its group. Inside `OPTIONAL` it decides whether the
optional part matches. Outside it removes whole rows:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?good WHERE {
  ?e :course :CS101 ; :student/:name ?name .
  OPTIONAL { ?e :grade ?good . FILTER (?good >= 3.5) }
}
ORDER BY ?name
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?good WHERE {
  ?e :course :CS101 ; :student/:name ?name .
  OPTIONAL { ?e :grade ?good }
  FILTER (?good >= 3.5)
}
ORDER BY ?name
```

## 🟧 Cypher: draw a pattern in steps

**Step 1.** One relationship:

```cypher
MATCH (i:Instructor {name: 'Kavya Rao'})-[:TEACHES]->(c:Course)
RETURN c.id AS id, c.title AS title ORDER BY id;
```

**Step 2.** Extend the drawing to the students. The arrow points the other
way, because the student is enrolled in the course:

```cypher
MATCH (:Instructor {name: 'Kavya Rao'})-[:TEACHES]->(c:Course)<-[e:ENROLLED_IN]-(s:Student)
RETURN s.name AS name, c.title AS title, e.grade AS grade
ORDER BY title, grade DESC;
```

The missing grades of *Knowledge Graphs* and *Machine Learning* need no special
treatment here. An absent property reads as null.

**Step 3.** Extend it once more. Which *other* instructors have taught these
students?

```cypher
MATCH (:Instructor {name: 'Kavya Rao'})-[:TEACHES]->()<-[:ENROLLED_IN]-(s:Student)
WITH DISTINCT s
MATCH (s)-[:ENROLLED_IN]->()<-[:TEACHES]-(other:Instructor)
WHERE other.name <> 'Kavya Rao'
RETURN other.name AS instructor, count(DISTINCT s) AS shared_students
ORDER BY shared_students DESC, instructor;
```

### Every match is a row

This pattern has one row for each *pair* of enrollments. Without
`DISTINCT`, the number of courses is counted several times:

```cypher
MATCH (c1:Course)<-[:ENROLLED_IN]-(s:Student {name: 'Ben Carter'})-[:ENROLLED_IN]->(c2:Course)
RETURN count(c1) AS rows_counted, count(DISTINCT c1) AS courses;
```

### Parameters

```python
cypher("MATCH (s:Student {program: $program}) WHERE s.startYear >= $year RETURN s.name AS name",
       program="Data Science", year=2024)
```

```julia
cypher(raw"MATCH (s:Student {program: $program}) WHERE s.startYear >= $year RETURN s.name AS name";
       program = "Data Science", year = 2024)
```

## ⚖️ The same answer from three systems

A program can check that the systems agree. This is a useful test when you
move data from one system to another.

```python
answers = {
    "sql": sql("SELECT name FROM student WHERE email IS NULL"),
    "sparql": sparql("""PREFIX : <http://example.org/uni#>
        SELECT ?name WHERE { ?s a :Student ; :name ?name FILTER NOT EXISTS { ?s :email ?m } }"""),
    "cypher": cypher("MATCH (s:Student) WHERE s.email IS NULL RETURN s.name AS name")}
sets = {k: sorted(v["name"]) for k, v in answers.items() if v is not None}
print(sets)
print("all equal:", len({tuple(v) for v in sets.values()}) == 1)
```

```julia
answers = Dict(
    "sql" => sql"SELECT name FROM student WHERE email IS NULL",
    "sparql" => sparql"""PREFIX : <http://example.org/uni#>
        SELECT ?name WHERE { ?s a :Student ; :name ?name FILTER NOT EXISTS { ?s :email ?m } }""",
    "cypher" => cypher"MATCH (s:Student) WHERE s.email IS NULL RETURN s.name AS name")
sets = Dict(k => sort(v.name) for (k, v) in answers if v !== nothing)
println(sets)
println("all equal: ", length(unique(values(sets))) == 1)
```

## Exercises

```exercise
1. List all students of Computer Science who started before 2024.
```

```exercise
2. Which courses with 3 credits does Kavya Rao teach?
```

```exercise
3. Which students have taken CS201 but not CS301?
```

```exercise
4. List each instructor with their courses, including one who teaches nothing.
```
