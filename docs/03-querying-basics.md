---
title: "3. Querying basics"
description: "Select, filter, sort, join and match patterns; ten questions answered in SQL, SPARQL and Cypher."
weight: 4
---

# 3. Querying basics: select, filter, sort

**Notebooks:** `python/03-querying-basics.ipynb`, `julia/03-querying-basics.ipynb`

## 3.1 🟦 SQL core

**Goal.** Ask questions about one table, then about several.

### One table

```sql
SELECT course_id, title, credits
FROM course
WHERE dept = 'CS' AND credits >= 3
ORDER BY credits DESC, course_id
LIMIT 4;
```
```output
course_id | title                       | credits
----------+-----------------------------+--------
CS101     | Introduction to Programming |       4
CS201     | Data Structures             |       4
CS301     | Databases                   |       3
CS340     | Machine Learning            |       3
```

`FROM` names the table, `WHERE` keeps rows, `SELECT` chooses columns, `ORDER
BY` sorts and `LIMIT` cuts. `OFFSET 4` would skip the first four rows. Without
`ORDER BY` the order is undefined, even if it looks stable.

| Condition | Example |
|-----------|---------|
| List of values | `dept IN ('CS', 'STAT')` |
| Range, both ends included | `credits BETWEEN 2 AND 3` |
| Text pattern | `title LIKE 'Data%'`, `title ILIKE '%analysis%'` (ignores case) |
| Combine | `AND`, `OR`, `NOT`, with brackets |

`DISTINCT` removes duplicate rows from the result:

```sql
SELECT DISTINCT dept FROM course ORDER BY dept;
```
```output
dept
----
CS
MATH
STAT
```

### NULL

`NULL` means that a value is unknown or missing. A comparison with `NULL` is
neither true nor false but *unknown*, and `WHERE` keeps only true rows. So
`= NULL` never matches:

```sql
SELECT count(*) FILTER (WHERE email = NULL)  AS equals_null,
       count(*) FILTER (WHERE email IS NULL) AS is_null
FROM student;
```
```output
equals_null | is_null
------------+--------
          0 |       2
```

Use `IS NULL` and `IS NOT NULL`. `coalesce(email, 'none')` replaces a null.

### Several tables

A join combines rows whose values match:

```sql
SELECT s.name, e.term, e.grade
FROM enrollment e
JOIN student s ON s.student_id = e.student_id
WHERE e.course_id = 'CS301'
ORDER BY e.grade DESC;
```
```output
name       | term    | grade
-----------+---------+------
Hana Sato  | 2024-08 |   4.0
Amara Osei | 2024-08 |   3.7
Ben Carter | 2024-08 |   3.3
```

An inner join drops rows without a partner. `LEFT JOIN` keeps every row of the
left table and fills the gaps with nulls. CS490 has no instructor and appears
only here:

```sql
SELECT c.course_id, i.name AS instructor
FROM course c
LEFT JOIN instructor i ON i.instructor_id = c.instructor_id
WHERE c.course_id LIKE 'CS4%'
ORDER BY c.course_id;
```
```output
course_id | instructor
----------+-----------
CS450     | Kavya Rao
CS490     |
```

> **Portable or specific?** `LIMIT` and `ILIKE` are not standard SQL. The
> standard form is `FETCH FIRST 4 ROWS ONLY`, which PostgreSQL also accepts.

## 3.2 🟩 SPARQL core

**Goal.** Describe a pattern of triples with variables and read the matches.

### Basic graph patterns

