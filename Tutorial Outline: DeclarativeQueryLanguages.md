
# Tutorial Outline: Declarative Query Languages (SQL, SPARQL, OpenCypher)

**Design principles.** Each chapter has seven sections in a fixed order. Sections 1–3 are independent, so a reader can follow one, two or all three languages. Section 4 is the comparison. Sections 5–7 are the advanced material, one per language. A reader can stop after Sections 1–3 or after Section 4. Every chapter uses the same running domain, so examples carry across languages.

**Running domain.** A university course dataset with Students, Courses, Instructors, Enrollments (with grade and term) and Prerequisites. It is relational, graph-shaped and small enough to type by hand. A larger generated dataset is used for the indexing and windowing examples.

**Concrete systems.** PostgreSQL (SQL), Apache Jena Fuseki (SPARQL), Neo4j (OpenCypher). Each section has a short "portable" part and a "system-specific" callout box.

**Version targets.** I wrote these from general knowledge and did not verify them against current releases. Pin exact versions before publishing. Likely targets are PostgreSQL 16 or 17, Fuseki 5, Neo4j 5 or 2025.x, SPARQL 1.1 (check for 1.2 status), and OpenCypher or the new ISO GQL where relevant.

______________________________________________________________________

## Front Matter

- **0.1 Audience and how to read the book:** reading paths (SQL-only, SQL+SPARQL, all three, "stop at the core", "stop at the comparison").
- **0.2 Environment setup** (Docker Compose with Postgres, Fuseki and Neo4j; client tools: `psql`, Fuseki UI/`curl`, Neo4j Browser/`cypher-shell`).
- **0.3 The running dataset:** the ER diagram, RDF graph and property graph side by side.
- **0.4 Data-model primer:** the three models in one page each (tables and rows, triples and IRIs, nodes, relationships and properties).
- **0.5 What "declarative" means:** what vs. how, query planners, and a first look at `EXPLAIN`.

______________________________________________________________________

## Chapter 1: Defining Structure and Loading Data

**1. SQL core**

- `CREATE TABLE`, data types, primary and foreign keys, `NOT NULL`, `CHECK`, `UNIQUE`
- Bulk load: `COPY` and `\copy` from CSV, plus `INSERT ... VALUES`
- Postgres callout: schemas, `SERIAL` vs. `GENERATED AS IDENTITY`

**2. SPARQL core**

- Schema is optional: RDF, prefixes, IRIs, literals and datatypes, blank nodes
- Brief note on RDFS/OWL/SHACL as optional schema layers (pointer only)
- Creating a dataset in Fuseki (TDB2, in-memory) and loading Turtle via the UI, `curl` to the Graph Store Protocol, `s-put`, or `LOAD <url>`
- Named graphs

**3. Cypher core**

- Implicit labels and properties, optional constraints (`CREATE CONSTRAINT`)
- `CREATE` for nodes and relationships
- Bulk load: `LOAD CSV WITH HEADERS`, `MERGE` for idempotent loads, `neo4j-admin import` mention
- Neo4j callout: batching with `CALL { } IN TRANSACTIONS`

**4. Similarities and differences**

- Table: how each language defines structure, identifies things, loads data and handles missing schema
- Key idea: rows vs. triples vs. property graphs, and keys vs. IRIs vs. internal IDs

**5. Advanced SQL:** DDL migrations, partitioned tables, generated columns, `JSONB` columns, foreign-data wrappers for loading, `COPY` pipelines

**6. Advanced SPARQL:** SHACL validation on load (Jena `shacl` CLI), loading into multiple named graphs, Fuseki config assemblers, text and spatial indexes at dataset creation

**7. Advanced Cypher:** schema constraints and property types, `apoc.load.*` and `apoc.periodic.iterate`, importing from JSON and relational sources, admin bulk import

______________________________________________________________________

## Chapter 2: Inserting, Updating and Deleting

**1. SQL core**

- `INSERT`, `UPDATE`, `DELETE`, `RETURNING`
- Transactions: `BEGIN`/`COMMIT`/`ROLLBACK`
- Referential actions (`ON DELETE CASCADE`)

**2. SPARQL core**

- SPARQL Update: `INSERT DATA`, `DELETE DATA`, `DELETE/INSERT ... WHERE`, `DROP`/`CLEAR`
- Updating inside named graphs (`WITH`, `GRAPH`)
- Fuseki's `/update` endpoint

**3. Cypher core**

- `CREATE`, `SET`, `REMOVE`, `DELETE`, `DETACH DELETE`
- `MERGE` with `ON CREATE`/`ON MATCH`
- Implicit transactions

**4. Similarities and differences**

- Table comparing the update model: set-based vs. pattern-based, upsert idioms (`ON CONFLICT` vs. `DELETE/INSERT` vs. `MERGE`), transaction semantics, integrity enforcement

