# 8. Capstone: find the bottleneck courses

This notebook goes with chapter 8. You carry one analysis from the raw data to
a chart: *which courses do many others depend on, while students do poorly in
them?*

The steps are the same for each language, so you can work through one of them
or compare all three:

1. Update the grades of spring 2025.
2. Find all dependent courses.
3. Combine dependencies and grades into a score.
4. Check the result and plot it.

## Setup

```setup
```

```python
import matplotlib.pyplot as plt
import pandas as pd
reset()

new_grades = pd.DataFrame(
    [(1, "CS340", 3.0), (2, "CS450", 3.0), (3, "CS201", 3.7), (4, "STAT200", 2.3), (5, "CS201", 1.7), (8, "CS450", 3.7)],
    columns=["student", "course", "grade"])
results = {}
new_grades
```

```julia
using DataFrames, CairoMakie, LibPQ
reset()

new_grades = DataFrame(student = [1, 2, 3, 4, 5, 8],
                       course = ["CS340", "CS450", "CS201", "STAT200", "CS201", "CS450"],
                       grade = [3.0, 3.0, 3.7, 2.3, 1.7, 3.7])
results = Dict{String,DataFrame}()
new_grades
```

## 🟦 SQL

**1. Update** from the data frame, all or nothing:

```python
if selected("sql"):
    with pg().transaction(), pg().cursor() as cur:
        cur.executemany("""UPDATE enrollment SET grade = %s
                           WHERE student_id = %s AND course_id = %s AND term = '2025-01'""",
                        new_grades[["grade", "student", "course"]].values.tolist())
sql("SELECT count(*) AS still_open FROM enrollment WHERE grade IS NULL")
```

```julia
if selected("sql")
    LibPQ.execute(pg(), "BEGIN")
    LibPQ.load!(select(new_grades, :grade, :student, :course), pg(),
        raw"UPDATE enrollment SET grade = $1 WHERE student_id = $2 AND course_id = $3 AND term = '2025-01'")
    LibPQ.execute(pg(), "COMMIT")
end
sql"SELECT count(*) AS still_open FROM enrollment WHERE grade IS NULL"
```

**2. Dependencies.** The view holds every pair of a course and something it
needs, directly or not:

```sql
CREATE VIEW depends_on AS
WITH RECURSIVE d (course_id, prereq_id) AS (
    SELECT course_id, prereq_id FROM prerequisite
    UNION
    SELECT d.course_id, p.prereq_id FROM d JOIN prerequisite p ON p.course_id = d.prereq_id)
SELECT * FROM d;
SELECT prereq_id AS course, count(*) AS dependents FROM depends_on GROUP BY prereq_id ORDER BY dependents DESC, course;
```

**3. Score.** Each measure is computed in its own subquery and then joined:

```python
r = sql("""
    SELECT d.course, dependents, n, mean, dependents * (4 - mean) AS score
    FROM (SELECT prereq_id AS course, count(*) AS dependents FROM depends_on GROUP BY 1) d
    JOIN (SELECT course_id AS course, count(grade) AS n, avg(grade) AS mean
          FROM enrollment GROUP BY 1 HAVING count(grade) > 0) g USING (course)
    ORDER BY score DESC, course""")
if r is not None:
    results["SQL"] = r
r
```

```julia
r = sql"""
    SELECT d.course, dependents, n, mean, dependents * (4 - mean) AS score
    FROM (SELECT prereq_id AS course, count(*) AS dependents FROM depends_on GROUP BY 1) d
    JOIN (SELECT course_id AS course, count(grade) AS n, avg(grade) AS mean
          FROM enrollment GROUP BY 1 HAVING count(grade) > 0) g USING (course)
    ORDER BY score DESC, course"""
r === nothing || (results["SQL"] = r)
r
```

## 🟩 SPARQL

**1. Update.** The rows become a `VALUES` table. The ids come from our own
data frame, and the pattern check refuses anything unexpected:

```python
import re
values = []
for g in new_grades.itertuples():
    assert re.fullmatch(r"[A-Z]+[0-9]+", g.course)
    values.append(f"(:s{int(g.student)} :{g.course} {float(g.grade)})")
sparql("""PREFIX : <http://example.org/uni#>
    INSERT { ?e :grade ?g }
    WHERE { VALUES (?s ?c ?g) { %s }
            ?e :student ?s ; :course ?c ; :term "2025-01" .
            FILTER NOT EXISTS { ?e :grade ?old } }""" % " ".join(values))
sparql("PREFIX : <http://example.org/uni#> SELECT (COUNT(*) AS ?still_open) WHERE { ?e a :Enrollment FILTER NOT EXISTS { ?e :grade ?g } }")
```

```julia
values_rows = map(eachrow(new_grades)) do g
    @assert occursin(r"^[A-Z]+[0-9]+$", g.course)
    "(:s$(g.student) :$(g.course) $(g.grade))"
end
sparql("""PREFIX : <http://example.org/uni#>
    INSERT { ?e :grade ?g }
    WHERE { VALUES (?s ?c ?g) { $(join(values_rows, " ")) }
            ?e :student ?s ; :course ?c ; :term "2025-01" .
            FILTER NOT EXISTS { ?e :grade ?old } }""")
sparql"PREFIX : <http://example.org/uni#> SELECT (COUNT(*) AS ?still_open) WHERE { ?e a :Enrollment FILTER NOT EXISTS { ?e :grade ?g } }"
```

**2. Dependencies:**

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course (COUNT(?later) AS ?dependents)
WHERE { ?later :requires+ ?course } GROUP BY ?course ORDER BY DESC(?dependents) ?course
```

**3. Score:**

```python
r = sparql("""PREFIX : <http://example.org/uni#>
    SELECT ?course ?dependents ?n ?mean (?dependents * (4 - ?mean) AS ?score) WHERE {
      { SELECT ?course (COUNT(?later) AS ?dependents) WHERE { ?later :requires+ ?course } GROUP BY ?course }
      { SELECT ?course (COUNT(*) AS ?n) (AVG(?g) AS ?mean) WHERE { ?e :course ?course ; :grade ?g } GROUP BY ?course }
    } ORDER BY DESC(?score) ?course""")
if r is not None:
    r["course"] = r["course"].str.lstrip(":")
    results["SPARQL"] = r
r
```

```julia
r = sparql"""PREFIX : <http://example.org/uni#>
    SELECT ?course ?dependents ?n ?mean (?dependents * (4 - ?mean) AS ?score) WHERE {
      { SELECT ?course (COUNT(?later) AS ?dependents) WHERE { ?later :requires+ ?course } GROUP BY ?course }
      { SELECT ?course (COUNT(*) AS ?n) (AVG(?g) AS ?mean) WHERE { ?e :course ?course ; :grade ?g } GROUP BY ?course }
    } ORDER BY DESC(?score) ?course"""
if r !== nothing
    r.course = String.(lstrip.(r.course, ':'))
    results["SPARQL"] = r
end
r
```

## 🟧 Cypher

**1. Update.** The data frame becomes a list of maps:

```python
cypher("""UNWIND $rows AS row
          MATCH (:Student {id: row.student})-[e:ENROLLED_IN {term: '2025-01'}]->(:Course {id: row.course})
          SET e.grade = row.grade""", rows=new_grades.to_dict("records"))
cypher("MATCH ()-[e:ENROLLED_IN]->() WHERE e.grade IS NULL RETURN count(e) AS still_open")
```

```julia
cypher(raw"""UNWIND $rows AS row
             MATCH (:Student {id: row.student})-[e:ENROLLED_IN {term: '2025-01'}]->(:Course {id: row.course})
             SET e.grade = row.grade"""; rows = [NamedTuple(x) for x in eachrow(new_grades)])