A query looks like the data, with variables in place of the unknown parts. A
variable that appears twice must have the same value in both places, and this
is how SPARQL joins:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?term ?grade
WHERE {
  ?e :course  :CS301 ;
     :student ?s ;
     :term    ?term ;
     :grade   ?grade .
  ?s :name    ?name .
}
ORDER BY DESC(?grade)
```
```output
name       | term    | grade
-----------+---------+------
Hana Sato  | 2024-08 |   4.0
Amara Osei | 2024-08 |   3.7
Ben Carter | 2024-08 |   3.3
```

### Filter

`FILTER` keeps matches for which an expression is true:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?title ?credits
WHERE {
  ?c a :Course ; :title ?title ;
     :dept ?dept ; :credits ?credits .
  FILTER (?dept = "CS" && ?credits >= 3)
}
ORDER BY DESC(?credits) ?c
LIMIT 4
```
```output
c      | title                       | credits
-------+-----------------------------+--------
:CS101 | Introduction to Programming |       4
:CS201 | Data Structures             |       4
:CS301 | Databases                   |       3
:CS340 | Machine Learning            |       3
```

| Condition | Example |
|-----------|---------|
| List of values | `FILTER (?dept IN ("CS", "STAT"))` |
| Text | `CONTAINS(?t, "Data")`, `STRSTARTS(?t, "Data")` |
| Regular expression | `regex(?t, "analysis", "i")` (ignores case) |
| Is there a value? | `BOUND(?mail)` |
| Combine | `&&`, `\|\|`, `!` |

`LIMIT`, `OFFSET` and `SELECT DISTINCT` work as you would expect. `BIND`
computes a value and gives it a name:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?years WHERE {
  ?s a :Student ; :name ?name ; :startYear ?y .
  BIND (2025 - ?y AS ?years)
  FILTER (?years >= 2)
}
ORDER BY ?name
```
```output
name         | years
-------------+------
Amara Osei   |     2
Ben Carter   |     2
Farah Haddad |     2
Hana Sato    |     2
```

### Optional parts

A pattern must match completely. A student without an `:email` triple would
drop out of the result. `OPTIONAL` keeps the student and leaves the variable
*unbound*:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?email WHERE {
  ?s a :Student ; :name ?name ; :program "Data Science" .
  OPTIONAL { ?s :email ?email }
}
ORDER BY ?name
```
```output
name         | email
-------------+------------------
Amara Osei   | amara@uni.example
Chen Li      |
Farah Haddad |
```

### Other forms of query

| Form | Result |
|------|--------|
| `SELECT` | A table of bindings |
| `ASK` | True or false |
| `CONSTRUCT` | A new graph, built from a template |
| `DESCRIBE` | Triples about a thing; the server decides which |

```sparql
PREFIX : <http://example.org/uni#>
ASK { ?c a :Course . FILTER NOT EXISTS { ?c :taughtBy ?i } }
```
```output
true
```

`CONSTRUCT` turns one shape of data into another. Here the enrollment nodes
become direct links:

```sparql volatile
PREFIX : <http://example.org/uni#>
CONSTRUCT { ?s :took ?c }
WHERE     { ?e :student ?s ; :course ?c ; :term "2024-08" ; :grade ?g . FILTER (?g >= 3.7) }
```
```output
PREFIX :    <http://example.org/uni#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

:s8     :took   :CS301 .

:s3     :took   :MATH101 , :CS101 .

:s1     :took   :CS301 .
```

> **Portable or specific?** All queries here are standard SPARQL 1.1. The web
> interface of Fuseki, and which triples `DESCRIBE` returns, are specific.

## 3.3 🟧 Cypher core

**Goal.** Draw a pattern, filter the matches and return values.

### Match nodes

```cypher
MATCH (c:Course)
WHERE c.dept = 'CS' AND c.credits >= 3
RETURN c.id AS id, c.title AS title, c.credits AS credits
ORDER BY credits DESC, id
LIMIT 4;
```
```output
id    | title                       | credits
------+-----------------------------+--------
CS101 | Introduction to Programming |       4
CS201 | Data Structures             |       4
CS301 | Databases                   |       3
CS340 | Machine Learning            |       3
```

`MATCH` draws the pattern, `WHERE` filters, `RETURN` chooses values. `SKIP 4`
skips rows, and `RETURN DISTINCT` removes duplicates.