**5. Advanced SQL:** `INSERT ... ON CONFLICT` (upsert), the `MERGE` statement, isolation levels, row locking (`SELECT ... FOR UPDATE`), triggers, `UPDATE ... FROM`

**6. Advanced SPARQL:** conditional updates, patterns for versioning and provenance with named graphs, RDF-star for annotations, update performance and batching

**7. Advanced Cypher:** concurrency and locking behavior, `MERGE` pitfalls and uniqueness constraints, `FOREACH`, `CALL {} IN TRANSACTIONS`, bulk mutation with APOC

______________________________________________________________________

## Chapter 3: Querying Basics: Select, Filter, Sort

**1. SQL core:** `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`/`OFFSET`, `DISTINCT`, `LIKE`, `IN`, `NULL` logic, basic `JOIN`

**2. SPARQL core:** `SELECT`, basic graph patterns, `FILTER`, `OPTIONAL`, `ORDER BY`, `LIMIT`/`OFFSET`, `DISTINCT`, `regex`, `BIND`, other query forms (`ASK`, `CONSTRUCT`, `DESCRIBE`), and Fuseki's query UI

**3. Cypher core:** `MATCH`, `WHERE`, `RETURN`, `ORDER BY`, `SKIP`/`LIMIT`, `OPTIONAL MATCH`, `WITH`, relationship patterns, variable-length paths (intro)

**4. Similarities and differences**

- Side-by-side table of the same ten questions in all three languages
- Topics: joins vs. patterns vs. traversals, NULL vs. unbound vs. missing property, three-valued logic, result shape (rows, bindings, records), duplicates and set vs. bag semantics

**5. Advanced SQL:** join types and join algorithms (via `EXPLAIN`), subqueries (correlated, `EXISTS`), set operations, `LATERAL`, `CASE`

**6. Advanced SPARQL:** `UNION`, `MINUS`, `FILTER NOT EXISTS`, subqueries, `VALUES`, `BIND`, property paths (`+`, `*`, `/`, `|`, `^`), language tags and datatypes

**7. Advanced Cypher:** variable-length and shortest paths (`shortestPath`, `allShortestPaths`), quantified path patterns (Neo4j 5), list and pattern comprehensions, `UNWIND`, `CASE`, `EXISTS {}` and `COUNT {}` subqueries

______________________________________________________________________

## Chapter 4: Aggregation, Grouping and Windowing

**1. SQL core:** `COUNT`/`SUM`/`AVG`/`MIN`/`MAX`, `GROUP BY`, `HAVING`, `FILTER (WHERE ...)` on aggregates

**2. SPARQL core:** aggregates, `GROUP BY`, `HAVING`, `GROUP_CONCAT`, `SAMPLE`, aggregates in subqueries

**3. Cypher core:** implicit grouping in `RETURN`/`WITH`, `count`, `collect`, `sum`, `avg`, `min`, `max`, `DISTINCT` inside aggregates

**4. Similarities and differences:** explicit vs. implicit grouping, aggregates over empty sets, the `collect` vs. `array_agg` vs. `GROUP_CONCAT` family, and how each handles windowing (native, absent, or emulated)

**5. Advanced SQL:** window functions (`OVER`, `PARTITION BY`, `ORDER BY`, frames), `RANK`/`DENSE_RANK`/`ROW_NUMBER`, `LAG`/`LEAD`, running totals, moving averages, `GROUPING SETS`/`ROLLUP`/`CUBE`, ordered-set aggregates (`percentile_cont`)

**6. Advanced SPARQL:** emulating windows and ranking (subqueries, counting with `FILTER`), top-N per group, nested aggregation, and notes on engine-specific extensions

**7. Advanced Cypher:** emulating windows with `collect()` + `UNWIND` + index, `reduce()`, top-N per group, and APOC functions for rolling and statistical work

______________________________________________________________________

## Chapter 5: Indexes, Performance and Query Plans

**1. SQL core:** B-tree indexes, unique and composite indexes, `EXPLAIN`/`EXPLAIN ANALYZE`, seq scan vs. index scan

**2. SPARQL core:** the triple-index model (SPO, POS, OSP) in TDB2, why no `CREATE INDEX` is needed, the `arq`/`tdb2.tdbstats` tools, and query logging

**3. Cypher core:** range, text and point indexes, uniqueness constraints (which create indexes), `EXPLAIN`/`PROFILE`, and db hits

**4. Similarities and differences:** table comparing what the user controls vs. what the engine controls; planner statistics; cost-based vs. rule-based planning; common anti-patterns in each language (cartesian products, unbounded paths, unselective patterns)

**5. Advanced SQL:** GIN/GiST/BRIN/hash indexes, partial and expression indexes, covering indexes (`INCLUDE`), `pg_stat_statements`, `VACUUM`/`ANALYZE`, and materialized views

**6. Advanced SPARQL:** the `jena-text` (Lucene) index, GeoSPARQL index, query optimizer options and join-order hints, inference and its cost

