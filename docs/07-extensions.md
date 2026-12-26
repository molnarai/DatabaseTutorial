---
title: "7. Extensions and ecosystem"
description: "Use the databases from programs, add extensions, run Cypher in PostgreSQL, federate SPARQL queries, and use APOC."
weight: 8
---

# 7. Extensions and ecosystem

**Notebooks:** `python/07-extensions.ipynb`, `julia/07-extensions.ipynb`

## 7.1 🟦 SQL core

**Goal.** Organize a database for several users, store logic in it, and call it
from a program.

### Roles and views

A role is a user or a group. Grant only what is needed. A view can show a part
of a table to somebody who may not read the table itself:

```sql
CREATE VIEW course_popularity AS
SELECT c.course_id, c.title, count(e.student_id) AS students
FROM course c LEFT JOIN enrollment e USING (course_id)
GROUP BY c.course_id;

CREATE ROLE reporting LOGIN PASSWORD 'change-me';
GRANT USAGE ON SCHEMA uni TO reporting;
GRANT SELECT ON course_popularity TO reporting;

SELECT has_table_privilege('reporting', 'uni.course_popularity', 'SELECT') AS view,
       has_table_privilege('reporting', 'uni.enrollment', 'SELECT') AS base_table;
```
```output
view | base_table
-----+-----------
true |      false
```

Roles belong to the whole server, not to one schema, so remove this one by
hand:

```sql
DROP OWNED BY reporting;
DROP ROLE reporting;
```

### Functions

```sql
CREATE FUNCTION transcript(who integer)
RETURNS TABLE (term text, title text, grade numeric)
LANGUAGE sql STABLE AS $$
    SELECT e.term, c.title, e.grade
    FROM enrollment e JOIN course c USING (course_id)
    WHERE e.student_id = who
    ORDER BY e.term, c.title
$$;
SELECT * FROM transcript(8);
```
```output
term    | title                       | grade
--------+-----------------------------+------
2023-08 | Introduction to Programming |   3.3
2024-01 | Data Structures             |   3.3
2024-08 | Databases                   |   4.0
2025-01 | Knowledge Graphs            |
```

### Extensions

An extension adds types, functions and index methods. It must be installed on
the server; then one command activates it in a database:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm SCHEMA public;
SELECT name, round(similarity(name, 'Amarra Ossei')::numeric, 2) AS similar
FROM student WHERE name % 'Amarra Ossei';
```
```output
name       | similar
-----------+--------
Amara Osei |    0.60
```

`pg_trgm` compares texts by groups of three letters, which finds misspelled
names. The view `pg_available_extensions` lists what is installed.

### Call it from a program

Pass values as *parameters*, never by building the query text yourself.
Otherwise a visitor can type SQL into your form (*SQL injection*):

```python
import psycopg

with psycopg.connect("host=localhost dbname=tutorial user=tutor password=tutorial-pw") as conn:
    rows = conn.execute(
        "SELECT name FROM student WHERE program = %s AND start_year >= %s",
        ("Data Science", 2023),
    ).fetchall()
```

> **Portable or specific?** Roles, `GRANT` and views are standard.
> `CREATE EXTENSION` exists only in PostgreSQL. Almost every language has a
> driver for the PostgreSQL protocol, for example psycopg, JDBC and LibPQ.jl.

## 7.2 🟩 SPARQL core

**Goal.** Use an endpoint from any program with plain HTTP.

The standard defines three protocols, and each is one address in Fuseki:

| Protocol | Address | Request |
|----------|---------|---------|
| Query | `/uni/sparql` | `GET` or `POST` with a query |
| Update | `/uni/update` | `POST` with an update |
| Graph Store | `/uni/data` | `GET`, `PUT`, `POST`, `DELETE` of whole graphs |

The `Accept` header chooses the format of the answer:

| Query form | Formats |
|------------|---------|
| `SELECT`, `ASK` | `application/sparql-results+json`, `application/sparql-results+xml`, `text/csv` |
| `CONSTRUCT`, `DESCRIBE` | `text/turtle`, `application/n-triples`, `application/ld+json` |

```bash run
curl -fsS http://localhost:3030/uni/sparql -H 'Accept: text/csv' \
  --data-urlencode 'query=PREFIX : <http://example.org/uni#>
    SELECT ?name WHERE { ?i a :Instructor ; :name ?name } ORDER BY ?name'