| Condition | Example |
|-----------|---------|
| Equality, short form | `(c:Course {dept: 'CS'})` |
| List of values | `c.dept IN ['CS', 'STAT']` |
| Text | `c.title STARTS WITH 'Data'`, `CONTAINS`, `ENDS WITH` |
| Regular expression | `c.title =~ '(?i).*analysis.*'` |
| Combine | `AND`, `OR`, `NOT`, `XOR` |

### Match relationships

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course {id: 'CS301'})
RETURN s.name AS name, e.term AS term, e.grade AS grade
ORDER BY grade DESC, name;
```
```output
name       | term    | grade
-----------+---------+------
Hana Sato  | 2024-08 |     4
Amara Osei | 2024-08 |   3.7
Ben Carter | 2024-08 |   3.3
```

Leave out the arrow head, `(a)-[:REQUIRES]-(b)`, to match either direction. A
pattern can continue over several steps. Who shares a course with Ben?

```cypher
MATCH (:Student {name: 'Ben Carter'})-[:ENROLLED_IN]->(c)<-[:ENROLLED_IN]-(other)
WITH other, c ORDER BY c.id
RETURN other.name AS name, collect(c.id) AS shared
ORDER BY size(shared) DESC, name;
```
```output
name         | shared
-------------+-------------------------------
Amara Osei   | [CS101, CS201, CS301, MATH101]
Hana Sato    | [CS101, CS201, CS301, CS450]
Chen Li      | [CS101, CS201, MATH101]
Elif Kaya    | [CS101, CS201]
Diego Ramos  | [MATH101]
Farah Haddad | [MATH101]
```

### Missing properties and optional patterns

A property that does not exist reads as `null`. As in SQL, use `IS NULL`,
because `= null` is never true. `OPTIONAL MATCH` keeps the row when the
pattern has no match:

```cypher
MATCH (c:Course) WHERE c.id STARTS WITH 'CS4'
OPTIONAL MATCH (i:Instructor)-[:TEACHES]->(c)
RETURN c.id AS course, i.name AS instructor
ORDER BY course;
```
```output
course | instructor
-------+-----------
CS450  | Kavya Rao
CS490  |
```

### Steps with WITH

`WITH` passes results from one part of a query to the next, like a pipe. You
can filter, sort or limit in the middle:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(:Course)
WITH s, count(e) AS courses
WHERE courses >= 5
RETURN s.name AS name, courses
ORDER BY courses DESC, name;
```
```output
name       | courses
-----------+--------
Amara Osei |       6
Ben Carter |       5
```

### A first look at longer paths

`*1..2` follows a relationship once or twice. [Chapter
6](06-recursion-and-paths.md) covers paths in depth.

```cypher
MATCH (:Course {id: 'CS450'})-[:REQUIRES*1..2]->(p)
RETURN p.id AS id, p.title AS title;
```
```output
id    | title
------+----------------
CS301 | Databases
CS201 | Data Structures
```

> **Portable or specific?** This section is openCypher, and the ISO standard
> GQL uses the same patterns. `=~` uses the regular expressions of Java.

## 3.4 ⚖️ Similarities and differences

| Topic | SQL | SPARQL | Cypher |
|-------|-----|--------|--------|
| Basic idea | Join tables on equal values | Match triple patterns | Match a drawn path |
| Missing value | `NULL` | Unbound variable | `null` |
| Keep rows without a partner | `LEFT JOIN` | `OPTIONAL` | `OPTIONAL MATCH` |
| Test for missing | `IS NULL` | `!BOUND(?x)`, `FILTER NOT EXISTS` | `IS NULL` |
| Comparison with a missing value | Unknown, row dropped | Error, row dropped | `null`, row dropped |
| Result | Rows | Bindings (or a graph, or true/false) | Records, which may hold nodes, lists and paths |
| Duplicates | Kept, `DISTINCT` removes them | Kept, `DISTINCT` removes them | Kept, `DISTINCT` removes them |

One difference is easy to miss. In one Cypher `MATCH`, a relationship is used
at most once. SQL and SPARQL have no such rule, so a student counts as their
own classmate until you exclude it (question 5).

