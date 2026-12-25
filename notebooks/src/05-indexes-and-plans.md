# 5. Indexes, performance and query plans

This notebook goes with chapter 5. You will measure queries before and after
adding an index, and read the plans that explain the difference.

Timings vary from run to run and from computer to computer. Look at the order
of magnitude and at the plans.

## Setup

```setup
```

```python
import statistics, time
load_big()
reset()

def milliseconds(f, repeat=20):
    """Median time of f in milliseconds. The first run warms up caches and is not counted."""
    f()
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        f()
        times.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(times), 2)
```

```julia
using DataFrames
load_big()
reset()

"Median time of f in milliseconds. The first run warms up caches and is not counted."
function milliseconds(f; times = 20)
    f()
    t = sort([1000 * @elapsed(f()) for _ in 1:times])
    round(t[length(t) ÷ 2]; digits = 2)
end;
```

## 🟦 SQL

The query: which students failed the course CS220? First the plan without a
fitting index:

```python
query = """SELECT student_id, term FROM big.enrollment WHERE course_id = 'CS220' AND grade < 1.0"""
show_plan(sql("EXPLAIN (ANALYZE, BUFFERS) " + query))
before = milliseconds(lambda: sql(query)) if selected("sql") else None
print("\nmedian:", before, "ms")
```

```julia
query = "SELECT student_id, term FROM big.enrollment WHERE course_id = 'CS220' AND grade < 1.0"
show_plan(sql("EXPLAIN (ANALYZE, BUFFERS) " * query))
before = selected("sql") ? milliseconds(() -> sql(query)) : nothing
println("\nmedian: ", before, " ms")
```

The line *Rows Removed by Filter* shows the waste: nearly 20,000 rows were read
to find a handful. Now the same with an index on the two columns:

```sql
CREATE INDEX enrollment_course_grade ON big.enrollment (course_id, grade);
ANALYZE big.enrollment;
```

```python
show_plan(sql("EXPLAIN (ANALYZE, BUFFERS) " + query))
if selected("sql"):
    print("\nbefore:", before, "ms   after:", milliseconds(lambda: sql(query)), "ms")
```

```julia
show_plan(sql("EXPLAIN (ANALYZE, BUFFERS) " * query))
if selected("sql")
    println("\nbefore: ", before, " ms   after: ", milliseconds(() -> sql(query)), " ms")
end
```

The measured time includes the way to the server and back, and the conversion
to a data frame. The plan shows the time inside the server alone.

### When the planner ignores the index

This condition is true for most rows. Reading the table from start to end is
then cheaper than jumping between index and table:

```python
show_plan(sql("EXPLAIN SELECT * FROM big.enrollment WHERE grade >= 1.0"))
```

```julia
show_plan(sql"EXPLAIN SELECT * FROM big.enrollment WHERE grade >= 1.0")
```

A function around the column also hides it from the index:

```python
show_plan(sql("EXPLAIN SELECT * FROM big.student WHERE lower(email) = 's77@big.example'"))
sql("CREATE INDEX student_email_lower ON big.student (lower(email)); ANALYZE big.student")
print()
show_plan(sql("EXPLAIN SELECT * FROM big.student WHERE lower(email) = 's77@big.example'"))
```

```julia
show_plan(sql"EXPLAIN SELECT * FROM big.student WHERE lower(email) = 's77@big.example'")
sql"CREATE INDEX student_email_lower ON big.student (lower(email)); ANALYZE big.student"
println()
show_plan(sql"EXPLAIN SELECT * FROM big.student WHERE lower(email) = 's77@big.example'")
```

### What an index costs

```sql
SELECT indexrelname AS index, pg_size_pretty(pg_relation_size(indexrelid)) AS size, idx_scan AS times_used
FROM pg_stat_user_indexes WHERE schemaname = 'big' AND relname = 'enrollment'
ORDER BY pg_relation_size(indexrelid) DESC;
```

An index that is never used only slows down inserts. The column `times_used`
helps you find such indexes in a real system. The counter is updated with a
short delay.

## 🟩 SPARQL

All triple indexes exist already. What you control is how much work the
patterns cause. Compare two ways to ask for the same thing. The first computes
a value for every student; the second starts from a known value:

```python
P = "PREFIX : <http://example.org/uni#> "
slow = P + 'SELECT ?s WHERE { ?s a :Student ; :email ?m . FILTER (STRSTARTS(?m, "s77@")) }'
fast = P + 'SELECT ?s WHERE { ?s :email "s77@big.example" }'
if selected("sparql"):
    print("filter on text:", milliseconds(lambda: sparql(slow, ds="big")), "ms")
    print("known value:   ", milliseconds(lambda: sparql(fast, ds="big")), "ms")
```

