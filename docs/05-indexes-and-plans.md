---
title: "5. Indexes and query plans"
description: "How servers find data fast, how to read EXPLAIN output, and which index helps which query."
weight: 6
---

# 5. Indexes, performance and query plans

**Notebooks:** `python/05-indexes-and-plans.ipynb`, `julia/05-indexes-and-plans.ipynb`

This chapter uses the generated data set: `tools/load-data.sh big`. Costs and
timings on your computer will differ from the ones shown. Look at the shape of
the plans.

## 5.1 🟦 SQL core

**Goal.** Read a plan, add an index, and see the plan change.

Without an index the server reads the whole table. This is a *sequential
scan*:

```sql volatile
EXPLAIN ANALYZE
SELECT * FROM big.enrollment WHERE course_id = 'CS220' AND term = '2024-08';
```
```output
Seq Scan on enrollment  (cost=0.00..491.06 rows=75 width=25) (actual time=0.074..0.748 rows=76.00 loops=1)
  Filter: ((course_id = 'CS220'::text) AND (term = '2024-08'::text))
  Rows Removed by Filter: 19861
  Buffers: shared hit=192
Planning:
  Buffers: shared hit=23
Planning Time: 0.072 ms
Execution Time: 0.760 ms
```

Read a plan from the inside out: the most indented step runs first. `cost` is
the estimate of the planner in arbitrary units, `rows` is the estimated number
of rows, and the second bracket holds the *measured* time and rows. `Buffers`
counts the pages of 8 kB that were read. `EXPLAIN`
alone does not run the query. `EXPLAIN ANALYZE` runs it, so be careful with
`DELETE`.

The primary key `(student_id, course_id, term)` has an index already. It does
not help here, because its first column is not in the condition. Add one that
fits:

```sql
CREATE INDEX enrollment_course_term ON big.enrollment (course_id, term);
ANALYZE big.enrollment;
```

```sql volatile
EXPLAIN ANALYZE
SELECT * FROM big.enrollment WHERE course_id = 'CS220' AND term = '2024-08';
```
```output
Bitmap Heap Scan on enrollment  (cost=5.06..149.92 rows=75 width=25) (actual time=0.024..0.066 rows=76.00 loops=1)
  Recheck Cond: ((course_id = 'CS220'::text) AND (term = '2024-08'::text))
  Heap Blocks: exact=60
  Buffers: shared hit=60 read=2
  ->  Bitmap Index Scan on enrollment_course_term  (cost=0.00..5.04 rows=75 width=0) (actual time=0.015..0.015 rows=76.00 loops=1)
        Index Cond: ((course_id = 'CS220'::text) AND (term = '2024-08'::text))
        Index Searches: 1
        Buffers: shared read=2
Planning:
  Buffers: shared hit=33 read=1
Planning Time: 0.103 ms
Execution Time: 0.079 ms
```

The index finds the matching rows directly. A *bitmap* scan collects the
positions first and then reads each page once.

### What a B-tree can do

The default index is a B-tree, a sorted structure. It supports `=`, `<`, `>`,
`BETWEEN`, `IN`, sorting, and prefixes of the column list:

| Condition | Uses an index on `(course_id, term)`? |
|-----------|----------------------------------------|
| `course_id = 'CS220'` | Yes, the first column |
| `course_id = 'CS220' AND term > '2023'` | Yes, both |
| `term = '2024-08'` | Rarely well, the first column is missing |
| `lower(course_id) = 'cs220'` | No, the index holds a different value |

An index costs space and slows down writes. The planner also ignores it when a
query returns a large part of the table, because reading everything in order is
then faster.

> **Portable or specific?** `CREATE INDEX` works in every SQL system, although
> it is not in the standard. The output of `EXPLAIN` differs everywhere.
> PostgreSQL does *not* create an index for a foreign key; add it yourself if
> you join or delete through it.

## 5.2 🟩 SPARQL core

**Goal.** Understand why there is no `CREATE INDEX`, and see how Jena orders a
query.

A triple has three parts, so a triple store simply sorts all triples in
several orders. TDB2 keeps three indexes for the default graph:

| Index | Answers patterns like |
|-------|-----------------------|
| SPO | `:s1 ?p ?o` (known subject) |
| POS | `?s :term "2024-08"` (known predicate, perhaps object) |
| OSP | `?s ?p :CS220` (known object) |

Every pattern with at least one known part is a lookup in one of them. Named
graphs have further indexes that include the graph.

What remains is the *order* in which the patterns run. A good order starts with
the most selective pattern. The `arq` tool prints the plan:

```bash
cat > /tmp/q.rq <<'EOF'
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?s :name ?name .
  ?e :student ?s ; :course :CS301 .
}
EOF
docker compose cp /tmp/q.rq fuseki:/tmp/q.rq
docker compose exec fuseki arq --explain --data /data/uni.ttl --query /tmp/q.rq
```

The output contains the query as an algebra expression, then the reordered
triple patterns under `Reorder`:

```text
BGP
  ?s <http://example.org/uni#name> ?name
  ?e <http://example.org/uni#student> ?s
  ?e <http://example.org/uni#course> <http://example.org/uni#CS301>
Reorder/generic
  ?e <http://example.org/uni#course> <http://example.org/uni#CS301>
  ?e <http://example.org/uni#student> ?s
  ?s <http://example.org/uni#name> ?name
```

Jena starts with the pattern that has two known parts, whatever order you
wrote.

### Statistics

These rules need no knowledge of the data. For better choices, `tdb2.tdbstats`
counts how often each predicate occurs. It works on a database that no server
is using. Try it on a copy of the big data set inside the container:

```bash
docker compose exec fuseki bash
cd /tmp
tdb2.tdbloader --loc=demo /data/big/big.ttl
tdb2.tdbstats --loc=demo > stats.opt
mv stats.opt demo/Data-0001/
tdb2.tdbquery --loc=demo --explain --query q.rq
```

The file `stats.opt` is plain text. A line such as
`(<http://example.org/uni#requires> 54)` tells the optimizer that the predicate
occurs 54 times, so a pattern with `:requires` is a good place to start.

> **Portable or specific?** Triple indexes are common to all triple stores;
> their number and names differ. There is no standard way to show a plan.

## 5.3 🟧 Cypher core

**Goal.** Read a plan with `PROFILE` and add an index.

`EXPLAIN` shows the plan without running the query. `PROFILE` runs it and
counts *db hits*, the number of times the storage was asked for something:

```cypher volatile
PROFILE
MATCH (s:BigStudent {email: 's77@big.example'}) RETURN s.name;
```
```output
ProduceResults  rows=1 dbHits=0   `s.name`
  Projection  rows=1 dbHits=1   s.name AS `s.name`
    Filter  rows=1 dbHits=2000   s.email = $autostring_0
      NodeByLabelScan  rows=2000 dbHits=2001   s:BigStudent
```

Read from the bottom up. `NodeByLabelScan` visited all 2,000 students. Add an
index and look again:

```cypher
CREATE INDEX big_student_email IF NOT EXISTS FOR (s:BigStudent) ON (s.email);
CALL db.awaitIndexes();
```

```cypher volatile
PROFILE
MATCH (s:BigStudent {email: 's77@big.example'}) RETURN s.name;
```
```output
ProduceResults  rows=1 dbHits=0   `s.name`
  Projection  rows=1 dbHits=1   s.name AS `s.name`
    NodeIndexSeek  rows=1 dbHits=2   RANGE INDEX s:BigStudent(email) WHERE email = $autostring_0
```

An index in Neo4j finds the *starting points* of a pattern. From there the
relationships are followed directly, without an index.

| Kind | Good for |
|------|----------|
| Range (default) | `=`, `<`, `>`, `IN`, `STARTS WITH`, sorting |
| Text | `CONTAINS`, `ENDS WITH` on text |
| Point | Distances and boxes on `point` values |
| Token lookup | Finding nodes by label; always present |

A uniqueness constraint creates a range index by itself, so do not add a
second one:

```cypher
SHOW INDEXES YIELD name, type, labelsOrTypes, properties
WHERE name STARTS WITH 'big_'
RETURN name, type, labelsOrTypes, properties ORDER BY name;
```
```output
name              | type  | labelsOrTypes | properties
------------------+-------+---------------+-----------
big_course_id     | RANGE | [BigCourse]   | [id]
big_student_email | RANGE | [BigStudent]  | [email]
big_student_id    | RANGE | [BigStudent]  | [id]
```

