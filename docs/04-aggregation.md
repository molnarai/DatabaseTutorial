---
title: "4. Aggregation and windowing"
description: "Count, sum and average, group and filter groups, and compute rankings and running totals."
weight: 5
---

# 4. Aggregation, grouping and windowing

**Notebooks:** `python/04-aggregation.ipynb`, `julia/04-aggregation.ipynb`

The advanced sections use the generated data set with 2,000 students and about
20,000 enrollments. Load it with `tools/load-data.sh big`. It lives beside the
small one: in the schema `big` (SQL), in the dataset `/big` (SPARQL), and under
the labels `BigStudent` and `BigCourse` (Cypher).

## 4.1 🟦 SQL core

**Goal.** Turn many rows into a few numbers.

An aggregate function reads many rows and returns one value:

```sql
SELECT count(*) AS enrollments,
       count(grade) AS graded,
       round(avg(grade), 2) AS mean,
       min(grade) AS lowest,
       max(grade) AS highest
FROM enrollment;
```
```output
enrollments | graded | mean | lowest | highest
------------+--------+------+--------+--------
         26 |     20 | 3.40 |    2.0 |     4.0
```

`count(*)` counts rows. `count(grade)` counts rows in which `grade` is not
null, and the other aggregates also ignore nulls.

### Groups

`GROUP BY` makes one group for each value and computes the aggregates per
group. Every other column in `SELECT` must appear in `GROUP BY`:

```sql
SELECT c.dept, count(*) AS enrollments, round(avg(e.grade), 2) AS mean
FROM enrollment e JOIN course c USING (course_id)
GROUP BY c.dept
ORDER BY mean DESC;
```
```output
dept | enrollments | mean
-----+-------------+-----
STAT |           4 | 3.67
CS   |          16 | 3.36
MATH |           6 | 3.33
```

`WHERE` removes rows before grouping. `HAVING` removes groups afterwards:

```sql
SELECT course_id, count(*) AS n, round(avg(grade), 2) AS mean
FROM enrollment
WHERE grade IS NOT NULL
GROUP BY course_id
HAVING count(*) >= 3
ORDER BY mean DESC;
```
```output
course_id | n | mean
----------+---+-----
CS301     | 3 | 3.67
CS201     | 3 | 3.33
MATH101   | 5 | 3.26
CS101     | 5 | 3.20
```

### Aggregates with their own filter

`FILTER` restricts a single aggregate, so one query can compare several
conditions:

```sql
SELECT course_id,
       count(*) FILTER (WHERE grade >= 3.7) AS excellent,
       count(*) FILTER (WHERE grade < 2.7)  AS weak,
       count(*) FILTER (WHERE grade IS NULL) AS in_progress
FROM enrollment
GROUP BY course_id
ORDER BY course_id LIMIT 5;
```
```output
course_id | excellent | weak | in_progress
----------+-----------+------+------------
CS101     |         2 |    1 |           0
CS201     |         1 |    0 |           2
CS301     |         2 |    0 |           0
CS340     |         0 |    0 |           1
CS450     |         0 |    0 |           2
```

> **Portable or specific?** `FILTER` is standard SQL, but several systems lack
> it. The portable form is `sum(CASE WHEN grade >= 3.7 THEN 1 ELSE 0 END)`.

## 4.2 🟩 SPARQL core

**Goal.** Count and average over matches.

```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(?e) AS ?enrollments) (COUNT(?g) AS ?graded)
       (AVG(?g) AS ?mean) (MIN(?g) AS ?lowest) (MAX(?g) AS ?highest)
WHERE {
  ?e a :Enrollment .
  OPTIONAL { ?e :grade ?g }
}
```
```output
enrollments | graded | mean | lowest | highest
------------+--------+------+--------+--------
         26 |     20 |      |        |
```

Each aggregate needs brackets and a name with `AS`. `COUNT(?g)` counts the
matches in which `?g` has a value. The other three columns are *empty*: `AVG`,
`MIN` and `MAX` fail as soon as one value in the group is missing, and here six
grades are. SQL and Cypher would skip them. In SPARQL, ask only for matches
that have a grade:

```sparql
PREFIX : <http://example.org/uni#>
SELECT (AVG(?g) AS ?mean) (MIN(?g) AS ?lowest) (MAX(?g) AS ?highest)
WHERE { ?e :grade ?g }
```
```output
mean | lowest | highest
-----+--------+--------
 3.4 |    2.0 |     4.0
```

### Groups

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c (COUNT(*) AS ?n) (ROUND(AVG(?g) * 100) / 100 AS ?mean)
WHERE { ?e :course ?c ; :grade ?g }
GROUP BY ?c
HAVING (COUNT(*) >= 3)
ORDER BY DESC(?mean)
```
```output
c        | n | mean
---------+---+-----
:CS301   | 3 | 3.67
:CS201   | 3 | 3.33
:MATH101 | 5 | 3.26
:CS101   | 5 |  3.2
```

### Combine text, pick any value

`GROUP_CONCAT` joins the values of a group into one text. `SAMPLE` returns
any one of them, which is handy for a label that is the same in the whole
group:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c (SAMPLE(?t) AS ?title) (GROUP_CONCAT(?name; separator=", ") AS ?students)
WHERE {
  { SELECT ?c ?t ?name WHERE {
      ?e :course ?c ; :term "2025-01" ; :student/:name ?name .
      ?c :title ?t
    } ORDER BY ?c ?name }
}
GROUP BY ?c ORDER BY ?c
```
```output
c        | title                      | students
---------+----------------------------+----------------------
:CS201   | Data Structures            | Chen Li, Elif Kaya
:CS340   | Machine Learning           | Amara Osei
:CS450   | Knowledge Graphs           | Ben Carter, Hana Sato
:STAT200 | Probability and Statistics | Diego Ramos
```

The inner query sorts the names. The standard does not promise that
`GROUP_CONCAT` keeps that order, but Jena does.

### Aggregate, then ask again

An aggregate in a subquery becomes an ordinary variable outside. Which courses
have more enrollments than the average course?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c ?n WHERE {
  { SELECT ?c (COUNT(*) AS ?n) WHERE { ?e :course ?c } GROUP BY ?c }
  { SELECT (AVG(?m) AS ?mean) WHERE {
      { SELECT ?d (COUNT(*) AS ?m) WHERE { ?f :course ?d } GROUP BY ?d } } }
  FILTER (?n > ?mean)
}
ORDER BY DESC(?n) ?c
```
```output
c        | n
---------+--
:CS101   | 5
:CS201   | 5
:MATH101 | 5
:CS301   | 3
:STAT200 | 3
```

> **Portable or specific?** These are the seven standard aggregates: `COUNT`,
> `SUM`, `AVG`, `MIN`, `MAX`, `GROUP_CONCAT`, `SAMPLE`. Median and standard
> deviation exist only as extensions.

## 4.3 🟧 Cypher core

**Goal.** Aggregate without naming the groups.

```cypher
MATCH ()-[e:ENROLLED_IN]->()
RETURN count(*) AS enrollments, count(e.grade) AS graded,
       round(avg(e.grade), 2) AS mean,
       min(e.grade) AS lowest, max(e.grade) AS highest;
```
```output
enrollments | graded | mean | lowest | highest
------------+--------+------+--------+--------
         26 |     20 |  3.4 |      2 |       4