```julia
P = "PREFIX : <http://example.org/uni#> "
slow = P * "SELECT ?s WHERE { ?s a :Student ; :email ?m . FILTER (STRSTARTS(?m, \"s77@\")) }"
fast = P * "SELECT ?s WHERE { ?s :email \"s77@big.example\" }"
if selected("sparql")
    println("filter on text: ", milliseconds(() -> sparql(slow; ds = "big")), " ms")
    println("known value:    ", milliseconds(() -> sparql(fast; ds = "big")), " ms")
end
```

### An accidental cartesian product

In the first query, the two patterns share no variable. Every course meets
every enrollment, which gives 60 × 19,937 rows, over a million:

```python
cross  = P + "SELECT (COUNT(*) AS ?n) WHERE { ?c a :Course . ?e :student ?s }"
joined = P + "SELECT (COUNT(*) AS ?n) WHERE { ?e :course ?c ; :student ?s }"
if selected("sparql"):
    print("no shared variable:", sparql(cross, ds="big")["n"][0], "rows,", milliseconds(lambda: sparql(cross, ds="big"), 5), "ms")
    print("joined:            ", sparql(joined, ds="big")["n"][0], "rows,", milliseconds(lambda: sparql(joined, ds="big"), 5), "ms")
```

```julia
cross  = P * "SELECT (COUNT(*) AS ?n) WHERE { ?c a :Course . ?e :student ?s }"
joined = P * "SELECT (COUNT(*) AS ?n) WHERE { ?e :course ?c ; :student ?s }"
if selected("sparql")
    println("no shared variable: ", sparql(cross; ds = "big").n[1], " rows, ", milliseconds(() -> sparql(cross; ds = "big"); times = 5), " ms")
    println("joined:             ", sparql(joined; ds = "big").n[1], " rows, ", milliseconds(() -> sparql(joined; ds = "big"); times = 5), " ms")
end
```

### Limit first, then look up the details

The subquery picks three students. Only their names are fetched:

```sparql
# dataset: big
PREFIX : <http://example.org/uni#>
SELECT ?name ?n WHERE {
  { SELECT ?s (COUNT(*) AS ?n) WHERE { ?e :student ?s ; :grade 4.0 }
    GROUP BY ?s ORDER BY DESC(?n) ?s LIMIT 3 }
  ?s :name ?name .
}
ORDER BY DESC(?n) ?name
```

To see the plan that Jena makes, use the command line tool, as shown in the
chapter: `docker compose exec fuseki arq --explain --data ... --query ...`.

## 🟧 Cypher

`PROFILE` counts db hits. Without an index, every student is checked:

```cypher
PROFILE MATCH (s:BigStudent) WHERE s.email = 's77@big.example' RETURN s.name;
```

```cypher
CREATE INDEX big_student_email IF NOT EXISTS FOR (s:BigStudent) ON (s.email);
CALL db.awaitIndexes();
```

```cypher
PROFILE MATCH (s:BigStudent) WHERE s.email = 's77@big.example' RETURN s.name;
```

From about 4,000 db hits down to a handful. After the starting node is found,
the relationships need no index at all:

```cypher
PROFILE
MATCH (s:BigStudent {email: 's77@big.example'})-[e:TOOK]->(c:BigCourse)
WHERE e.grade = 4.0
RETURN c.id;
```

### Where does the planner start?

This pattern can be read from the student or from the course. The planner
compares estimates. Here both ends are found through an index, and the
planner only checks whether a relationship connects them. The operator
`CartesianProduct` in this plan is harmless, because each side has one row:

```cypher
PROFILE
MATCH (s:BigStudent {email: 's77@big.example'})-[e:TOOK]->(c:BigCourse {id: 'CS220'})
RETURN count(e);
```

```cypher
PROFILE
MATCH (s:BigStudent)-[e:TOOK]->(c:BigCourse {id: 'CS220'})
WHERE s.email ENDS WITH '77@big.example'
RETURN count(e);
```

In this second query the range index on `email` does not support `ENDS WITH`,
so the search starts at the course and checks each of its students. A text
index would help if this were a frequent question.

## ⚖️ Compare

| Sign of trouble | SQL | SPARQL | Cypher |
|---|---|---|---|
| Reads too much | `Seq Scan` with many *Rows Removed* | `FILTER` on a text function | `NodeByLabelScan` |
| Cartesian product | `Nested Loop` without condition | Patterns without a shared variable | `CartesianProduct` |
| Wrong estimate | `rows=` far from the actual rows | not shown | estimated rows far from rows |

## Exercises

```exercise
1. Look at the plan for all enrollments of the term 2023-01. How many rows are read, how many returned?
```

```exercise
2. Find the students whose name starts with Ada. Which index helps?
```

```exercise
3. Write a query with an accidental cartesian product. Compare its plan with the corrected one.
```