> **Portable or specific?** Indexes and plans are specific to Neo4j. Other
> systems with Cypher have their own commands.

## 5.4 ⚖️ Similarities and differences

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| Which indexes exist from the start? | Primary keys and unique columns | All triple orders | Labels; constraint properties |
| What do you add? | Indexes on columns in `WHERE`, `JOIN`, `ORDER BY` | Only special ones: text, spatial | Indexes on the properties where a pattern starts |
| How does one step of a join work? | Join algorithm, perhaps with an index | Index lookup per pattern | Follows stored relationships |
| Planner | Cost-based, with statistics | Rules; statistics if you provide them | Cost-based, with statistics |
| Refresh statistics | `ANALYZE`, also automatic | `tdb2.tdbstats` | Automatic |
| See the plan | `EXPLAIN`, `EXPLAIN ANALYZE` | `arq --explain`, server log | `EXPLAIN`, `PROFILE` |

### Common mistakes

| Mistake | SQL | SPARQL | Cypher |
|---------|-----|--------|--------|
| Every row with every row | Missing join condition | Patterns that share no variable | `MATCH (a), (b)` without a link |
| Work on the indexed value | `WHERE lower(email) = ...` | `FILTER (STR(?x) = "...")` instead of the IRI | `WHERE toLower(s.email) = ...` |
| Unlimited search | Recursion without a stop | `(:a\|:b)*` from an unbound start | `-[*]-` without a type or upper limit |
| Fetch everything, filter at home | `SELECT *` | `?s ?p ?o` | `MATCH (n) RETURN n` |

*Compare how selective conditions are written. All three use an index:*

```sql
SELECT count(*) AS n
FROM big.enrollment
WHERE course_id = 'CS220'
  AND term = '2024-08';
```
```output
 n
--
76
```
```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?n) WHERE {
  ?e :course :CS220 ;
     :term "2024-08" .
}
```
```output
 n
--
76
```
```cypher
MATCH (:BigCourse {id: 'CS220'})
      <-[e:TOOK {term: '2024-08'}]-()
RETURN count(e) AS n;
```
```output
 n
--
76
```

## 5.5 🟦 Advanced SQL

### Smaller and smarter indexes

A *partial* index covers only some rows. An *expression* index stores a
computed value. A *covering* index carries extra columns, so the table need
not be read at all:

```sql
CREATE INDEX enrollment_failed ON big.enrollment (course_id) WHERE grade < 1.0;
CREATE INDEX student_email_lower ON big.student (lower(email));
CREATE INDEX enrollment_student_cover ON big.enrollment (student_id) INCLUDE (grade);
```

```sql
VACUUM ANALYZE big.enrollment;
```

```sql volatile
EXPLAIN (COSTS off)
SELECT avg(grade) FROM big.enrollment WHERE student_id = 77;
```
```output
Aggregate
  ->  Index Only Scan using enrollment_student_cover on enrollment
        Index Cond: (student_id = 77)
```

`Index Only Scan` means that the answer came from the index alone.

### Other index types

| Type | Use |
|------|-----|
| GIN | Many values per row: `jsonb`, arrays, full text |
| GiST | Shapes, ranges, nearest neighbours |
| BRIN | Very large tables stored in the order of the column, such as logs |
| Hash | Equality only |

Full-text search with a GIN index:

```sql
CREATE INDEX course_title_fts ON big.course USING gin (to_tsvector('english', title));
SELECT course_id, title FROM course
WHERE to_tsvector('english', title) @@ websearch_to_tsquery('english', 'statistic OR learn')
ORDER BY course_id;
```
```output
course_id | title
----------+---------------------------
CS340     | Machine Learning
STAT200   | Probability and Statistics
```

The search word *learn* finds *Learning*, because both have the same stem.

### Find slow queries

The extension `pg_stat_statements` counts every kind of query. The values in a
query are replaced by `$1`, `$2`:

```sql volatile
SELECT calls, round(mean_exec_time::numeric, 2) AS mean_ms, left(query, 60) AS query
FROM pg_stat_statements
WHERE query ILIKE '%big.enrollment%'
ORDER BY total_exec_time DESC LIMIT 3;
```
```output
calls | mean_ms | query
------+---------+-------------------------------------------------------------
   16 |  122.47 | COPY big.enrollment FROM '/data/big/enrollments.csv' WITH (F
    7 |   20.12 | ANALYZE big.enrollment
  168 |    0.58 | SELECT student_id, term FROM big.enrollment WHERE course_id
```

### VACUUM, ANALYZE and materialized views

An update in PostgreSQL writes a new version of the row. `VACUUM` frees the
old versions and `ANALYZE` refreshes the statistics. Both run automatically;
run them by hand after a large load.

A *materialized view* stores the result of a query. Reading is fast, and you
decide when it is refreshed:

```sql
CREATE MATERIALIZED VIEW big.course_stats AS
SELECT course_id, count(*) AS n, round(avg(grade), 2) AS mean
FROM big.enrollment GROUP BY course_id;
CREATE UNIQUE INDEX ON big.course_stats (course_id);
REFRESH MATERIALIZED VIEW CONCURRENTLY big.course_stats;
SELECT * FROM big.course_stats ORDER BY mean DESC, course_id LIMIT 3;
```
```output
course_id |   n | mean
----------+-----+-----
MATH380   | 344 | 3.00
CS100     | 330 | 2.99
STAT380   | 348 | 2.99
```

## 5.6 🟩 Advanced SPARQL

### Full-text search

`FILTER regex(...)` tests every value. The `jena-text` module adds a Lucene
index, which you declare in the server configuration before loading data. The
dataset `/text` is set up this way for `:title` and `:name`:

```bash run
curl -fsS -X POST -H 'Content-Type: text/turtle' \
     --data-binary @data/uni.ttl \
     'http://localhost:3030/text/data?default'
```

```sparql
# dataset: text
PREFIX : <http://example.org/uni#>
PREFIX text: <http://jena.apache.org/text#>
SELECT ?c ?title WHERE {
  ?c text:query (:title "data* OR learn*") ;
     :title ?title .
}
ORDER BY ?title
```
```output
c      | title
-------+-----------------
:CS201 | Data Structures
:CS301 | Databases
:CS340 | Machine Learning
```

The command uses `POST`, which adds triples. `PUT` replaces the triples but
leaves the old entries in the text index, so each hit would appear twice. To
start over, remove everything with `DELETE WHERE { ?s ?p ?o }` and load again.

Put the text query first; it provides the starting points for the rest. The
related module `jena-geosparql` adds a spatial index for GeoSPARQL queries.

### Help the optimizer

Three habits cover most cases:

1. Bind early. `VALUES` or a known IRI at the start limits everything after it.
2. Filter close to the pattern that binds the variable, inside the same
   group.