```
```output
name
Ines Moreau
Jonas Weber
Kavya Rao
Liam Byrne
```

CSV is short but loses the datatypes. The JSON format keeps the type of every
value:

```bash run
curl -fsS http://localhost:3030/uni/sparql -H 'Accept: application/sparql-results+json' \
  --data-urlencode 'query=SELECT * WHERE { <http://example.org/uni#CS301> <http://example.org/uni#credits> ?credits }'
```
```output
{ "head": {
    "vars": [ "credits" ]
  } ,
  "results": {
    "bindings": [
      { 
        "credits": { "type": "literal" , "datatype": "http://www.w3.org/2001/XMLSchema#integer" , "value": "3" }
      }
    ]
  }
}
```

### Call it from a program

```python
import requests

query = """PREFIX : <http://example.org/uni#>
SELECT ?name WHERE { ?s :name ?name ; :program "Data Science" }"""
r = requests.post("http://localhost:3030/uni/sparql", data={"query": query},
                  headers={"Accept": "application/sparql-results+json"})
names = [b["name"]["value"] for b in r.json()["results"]["bindings"]]
```

The protocol has no parameters. Never paste user input into a query text. Use
a library that inserts values as proper RDF terms: `prepareQuery` with
`initBindings` in rdflib for local graphs, or `ParameterizedSparqlString` in
Jena. The notebooks contain a small helper for remote endpoints.

> **Portable or specific?** All of this is standard, so a program written for
> Fuseki also works with other SPARQL servers.

## 7.3 🟧 Cypher core

**Goal.** Send parameters from a program and call procedures.

Neo4j drivers use a binary protocol called *Bolt* on port 7687. A parameter is
written `$name` in the query:

```python
from neo4j import GraphDatabase

with GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "tutorial-pw")) as driver:
    records, summary, keys = driver.execute_query(
        "MATCH (s:Student {program: $program}) RETURN s.name AS name",
        program="Data Science",
    )
    names = [r["name"] for r in records]
```

Parameters prevent injection, and Neo4j can reuse the plan. Labels and
relationship types cannot be parameters in the usual form; since Cypher 5.26
you can write `(n:$($label))`. In the browser and in `cypher-shell`, set one
with `:param program => 'Data Science'`.

### Procedures

A procedure is called with `CALL`, and `YIELD` names the columns you want. The
result continues into the rest of the query:

```cypher
CALL db.labels() YIELD label
WITH label ORDER BY label WHERE NOT label STARTS WITH 'Big'
RETURN collect(label) AS labels;
```
```output
labels
-----------------------------
[Course, Instructor, Student]
```

```cypher
SHOW PROCEDURES YIELD name
RETURN DISTINCT split(name, '.')[0] AS family ORDER BY family;
```
```output
family
---------------
apoc
db
dbms
fleetManagement
gds
tx
```

`apoc` and `gds` are plugins. The compose file installs them with one line,
`NEO4J_PLUGINS`.

> **Portable or specific?** `$name` parameters and `CALL ... YIELD` are
> openCypher. The procedures themselves belong to Neo4j. Besides Bolt, Neo4j
> offers an HTTP *Query API* at `/db/neo4j/query/v2`, which the Julia notebooks
> use.
> Check the field `errors` in each reply. A failed statement can still arrive
> with a status code that reports success.

## 7.4 ⚖️ Similarities and differences

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| Protocol | Own binary protocol per product | HTTP, standardized | Bolt, or HTTP |
| Python | psycopg | requests, SPARQLWrapper, rdflib | neo4j |
| Julia | LibPQ.jl | HTTP.jl | HTTP.jl with the Query API |
| Java | JDBC | Jena, RDF4J | Neo4j Java driver |
| Parameters | `%s` or `$1` in the driver | None in the protocol; bind in the client | `$name` |
| Extend the server | Extensions, functions in several languages | Java modules, rules, custom functions | Plugins: APOC, GDS, own procedures |
| Query another server | Foreign data wrappers | `SERVICE` | Composite databases (Enterprise) |
| Standard | ISO/IEC 9075 | W3C SPARQL 1.1; version 1.2 in progress | openCypher; ISO/IEC 39075 GQL since 2024 |

Standards matter most when you change products. SPARQL is the most uniform:
queries, results and protocol are all standardized. SQL shares a large core
with many dialects. Cypher is used by several products, and GQL is now the
common target.

## 7.5 🟦 Advanced SQL: PostgreSQL extensions

### Vectors with pgvector

`pgvector` stores embeddings and finds the nearest ones. The operator `<=>` is
the cosine distance:

```sql
CREATE EXTENSION IF NOT EXISTS vector SCHEMA public;
CREATE TABLE course_embedding (course_id text PRIMARY KEY REFERENCES course, v vector(3));
INSERT INTO course_embedding VALUES
    ('CS101', '[1.0, 0.1, 0.1]'), ('CS301', '[0.5, 0.1, 1.0]'),
    ('CS340', '[0.6, 0.7, 0.8]'), ('MATH210', '[0.1, 1.0, 0.1]');