### Ten questions in all languages

**1. Which courses does the statistics department offer?**

```sql
SELECT course_id, title
FROM course
WHERE dept = 'STAT'
ORDER BY course_id;
```
```output
course_id | title
----------+---------------------------
STAT200   | Probability and Statistics
STAT310   | Regression Analysis
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?title WHERE {
  ?c :dept "STAT" ; :title ?title .
} ORDER BY ?c
```
```output
c        | title
---------+---------------------------
:STAT200 | Probability and Statistics
:STAT310 | Regression Analysis
```
```cypher
MATCH (c:Course {dept: 'STAT'})
RETURN c.id AS id, c.title AS title
ORDER BY id;
```
```output
id      | title
--------+---------------------------
STAT200 | Probability and Statistics
STAT310 | Regression Analysis
```

**2. Who teaches *Databases*?**

```sql
SELECT i.name
FROM instructor i
JOIN course c USING (instructor_id)
WHERE c.title = 'Databases';
```
```output
name
---------
Kavya Rao
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?c :title "Databases" ;
     :taughtBy ?i .
  ?i :name ?name .
}
```
```output
name
---------
Kavya Rao
```
```cypher
MATCH (i:Instructor)-[:TEACHES]->
      (:Course {title: 'Databases'})
RETURN i.name AS name;
```
```output
name
---------
Kavya Rao
```

**3. Which courses has Amara enrolled in, by term?**

```sql
SELECT e.term, c.title
FROM student s
JOIN enrollment e USING (student_id)
JOIN course c USING (course_id)
WHERE s.name = 'Amara Osei'
ORDER BY e.term, c.title;
```
```output
term    | title
--------+----------------------------
2023-08 | Calculus I
2023-08 | Introduction to Programming
2024-01 | Data Structures
2024-01 | Probability and Statistics
2024-08 | Databases
2025-01 | Machine Learning
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?term ?title WHERE {
  ?s :name "Amara Osei" .
  ?e :student ?s ; :term ?term ;
     :course ?c .
  ?c :title ?title .
} ORDER BY ?term ?title
```
```output
term    | title
--------+----------------------------
2023-08 | Calculus I
2023-08 | Introduction to Programming
2024-01 | Data Structures
2024-01 | Probability and Statistics
2024-08 | Databases
2025-01 | Machine Learning
```
```cypher
MATCH (:Student {name: 'Amara Osei'})
      -[e:ENROLLED_IN]->(c:Course)
RETURN e.term AS term, c.title AS title
ORDER BY term, title;
```
```output
term    | title
--------+----------------------------
2023-08 | Calculus I
2023-08 | Introduction to Programming
2024-01 | Data Structures
2024-01 | Probability and Statistics
2024-08 | Databases
2025-01 | Machine Learning
```

**4. Which students have no email address?**

```sql
SELECT name FROM student
WHERE email IS NULL
ORDER BY name;
```
```output
name
------------
Chen Li
Farah Haddad
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?s a :Student ; :name ?name .
  FILTER NOT EXISTS { ?s :email ?m }
} ORDER BY ?name
```
```output
name
------------
Chen Li
Farah Haddad
```
```cypher
MATCH (s:Student)
WHERE s.email IS NULL
RETURN s.name AS name
ORDER BY name;
```
```output
name
------------
Chen Li
Farah Haddad
```

**5. Who took CS301 in the same term as Ben?**