cypher"MATCH ()-[e:ENROLLED_IN]->() WHERE e.grade IS NULL RETURN count(e) AS still_open"
```

**2. Dependencies:**

```cypher
MATCH (c:Course)<-[:REQUIRES]-+(later)
RETURN c.id AS course, count(DISTINCT later) AS dependents
ORDER BY dependents DESC, course;
```

**3. Score:**

```python
r = cypher("""
    MATCH (c:Course)
    CALL (c) { MATCH (c)<-[:REQUIRES]-+(later) RETURN count(DISTINCT later) AS dependents }
    CALL (c) { MATCH (c)<-[e:ENROLLED_IN]-() RETURN count(e.grade) AS n, avg(e.grade) AS mean }
    WITH * WHERE dependents > 0 AND n > 0
    RETURN c.id AS course, dependents, n, mean, dependents * (4 - mean) AS score
    ORDER BY score DESC, course""")
if r is not None:
    results["Cypher"] = r
r
```

```julia
r = cypher"""
    MATCH (c:Course)
    CALL (c) { MATCH (c)<-[:REQUIRES]-+(later) RETURN count(DISTINCT later) AS dependents }
    CALL (c) { MATCH (c)<-[e:ENROLLED_IN]-() RETURN count(e.grade) AS n, avg(e.grade) AS mean }
    WITH * WHERE dependents > 0 AND n > 0
    RETURN c.id AS course, dependents, n, mean, dependents * (4 - mean) AS score
    ORDER BY score DESC, course"""
r === nothing || (results["Cypher"] = r)
r
```

## 4. Check and plot

If you ran several languages, their scores must agree up to rounding:

```python
table = pd.concat({k: v.set_index("course")["score"].astype(float) for k, v in results.items()}, axis=1)
print("largest difference between systems:", float((table.max(axis=1) - table.min(axis=1)).max().round(9)))
table.round(2)
```

```julia
tables = [select(v, :course, :score => k) for (k, v) in sort(collect(results); by = first)]
table = length(tables) == 1 ? tables[1] : innerjoin(tables...; on = :course)
scores = Matrix(table[:, 2:end])
println("largest difference between systems: ", round(maximum(maximum(scores; dims = 2) .- minimum(scores; dims = 2)); digits = 9))
table
```

```python
first = next(iter(results.values())).sort_values("score")
fig, ax = plt.subplots(figsize=(8, 3.8))
bars = ax.barh(first["course"], first["score"].astype(float), color="#4a6078")
ax.bar_label(bars, labels=[f"{d} dependents, mean {float(m):.2f} (n = {n})" for d, m, n in
                           zip(first["dependents"], first["mean"], first["n"])], padding=4, fontsize=9)
ax.set(xlabel="Score: dependents × (4 − mean grade)", title="Bottleneck courses", xlim=(0, 6))
ax.spines[["top", "right"]].set_visible(False)
plt.show()
```

```julia
top = sort(first(values(results)), :score)
fig = Figure(size = (800, 380))
ax = Axis(fig[1, 1]; yticks = (1:nrow(top), String.(top.course)), title = "Bottleneck courses",
          xlabel = "Score: dependents × (4 − mean grade)", limits = (0, 6, nothing, nothing))
barplot!(ax, 1:nrow(top), Float64.(top.score); direction = :x, color = "#4a6078",
         bar_labels = ["$(r.dependents) dependents, mean $(round(r.mean; digits = 2)) (n = $(r.n))" for r in eachrow(top)],
         label_size = 12)
hidespines!(ax, :t, :r)
fig
```

**Reading the chart.** Introduction to Programming has the highest score. Many
courses depend on it, and its mean grade is among the lowest. Data Structures
and Calculus I follow closely. The scores of courses with one or two grades
say little. That is why the labels show the number of grades.

## Exercises

```exercise
1. Weight the score by the number of students. Does the order change?
```

```exercise
2. Report the students at risk: a mean grade below 3.0, or any grade below 2.0.
```

```exercise
3. Repeat the analysis with the big data set (load_big). Which step is slowest?
```
