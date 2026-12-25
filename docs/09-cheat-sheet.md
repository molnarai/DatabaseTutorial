---
title: "A. Cheat sheet"
description: "Common tasks in SQL, SPARQL and Cypher in one table each."
weight: 10
---

# A. Cheat sheet

Every SPARQL example assumes `PREFIX : <http://example.org/uni#>`.

## A.1 Define and load

| Task | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Define structure | `CREATE TABLE t (id int PRIMARY KEY)` | Not needed | Not needed |
| Unique key | `PRIMARY KEY`, `UNIQUE` | The IRI itself | `CREATE CONSTRAINT FOR (n:T) REQUIRE n.id IS UNIQUE` |
| Load a file | `COPY t FROM '/f.csv' WITH (FORMAT csv, HEADER)` | `PUT` to `/data`, `LOAD <http://...>` | `LOAD CSV WITH HEADERS FROM 'file:///f.csv' AS row` |
| Remove everything | `TRUNCATE t` | `CLEAR ALL` | `MATCH (n) DETACH DELETE n` |

## A.2 Change

| Task | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Insert | `INSERT INTO t VALUES (...)` | `INSERT DATA { :x :p 1 }` | `CREATE (:T {id: 1})` |
| Link two things | Insert the key of the other row | `INSERT DATA { :x :knows :y }` | `MATCH (a), (b) CREATE (a)-[:KNOWS]->(b)` |
| Change a value | `UPDATE t SET a = 1 WHERE ...` | `DELETE { ?x :a ?o } INSERT { ?x :a 1 } WHERE { ... }` | `MATCH ... SET n.a = 1` |
| Insert or update | `ON CONFLICT ... DO UPDATE` | Same, with `OPTIONAL { ?x :a ?o }` | `MERGE ... ON CREATE SET ... ON MATCH SET ...` |
| Delete | `DELETE FROM t WHERE ...` | `DELETE WHERE { :x ?p ?o }` | `MATCH ... DETACH DELETE n` |

## A.3 Ask

| Task | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Choose | `SELECT a FROM t` | `SELECT ?a WHERE { ?x :a ?a }` | `MATCH (n:T) RETURN n.a` |
| Filter | `WHERE a > 1` | `FILTER (?a > 1)` | `WHERE n.a > 1` |
| Join | `JOIN u ON u.id = t.uid` | Repeat the variable | `(t)-[:HAS]->(u)` |
| Optional part | `LEFT JOIN` | `OPTIONAL { }` | `OPTIONAL MATCH` |
| Does not exist | `NOT EXISTS (SELECT ...)` | `FILTER NOT EXISTS { }` | `NOT EXISTS { }` |
| Missing value | `a IS NULL` | `!BOUND(?a)` | `n.a IS NULL` |
| Contains text | `a ILIKE '%x%'` | `CONTAINS(LCASE(?a), "x")` | `toLower(n.a) CONTAINS 'x'` |
| Inline table | `(VALUES (1), (2)) AS v(x)` | `VALUES ?x { 1 2 }` | `UNWIND [1, 2] AS x` |
| Condition | `CASE WHEN ... THEN ... END` | `IF(cond, a, b)` | `CASE WHEN ... THEN ... END` |
| Default value | `coalesce(a, 0)` | `COALESCE(?a, 0)` | `coalesce(n.a, 0)` |
| Sort and cut | `ORDER BY a DESC LIMIT 5` | `ORDER BY DESC(?a) LIMIT 5` | `ORDER BY n.a DESC LIMIT 5` |

## A.4 Aggregate

| Task | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Count per group | `SELECT a, count(*) ... GROUP BY a` | `SELECT ?a (COUNT(*) AS ?n) ... GROUP BY ?a` | `RETURN n.a, count(*)` |
| Filter groups | `HAVING count(*) > 1` | `HAVING (COUNT(*) > 1)` | `WITH n.a AS a, count(*) AS c WHERE c > 1` |
| Values as a list | `array_agg(b)` | `GROUP_CONCAT(?b; separator=",")` | `collect(n.b)` |
| Rank | `rank() OVER (ORDER BY a)` | Count the better ones | `collect`, then `UNWIND range(...)` |

## A.5 Paths

| Task | SQL | SPARQL | Cypher |
|------|-----|--------|--------|
| Two steps | Two joins | `?x :p/:p ?y` | `(x)-[:P]->()-[:P]->(y)` |
| Any number of steps | `WITH RECURSIVE` | `?x :p+ ?y` | `(x)-[:P]->+(y)` |
| One to three steps | Depth column | `?x :p/:p?/:p? ?y` | `(x)-[:P]->{1,3}(y)` |
| Shortest path | Recursion with depth | Not available | `SHORTEST 1 (x)-[:P]->+(y)` |
| Show the plan | `EXPLAIN ANALYZE` | `arq --explain` | `PROFILE` |