```sql
SELECT o.name
FROM student b
JOIN enrollment eb USING (student_id)
JOIN enrollment eo
  ON eo.course_id = eb.course_id
 AND eo.term = eb.term
JOIN student o
  ON o.student_id = eo.student_id
WHERE b.name = 'Ben Carter'
  AND eb.course_id = 'CS301'
  AND o.student_id <> b.student_id
ORDER BY o.name;
```
```output
name
----------
Amara Osei
Hana Sato
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?b :name "Ben Carter" .
  ?eb :student ?b ; :course :CS301 ;
      :term ?term .
  ?eo :student ?o ; :course :CS301 ;
      :term ?term .
  ?o :name ?name .
  FILTER (?o != ?b)
} ORDER BY ?name
```
```output
name
----------
Amara Osei
Hana Sato
```
```cypher
MATCH (:Student {name: 'Ben Carter'})
      -[eb:ENROLLED_IN]->
      (:Course {id: 'CS301'})
      <-[eo:ENROLLED_IN]-(o:Student)
WHERE eo.term = eb.term
RETURN o.name AS name
ORDER BY name;
```
```output
name
----------
Amara Osei
Hana Sato
```

**6. Which students have never enrolled in a course?**

```sql
SELECT name FROM student s
WHERE NOT EXISTS (
  SELECT 1 FROM enrollment e
  WHERE e.student_id = s.student_id);
```
```output
name
------------
George Novak
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name WHERE {
  ?s a :Student ; :name ?name .
  FILTER NOT EXISTS { ?e :student ?s }
}
```
```output
name
------------
George Novak
```
```cypher
MATCH (s:Student)
WHERE NOT (s)-[:ENROLLED_IN]->()
RETURN s.name AS name;
```
```output
name
------------
George Novak
```

**7. Which titles contain the word "data", in any case?**

```sql
SELECT title FROM course
WHERE title ILIKE '%data%'
ORDER BY title;
```
```output
title
---------------
Databases
Data Structures
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title WHERE {
  ?c :title ?title .
  FILTER CONTAINS(LCASE(?title), "data")
} ORDER BY ?title
```
```output
title
---------------
Data Structures
Databases
```
```cypher
MATCH (c:Course)
WHERE toLower(c.title) CONTAINS 'data'
RETURN c.title AS title
ORDER BY title;
```
```output
title
---------------
Data Structures
Databases
```

🟦 The order differs from the other two. PostgreSQL sorts text by the rules of a
language (here `en_US`), which ignore the space at first. Add `COLLATE "C"` to
sort by character codes, as SPARQL and Cypher do.

**8. What are the three best grades, and who earned them?**

```sql
SELECT s.name, e.course_id, e.grade
FROM enrollment e
JOIN student s USING (student_id)
WHERE e.grade IS NOT NULL
ORDER BY e.grade DESC, s.name, course_id
LIMIT 3;
```
```output
name         | course_id | grade
-------------+-----------+------
Amara Osei   | CS201     |   4.0
Chen Li      | CS101     |   4.0
Farah Haddad | MATH101   |   4.0
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?c ?grade WHERE {
  ?e :student ?s ; :course ?c ;
     :grade ?grade .
  ?s :name ?name .
}
ORDER BY DESC(?grade) ?name ?c
LIMIT 3
```
```output
name         | c        | grade
-------------+----------+------
Amara Osei   | :CS201   |   4.0
Chen Li      | :CS101   |   4.0
Farah Haddad | :MATH101 |   4.0
```
```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c)
WHERE e.grade IS NOT NULL
RETURN s.name AS name, c.id AS course,
       e.grade AS grade
ORDER BY grade DESC, name, course
LIMIT 3;
```
```output
name         | course  | grade
-------------+---------+------
Amara Osei   | CS201   |     4
Chen Li      | CS101   |     4
Farah Haddad | MATH101 |     4
```

🟦🟧 The `IS NOT NULL` test matters: in PostgreSQL and Neo4j, nulls come first
in descending order. 🟩 In SPARQL the pattern already requires a grade.

**9. What does CS340 require directly?**

```sql
SELECT c.title
FROM prerequisite p
JOIN course c
  ON c.course_id = p.prereq_id
WHERE p.course_id = 'CS340'
ORDER BY c.title;
```
```output
title
--------------------------
Data Structures
Linear Algebra
Probability and Statistics
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?title WHERE {
  :CS340 :requires ?p .
  ?p :title ?title .
} ORDER BY ?title
```
```output
title
--------------------------
Data Structures
Linear Algebra
Probability and Statistics
```
```cypher
MATCH (:Course {id: 'CS340'})
      -[:REQUIRES]->(p)
RETURN p.title AS title
ORDER BY title;
```
```output
title
--------------------------
Data Structures
Linear Algebra
Probability and Statistics
```