```

There is no `GROUP BY`. Everything in `RETURN` or `WITH` that is not an
aggregate forms the group:

```cypher
MATCH ()-[e:ENROLLED_IN]->(c:Course)
RETURN c.dept AS dept, count(*) AS enrollments, round(avg(e.grade), 2) AS mean
ORDER BY mean DESC;
```
```output
dept | enrollments | mean
-----+-------------+-----
STAT |           4 | 3.67
CS   |          16 | 3.36
MATH |           6 | 3.33
```

To filter groups, aggregate in `WITH` and test in `WHERE`:

```cypher
MATCH ()-[e:ENROLLED_IN]->(c:Course)
WHERE e.grade IS NOT NULL
WITH c.id AS course, count(*) AS n, avg(e.grade) AS mean
WHERE n >= 3
RETURN course, n, round(mean, 2) AS mean ORDER BY mean DESC;
```
```output
course  | n | mean
--------+---+-----
CS301   | 3 | 3.67
CS201   | 3 | 3.33
MATH101 | 5 | 3.26
CS101   | 5 |  3.2
```

### Collect

`collect` gathers the values of a group in a list. `DISTINCT` works inside
every aggregate:

```cypher
MATCH (s:Student)-[:ENROLLED_IN]->(c:Course)
WITH s, c ORDER BY c.dept
RETURN s.name AS name, count(DISTINCT c.dept) AS depts, collect(DISTINCT c.dept) AS list
ORDER BY depts DESC, name LIMIT 4;
```
```output
name        | depts | list
------------+-------+-----------------
Amara Osei  |     3 | [CS, MATH, STAT]
Ben Carter  |     2 | [CS, MATH]
Chen Li     |     2 | [CS, MATH]
Diego Ramos |     2 | [MATH, STAT]
```

> **Portable or specific?** `count`, `sum`, `avg`, `min`, `max` and `collect`
> are openCypher. `stDev` and `percentileCont` are built into Neo4j.

## 4.4 ⚖️ Similarities and differences

| Question | SQL | SPARQL | Cypher |
|----------|-----|--------|--------|
| How are groups chosen? | `GROUP BY` | `GROUP BY` | Implicitly, from the other returned values |
| Filter groups | `HAVING` | `HAVING` | `WITH ... WHERE` |
| Filter one aggregate | `FILTER (WHERE ...)` | `SUM(IF(...))` | `sum(CASE ...)` or `count(CASE ...)` |
| Values of a group as a list | `array_agg`, `string_agg` | `GROUP_CONCAT` (text only) | `collect` |
| Missing values | Ignored | Skipped by `COUNT`; the others return nothing | Ignored |
| Window functions | Built in | None; use subqueries | None; use lists |

*Students per program, with their names:*

```sql
SELECT program, count(*) AS n,
       string_agg(name, ', '
                  ORDER BY name) AS names
FROM student
GROUP BY program
ORDER BY program;
```
```output
program          | n | names
-----------------+---+----------------------------------
Computer Science | 3 | Ben Carter, Elif Kaya, Hana Sato
Data Science     | 3 | Amara Osei, Chen Li, Farah Haddad
Statistics       | 2 | Diego Ramos, George Novak
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT ?program (COUNT(*) AS ?n)
  (GROUP_CONCAT(?name; separator=", ")
   AS ?names)
WHERE {
  { SELECT ?program ?name WHERE {
      ?s :program ?program ; :name ?name
    } ORDER BY ?name }
}
GROUP BY ?program ORDER BY ?program
```
```output
program          | n | names
-----------------+---+----------------------------------
Computer Science | 3 | Ben Carter, Elif Kaya, Hana Sato
Data Science     | 3 | Amara Osei, Chen Li, Farah Haddad
Statistics       | 2 | Diego Ramos, George Novak
```
```cypher
MATCH (s:Student)
WITH s ORDER BY s.name
RETURN s.program AS program,
       count(*) AS n,
       collect(s.name) AS names
ORDER BY program;
```
```output
program          | n | names
-----------------+---+------------------------------------
Computer Science | 3 | [Ben Carter, Elif Kaya, Hana Sato]
Data Science     | 3 | [Amara Osei, Chen Li, Farah Haddad]
Statistics       | 2 | [Diego Ramos, George Novak]
```

### Aggregates over nothing

What is the average grade of a course that nobody took?

```sql
SELECT count(*) AS n,
       sum(grade) AS sum,
       avg(grade) AS avg
FROM enrollment
WHERE course_id = 'CS490';
```
```output
n | sum | avg
--+-----+----
0 |     |
```
```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?n)
       (SUM(?g) AS ?sum)
       (AVG(?g) AS ?avg)
WHERE { ?e :course :CS490 ; :grade ?g }
```
```output
n | sum | avg
--+-----+----
0 |   0 |   0
```
```cypher
MATCH ()-[e:ENROLLED_IN]->
      (:Course {id: 'CS490'})