CREATE INDEX ON course_embedding USING hnsw (v vector_cosine_ops);
SELECT course_id, round((v <=> '[0.4, 0.2, 0.9]')::numeric, 3) AS distance
FROM course_embedding ORDER BY v <=> '[0.4, 0.2, 0.9]' LIMIT 2;
```
```output
course_id | distance
----------+---------
CS301     |    0.007
CS340     |    0.103
```

### Places with PostGIS

```sql
CREATE EXTENSION IF NOT EXISTS postgis SCHEMA public;
CREATE TABLE building (name text, at geography(Point, 4326));
INSERT INTO building VALUES
    ('Library', ST_Point(-84.3863, 33.7530, 4326)), ('Lab', ST_Point(-84.3900, 33.7557, 4326));
SELECT round(ST_Distance(a.at, b.at)) AS meters
FROM building a, building b WHERE a.name = 'Library' AND b.name = 'Lab';
```
```output
meters
------
   455
```

### Other servers with postgres_fdw

`postgres_fdw` makes the tables of another PostgreSQL server available. Here
the server connects to itself, and `big.course` plays the remote table:

```sql
CREATE EXTENSION IF NOT EXISTS postgres_fdw SCHEMA public;
CREATE SERVER archive FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'localhost', dbname 'tutorial');
CREATE USER MAPPING FOR CURRENT_USER SERVER archive
    OPTIONS (user 'tutor', password 'tutorial-pw');
CREATE FOREIGN TABLE remote_course (course_id text, title text, dept text)
    SERVER archive OPTIONS (schema_name 'uni', table_name 'course');
SELECT dept, count(*) AS n FROM remote_course GROUP BY dept ORDER BY dept;
```
```output
dept | n
-----+--
CS   | 6
MATH | 2
STAT | 2
```

```sql
DROP SERVER archive CASCADE;
```

### PL/pgSQL

SQL functions hold queries. PL/pgSQL adds variables, loops and errors:

```sql
CREATE FUNCTION enroll(who integer, what text, in_term text) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE missing text;
BEGIN
    SELECT string_agg(p.prereq_id, ', ' ORDER BY p.prereq_id) INTO missing
    FROM prerequisite p
    WHERE p.course_id = what AND NOT EXISTS (
        SELECT 1 FROM enrollment e
        WHERE e.student_id = who AND e.course_id = p.prereq_id AND e.grade >= 2.0);
    IF missing IS NOT NULL THEN
        RAISE EXCEPTION 'student % still needs %', who, missing;
    END IF;
    INSERT INTO enrollment (student_id, course_id, term) VALUES (who, what, in_term);
    RETURN 'ok';
END $$;
SELECT enroll(8, 'MATH101', '2025-08') AS result;
```
```output
result
------
ok
```

Hana lacks two courses for Machine Learning, so this call fails:

```sql error
SELECT enroll(8, 'CS340', '2025-08') AS result;
```
```output
ERROR: student 8 still needs MATH210, STAT200
```

### Query JSON

`jsonb_path_query` follows a path in a JSON document, and `jsonb_agg` with
`jsonb_build_object` creates one:

```sql
SELECT jsonb_build_object('dept', dept,
         'courses', jsonb_agg(course_id ORDER BY course_id)) AS doc
