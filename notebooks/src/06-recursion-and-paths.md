# 6. Recursion, paths and graph questions

This notebook goes with chapter 6. The running question is: *what do you need
before the capstone project CS490, and in which order can you take it?*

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

### Watch the recursion

`WITH RECURSIVE` works in rounds. The column `round` shows in which round a
row was found:

```sql
WITH RECURSIVE needed AS (
    SELECT prereq_id AS course, 1 AS round
    FROM prerequisite WHERE course_id = 'CS490'
    UNION
    SELECT p.prereq_id, n.round + 1
    FROM needed n JOIN prerequisite p ON p.course_id = n.course
)
SELECT round, string_agg(course, ', ' ORDER BY course) AS found
FROM needed GROUP BY round ORDER BY round;
```

CS201 appears in rounds 2 and 3, because two routes of different length lead
to it. The *last* round in which a course appears tells you how early you must
take it. That gives a study plan:

```sql
WITH RECURSIVE needed AS (
    SELECT prereq_id AS course, 1 AS depth
    FROM prerequisite WHERE course_id = 'CS490'
    UNION
    SELECT p.prereq_id, n.depth + 1
    FROM needed n JOIN prerequisite p ON p.course_id = n.course
), latest AS (SELECT course, max(depth) AS depth FROM needed GROUP BY course)
SELECT max(depth) OVER () - depth + 1 AS semester, course, title, credits
FROM latest JOIN course ON course_id = course
ORDER BY semester, course;
```

### Cycles

A wrong entry creates a loop. A `UNION` without extra columns ends anyway,
since no new row appears. With a depth column, every round looks new and the
query would run forever. A limit is a simple protection:

```python
if selected("sql"):
    with pg().transaction(force_rollback=True):         # try it, then undo it
        pg().execute("INSERT INTO prerequisite VALUES ('CS101', 'CS490')")
        print(sql("""
            WITH RECURSIVE needed AS (
                SELECT prereq_id AS course, 1 AS depth FROM prerequisite WHERE course_id = 'CS490'
                UNION
                SELECT p.prereq_id, n.depth + 1 FROM needed n JOIN prerequisite p ON p.course_id = n.course
                WHERE n.depth < 20)
            SELECT max(depth) AS rounds, count(*) AS rows, count(DISTINCT course) AS courses FROM needed"""))
```

```julia
if selected("sql")
    sql"BEGIN"                                          # try it, then undo it
    sql"INSERT INTO prerequisite VALUES ('CS101', 'CS490')"
    display(sql"""
        WITH RECURSIVE needed AS (
            SELECT prereq_id AS course, 1 AS depth FROM prerequisite WHERE course_id = 'CS490'
            UNION
            SELECT p.prereq_id, n.depth + 1 FROM needed n JOIN prerequisite p ON p.course_id = n.course
            WHERE n.depth < 20)
        SELECT max(depth) AS rounds, count(*) AS rows, count(DISTINCT course) AS courses FROM needed""")
    sql"ROLLBACK"
end
```

All twenty rounds were used, and CS490 is now among its own prerequisites. In
real queries, prefer the `CYCLE` clause from the chapter.

## 🟩 SPARQL

### Reachability is one character

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course ?title WHERE { :CS490 :requires+ ?course . ?course :title ?title } ORDER BY ?course
```

Combine the path with other patterns. Which of these has Chen (`:s3`) not
finished?

```sparql
PREFIX : <http://example.org/uni#>
SELECT ?course WHERE {
  :CS490 :requires+ ?course .
  FILTER NOT EXISTS { ?e :student :s3 ; :course ?course ; :grade ?g }
}
ORDER BY ?course
```

### Rebuild the routes in your program

A property path does not return the route. Ask for the edges and do the rest
here. The function below walks through the edges and lists all routes:

```python
edges = sparql("""PREFIX : <http://example.org/uni#>
    SELECT ?a ?b WHERE { :CS490 :requires* ?a . ?a :requires ?b }""")

def routes(graph, start, goal, seen=()):
    if start == goal:
        yield [*seen, goal]
    for nxt in graph.get(start, []):
        if nxt not in seen:                 # never visit a course twice: safe with cycles
            yield from routes(graph, nxt, goal, (*seen, start))

if edges is not None:
    graph = edges.groupby("a")["b"].apply(list).to_dict()
    for r in sorted(routes(graph, ":CS490", ":MATH101"), key=len):
        print(len(r) - 1, "steps:", " -> ".join(r))
    longest = max((r for c in set(edges["b"]) for r in routes(graph, ":CS490", c)), key=len)
    print("longest chain:", len(longest) - 1, "steps:", " -> ".join(longest))
```

```julia
links = sparql"""PREFIX : <http://example.org/uni#>
    SELECT ?a ?b WHERE { :CS490 :requires* ?a . ?a :requires ?b }"""