3. Compute a small set in a subquery and join the rest to it.

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT ?name ?mean WHERE {
  { SELECT ?s (AVG(?g) AS ?mean) WHERE { ?e :student ?s ; :grade ?g }
    GROUP BY ?s HAVING (COUNT(*) >= 10) ORDER BY DESC(?mean) ?s LIMIT 3 }
  ?s :name ?name .
}
ORDER BY DESC(?mean)
```
```output
name       |  mean
-----------+------
Iris Lopez | 3.618
Tara Okoye | 3.555
Sven Ito   | 3.529
```

The names are looked up for three students, not for two thousand.

A file named `none.opt` in the database folder switches reordering off, and
`fixed.opt` selects the simple rules. This is useful when you want your own
order. To see the plan of a query in the server log, set the context symbol
`arq:logExec` to `"info"` in the configuration.

### Inference has a price

A reasoner derives new triples, for example that a graduate course is a
course. Some rules run when data is loaded, others when you ask. The dataset
`/inf` applies the RDFS rules:

```sparql
# dataset: inf
PREFIX : <http://example.org/uni#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
INSERT DATA {
  :GraduateCourse rdfs:subClassOf :Course .
  :CS601 a :GraduateCourse ; :title "Advanced Databases" .
}
```

```sparql
# dataset: inf
PREFIX : <http://example.org/uni#>
SELECT ?c ?title WHERE { ?c a :Course ; :title ?title }
```
```output
c      | title
-------+-------------------
:CS601 | Advanced Databases
```

Nobody stated that `:CS601` is a `:Course`. For large data, derive the triples
once, store them, and query the plain graph. The Jena command `infer` does
this for RDFS.

## 5.7 🟧 Advanced Cypher

### Composite, relationship and full-text indexes

```cypher
CREATE INDEX big_student_program_year IF NOT EXISTS
FOR (s:BigStudent) ON (s.program, s.startYear);
CREATE INDEX big_took_term IF NOT EXISTS
FOR ()-[e:TOOK]-() ON (e.term);
CREATE FULLTEXT INDEX course_text IF NOT EXISTS
FOR (c:Course) ON EACH [c.title];
CALL db.awaitIndexes();
```

A composite index needs a condition on every property. A full-text index is
asked through a procedure and returns a score:

```cypher
CALL db.index.fulltext.queryNodes('course_text', 'data* OR learning') YIELD node, score
RETURN node.id AS id, node.title AS title ORDER BY id;
```
```output
id    | title
------+-----------------
CS201 | Data Structures
CS301 | Databases
CS340 | Machine Learning
```

### Vector indexes

A vector index finds the nodes whose vectors are closest to a given one. The
vectors normally come from an embedding model. Here are tiny ones with three
numbers (programming, mathematics, data):

```cypher
UNWIND [['CS101', [1.0, 0.1, 0.1]], ['CS301', [0.5, 0.1, 1.0]],
        ['CS340', [0.6, 0.7, 0.8]], ['MATH210', [0.1, 1.0, 0.1]]] AS r
MATCH (c:Course {id: r[0]}) SET c.embedding = r[1];
CREATE VECTOR INDEX course_vec IF NOT EXISTS FOR (c:Course) ON c.embedding
OPTIONS {indexConfig: {`vector.dimensions`: 3, `vector.similarity_function`: 'cosine'}};
CALL db.awaitIndexes();
```

```cypher
CALL db.index.vector.queryNodes('course_vec', 2, [0.4, 0.2, 0.9]) YIELD node, score
RETURN node.id AS id, node.title AS title, round(score, 3) AS score;
```
```output
id    | title            | score
------+------------------+------
CS301 | Databases        | 0.996
CS340 | Machine Learning | 0.948
```

### Hints

If the planner starts from the wrong side, `USING INDEX` forces the starting
point. Check first that the statistics and indexes are right:

```cypher volatile
PROFILE
MATCH (s:BigStudent)-[e:TOOK]->(c:BigCourse {id: 'CS220'})
USING INDEX s:BigStudent(program, startYear)
WHERE s.program = 'Statistics' AND s.startYear = 2023
RETURN count(e);
```
```output
ProduceResults  rows=1 dbHits=0   `count(e)`
  EagerAggregation  rows=1 dbHits=0   count(e) AS `count(e)`
    Expand(Into)  rows=21 dbHits=127   (s)-[e:TOOK]->(c)
      CartesianProduct  rows=106 dbHits=0
        NodeUniqueIndexSeek  rows=1 dbHits=2   UNIQUE c:BigCourse(id) WHERE id = $autostring_0
        NodeIndexSeek  rows=106 dbHits=107   RANGE INDEX s:BigStudent(program, startYear) WHERE program = $autostring_1 AND startYear = $autoint_2
```

### Runtimes

| Runtime | Notes |
|---------|-------|
| Slotted | Row by row; used by the Community Edition |
| Pipelined | Batches; the default of the Enterprise Edition |
| Parallel | Several threads for one large analytical query; Enterprise Edition |

Choose one with a prefix such as `CYPHER runtime = parallel`. The Community
Edition accepts the prefix but still uses the slotted runtime.

## Exercises

1. Look at the plan of a query that finds all enrollments of the term
   `2023-01` in the big data set. How many rows are read, and how many are
   returned?
2. Find the students of the big data set whose name starts with `Ada`. Which
   index helps, if any?
3. Write a query with an accidental cartesian product and compare its plan
   with the corrected version.

Solutions are in [appendix B](10-solutions.md).
