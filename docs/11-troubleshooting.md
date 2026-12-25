---
title: "C. Troubleshooting"
description: "Common errors with their causes, the files of the repository, and further reading."
weight: 12
---

# C. Troubleshooting and further reading

## C.1 Docker and ports

| Symptom | Cause and remedy |
|---------|------------------|
| `port is already allocated` | Another program uses the port. Choose a different one, for example `PG_PORT=5433 docker compose up -d`, and set the same variable for the notebooks. |
| A container stops again | Read its log: `docker compose logs neo4j`. Often Docker has too little memory; the three servers need about 4 GB. |
| Data are gone | `docker compose down` removes the containers with their data. Use `docker compose stop` to pause, and `tools/load-data.sh` to load again. |

## C.2 🟦 PostgreSQL

| Message | Cause and remedy |
|---------|------------------|
| `relation "student" does not exist` | The data are not loaded, or the schema is not on the search path: `SET search_path = uni, public` |
| `column "x" must appear in the GROUP BY clause` | Add the column to `GROUP BY` or put it into an aggregate |
| `current transaction is aborted` | An earlier statement failed; send `ROLLBACK` |
| `violates foreign key constraint` | Insert the target row first, or delete the referring rows first |
| `VACUUM cannot run inside a transaction block` | Send it alone, with autocommit on |
| `function cypher(...) does not exist` | Run `LOAD 'age'` and add `ag_catalog` to the search path in this session |

## C.3 🟩 Fuseki

| Symptom | Cause and remedy |
|---------|------------------|
| Empty result, no error | A wrong prefix or a misspelled predicate. Test with `SELECT * WHERE { ?s ?p ?o } LIMIT 10`. |
| `Unresolved prefixed name` | A `PREFIX` line is missing |
| An aggregate column is empty | One value in the group is unbound; see [chapter 4](04-aggregation.md) |
| `400` with a message about a missing parameter | A query was sent to `/update`, or an update to `/sparql` |
| A number does not match | `"3"` and `3` are different; compare with `xsd:integer(?x)` |
| `Failed to LOAD 'file:...'` | The server accepts only web addresses; use `PUT` to `/data` |

## C.4 🟧 Neo4j

| Symptom | Cause and remedy |
|---------|------------------|
| Nothing was created | A `MATCH` before `CREATE` found nothing. Run the `MATCH` alone. |
| Duplicate nodes | `CREATE` or `MERGE` without a constraint; see [chapter 2](02-changing-data.md) |
| `Cannot delete node, because it still has relationships` | Use `DETACH DELETE` |
| `Couldn't load the external resource` | The file must be in the import folder: `file:///name.csv` |
| A query never ends | A variable-length pattern without a type or limit, or a cartesian product; check with `EXPLAIN` |
| `Invalid input 'LET'` | The query runs as Cypher 5; put `CYPHER 25` in front |

## C.5 Files in the repository

| File | Content |
|------|---------|
| `docker-compose.yml`, `docker/` | The three servers |
| `data/*.csv`, `data/uni.ttl` | The small data set as tables and as RDF |
| `data/uni.sql`, `data/uni.cypher` | Scripts that load it |
| `data/big/` | The generated data set; `data/generate.py` creates it |
| `data/careers.ttl`, `data/courses.json`, `data/shapes.ttl` | Extra files for single examples |
| `notebooks/python`, `notebooks/julia` | The notebooks |
| `tools/load-data.sh` | Loads or restores the data |
| `tools/test-docs.py` | Runs every example in this text and compares the results |

## C.6 Further reading

- 🟦 [PostgreSQL manual](https://www.postgresql.org/docs/current/) and
  [Apache AGE manual](https://age.apache.org/age-manual/master/index.html)
- 🟦 The SQL standard is ISO/IEC 9075. It is sold by ISO; the PostgreSQL manual
  lists which features are supported.
- 🟩 [SPARQL 1.1 overview](https://www.w3.org/TR/sparql11-overview/),
  [query language](https://www.w3.org/TR/sparql11-query/) and
  [update](https://www.w3.org/TR/sparql11-update/)
- 🟩 [SPARQL 1.2 query language](https://www.w3.org/TR/sparql12-query/) and
  [SHACL](https://www.w3.org/TR/shacl/)
- 🟩 [Apache Jena documentation](https://jena.apache.org/documentation/)
- 🟧 [Cypher manual](https://neo4j.com/docs/cypher-manual/current/),
  [APOC](https://neo4j.com/docs/apoc/current/) and
  [Graph Data Science](https://neo4j.com/docs/graph-data-science/current/)
- 🟧 [openCypher](https://opencypher.org/) and the
  [GQL standard](https://www.gqlstandards.org/) (ISO/IEC 39075:2024)