**10. Which courses are taught by someone from another department, or by
nobody?**

```sql
SELECT c.course_id, i.name
FROM course c
LEFT JOIN instructor i USING (instructor_id)
WHERE i.instructor_id IS NULL
   OR i.dept <> c.dept;
```
```output
course_id | name
----------+-----
CS490     |
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?name WHERE {
  ?c a :Course ; :dept ?d .
  OPTIONAL { ?c :taughtBy ?i .
             ?i :name ?name ; :dept ?di }
  FILTER (!BOUND(?i) || ?di != ?d)
}
```
```output
c      | name
-------+-----
:CS490 |
```
```cypher
MATCH (c:Course)
OPTIONAL MATCH (i)-[:TEACHES]->(c)
WITH c, i
WHERE i IS NULL OR i.dept <> c.dept
RETURN c.id AS course, i.name AS name;
```
```output
course | name
-------+-----
CS490  |
```

## 3.5 🟦 Advanced SQL

### Subqueries

A subquery can stand wherever a value or table can. A *correlated* subquery
uses a column of the outer query. Who got a better grade than the average of
the course?

```sql
SELECT s.name, e.course_id, e.grade
FROM enrollment e JOIN student s USING (student_id)
WHERE e.grade > (SELECT avg(x.grade) FROM enrollment x
                 WHERE x.course_id = e.course_id)
  AND e.course_id LIKE 'CS%'
ORDER BY e.course_id, e.grade DESC;
```
```output
name       | course_id | grade
-----------+-----------+------
Chen Li    | CS101     |   4.0
Amara Osei | CS101     |   3.7
Hana Sato  | CS101     |   3.3
Amara Osei | CS201     |   4.0
Hana Sato  | CS301     |   4.0
Amara Osei | CS301     |   3.7
```

`EXISTS` asks only whether a row exists. Prefer `NOT EXISTS` to `NOT IN`:
if the list for `NOT IN` contains one null, the result is empty.

```sql
SELECT course_id FROM course
WHERE instructor_id NOT IN (SELECT instructor_id FROM course WHERE dept = 'CS');
```
```output
course_id
---------
(0 rows)
```

### Set operations and CASE

`UNION` merges two results and removes duplicates; `UNION ALL` keeps them.
`INTERSECT` and `EXCEPT` give the common rows and the difference:

```sql
SELECT course_id FROM course
EXCEPT
SELECT course_id FROM enrollment
ORDER BY course_id;
```
```output
course_id
---------
CS490
```

`CASE` chooses a value:

```sql
SELECT DISTINCT grade,
       CASE WHEN grade >= 3.7 THEN 'A'
            WHEN grade >= 2.7 THEN 'B'
            WHEN grade IS NULL THEN 'in progress'
            ELSE 'C or lower' END AS letter
FROM enrollment ORDER BY grade DESC NULLS LAST;
```
```output
grade | letter
------+------------
  4.0 | A
  3.7 | A
  3.3 | B
  3.0 | B
  2.7 | B
  2.3 | C or lower
  2.0 | C or lower
      | in progress
```

### LATERAL

A `LATERAL` subquery runs once for each row on its left. It answers questions
of the form "the best two for each":

```sql
SELECT c.course_id, best.name, best.grade
FROM course c
CROSS JOIN LATERAL (
    SELECT s.name, e.grade
    FROM enrollment e JOIN student s USING (student_id)
    WHERE e.course_id = c.course_id AND e.grade IS NOT NULL
    ORDER BY e.grade DESC, s.name LIMIT 2) AS best
WHERE c.dept = 'CS'
ORDER BY c.course_id, best.grade DESC;
```
```output
course_id | name       | grade
----------+------------+------
CS101     | Chen Li    |   4.0
CS101     | Amara Osei |   3.7
CS201     | Amara Osei |   4.0
CS201     | Hana Sato  |   3.3
CS301     | Hana Sato  |   4.0
CS301     | Amara Osei |   3.7
```

