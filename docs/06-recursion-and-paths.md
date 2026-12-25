---
title: "6. Recursion and paths"
description: "Common table expressions, property paths and path patterns for questions about connections."
weight: 7
---

# 6. Recursion, paths and graph questions

**Notebooks:** `python/06-recursion-and-paths.ipynb`, `julia/06-recursion-and-paths.ipynb`

What must you take before the capstone project? The answer needs a chain of
prerequisites of unknown length.

```mermaid
flowchart RL
    CS490 --> CS340
    CS490 --> CS450
    CS450 --> CS301
    CS301 --> CS201
    CS340 --> CS201
    CS340 --> MATH210
    CS340 --> STAT200
    CS201 --> CS101
    MATH210 --> MATH101
    STAT200 --> MATH101
    STAT310 --> STAT200
    STAT310 --> MATH210
```

An arrow means *requires*.

## 6.1 🟦 SQL core

**Goal.** Give names to steps, so that a long query stays readable.

A *common table expression* (CTE) is a named subquery at the start of a
statement. Later parts use it like a table:

```sql
WITH finished AS (
    SELECT student_id, course_id, grade
    FROM enrollment WHERE grade IS NOT NULL
), summary AS (
    SELECT student_id, count(*) AS courses, round(avg(grade), 2) AS mean
    FROM finished GROUP BY student_id
)
SELECT s.name, courses, mean
FROM summary JOIN student s USING (student_id)
WHERE courses >= 3
ORDER BY mean DESC;
```
```output
name         | courses | mean
-------------+---------+-----
Farah Haddad |       4 | 3.75
Amara Osei   |       5 | 3.68
Hana Sato    |       3 | 3.53
Ben Carter   |       4 | 2.83
```

A *view* is a stored CTE with a permanent name. It holds the query, not the
data:

```sql
CREATE VIEW prerequisite_titles AS
SELECT p.course_id, c.title AS course, p.prereq_id, q.title AS prereq
FROM prerequisite p
JOIN course c ON c.course_id = p.course_id
JOIN course q ON q.course_id = p.prereq_id;

SELECT course, prereq FROM prerequisite_titles
WHERE course_id = 'CS490' ORDER BY prereq;
```
```output
course           | prereq
-----------------+-----------------
Capstone Project | Knowledge Graphs
Capstone Project | Machine Learning
```

A fixed number of steps needs one join per step. The prerequisites of the
prerequisites:

```sql
SELECT DISTINCT p2.prereq_id
FROM prerequisite p1
JOIN prerequisite p2 ON p2.course_id = p1.prereq_id
WHERE p1.course_id = 'CS490'
ORDER BY p2.prereq_id;
```
```output
prereq_id
---------
CS201
CS301
MATH210
STAT200
```

For an unknown number of steps you need `WITH RECURSIVE`, which is part of
[section 6.5](06-recursion-and-paths.md) and short enough to read now.

> **Portable or specific?** CTEs and views are standard. PostgreSQL merges a
> simple CTE into the main query; write `AS MATERIALIZED` to compute it once
> and separately.

## 6.2 🟩 SPARQL core

**Goal.** Follow a predicate any number of times.

A plus sign after a predicate means *one or more steps*:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?id ?title WHERE {
  :CS490 :requires+ ?id .
  ?id :title ?title .
}
ORDER BY ?id
```
```output
id       | title
---------+----------------------------
:CS101   | Introduction to Programming
:CS201   | Data Structures
:CS301   | Databases
:CS340   | Machine Learning
:CS450   | Knowledge Graphs
:MATH101 | Calculus I
:MATH210 | Linear Algebra
:STAT200 | Probability and Statistics
```

Each course appears once, although several routes lead to `MATH101`. The path
also works backwards. What does Calculus open up?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?id WHERE { ?id :requires+ :MATH101 } ORDER BY ?id
```
```output
id
--------
:CS340
:CS490
:MATH210
:STAT200
:STAT310
```

### Class hierarchies

`*` means *zero or more steps*. The most common use is a class with all its
subclasses:

```sparql
PREFIX : <http://example.org/uni#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
INSERT DATA {
  :Seminar rdfs:subClassOf :GraduateCourse .
  :GraduateCourse rdfs:subClassOf :Course .
  :CS610 a :Seminar ; :title "Reading Group: Query Languages" .
}
```

```sparql
PREFIX : <http://example.org/uni#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?c ?class WHERE {
  ?c a ?class .
  ?class rdfs:subClassOf* :GraduateCourse .
}
```
```output
c      | class
-------+---------
:CS610 | :Seminar
```