RETURN count(*) AS n,
       sum(e.grade) AS sum,
       avg(e.grade) AS avg;
```
```output
n | sum | avg
--+-----+----
0 |   0 |
```

The count is zero everywhere. The sum is null in SQL and zero in the other
two, and SPARQL even defines the average as zero. Check the count before you
trust an average.

## 4.5 🟦 Advanced SQL

### Window functions

`GROUP BY` collapses rows. A window function keeps every row and adds a value
computed from related rows. `PARTITION BY` chooses the related rows and `ORDER
BY` puts them in order:

```sql
SELECT s.name, e.term, e.course_id, e.grade,
       round(avg(e.grade) OVER (PARTITION BY e.course_id), 2) AS course_mean,
       rank() OVER (PARTITION BY e.course_id ORDER BY e.grade DESC) AS place
FROM enrollment e JOIN student s USING (student_id)
WHERE e.grade IS NOT NULL AND e.course_id IN ('CS201', 'CS301')
ORDER BY e.course_id, place;
```
```output
name       | term    | course_id | grade | course_mean | place
-----------+---------+-----------+-------+-------------+------
Amara Osei | 2024-01 | CS201     |   4.0 |        3.33 |     1
Hana Sato  | 2024-01 | CS201     |   3.3 |        3.33 |     2
Ben Carter | 2024-01 | CS201     |   2.7 |        3.33 |     3
Hana Sato  | 2024-08 | CS301     |   4.0 |        3.67 |     1
Amara Osei | 2024-08 | CS301     |   3.7 |        3.67 |     2
Ben Carter | 2024-08 | CS301     |   3.3 |        3.67 |     3
```

| Function | Ties |
|----------|------|
| `row_number()` | No ties: 1, 2, 3, 4 |
| `rank()` | Equal places, then a gap: 1, 2, 2, 4 |
| `dense_rank()` | Equal places, no gap: 1, 2, 2, 3 |

A window function cannot appear in `WHERE`, because it is computed after the
filter. Put it into a subquery to get the *top N per group*:

```sql
SELECT dept, course_id, n FROM (
  SELECT c.dept, c.course_id, count(*) AS n,
         row_number() OVER (PARTITION BY c.dept ORDER BY count(*) DESC, c.course_id) AS place
  FROM big.enrollment e JOIN big.course c USING (course_id)
  GROUP BY c.dept, c.course_id) t
WHERE place <= 2
ORDER BY dept, place LIMIT 6;
```
```output
dept | course_id |   n
-----+-----------+----
BIO  | BIO460    | 353
BIO  | BIO180    | 345
CS   | CS140     | 358
CS   | CS340     | 342
ECON | ECON100   | 357
ECON | ECON420   | 343
```

### Frames: running totals and moving averages

With `ORDER BY`, a window also has a *frame*: the rows around the current one
that count. `lag` and `lead` read a neighbouring row:

```sql
SELECT term, n,
       sum(n) OVER (ORDER BY term) AS running_total,
       round(avg(n) OVER (ORDER BY term ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1) AS moving_avg,
       n - lag(n) OVER (ORDER BY term) AS change
FROM (SELECT term, count(*) AS n FROM big.enrollment GROUP BY term) t
ORDER BY term;
```
```output
term    |    n | running_total | moving_avg | change
--------+------+---------------+------------+-------
2020-01 |  360 |           360 |      360.0 |
2020-08 |  353 |           713 |      356.5 |     -7
2021-01 |  884 |          1597 |      532.3 |    531
2021-08 |  831 |          2428 |      689.3 |    -53
2022-01 | 1485 |          3913 |     1066.7 |    654
2022-08 | 1477 |          5390 |     1264.3 |     -8
2023-01 | 2568 |          7958 |     1843.3 |   1091
2023-08 | 2563 |         10521 |     2202.7 |     -5
2024-01 | 4687 |         15208 |     3272.7 |   2124
2024-08 | 4729 |         19937 |     3993.0 |     42
```

Without a frame clause, the frame is everything up to the current row
*including its ties* (`RANGE`). Write `ROWS` when you mean a number of rows.

### Several groupings at once

`ROLLUP (a, b)` adds subtotals for `a` and a grand total. `CUBE` adds all
combinations, and `GROUPING SETS` lists exactly the ones you want:

```sql
SELECT coalesce(c.dept, '(all)') AS dept,
       coalesce(e.term, '(all)') AS term,
       count(*) AS n
FROM enrollment e JOIN course c USING (course_id)
WHERE e.term >= '2024-08'
GROUP BY ROLLUP (c.dept, e.term)
ORDER BY grouping(c.dept), c.dept, grouping(e.term), e.term;
```
```output
dept  | term    |  n
------+---------+---
CS    | 2024-08 |  5
CS    | 2025-01 |  5
CS    | (all)   | 10
MATH  | 2024-08 |  2
MATH  | (all)   |  2
STAT  | 2024-08 |  1
STAT  | 2025-01 |  1
STAT  | (all)   |  2
(all) | (all)   | 14
```

### Percentiles

```sql
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY grade) AS median,
       percentile_cont(ARRAY[0.1, 0.9]) WITHIN GROUP (ORDER BY grade) AS p10_p90,
       round(stddev_samp(grade), 2) AS sd