FROM course WHERE dept <> 'CS' GROUP BY dept ORDER BY dept;
```
```output
doc
-----------------------------------------
{dept: MATH, courses: [MATH101, MATH210]}
{dept: STAT, courses: [STAT200, STAT310]}
```

### Cypher inside PostgreSQL: Apache AGE

The extension Apache AGE adds property graphs to PostgreSQL. Each session
loads the library and puts `ag_catalog` on the search path:

```sql
CREATE EXTENSION IF NOT EXISTS age;
LOAD 'age';
SET search_path = uni, public, ag_catalog;
SELECT create_graph('unigraph');
```

The function `cypher` takes the name of the graph and a query. You must
declare the result columns, with the type `agtype`:

```sql
SELECT * FROM cypher('unigraph', $$
    CREATE (c1:Course {id: 'CS101'}), (c2:Course {id: 'CS201'}),
           (c3:Course {id: 'CS301'}), (c4:Course {id: 'CS450'}),
           (c4)-[:REQUIRES]->(c3)-[:REQUIRES]->(c2)-[:REQUIRES]->(c1)
$$) AS (nothing agtype);

SELECT * FROM cypher('unigraph', $$
    MATCH p = (:Course {id: 'CS450'})-[:REQUIRES*]->(c:Course)
    RETURN c.id, length(p)
$$) AS (id agtype, steps agtype);
```
```output
id      | steps
--------+------
"CS301" | 1
"CS201" | 2
"CS101" | 3
```

Text of type `agtype` is shown in quotes. If you declare the columns as `text`
and `int` instead, you get ordinary values, and the result joins with your
other tables. Traverse with Cypher and aggregate with SQL:

```sql
SELECT c.course_id, c.title, g.steps, count(e.student_id) AS students
FROM cypher('unigraph', $$
       MATCH p = (:Course {id: 'CS450'})-[:REQUIRES*]->(c:Course)
       RETURN c.id, length(p)
     $$) AS g(id text, steps int)
JOIN course c ON c.course_id = g.id
LEFT JOIN enrollment e USING (course_id)
GROUP BY c.course_id, c.title, g.steps ORDER BY g.steps;
```
```output
course_id | title                       | steps | students
----------+-----------------------------+-------+---------
CS301     | Databases                   |     1 |        3
CS201     | Data Structures             |     2 |        5
CS101     | Introduction to Programming |     3 |        5
```

| | Apache AGE | Neo4j |
|---|------------|-------|
| Storage | PostgreSQL tables, one per label | Native graph storage |
| Cypher | openCypher, not all features | Cypher 25 |
| Shortest and quantified paths | Not with the Neo4j syntax | Yes |
| Algorithms, APOC | No | Yes |
| Joins with tables, SQL transactions | Yes | No |

```sql
SELECT drop_graph('unigraph', true);
SET search_path = uni, public;
```

### SQL/PGQ: graph patterns in the SQL standard

SQL:2023 defines *property graph queries*. A property graph is declared over
existing tables, and `GRAPH_TABLE` matches patterns similar to those of
Cypher:

```sql no-test
CREATE PROPERTY GRAPH uni_graph
  VERTEX TABLES (student KEY (student_id), course KEY (course_id))
  EDGE TABLES (enrollment KEY (student_id, course_id, term)
    SOURCE KEY (student_id) REFERENCES student (student_id)
    DESTINATION KEY (course_id) REFERENCES course (course_id));

SELECT * FROM GRAPH_TABLE (uni_graph
  MATCH (s IS student)-[e IS enrollment]->(c IS course WHERE c.course_id = 'CS301')
  COLUMNS (s.name, e.grade));
```

> **Status, December 2026.** PostgreSQL does not support this syntax. We tried
> it on versions 18.7 and 19.0, and both answer with a syntax error. Oracle
> Database 23ai supports SQL/PGQ, and DuckDB has an extension for it. The
> example above is therefore not tested.

## 7.6 🟩 Advanced SPARQL: federation and more

### Ask several endpoints in one query

`SERVICE` sends a part of the query to another endpoint and joins the answer.
The dataset `/careers` stands for a different organization that uses the same
course IRIs:

```bash run
curl -fsS -X PUT -H 'Content-Type: text/turtle' \
     --data-binary @data/careers.ttl \
     'http://localhost:3030/careers/data?default'