> **Portable or specific?** Property paths are standard SPARQL 1.1. A path of
> limited length, `:requires{1,3}`, is an extension of Jena. The portable form
> `:requires/:requires?/:requires?` returns a target once per route, so add
> `DISTINCT`.

## 6.3 🟧 Cypher core

**Goal.** Match paths of variable length and look inside them.

`*` after a relationship type repeats it, and `*1..5` sets limits:

```cypher
MATCH (:Course {id: 'CS490'})-[:REQUIRES*]->(p:Course)
RETURN DISTINCT p.id AS id, p.title AS title
ORDER BY id;
```
```output
id      | title
--------+----------------------------
CS101   | Introduction to Programming
CS201   | Data Structures
CS301   | Databases
CS340   | Machine Learning
CS450   | Knowledge Graphs
MATH101 | Calculus I
MATH210 | Linear Algebra
STAT200 | Probability and Statistics
```

Without `DISTINCT`, a course appears once for every route that leads to it.

A variable in front of the pattern holds the whole path. `nodes(p)`,
`relationships(p)` and `length(p)` take it apart:

```cypher
MATCH p = (:Course {id: 'CS490'})-[:REQUIRES*1..5]->(:Course {id: 'CS101'})
RETURN [c IN nodes(p) | c.id] AS route, length(p) AS steps
ORDER BY steps;
```
```output
route                               | steps
------------------------------------+------
[CS490, CS340, CS201, CS101]        |     3
[CS490, CS450, CS301, CS201, CS101] |     4
```

Always set a type and, on large graphs, an upper limit. The number of routes
can grow exponentially with the length.

> **Portable or specific?** `-[:REQUIRES*1..5]->` is openCypher. The GQL
> standard writes the same as `-[:REQUIRES]->{1,5}`, which Neo4j accepts too
> and recommends for new code.

## 6.4 ⚖️ Similarities and differences

*All direct and indirect prerequisites of CS490:*

```sql
WITH RECURSIVE needed AS (
  SELECT prereq_id FROM prerequisite
  WHERE course_id = 'CS490'
  UNION
  SELECT p.prereq_id
  FROM needed n
  JOIN prerequisite p
    ON p.course_id = n.prereq_id
)
SELECT prereq_id FROM needed
ORDER BY prereq_id;
```
```output
prereq_id
---------
CS101
CS201
CS301
CS340
CS450
MATH101
MATH210
STAT200
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?prereq WHERE {
  :CS490 :requires+ ?prereq
}
ORDER BY ?prereq
```
```output
prereq
--------
:CS101
:CS201
:CS301
:CS340
:CS450
:MATH101
:MATH210
:STAT200
```
```cypher
MATCH (:Course {id: 'CS490'})
      -[:REQUIRES]->+(p)
RETURN DISTINCT p.id AS prereq
ORDER BY prereq;
```
```output
prereq
-------
CS101
CS201
CS301
CS340
CS450
MATH101
MATH210
STAT200
```

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| Notation | `WITH RECURSIVE` | `:requires+` | `-[:REQUIRES]->+` |
| Stops at a cycle? | With `UNION`, or with `CYCLE` | Yes, always | Yes, no relationship is used twice in a path |
| What do you get? | Any columns you compute | End points only | Whole paths |
| One result per route or per target? | Your choice | Per target | Per route; `DISTINCT` for targets |
| Limit the length | Count steps in a column | Write out the steps | `{1,5}` |
| Shortest path | Recursion with a depth column | Not available | `SHORTEST 1` |
| Weighted path | Recursion with a sum; slow | Not available | Graph Data Science library |

**Performance.** A recursive query in SQL joins once per level, and an index
on `prerequisite(course_id)` keeps this fast. SPARQL visits every target once,
so its work grows with the number of targets. Cypher counts routes unless you
ask for reachability or a shortest path. On a densely connected graph that is
the expensive choice.

## 6.5 🟦 Advanced SQL

### How WITH RECURSIVE works

The first part gives the starting rows. The second part runs again and again,
each time on the rows that were new in the last round, until nothing new
appears:

```sql
WITH RECURSIVE chain AS (
    SELECT prereq_id, 1 AS depth, ARRAY['CS490', prereq_id] AS route
    FROM prerequisite WHERE course_id = 'CS490'
    UNION ALL
    SELECT p.prereq_id, c.depth + 1, c.route || p.prereq_id
    FROM chain c JOIN prerequisite p ON p.course_id = c.prereq_id
)
SELECT depth, route FROM chain
WHERE prereq_id = 'MATH101' ORDER BY depth, route;
```
```output
depth | route
------+---------------------------------
    3 | [CS490, CS340, MATH210, MATH101]
    3 | [CS490, CS340, STAT200, MATH101]
```

`UNION ALL` keeps every route. `UNION` removes duplicate rows and so stops at
cycles, but only if the rows are really equal: a depth column makes them
different again.

### Cycles and search order

Suppose somebody enters that CS101 requires CS301. `CYCLE` detects the loop
and marks the row where it closes. `SEARCH` gives a column for sorting depth
first or breadth first:

```sql
BEGIN;
INSERT INTO prerequisite VALUES ('CS101', 'CS301');
WITH RECURSIVE chain AS (
    SELECT course_id, prereq_id FROM prerequisite WHERE course_id = 'CS301'
    UNION ALL
    SELECT p.course_id, p.prereq_id
    FROM chain c JOIN prerequisite p ON p.course_id = c.prereq_id
) SEARCH DEPTH FIRST BY prereq_id SET sort_key
  CYCLE prereq_id SET is_cycle USING path
SELECT course_id, prereq_id, is_cycle FROM chain ORDER BY sort_key;
```
```output
course_id | prereq_id | is_cycle
----------+-----------+---------
CS301     | CS201     |    false
CS201     | CS101     |    false
CS101     | CS301     |    false
CS301     | CS201     |     true
```

```sql
ROLLBACK;
```

### Trees with ltree

If your data is a tree, the extension `ltree` stores the whole path in a
column and can index it. No recursion is needed:

```sql
CREATE EXTENSION IF NOT EXISTS ltree SCHEMA public;
CREATE TABLE topic (path ltree PRIMARY KEY);
CREATE INDEX topic_gist ON topic USING gist (path);
INSERT INTO topic VALUES ('science'), ('science.cs'), ('science.cs.databases'),
    ('science.cs.databases.graph'), ('science.math'), ('science.math.algebra');
SELECT path, nlevel(path) AS level FROM topic WHERE path <@ 'science.cs' ORDER BY path;
```
```output
path                       | level
---------------------------+------
science.cs                 |     2
science.cs.databases       |     3
science.cs.databases.graph |     4
```

## 6.6 🟩 Advanced SPARQL

### What property paths cannot do

A path with `+` or `*` tells you *that* two things are connected. It returns
neither the route nor its length, and it yields each target once. A path with
fixed steps, such as `:requires/:requires`, is an ordinary join and can return
duplicates.

### Get the steps back

To see the edges on all routes from A to B, ask for the edges that lie
between them:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?from ?to WHERE {
  :CS490 :requires* ?from .
  ?from  :requires  ?to .
  ?to    :requires* :CS101 .
}
ORDER BY ?from ?to
```
```output
from   | to
-------+-------
:CS201 | :CS101
:CS301 | :CS201
:CS340 | :CS201
:CS450 | :CS301
:CS490 | :CS340
:CS490 | :CS450
```

A program can assemble the routes from this list; the notebooks do that. For
the distance, count the nodes in between. This works when the graph is a
simple chain and gives an upper bound otherwise:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?to (COUNT(?mid) AS ?nodes_on_the_way) WHERE {
  :CS301 :requires+ ?mid .
  ?mid   :requires* ?to .
}
GROUP BY ?to ORDER BY ?nodes_on_the_way
```
```output
to     | nodes_on_the_way
-------+-----------------
:CS201 |                1
:CS101 |                2
```

### Let rules do the work

Jena can derive triples with your own rules. This rule file makes a new,
transitive predicate. A Fuseki configuration refers to it with `ja:rulesFrom`:

```text
@prefix : <http://example.org/uni#>.
[direct: (?a :requires ?b) -> (?a :needs ?b)]
[chain:  (?a :requires ?b), (?b :needs ?c) -> (?a :needs ?c)]
```

The standard way is to declare the predicate as `owl:TransitiveProperty` and
use an OWL reasoner. In both cases queries become simple, `?a :needs ?b`, and
you pay when the data changes. The same result without a reasoner is one
update:

```sparql
PREFIX : <http://example.org/uni#>
INSERT { ?a :needs ?b } WHERE { ?a :requires+ ?b }
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?a (COUNT(?b) AS ?needs) WHERE { ?a :needs ?b }
GROUP BY ?a ORDER BY DESC(?needs) ?a LIMIT 4
```
```output
a        | needs
---------+------
:CS490   |     8
:CS340   |     5
:CS450   |     3
:STAT310 |     3
```