FROM big.enrollment;
```
```output
median | p10_p90  |   sd
-------+----------+-----
     3 | [1.7, 4] | 0.89
```

## 4.6 🟩 Advanced SPARQL

SPARQL 1.1 has no window functions. You compute the same results with joins,
and you should know what this costs.

### Rank by counting

The rank of a grade is one more than the number of better grades:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?name ?grade (COUNT(?better) + 1 AS ?place) WHERE {
  ?e :course :CS201 ; :grade ?grade ; :student/:name ?name .
  OPTIONAL { ?better :course :CS201 ; :grade ?b . FILTER (?b > ?grade) }
}
GROUP BY ?e ?name ?grade
ORDER BY ?place ?name
```
```output
name       | grade | place
-----------+-------+------
Amara Osei |   4.0 |     1
Hana Sato  |   3.3 |     2
Ben Carter |   2.7 |     3
```

Each row is compared with every other row of its group, so the work grows
with the square of the group size. This is fine for hundreds of rows and slow
for many thousands.

### Top N per group

Keep a row if fewer than N rows of its group are better. Here it is the two
largest courses of each department:

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT ?dept ?c ?n WHERE {
  { SELECT ?c ?dept (COUNT(*) AS ?n)
    WHERE { ?e :course ?c . ?c :dept ?dept } GROUP BY ?c ?dept }
  OPTIONAL {
    { SELECT ?c2 ?dept (COUNT(*) AS ?n2)
      WHERE { ?e2 :course ?c2 . ?c2 :dept ?dept } GROUP BY ?c2 ?dept }
    FILTER (?n2 > ?n || (?n2 = ?n && STR(?c2) < STR(?c)))
  }
}
GROUP BY ?dept ?c ?n
HAVING (COUNT(?c2) < 2)
ORDER BY ?dept DESC(?n) LIMIT 6
```
```output
dept | c        |   n
-----+----------+----
BIO  | :BIO460  | 353
BIO  | :BIO180  | 345
CS   | :CS140   | 358
CS   | :CS340   | 342
ECON | :ECON100 | 357
ECON | :ECON420 | 343
```

### Running total

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT ?term ?n (SUM(?m) AS ?running) WHERE {
  { SELECT ?term (COUNT(*) AS ?n) WHERE { ?e :term ?term } GROUP BY ?term }
  { SELECT ?t (COUNT(*) AS ?m)    WHERE { ?f :term ?t }    GROUP BY ?t }
  FILTER (?t <= ?term)
}
GROUP BY ?term ?n ORDER BY ?term LIMIT 5
```
```output
term    |    n | running
--------+------+--------
2020-01 |  360 |     360
2020-08 |  353 |     713
2021-01 |  884 |    1597
2021-08 |  831 |    2428
2022-01 | 1485 |    3913
```

### Extensions

Jena adds aggregates such as `MEDIAN`, `STDEV` and `VARIANCE`. They are
convenient and tie the query to Jena:

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT (MEDIAN(?g) AS ?median) (STDEV(?g) AS ?sd)
WHERE { ?e :grade ?g }
```
```output
median |     sd
-------+-------
   3.0 | 0.8886