### Join types and algorithms

You write the logical join: `INNER`, `LEFT`, `RIGHT`, `FULL` or `CROSS`. The
planner chooses the algorithm:

| Algorithm | Good when |
|-----------|-----------|
| Nested loop | One side is small, or the other side has an index |
| Hash join | Large inputs, equality condition |
| Merge join | Both inputs are already sorted |

`EXPLAIN` shows which one is used; see [chapter 5](05-indexes-and-plans.md).

## 3.6 🟩 Advanced SPARQL

### Alternatives and negation

`UNION` joins the matches of two patterns:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?role WHERE {
  { ?x a :Instructor ; :dept "CS" . BIND ("teaches" AS ?role) }
  UNION
  { ?e :student ?x ; :course :CS450 . BIND ("studies" AS ?role) }
  ?x :name ?name .
}
ORDER BY ?role ?name
```
```output
name        | role
------------+--------
Ben Carter  | studies
Hana Sato   | studies
Ines Moreau | teaches
Kavya Rao   | teaches
```

There are two ways to say "not". `FILTER NOT EXISTS` tests a pattern for each
match. `MINUS` removes matches that agree with another result. They differ
when the two sides share no variable: `MINUS` then removes nothing.

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c WHERE {
  ?c a :Course .
  MINUS { ?e :course ?c }
}
```
```output
c
------
:CS490
```

### Subqueries and VALUES

A subquery is evaluated first, and its result joins with the rest. `VALUES`
supplies a small table inside the query:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?title ?n WHERE {
  VALUES ?c { :CS101 :CS301 :MATH101 }
  ?c :title ?title .
  { SELECT ?c (COUNT(*) AS ?n) WHERE { ?e :course ?c } GROUP BY ?c }
}
ORDER BY DESC(?n) ?c
```
```output
c        | title                       | n
---------+-----------------------------+--
:CS101   | Introduction to Programming | 5
:MATH101 | Calculus I                  | 5
:CS301   | Databases                   | 3
```

### Property paths

A path describes a route between two things without naming the steps:

| Path | Meaning |
|------|---------|
| `:a/:b` | First `:a`, then `:b` |
| `:a\|:b` | Either one |
| `^:a` | Backwards |
| `:a+`, `:a*`, `:a?` | One or more, zero or more, zero or one |
| `!:a` | Any predicate except `:a` |

```sparql
PREFIX : <http://example.org/uni#>
SELECT DISTINCT ?teacher WHERE {
  :s1 ^:student/:course/:taughtBy/:name ?teacher .
}
ORDER BY ?teacher
```
```output
teacher
-----------
Ines Moreau
Jonas Weber
Kavya Rao
Liam Byrne
```

### Datatypes and languages

`"3"`, `3` and `"3"@en` are three different literals. Functions let you
inspect and convert them:

```sparql
PREFIX : <http://example.org/uni#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?v (DATATYPE(?v) AS ?type) (LANG(?v) AS ?lang) (xsd:integer(STR(?v)) AS ?n)
WHERE { VALUES ?v { "3" 3 3.0 "3"@en } }
```
```output
v    | type                                     | lang | n
-----+------------------------------------------+------+--
3    | http://www.w3.org/2001/XMLSchema#string  |      | 3
3    | http://www.w3.org/2001/XMLSchema#integer |      | 3
3.0  | http://www.w3.org/2001/XMLSchema#decimal |      |
3@en | rdf:langString                           | en   | 3
```

The cast of the text `3.0` to an integer fails, so `?n` stays unbound in that
row. An error in an expression never stops the query.

`FILTER (LANGMATCHES(LANG(?label), "de"))` picks German labels, which is
common when you work with Wikidata or DBpedia.

## 3.7 🟧 Advanced Cypher

### Shortest and quantified paths

A *quantified path pattern* repeats a piece of a path. It is the form that the
GQL standard uses:

```cypher
MATCH p = SHORTEST 1
  (:Course {id: 'CS490'})-[:REQUIRES]->+(:Course {id: 'CS101'})
