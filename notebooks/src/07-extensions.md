# 7. Extensions and ecosystem

This notebook goes with chapter 7. The focus is on using the databases from a
program: safe parameters, extensions, graph queries inside PostgreSQL, and
queries that span two servers.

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

### See an injection happen

The function below builds the query by pasting text. It works until somebody
types something clever:

```python
def students_unsafe(course):
    return sql(f"SELECT s.name FROM student s JOIN enrollment e USING (student_id) WHERE e.course_id = '{course}'")

def students_safe(course):
    return sql("SELECT s.name FROM student s JOIN enrollment e USING (student_id) WHERE e.course_id = %(c)s", c=course)

attack = "x' OR '1'='1"
if selected("sql"):
    print("normal input:", len(students_unsafe("CS301")), "rows")
    print("attack, unsafe:", len(students_unsafe(attack)), "rows")
    print("attack, safe:  ", len(students_safe(attack)), "rows")
```

```julia
using DataFrames

students_unsafe(course) =
    sql("SELECT s.name FROM student s JOIN enrollment e USING (student_id) WHERE e.course_id = '$course'")
students_safe(course) =
    sql(raw"SELECT s.name FROM student s JOIN enrollment e USING (student_id) WHERE e.course_id = $1", [course])

attack = "x' OR '1'='1"
if selected("sql")
    println("normal input: ", nrow(students_unsafe("CS301")), " rows")
    println("attack, unsafe: ", nrow(students_unsafe(attack)), " rows")
    println("attack, safe:   ", nrow(students_safe(attack)), " rows")
end
```

The attack turned the condition into one that is always true and returned all
enrollments. With a parameter, the same input is only a strange course id.

### Vectors: courses with similar descriptions

An embedding model would turn each description into a vector. To keep this
notebook free of downloads, the vectors here simply count a few key words. The
database part is the same with real embeddings:

```python
WORDS = ["data", "graph", "statistic", "program", "algebra", "learn"]
TEXT = {"CS101": "learn to program", "CS301": "store data and query data with a program",
        "CS340": "learn from data with statistics and algebra", "CS450": "graph data and graph queries",
        "STAT310": "statistics of data, linear algebra"}
def embed(text):
    return [float(text.count(w)) for w in WORDS]

if selected("sql"):
    sql("""CREATE EXTENSION IF NOT EXISTS vector SCHEMA public;
           CREATE TABLE course_vector (course_id text PRIMARY KEY REFERENCES course, v vector(6))""")
    with pg().cursor() as cur:
        cur.executemany("INSERT INTO course_vector VALUES (%s, %s::vector)", [(k, str(embed(t))) for k, t in TEXT.items()])
sql("""SELECT course_id, title, round((v <=> %(q)s::vector)::numeric, 3) AS distance
       FROM course_vector JOIN course USING (course_id) ORDER BY distance, course_id""",
    q=str(embed("statistics with data")))
```

```julia
const WORDS = ["data", "graph", "statistic", "program", "algebra", "learn"]
texts = Dict("CS101" => "learn to program", "CS301" => "store data and query data with a program",
             "CS340" => "learn from data with statistics and algebra", "CS450" => "graph data and graph queries",
             "STAT310" => "statistics of data, linear algebra")
embed(text) = [Float64(count(w, text)) for w in WORDS]

if selected("sql")
    sql"""CREATE EXTENSION IF NOT EXISTS vector SCHEMA public;
          CREATE TABLE course_vector (course_id text PRIMARY KEY REFERENCES course, v vector(6))"""
    for (id, t) in texts
        sql(raw"INSERT INTO course_vector VALUES ($1, $2::vector)", [id, string(embed(t))])
    end
end
sql(raw"""SELECT course_id, title, round((v <=> $1::vector)::numeric, 3) AS distance
          FROM course_vector JOIN course USING (course_id) ORDER BY distance, course_id""",
    [string(embed("statistics with data"))])
```

### Cypher inside PostgreSQL

Copy the prerequisites into a graph with Apache AGE. Each edge is one call of
`cypher(...)`:

```python
if selected("sql"):
    sql("CREATE EXTENSION IF NOT EXISTS age")
    sql("LOAD 'age'; SET search_path = uni, public, ag_catalog")
    if sql("SELECT count(*) AS n FROM ag_graph WHERE name = 'notebook'")["n"][0]:
        sql("SELECT drop_graph('notebook', true)")
    sql("SELECT create_graph('notebook')")
    for r in sql("SELECT course_id, prereq_id FROM prerequisite").itertuples():
        pg().execute(f"""SELECT * FROM cypher('notebook', $$
            MERGE (a:Course {{id: "{r.course_id}"}}) MERGE (b:Course {{id: "{r.prereq_id}"}})
            MERGE (a)-[:REQUIRES]->(b) $$) AS (x agtype)""")
```

```julia
if selected("sql")
    sql"CREATE EXTENSION IF NOT EXISTS age"
    sql"LOAD 'age'; SET search_path = uni, public, ag_catalog"
    if sql"SELECT count(*) AS n FROM ag_graph WHERE name = 'notebook'".n[1] > 0
        sql"SELECT drop_graph('notebook', true)"
    end
    sql"SELECT create_graph('notebook')"
    for r in eachrow(sql"SELECT course_id, prereq_id FROM prerequisite")
        sql("""SELECT * FROM cypher('notebook', \$\$
            MERGE (a:Course {id: "$(r.course_id)"}) MERGE (b:Course {id: "$(r.prereq_id)"})
            MERGE (a)-[:REQUIRES]->(b) \$\$) AS (x agtype)""")
    end
end
```