function routes(graph, start, goal, seen = String[])
    start == goal && return [[seen; goal]]
    found = Vector{String}[]
    for nxt in get(graph, start, String[])
        nxt in seen || append!(found, routes(graph, nxt, goal, [seen; start]))   # safe with cycles
    end
    found
end

if links !== nothing
    graph = Dict(a => links.b[links.a .== a] for a in unique(links.a))
    for r in sort(routes(graph, ":CS490", ":MATH101"); by = length)
        println(length(r) - 1, " steps: ", join(r, " -> "))
    end
    all_routes = reduce(vcat, [routes(graph, ":CS490", c) for c in unique(links.b)])
    longest = argmax(length, all_routes)
    println("longest chain: ", length(longest) - 1, " steps: ", join(longest, " -> "))
end
```

@python For larger graphs, hand the edges to a library such as networkx.
@julia For larger graphs, hand the edges to a library such as Graphs.jl. The last section of this notebook does that.

## 🟧 Cypher

### The path is a value

```cypher
MATCH p = (:Course {id: 'CS490'})-[:REQUIRES]->+(:Course {id: 'MATH101'})
RETURN [c IN nodes(p) | c.id] AS route, length(p) AS steps,
       reduce(s = 0, c IN tail(nodes(p)) | s + c.credits) AS credits_on_the_way
ORDER BY steps, route;
```

### A study plan

The longest route to each course gives the latest possible semester, as in the
SQL version:

```cypher
MATCH p = (:Course {id: 'CS490'})-[:REQUIRES]->+(c)
WITH c, max(length(p)) AS depth
WITH collect({c: c, depth: depth}) AS rows, max(depth) AS total
UNWIND rows AS r
WITH r, total ORDER BY r.c.id
RETURN total - r.depth + 1 AS semester, collect(r.c.id) AS courses, sum(r.c.credits) AS credits
ORDER BY semester;
```

### Who is connected to whom?

Follow enrollments in both directions. Two students are one *handshake* apart
if they took the same course:

```cypher
MATCH (a:Student {name: 'Diego Ramos'}), (b:Student)
WHERE a <> b
OPTIONAL MATCH p = SHORTEST 1 (a)-[:ENROLLED_IN]-+(b)
RETURN b.name AS name, length(p) / 2 AS handshakes
ORDER BY handshakes, name;
```

George has no enrollment and is connected to nobody, so the number is missing.

### Algorithms on a projected graph

Which course is the most important stepping stone? *Betweenness* counts how
many shortest routes pass through a node:

```cypher
CALL gds.graph.drop('courses', false) YIELD graphName RETURN count(*) AS dropped;
MATCH (a:Course)-[:REQUIRES]->(b:Course)
RETURN gds.graph.project('courses', a, b) AS projected;
CALL gds.betweenness.stream('courses') YIELD nodeId, score
RETURN gds.util.asNode(nodeId).id AS course, score
ORDER BY score DESC, course LIMIT 5;
```

```cypher
CALL gds.graph.drop('courses') YIELD graphName RETURN graphName;
```

## ⚖️ The graph in your program

Any of the systems can deliver the edges. Then a graph library in your
language takes over. A *topological order* lists the courses so that each
comes after its prerequisites:

```python
from graphlib import TopologicalSorter

source = next((f for f in (
    lambda: sql("SELECT course_id AS a, prereq_id AS b FROM prerequisite") if selected("sql") else None,
    lambda: cypher("MATCH (x)-[:REQUIRES]->(y) RETURN x.id AS a, y.id AS b") if selected("cypher") else None,
    lambda: sparql("PREFIX : <http://example.org/uni#> SELECT ?a ?b WHERE { ?a :requires ?b }"),
) if f() is not None))
edges = source().sort_values(["a", "b"])
needs = edges.groupby("a")["b"].apply(list).to_dict()
print(" -> ".join(TopologicalSorter(needs).static_order()))
```

```julia
using Graphs

links = selected("sql")    ? sql"SELECT course_id AS a, prereq_id AS b FROM prerequisite" :
        selected("cypher") ? cypher"MATCH (x)-[:REQUIRES]->(y) RETURN x.id AS a, y.id AS b" :
        sparql"PREFIX : <http://example.org/uni#> SELECT ?a ?b WHERE { ?a :requires ?b }"
names = sort(union(links.a, links.b))
number = Dict(n => i for (i, n) in enumerate(names))
g = SimpleDiGraph(length(names))
foreach(r -> add_edge!(g, number[r.b], number[r.a]), eachrow(links))    # prerequisite -> course
println(join(names[topological_sort_by_dfs(g)], " -> "))
```

## Exercises

```exercise
1. Which courses can you take after MATH101, directly or indirectly?
```

```exercise
2. Which courses are prerequisites of both CS490 and STAT310?
```

```exercise
3. How many steps has the longest chain that starts at CS490? Check it against the output above.
```

```exercise
4. For Chen, list the courses whose prerequisites are all finished and that are not taken yet.
```
