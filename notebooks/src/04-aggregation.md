# 4. Aggregation, grouping and windowing

This notebook goes with chapter 4. You will aggregate in the database, plot
the result, and decide when it is better to continue in your program.

## Setup

```setup
```

```python
import matplotlib.pyplot as plt
load_big()
reset()
```

```julia
using DataFrames, CairoMakie
load_big()
reset()
```

## 🟦 SQL

### Three questions about one group

Put the row count beside every average. A mean of one value says little:

```sql
SELECT c.course_id, c.title, count(*) AS enrolled, count(e.grade) AS graded,
       round(avg(e.grade), 2) AS mean
FROM course c LEFT JOIN enrollment e USING (course_id)
GROUP BY c.course_id
ORDER BY c.course_id;
```

Look at CS490. It has no enrollment, but `count(*)` says 1: the left join
produced one row, filled with nulls. `count(e.student_id)` would give 0.

### Running totals, then a plot

The database does the heavy work on 20,000 rows and returns ten:

```python
terms = sql("""
    SELECT term, count(*) AS n, sum(count(*)) OVER (ORDER BY term) AS total
    FROM big.enrollment GROUP BY term ORDER BY term""")
terms
```

```julia
terms = sql"""
    SELECT term, count(*) AS n, sum(count(*)) OVER (ORDER BY term) AS total
    FROM big.enrollment GROUP BY term ORDER BY term"""
```

```python
if terms is not None:
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.bar(terms["term"], terms["n"], color="#2563a8")
    ax.set(xlabel="Term", ylabel="Enrollments", title="Enrollments per term, generated data")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", rotation=45)
    plt.show()
```

```julia
if terms !== nothing
    fig = Figure(size = (760, 340))
    ax = Axis(fig[1, 1]; xticks = (1:nrow(terms), terms.term), xticklabelrotation = pi / 4,
              xlabel = "Term", ylabel = "Enrollments", title = "Enrollments per term, generated data")
    barplot!(ax, 1:nrow(terms), terms.n; color = "#2563a8")
    hidespines!(ax, :t, :r)
    fig
end
```

An aggregate can stand *inside* a window function, as `sum(count(*)) OVER
(...)` shows. The grouping happens first and the window works on its result.

### Rank inside a group

```sql
SELECT * FROM (
    SELECT c.dept, s.name, e.grade, e.course_id,
           dense_rank() OVER (PARTITION BY c.dept ORDER BY e.grade DESC) AS place
    FROM enrollment e JOIN course c USING (course_id) JOIN student s USING (student_id)
    WHERE e.grade IS NOT NULL) t
WHERE place <= 2
ORDER BY dept, place, name;
```

### Compare each row with the previous one

How did each student develop from term to term? `lag` reads the previous row
of the same student:

```sql
SELECT name, term, mean, round(mean - lag(mean) OVER (PARTITION BY name ORDER BY term), 2) AS change
FROM (SELECT s.name, e.term, round(avg(e.grade), 2) AS mean
      FROM enrollment e JOIN student s USING (student_id)
      WHERE e.grade IS NOT NULL GROUP BY s.name, e.term) t
WHERE name IN ('Amara Osei', 'Ben Carter', 'Farah Haddad')
ORDER BY name, term;
```

## 🟩 SPARQL

### An unbound value spoils an average

Six enrollments have no grade. Compare the two results:

```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?rows) (COUNT(?g) AS ?graded) (AVG(?g) AS ?mean)
WHERE { ?e a :Enrollment . OPTIONAL { ?e :grade ?g } }
```

```sparql
PREFIX : <http://example.org/uni#>
SELECT (COUNT(*) AS ?rows) (AVG(?g) AS ?mean)
WHERE { ?e a :Enrollment ; :grade ?g }
```

In the first query the average is missing. No error is shown, so an empty
column in a result deserves your attention.

### Group by a computed value

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT ?letter (COUNT(*) AS ?n) WHERE {
  ?e :grade ?g .
  BIND (IF(?g >= 3.7, "A", IF(?g >= 2.7, "B", IF(?g >= 1.7, "C", "D or F"))) AS ?letter)
}
GROUP BY ?letter ORDER BY ?letter
```

### Finish the work in your program

A running total needs a self-join in SPARQL. With ten groups, it is simpler
to fetch the groups and add them up here:

```python
terms = sparql("""PREFIX : <http://example.org/uni#>
    SELECT ?term (COUNT(*) AS ?n) WHERE { ?e :term ?term } GROUP BY ?term ORDER BY ?term""", ds="big")