## 6.7 🟧 Advanced Cypher

### Shortest paths

```cypher
MATCH p = ALL SHORTEST
  (:Course {id: 'CS490'})-[:REQUIRES]->+(:Course {id: 'MATH101'})
RETURN [c IN nodes(p) | c.id] AS route
ORDER BY route;
```
```output
route
--------------------------------
[CS490, CS340, MATH210, MATH101]
[CS490, CS340, STAT200, MATH101]
```

Two people are connected if they shared a course. The direction is left out,
so the pattern walks from student to course and back:

```cypher
MATCH p = SHORTEST 1
  (:Student {name: 'Diego Ramos'})-[:ENROLLED_IN]-+(:Student {name: 'Elif Kaya'})
RETURN length(p) / 2 AS handshakes,
       [n IN nodes(p) WHERE n:Student | n.name][0] AS first,
       [n IN nodes(p) WHERE n:Student | n.name][-1] AS last;
```
```output
handshakes | first       | last
-----------+-------------+----------
         2 | Diego Ramos | Elif Kaya
```

### Conditions inside a repeated pattern

In a quantified pattern, variables become lists with one entry per step. You
can filter each step and compute over all of them:

```cypher
MATCH (start:Course {id: 'CS490'})
      ((a)-[:REQUIRES]->(b) WHERE b.credits >= 3){1,4}
      (last:Course)
WHERE NOT (last)-[:REQUIRES]->()
RETURN last.id AS first_course,
       [x IN b | x.id] AS steps,
       reduce(c = 0, x IN b | c + x.credits) AS credits
ORDER BY credits DESC, steps LIMIT 4;
```
```output
first_course | steps                        | credits
-------------+------------------------------+--------
CS101        | [CS450, CS301, CS201, CS101] |      14
CS101        | [CS340, CS201, CS101]        |      11
MATH101      | [CS340, MATH210, MATH101]    |      10
MATH101      | [CS340, STAT200, MATH101]    |      10
```

### Graph Data Science

The GDS library runs graph algorithms on a copy of the graph in memory. First
*project* the part you need, then call algorithms on it, then drop it:

```cypher
MATCH (a:Course)-[r:REQUIRES]->(b:Course)
RETURN gds.graph.project('prereqs', a, b,
  {relationshipProperties: {credits: toFloat(b.credits)}}) AS g;

CALL gds.pageRank.stream('prereqs') YIELD nodeId, score
RETURN gds.util.asNode(nodeId).id AS course, round(score, 2) AS score
ORDER BY score DESC, course LIMIT 4;
```
```output
course  | score
--------+------
MATH101 |  0.62
CS101   |  0.57
CS201   |  0.49
CS301   |  0.33
```

PageRank is high for courses that many important courses build on. A weighted
shortest path uses the property from the projection, here the fewest credits
on the way from CS490 to CS101:

```cypher
MATCH (a:Course {id: 'CS490'}), (b:Course {id: 'CS101'})
CALL gds.shortestPath.dijkstra.stream('prereqs',
  {sourceNode: a, targetNode: b, relationshipWeightProperty: 'credits'})
YIELD totalCost, nodeIds
RETURN totalCost AS credits, [n IN nodeIds | gds.util.asNode(n).id] AS route;
```
```output
credits | route
--------+-----------------------------
     11 | [CS490, CS340, CS201, CS101]
```

| Task | Procedures |
|------|------------|
| Importance | `gds.pageRank`, `gds.betweenness`, `gds.degree` |
| Communities | `gds.louvain`, `gds.wcc`, `gds.labelPropagation` |
| Paths | `gds.shortestPath.dijkstra`, `gds.allShortestPaths` |
| Similarity | `gds.nodeSimilarity`, `gds.knn` |

```cypher
CALL gds.graph.drop('prereqs') YIELD graphName RETURN graphName;
```
```output
graphName
---------
prereqs
```

## Exercises

1. Which courses can you take *after* MATH101, directly or indirectly?
2. Which courses are in the prerequisite chain of both CS490 and STAT310?
3. How many steps is the longest chain that starts at CS490? In SPARQL,
   explain what is missing and how a program could help.
4. For Chen Li, list the courses whose prerequisites Chen has all finished,
   and that Chen has not taken yet.

Solutions are in [appendix B](10-solutions.md).
