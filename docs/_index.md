---
title: "Declarative Query Languages"
description: "Learn SQL, SPARQL and Cypher on one data set, with PostgreSQL, Apache Jena Fuseki and Neo4j. Choose one, two or all three languages."
weight: 0
---

# Declarative query languages: SQL, SPARQL, Cypher

This tutorial teaches three query languages on one small university data set.
You can learn one of them, or read two or three side by side.

| Language | Data model | System used here |
|----------|------------|------------------|
| 🟦 SQL | Tables with rows and columns | PostgreSQL 18 |
| 🟩 SPARQL | RDF triples | Apache Jena Fuseki 6 |
| 🟧 Cypher | Property graph: nodes and relationships | Neo4j 2026 (Community Edition) |

**Choose your languages first.** On the website, use the switch at the top of
every page. It hides sections, examples and table columns of the languages you
did not choose, and it remembers your choice. In the wiki, each page links to
versions for a single language.

## Chapters

Every chapter has the same seven sections: a core section for each language, a
comparison, and an advanced section for each language.

| Chapter | Topic | Notebook |
|---------|-------|----------|
| 0 | [Setup and data models](00-setup.md) | |
| 1 | [Defining structure and loading data](01-structure-and-loading.md) | `python/01-structure-and-loading.ipynb`, `julia/01-structure-and-loading.ipynb` |
| 2 | [Inserting, updating and deleting](02-changing-data.md) | `python/02-changing-data.ipynb`, `julia/02-changing-data.ipynb` |
| 3 | [Querying basics](03-querying-basics.md) | `python/03-querying-basics.ipynb`, `julia/03-querying-basics.ipynb` |
| 4 | [Aggregation, grouping and windowing](04-aggregation.md) | `python/04-aggregation.ipynb`, `julia/04-aggregation.ipynb` |
| 5 | [Indexes, performance and query plans](05-indexes-and-plans.md) | `python/05-indexes-and-plans.ipynb`, `julia/05-indexes-and-plans.ipynb` |
| 6 | [Recursion, paths and graph questions](06-recursion-and-paths.md) | `python/06-recursion-and-paths.ipynb`, `julia/06-recursion-and-paths.ipynb` |
| 7 | [Extensions and ecosystem](07-extensions.md) | `python/07-extensions.ipynb`, `julia/07-extensions.ipynb` |
| 8 | [Capstone: curriculum analytics](08-capstone.md) | `python/08-capstone.ipynb`, `julia/08-capstone.ipynb` |
| A | [Cheat sheet](09-cheat-sheet.md) | |
| B | [Solutions to the exercises](10-solutions.md) | |
| C | [Troubleshooting and further reading](11-troubleshooting.md) | |

## Reading paths

- **One language.** Choose it in the switch. Read the core section of each
  chapter in order, then return for the advanced sections.
- **You know SQL and want a graph language.** Choose SQL and one other
  language. Read the comparison section of each chapter first.
- **Choosing a database.** Read [setup and data models](00-setup.md), the
  comparison sections, and the decision matrix in the
  [capstone](08-capstone.md).
- **Short on time.** Stop after the core sections of chapters 1 to 4.

## Conventions

- Coloured squares mark content for one language: 🟦 SQL, 🟩 SPARQL,
  🟧 Cypher. The sign ⚖️ marks a comparison.
- The result below a query is the real output of the servers in this
  repository. Long results are cut after twelve rows.
- A note named **Portable or specific?** says which parts are standard and
  which belong to one product.
- The exercises of a chapter can be solved in any of the languages.