if terms is not None:
    terms["total"] = terms["n"].cumsum()
    terms["moving_avg"] = terms["n"].rolling(3).mean().round(1)
terms
```

```julia
terms = sparql("""PREFIX : <http://example.org/uni#>
    SELECT ?term (COUNT(*) AS ?n) WHERE { ?e :term ?term } GROUP BY ?term ORDER BY ?term"""; ds = "big")
if terms !== nothing
    terms.total = cumsum(terms.n)
    terms.moving_avg = [i < 3 ? missing : round(sum(terms.n[i-2:i]) / 3; digits = 1) for i in 1:nrow(terms)]
end
terms
```

A good rule: *filter and group in the database, order and window in the
program*. The wrong way is to fetch all 20,000 enrollments first.

### Do not mix two groups

Count enrollments and prerequisites for each course in one pattern, and the
rows multiply. CS340 has one enrollment and three prerequisites:

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?c (COUNT(?e) AS ?wrong) (COUNT(DISTINCT ?e) AS ?right) (COUNT(DISTINCT ?p) AS ?prerequisites)
WHERE { VALUES ?c { :CS340 :CS201 :STAT310 } ?e :course ?c . ?c :requires ?p }
GROUP BY ?c ORDER BY ?c
```

`DISTINCT` repairs a count but not a sum. Then use one subquery for each
measure.

## 🟧 Cypher

### Grouping by what you return

Add one value to `RETURN` and the groups change. First per department, then
per department and term:

```cypher
MATCH ()-[e:ENROLLED_IN]->(c:Course)
RETURN c.dept AS dept, count(*) AS n ORDER BY dept;
```

```cypher
MATCH ()-[e:ENROLLED_IN]->(c:Course)
RETURN c.dept AS dept, e.term AS term, count(*) AS n ORDER BY dept, term;
```

### Lists as intermediate results

`collect` keeps the details of a group, so you can compute the mean and still
return to the single rows. Which grades lie more than 0.4 points below the
student's own mean?

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
WHERE e.grade IS NOT NULL
WITH s, avg(e.grade) AS mean, collect({course: c.id, grade: e.grade}) AS rows
UNWIND rows AS r
WITH s, mean, r WHERE r.grade < mean - 0.4
RETURN s.name AS name, round(mean, 2) AS mean, r.course AS course, r.grade AS grade
ORDER BY name;
```

### A distribution and a plot

```python
dist = cypher("""
    MATCH ()-[e:TOOK]->(c:BigCourse)
    RETURN e.grade AS grade, count(*) AS n ORDER BY grade""")
if dist is not None:
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.bar(dist["grade"].astype(str), dist["n"], color="#b0560c")
    ax.set(xlabel="Grade", ylabel="Enrollments", title="Distribution of grades, generated data")
    ax.spines[["top", "right"]].set_visible(False)
    plt.show()
```

```julia
dist = cypher"""
    MATCH ()-[e:TOOK]->(c:BigCourse)
    RETURN e.grade AS grade, count(*) AS n ORDER BY grade"""
if dist !== nothing
    fig = Figure(size = (760, 340))
    ax = Axis(fig[1, 1]; xticks = (1:nrow(dist), string.(dist.grade)), xlabel = "Grade",
              ylabel = "Enrollments", title = "Distribution of grades, generated data")
    barplot!(ax, 1:nrow(dist), dist.n; color = "#b0560c")
    hidespines!(ax, :t, :r)
    fig
end
```

### A moving average

A slice of the collected list is the window:

```cypher
MATCH ()-[e:TOOK]->()
WITH e.term AS term, count(*) AS n ORDER BY term
WITH collect(term) AS terms, collect(n) AS ns
UNWIND range(2, size(ns) - 1) AS i
WITH terms[i] AS term, ns[i-2..i+1] AS window
RETURN term, window, round(reduce(s = 0.0, x IN window | s + x) / size(window), 1) AS moving_avg
ORDER BY term;
```

## ⚖️ Compare

| | SQL | SPARQL | Cypher |
|---|---|---|---|
| Running total | One window function | Self-join, or in the program | `collect` and `reduce` |
| Missing values in `avg` | Skipped | The result is empty | Skipped |
| Typical mistake | `count(*)` after a left join | Unbound value in `AVG` | One more value in `RETURN` changes the groups |

## Exercises

```exercise
1. For each student, compute the number of finished courses and the mean grade.
```

```exercise
2. How many credits has each student earned (grade 2.0 or better)?
```

```exercise
3. Which department has the highest share of grades of 3.7 or better?
```

```exercise
4. For Amara, list each grade with its difference from the mean of these grades.
```