```

For heavy statistics, fetch the grouped data and continue in Python or Julia,
as the notebooks do.

## 4.7 🟧 Advanced Cypher

### Windows with lists

Cypher has no window functions either. The usual replacement has three steps:
sort, `collect` the group into a list, and `UNWIND` it with an index. The
index is the row number:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
WHERE e.grade IS NOT NULL AND c.id IN ['CS201', 'CS301']
WITH c, s, e ORDER BY e.grade DESC, s.name
WITH c, collect({name: s.name, grade: e.grade}) AS rows, avg(e.grade) AS mean
UNWIND range(0, size(rows) - 1) AS i
RETURN c.id AS course, i + 1 AS place, rows[i].name AS name,
       rows[i].grade AS grade, round(mean, 2) AS course_mean
ORDER BY course, place;
```
```output
course | place | name       | grade | course_mean
-------+-------+------------+-------+------------
CS201  |     1 | Amara Osei |     4 |        3.33
CS201  |     2 | Hana Sato  |   3.3 |        3.33
CS201  |     3 | Ben Carter |   2.7 |        3.33
CS301  |     1 | Hana Sato  |     4 |        3.67
CS301  |     2 | Amara Osei |   3.7 |        3.67
CS301  |     3 | Ben Carter |   3.3 |        3.67
```

### Top N per group

A slice of the collected list is the shortest solution:

```cypher
MATCH ()-[e:TOOK]->(c:BigCourse)
WITH c, count(e) AS n ORDER BY n DESC, c.id
WITH c.dept AS dept, collect({id: c.id, n: n})[..2] AS best
UNWIND best AS b
RETURN dept, b.id AS course, b.n AS n
ORDER BY dept, n DESC LIMIT 6;
```
```output
dept | course  |   n
-----+---------+----
BIO  | BIO460  | 353
BIO  | BIO180  | 345
CS   | CS140   | 358
CS   | CS340   | 342
ECON | ECON100 | 357
ECON | ECON420 | 343
```

### Running totals

`reduce` folds a list into one value. Together with an index it sums
everything up to the current row:

```cypher
MATCH ()-[e:TOOK]->()
WITH e.term AS term, count(*) AS n ORDER BY term
WITH collect({term: term, n: n}) AS t
UNWIND range(0, size(t) - 1) AS i
RETURN t[i].term AS term, t[i].n AS n,
       reduce(total = 0, x IN t[..i+1] | total + x.n) AS running,
       CASE WHEN i > 0 THEN t[i].n - t[i-1].n END AS change
ORDER BY term LIMIT 5;
```
```output
term    |    n | running | change
--------+------+---------+-------
2020-01 |  360 |     360 |
2020-08 |  353 |     713 |     -7
2021-01 |  884 |    1597 |    531
2021-08 |  831 |    2428 |    -53
2022-01 | 1485 |    3913 |    654
```

### Statistics

```cypher
MATCH ()-[e:TOOK]->()
RETURN percentileCont(e.grade, 0.5) AS median,
       percentileCont(e.grade, 0.9) AS p90,
       round(stDev(e.grade), 2) AS sd;
```
```output
median | p90 |   sd
-------+-----+-----
     3 |   4 | 0.89
```

APOC adds functions for lists of numbers, such as `apoc.coll.runningTotal`,
`apoc.coll.zip` and `apoc.agg.statistics`:

```cypher
MATCH ()-[e:TOOK]->()
WITH e.term AS term, count(*) AS n ORDER BY term
RETURN apoc.coll.runningTotal(collect(n))[..5] AS running;
```
```output
running
----------------------------
[360, 713, 1597, 2428, 3913]
```

## Exercises

1. For each student, compute the number of finished courses and the mean
   grade, best mean first.
2. How many credits has each student earned? Count only courses with a grade
   of at least 2.0.
3. Which department has the highest share of grades of 3.7 or better?
4. For Amara, list the grades in order of term, each with the difference from
   the mean of these grades.

Solutions are in [appendix B](10-solutions.md).