RETURN [c IN nodes(p) | c.id] AS route, length(p) AS steps;
```
```output
route                        | steps
-----------------------------+------
[CS490, CS340, CS201, CS101] |     3
```

`ALL SHORTEST` returns every path of the smallest length. Older code uses the
functions `shortestPath()` and `allShortestPaths()`. The repeated piece can
hold several nodes and its own condition:

```cypher
MATCH (:Course {id: 'CS490'})
      ((a)-[:REQUIRES]->(b) WHERE b.dept = 'CS')+
      (end:Course)
RETURN DISTINCT end.id AS course ORDER BY course;
```
```output
course
------
CS101
CS201
CS301
CS340
CS450
```

### Lists and comprehensions

`UNWIND` turns a list into rows. A *list comprehension* filters and transforms
a list. A *pattern comprehension* collects matches of a pattern in place:

```cypher
MATCH (s:Student) WHERE s.id <= 4
RETURN s.name AS name,
       coll.sort([(s)-[e:ENROLLED_IN]->(c) WHERE e.grade >= 3.5 | c.id]) AS good,
       [x IN range(1, 4) WHERE x % 2 = 0 | x * 10] AS tens
ORDER BY name;
```
```output
name        | good                           | tens
------------+--------------------------------+---------
Amara Osei  | [CS101, CS201, CS301, STAT200] | [20, 40]
Ben Carter  | []                             | [20, 40]
Chen Li     | [CS101, MATH101]               | [20, 40]
Diego Ramos | []                             | [20, 40]
```

```cypher
UNWIND [['CS301', 40], ['CS999', 10]] AS r
OPTIONAL MATCH (c:Course {id: r[0]})
RETURN r[0] AS id, r[1] AS seats,
       CASE WHEN c IS NULL THEN 'unknown' ELSE c.title END AS title;
```
```output
id    | seats | title
------+-------+----------
CS301 |    40 | Databases
CS999 |    10 | unknown
```

### Subqueries

`EXISTS { }`, `COUNT { }` and `COLLECT { }` run a pattern for each row:

```cypher
MATCH (c:Course)
WHERE EXISTS { (c)<-[:ENROLLED_IN]-(:Student {program: 'Statistics'}) }
RETURN c.id AS id,
       COUNT { (c)<-[:ENROLLED_IN]-() } AS students,
       COLLECT { MATCH (c)-[:REQUIRES]->(p) RETURN p.id ORDER BY p.id } AS requires
ORDER BY id;
```
```output
id      | students | requires
--------+----------+----------
MATH101 |        5 | []
STAT200 |        3 | [MATH101]
```

`CALL (c) { ... }` runs a full subquery for each row and can return several
rows, for example the best two students of each course:

```cypher
MATCH (c:Course {dept: 'CS'})
CALL (c) {
  MATCH (s:Student)-[e:ENROLLED_IN]->(c) WHERE e.grade IS NOT NULL
  RETURN s.name AS name, e.grade AS grade
  ORDER BY grade DESC, name LIMIT 2
}
RETURN c.id AS course, name, grade ORDER BY course, grade DESC, name;
```
```output
course | name       | grade
-------+------------+------
CS101  | Chen Li    |     4
CS101  | Amara Osei |   3.7
CS201  | Amara Osei |     4
CS201  | Hana Sato  |   3.3
CS301  | Hana Sato  |     4
CS301  | Amara Osei |   3.7
```

## Exercises

1. List all students of Computer Science who started before 2024.
2. Which courses with 3 credits does Kavya Rao teach?
3. Which students have taken CS201 but not CS301?
4. List each instructor with their courses, including instructors who teach
   nothing. (Add one first, so that the case occurs.)

Solutions are in [appendix B](10-solutions.md).