**7. Advanced Cypher:** full-text and vector indexes, composite and relationship-property indexes, query hints (`USING INDEX`), Cypher runtimes (slotted, pipelined, parallel)

______________________________________________________________________

## Chapter 6: Recursion, Paths and Graph Questions

This chapter is the natural place for common table expressions (CTEs), property paths and path patterns.

**1. SQL core:** non-recursive CTEs (`WITH`), views, and subquery readability

**2. SPARQL core:** property paths for transitive closure (`prereq+`), and `rdfs:subClassOf*` hierarchies

**3. Cypher core:** variable-length patterns (`[:PREREQ*1..5]`), path variables, `nodes(p)` and `relationships(p)`

**4. Similarities and differences:** the same question ("all transitive prerequisites of a course") in all three languages, covering readability, cycle handling, path return, and performance

**5. Advanced SQL:** `WITH RECURSIVE` (hierarchies, graph traversal, cycle detection with `CYCLE` and `SEARCH` clauses), recursive CTE pitfalls, and `ltree`

**6. Advanced SPARQL:** limits of property paths (no path return, cardinality semantics), emulating path retrieval, and reasoning-based alternatives (RDFS/OWL rules in Jena)

**7. Advanced Cypher:** shortest and weighted paths, quantified path patterns, and Graph Data Science library (centrality, community detection, pathfinding)

______________________________________________________________________

## Chapter 7: Extensions and Ecosystem

**1. SQL core:** schemas and roles, views, and functions, with Postgres's extension system introduced via `CREATE EXTENSION`

**2. SPARQL core:** endpoints and protocols (Query, Update, Graph Store), result formats (JSON, CSV, XML, Turtle), and calling Fuseki from a script

**3. Cypher core:** drivers and Bolt, parameters (`$param`), and procedures with `CALL ... YIELD`

**4. Similarities and differences:** the protocol and driver landscape (JDBC/psycopg, SPARQL HTTP, Bolt), parameterization and injection safety, and standards status (ISO SQL, W3C SPARQL, openCypher and ISO GQL)

**5. Advanced SQL (Postgres):**

- Extensions: `pgvector`, PostGIS, `pg_trgm`, `postgres_fdw`
- **Cypher in Postgres: Apache AGE**
    - Install and load, `ag_catalog`, `create_graph`
    - Running `cypher()` inside SQL, `agtype`, mixing SQL and Cypher in one query
    - Limitations vs. Neo4j
- JSONB querying, PL/pgSQL, and SQL/PGQ (SQL:2023 property graph queries), including its Postgres support status

**6. Advanced SPARQL (Fuseki/Jena):**

- Federated queries: `SERVICE`, `SERVICE SILENT`, querying Wikidata or DBpedia alongside local data, join order and performance, security (disabling or allow-listing SERVICE)
- `VALUES` for pushing bindings, and custom functions in Jena
- SHACL, inference and GeoSPARQL

**7. Advanced Cypher (Neo4j):**

- APOC (procedures, functions, triggers, virtual nodes)
- Graph Data Science library
- Vector search and GenAI integrations
- Fabric and composite databases (federation), plus Bolt drivers and `neo4j-admin`
- Cypher 5 vs. Cypher 25 and GQL alignment

______________________________________________________________________

## Chapter 8: Capstone: One Question, Three Systems

**1. SQL core** through **3. Cypher core:** an end-to-end mini-project (curriculum analytics: load, update, query, aggregate, index) done in all three systems in the same order.

**4. Similarities and differences:** a final decision matrix covering data shape, schema flexibility, interoperability and linked data, traversal depth, analytics and windowing, tooling, and scalability.

**5.–7. Advanced:** one hybrid scenario per language (a SQL warehouse view over graph data, a federated SPARQL query across two endpoints, and a Neo4j recommendation query).

______________________________________________________________________

## Appendices

- **A. Cheat sheet:** a three-column syntax mapping (create, insert, select, filter, aggregate, path).
- **B. Setup files:** `docker-compose.yml`, the dataset in CSV, Turtle and Cypher forms, and the scripts.
- **C. Exercises and solutions** per chapter, tagged by language so readers can do only theirs.
- **D. Troubleshooting:** common errors in each system.
- **E. Further reading:** the SQL standard, the W3C SPARQL 1.1 specs, the openCypher and GQL documents, and the Postgres, Jena and Neo4j manuals.

______________________________________________________________________

## Authoring Conventions

- Each section opens with a "Goal" line, a minimal runnable example, then variations, a "Portable vs. system-specific" callout, and 3–5 exercises.
- Section 4 of each chapter always uses a table, and each table uses the same questions as the language sections.
- Consistent visual tags (for example 🟦 SQL, 🟩 SPARQL, 🟧 Cypher) let readers skim to their language.
- Every code block is tested against the pinned Docker images. CI can run the examples and compare outputs, which suits a Git-based workflow.

I can expand any chapter into a full draft, with runnable examples for each language. I can also generate the Docker Compose setup and dataset files.

