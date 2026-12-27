# Declarative Query Languages: SQL, SPARQL, Cypher

A hands-on tutorial that teaches three query languages on one data set, with
PostgreSQL 18, Apache Jena Fuseki 6 and Neo4j 2026. Readers choose which of the
languages they want to see.

- Website: https://database-tutorial.molnar.ai (Hugo, GitHub Pages)
- ARC wiki: namespace `tutorials:databases` (DokuWiki)
- Notebooks: [notebooks/python](notebooks/python) and [notebooks/julia](notebooks/julia)

## Start

```bash
docker compose up -d --wait        # PostgreSQL, Fuseki, Neo4j (about 4 GB of memory)
tools/load-data.sh                 # small data set; "tools/load-data.sh big" for chapters 4 and 5
```

Python notebooks:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/jupyter lab notebooks/python
```

Julia notebooks (1.10 or newer; `Manifest.toml` was resolved with 1.11, delete
it for another version):

```bash
julia --project=notebooks/julia -e 'using Pkg; Pkg.instantiate(); using IJulia; installkernel("Julia")'
jupyter lab notebooks/julia
```

## Layout

| Path | Content |
|------|---------|
| `docs/` | The chapters in plain Markdown, the source of the website and the wiki |
| `notebooks/src/` | One source per chapter for both notebooks |
| `notebooks/python/`, `notebooks/julia/` | Generated notebooks with outputs, and the client helpers `tutorial.py` and `Tutorial.jl` |
| `data/` | Data files, load scripts, and `generate.py`, which writes the data files |
| `docker/`, `docker-compose.yml` | The three servers |
| `tools/` | Building, testing and publishing |

## Writing

Everything in `docs/` is plain Markdown without shortcodes or HTML. These
conventions decide what belongs to a language, on the website
(`tools/hugo/static/languages.js`) and in the wiki export
(`tools/dokuwiki-language.py`):

| Markdown | Effect |
|----------|--------|
| Heading with 🟦, 🟩 or 🟧 | The whole section belongs to SQL, SPARQL or Cypher |
| Heading with ⚖️ | Comparison; hidden when only one language is chosen |
| Paragraph, list item or table row that starts with a square | Belongs to that language |
| Table column headed SQL, SPARQL or Cypher | Hidden with its language |
| Fenced `sql`, `sparql`, `cypher` blocks | Adjacent blocks are shown side by side |
| Fenced `output` block | Result of the code block before it |

Words after the language of a code block control the tests: `no-test`,
`error`, `volatile`, `fresh`, `run` (see `tools/test-docs.py --help`).

After a change:

```bash
.venv/bin/python tools/test-docs.py              # run all examples and compare the results
.venv/bin/python tools/test-docs.py --update 03  # or write the real results into chapter 3
.venv/bin/python tools/build-notebooks.py --run  # rebuild and run all notebooks
tools/build-hugo.sh serve                        # preview on http://localhost:1313
```

Do not edit the notebooks themselves; edit `notebooks/src/`. The tests replace
the data in the three servers.

## Look of the website

Layouts and styles come from the shared theme
[molnar-hugo-theme](https://github.com/molnarai/molnar-hugo-theme); `tools/hugo` holds only
the settings and the language switch. `tools/hugo/go.mod` pins the theme's version. The first build
downloads it, which needs [Go](https://go.dev). To take the newest version:

```bash
cd tools/hugo && hugo mod get -u github.com/molnarai/molnar-hugo-theme && hugo mod tidy
```

## Publishing

Pushing `main` to GitHub builds the site with GitHub Actions. The pre-push hook
also converts `docs/` for the ARC wiki and pushes to `dokuwiki-arc-content`.
The wiki has no language switch, so each page is written four times: complete,
and for one language each in `tutorials:databases:sql`, `:sparql` and `:cypher`.
These namespaces are generated; do not edit them in the wiki.

```bash
git config core.hooksPath tools/git-hooks        # once per clone
SKIP_DOKUWIKI=1 git push                         # push without the wiki
DOKUWIKI_REPO=/tmp/wiki tools/publish-dokuwiki.sh   # dry run into any git repository
```