Pasting values is acceptable here only because the course ids come from our
own table and have a fixed form. Now one query uses both languages: Cypher
finds the prerequisites, and SQL adds titles and grades:

```sql
SELECT g.steps, c.title, round(avg(e.grade), 2) AS mean_grade
FROM cypher('notebook', $$
       MATCH p = (:Course {id: 'CS490'})-[:REQUIRES*]->(c:Course)
       RETURN c.id, min(length(p))
     $$) AS g(id text, steps int)
JOIN course c ON c.course_id = g.id
LEFT JOIN enrollment e USING (course_id)
GROUP BY g.steps, c.title
ORDER BY g.steps, c.title;
```

```sql
SELECT drop_graph('notebook', true);
SET search_path = uni, public;
```

## 🟩 SPARQL

### One endpoint, several formats

The `Accept` header decides what you get. CSV goes straight into a data
frame:

```python
import io, requests
import pandas as pd

query = """PREFIX : <http://example.org/uni#>
SELECT ?name ?dept WHERE { ?i a :Instructor ; :name ?name ; :dept ?dept } ORDER BY ?name"""
if selected("sparql"):
    r = requests.post("http://localhost:3030/uni/sparql", data={"query": query}, headers={"Accept": "text/csv"})
    display(pd.read_csv(io.StringIO(r.text)))
```

```julia
using HTTP

query = """PREFIX : <http://example.org/uni#>
SELECT ?name ?dept WHERE { ?i a :Instructor ; :name ?name ; :dept ?dept } ORDER BY ?name"""
if selected("sparql")
    r = HTTP.post("http://localhost:3030/uni/sparql",
                  ["Content-Type" => "application/sparql-query", "Accept" => "text/csv"], query)
    print(String(r.body))
end
```

### Federation

Load the data of the second organization into its own dataset, then ask both
in one query:

```python
if selected("sparql"):
    requests.put("http://localhost:3030/careers/data?default", data=open("../../data/careers.ttl", "rb").read(),
                 headers={"Content-Type": "text/turtle"}).raise_for_status()
```

```julia
if selected("sparql")
    HTTP.put("http://localhost:3030/careers/data?default", ["Content-Type" => "text/turtle"],
             read("../../data/careers.ttl"))
end;
```

*For each student, which occupation matches the most finished courses?*

```sparql
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT ?name ?occupation (COUNT(?c) AS ?matching_courses) WHERE {
  ?e :student/:name ?name ; :course ?c ; :grade ?g .
  SERVICE <http://localhost:3030/careers/sparql> { ?j job:usesCourse ?c ; job:label ?occupation }
}
GROUP BY ?name ?occupation
HAVING (COUNT(?c) >= 2)
ORDER BY ?name DESC(?matching_courses) ?occupation
```

`localhost` in the `SERVICE` address is seen from the *server*, not from your
program. In this setup both datasets live in the same Fuseki.

## 🟧 Cypher

### Parameters

@python The driver sends parameters separately from the query text.
@julia The Query API takes the parameters as a JSON object next to the query text.

```python
attack = "x' OR '1'='1"
q = "MATCH (s:Student)-[:ENROLLED_IN]->(:Course {id: $course}) RETURN s.name AS name"
if selected("cypher"):
    print("normal input:", len(cypher(q, course="CS301")), "rows")
    print("attack:      ", len(cypher(q, course=attack)), "rows")
```

```julia
attack = "x' OR '1'='1"
q = raw"MATCH (s:Student)-[:ENROLLED_IN]->(:Course {id: $course}) RETURN s.name AS name"
if selected("cypher")
    println("normal input: ", nrow(cypher(q; course = "CS301")), " rows")
    println("attack:       ", nrow(cypher(q; course = attack)), " rows")
end
```

### APOC: compare texts

Find the course for a title with typing mistakes:

```cypher
MATCH (c:Course)
WITH c, apoc.text.sorensenDiceSimilarity(c.title, 'Liner Algebar') AS similarity
RETURN c.title AS title, round(similarity, 2) AS similarity
ORDER BY similarity DESC LIMIT 3;
```

### Graph Data Science: similar students

Two students are similar if they took the same courses. The library compares
all pairs:

```cypher
CALL gds.graph.drop('taken', false) YIELD graphName RETURN count(*) AS dropped;
MATCH (s:Student)-[:ENROLLED_IN]->(c:Course)
RETURN gds.graph.project('taken', s, c) AS projected;
CALL gds.nodeSimilarity.stream('taken') YIELD node1, node2, similarity
WITH gds.util.asNode(node1).name AS a, gds.util.asNode(node2).name AS b, similarity
WHERE a < b
RETURN a, b, round(similarity, 2) AS similarity
ORDER BY similarity DESC, a, b LIMIT 5;
```

```cypher
CALL gds.graph.drop('taken') YIELD graphName RETURN graphName;
```

## ⚖️ Compare

| | SQL | SPARQL | Cypher |
|---|---|---|---|
| Safe values | Parameters in the driver | Check and escape yourself | Parameters in the driver |
| Another server | Foreign data wrapper | `SERVICE` | Composite database (Enterprise) |
| Graph algorithms | In your program | In your program | Graph Data Science |

## Exercises

```exercise
1. Write a program that asks for a course id and prints its students. Test it with CS301' OR '1'='1
```

```exercise
2. Rank the courses by how similar their title is to "statistical learning".
```

```exercise
3. Which occupations in data/careers.ttl fit the finished courses of Farah?
```