```

```sparql
PREFIX : <http://example.org/uni#>
PREFIX job: <http://example.org/jobs#>
SELECT ?occupation ?salary ?title WHERE {
  ?e :student :s2 ; :course ?c ; :grade ?g .
  ?c :title ?title .
  SERVICE <http://localhost:3030/careers/sparql> {
    ?j job:usesCourse ?c ; job:label ?occupation ; job:medianSalary ?salary .
  }
}
ORDER BY ?occupation ?title
```
```output
occupation         | salary | title
-------------------+--------+----------------
Data engineer      | 118000 | Data Structures
Data engineer      | 118000 | Databases
Knowledge engineer | 111000 | Databases
```

These are the occupations that use a course Ben has finished.

### Keep it fast and robust

| Problem | Remedy |
|---------|--------|
| The other server returns far too much | Make the pattern inside `SERVICE` selective; push known values with `VALUES` |
| The other server is down | `SERVICE SILENT` continues without it |
| Slow, repeated queries | Copy the needed part once with `CONSTRUCT` or `INSERT ... WHERE` |

```sparql
PREFIX job: <http://example.org/jobs#>
PREFIX : <http://example.org/uni#>
SELECT ?label WHERE {
  SERVICE <http://localhost:3030/careers/sparql> {
    VALUES ?c { :CS301 :CS450 }
    ?j job:usesCourse ?c ; job:label ?label .
  }
}
GROUP BY ?label ORDER BY ?label
```
```output
label
------------------
Data engineer
Knowledge engineer
```

An unreachable server with `SILENT` gives a result without the remote
columns:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title ?x WHERE {
  :CS301 :title ?title .
  SERVICE SILENT <http://localhost:9/sparql> { :CS301 :rating ?x }
}
```
```output
title     | x
----------+--
Databases |
```

### Public knowledge graphs

Wikidata and DBpedia are public SPARQL endpoints. This query asks Wikidata
for query languages and the year they appeared:

```sparql no-test
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?label ?year WHERE {
  SERVICE <https://query.wikidata.org/sparql> {
    ?lang wdt:P31 wd:Q845739 ; wdt:P571 ?date ; rdfs:label ?label .
    FILTER (LANG(?label) = "en")
    BIND (YEAR(?date) AS ?year)
  }
}
ORDER BY ?year
```

This example is not part of the automatic tests, because it depends on a
service on the internet. Be polite to public servers: use `LIMIT`, and
identify your program in the `User-Agent` header.

### Security

With `SERVICE`, somebody who can query your server can make it send requests
to other addresses, including ones inside your network. Fuseki allows
`SERVICE` by default. Switch it off for a public endpoint with this line in
the configuration:

```turtle
[] a fuseki:Server ;
   ja:context [ ja:cxtName "arq:httpServiceAllowed" ; ja:cxtValue "false" ] .
```

To allow only certain addresses, restrict outgoing connections with a
firewall or a proxy. Offer the update endpoint only to users who have logged
in.

### More modules for Jena

- **Property functions** compute bindings inside a pattern, such as
  `text:query` from [chapter 5](05-indexes-and-plans.md). You can write your
  own functions in Java or JavaScript.
- **SHACL** checks data ([chapter 1](01-structure-and-loading.md)).
- **Inference** with RDFS, OWL or your own rules
  ([chapter 6](06-recursion-and-paths.md)).
- **GeoSPARQL** adds geometry types and distances with the module
  `jena-geosparql`.

## 7.7 🟧 Advanced Cypher: the Neo4j ecosystem

### APOC

APOC has hundreds of functions and procedures. `apoc.help('text')` searches
them. Three examples:

```cypher
RETURN apoc.text.capitalizeAll('knowledge graphs') AS title,
       apoc.coll.frequencies(['a', 'b', 'a']) AS counts,
       round(apoc.text.sorensenDiceSimilarity('Osei', 'Ossei'), 2) AS similar;
```
```output
title            | counts                                     | similar
-----------------+--------------------------------------------+--------
Knowledge Graphs | [{count: 2, item: a}, {count: 1, item: b}] |    0.86
```

*Virtual* nodes and relationships exist only in the result. They are useful
for a picture of a summary. This draws departments that depend on each other:

```cypher
MATCH (a:Course)-[:REQUIRES]->(b:Course) WHERE a.dept <> b.dept
WITH a.dept AS from, b.dept AS to, count(*) AS n
CALL apoc.create.vNode(['Dept'], {name: from}) YIELD node AS x
CALL apoc.create.vNode(['Dept'], {name: to}) YIELD node AS y
CALL apoc.create.vRelationship(x, 'NEEDS', {n: n}, y) YIELD rel
RETURN from, type(rel) AS type, to, rel.n AS n ORDER BY from, to;
```
```output
from | type  | to   | n
-----+-------+------+--
CS   | NEEDS | MATH | 1
CS   | NEEDS | STAT | 1
STAT | NEEDS | MATH | 2
```

`apoc.trigger` runs a statement after each change. It must be enabled in the
configuration with `apoc.trigger.enabled=true`.

### Search by meaning

A typical application with a language model works in three steps: embed the
question as a vector, find similar nodes with a vector index
([chapter 5](05-indexes-and-plans.md)), then expand from these nodes along
relationships to collect context. The last step is what a graph adds to a
plain vector search:

```cypher
MATCH (c:Course) WHERE c.id IN ['CS301', 'CS340']
RETURN c.title AS hit,
       COLLECT { MATCH (c)-[:REQUIRES]->(p) RETURN p.title ORDER BY p.title } AS background,
       COLLECT { MATCH (i)-[:TEACHES]->(c) RETURN i.name } AS contact
ORDER BY hit;
```
```output
hit              | background                                                    | contact
-----------------+---------------------------------------------------------------+------------
Databases        | [Data Structures]                                             | [Kavya Rao]
Machine Learning | [Data Structures, Linear Algebra, Probability and Statistics] | [Kavya Rao]
```

### Several databases

A *composite database* joins several graphs, also on different servers. It
needs the Enterprise Edition, so this example is not tested here:

```cypher no-test
CREATE COMPOSITE DATABASE campus;
CREATE ALIAS campus.uni FOR DATABASE uni;
CREATE ALIAS campus.jobs FOR DATABASE jobs;

USE campus.uni
MATCH (c:Course {id: 'CS301'})
CALL (c) {
  USE campus.jobs
  MATCH (o:Occupation)-[:USES]->(:Course {id: c.id})
  RETURN o.label AS occupation
}
RETURN c.title, occupation;
```

`neo4j-admin` handles tasks outside the query language: `database dump` and
`load` for backups, `database import` for bulk loads, `server memory-recommendation`
for settings.

### Cypher 25 and GQL

Neo4j has two versions of the language side by side. Cypher 5 is frozen, and
Cypher 25 receives the new features and moves toward the ISO standard GQL. New
databases on this server use Cypher 25. A prefix selects the version for one
query:

```cypher
SHOW DATABASES YIELD name, defaultLanguage WHERE name = 'neo4j' RETURN name, defaultLanguage;
```
```output
name  | defaultLanguage
------+----------------
neo4j | CYPHER 25
```

Two features of Cypher 25: `LET` defines variables, and `NEXT` hands the
result to another query:

```cypher
CYPHER 25
MATCH (c:Course)<-[e:ENROLLED_IN]-()
RETURN c, avg(e.grade) AS mean
NEXT
LET level = toInteger(right(c.id, 3)) / 100
RETURN level, round(avg(mean), 2) AS mean_of_courses ORDER BY level;
```
```output
level | mean_of_courses
------+----------------
    1 |            3.23
    2 |            3.63
    3 |            3.48
    4 |
```

```cypher error
CYPHER 5
MATCH (c:Course) LET level = 1 RETURN level;
```
```output
ERROR: Invalid input 'LET': expected a graph pattern, ',', 'ORDER BY', 'CALL', 'CREATE', 'LOAD CSV', 'DELETE', 'DETACH', 'FINISH', 'FOREACH', 'INSERT', 'LIMIT', 'MATCH', 'MERGE', 'NODETACH', 'OFFSET', 'OPTIONAL', 'REMOVE', 'RETURN', 'SET', 'SKIP', 'UNION', 'UNWIND', 'USE', 'USING', 'WHERE', 'WITH' or <EOF> (line 2, column 18 (offset: 26))
```

## Exercises

1. Write a program that takes a course id from the user and prints the
   students of the course. Test it with the input `CS301' OR '1'='1`.
2. Rank the courses by how similar their title is to the text
   "statistical learning". Use an extension of your system.
3. Which occupations in `data/careers.ttl` fit the finished courses of Farah?
   In SPARQL, use federation. In SQL and Cypher, load the data first.

Solutions are in [appendix B](10-solutions.md).
