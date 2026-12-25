"""Small clients for the three database servers of the tutorial.

    from tutorial import *
    use("sql", "cypher")          # only these two languages; sparql() cells are skipped
    reset()                       # load the small data set into the selected servers

    sql("SELECT ... WHERE x = %(x)s", x=1)          -> pandas DataFrame
    sparql("SELECT ...", ds="uni")                  -> DataFrame, bool (ASK) or Turtle text
    cypher("MATCH ... WHERE n.x = $x ...", x=1)     -> DataFrame

A statement without a result table returns a short status text. Connections open
on first use, so a server you do not select need not run. Host, port and password
come from environment variables (PG_PORT, FUSEKI_PORT, NEO4J_BOLT_PORT, ...).
"""
import json
import os
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd

__all__ = ["use", "reset", "load_big", "sql", "sparql", "cypher", "pg", "neo", "selected", "show_plan"]

ROOT = Path(__file__).resolve().parents[2]
HOST = os.environ.get("DB_HOST", "localhost")
PASSWORD = os.environ.get("TUTORIAL_PASSWORD", "tutorial-pw")
FUSEKI = f"http://{HOST}:{os.environ.get('FUSEKI_PORT', '3030')}"
LANGS = ("sql", "sparql", "cypher")
_selected = set(LANGS)
_conn = {}


def use(*langs):
    """Choose the languages to run. Cells of the other languages are skipped."""
    global _selected
    unknown = set(langs) - set(LANGS)
    if unknown:
        raise ValueError(f"unknown language {unknown}; choose from {LANGS}")
    _selected = set(langs) or set(LANGS)
    print("running:", ", ".join(l for l in LANGS if l in _selected))


def selected(lang):
    return lang in _selected


def _skip(lang):
    if lang in _selected:
        return False
    print(f"skipped ({lang} is not selected)")
    return True


# --- SQL -----------------------------------------------------------------------
def pg(port=None):
    """The psycopg connection (autocommit, like psql)."""
    import psycopg
    port = port or os.environ.get("PG_PORT", "5432")
    key = f"pg{port}"
    if key not in _conn or _conn[key].closed:
        _conn[key] = psycopg.connect(host=HOST, port=port, dbname="tutorial", user="tutor",
                                     password=PASSWORD, autocommit=True)
    return _conn[key]


def run_sql(query, params=None, port=None):
    """Return (columns, rows) of the last result set, or a status text."""
    cur = pg(port).cursor()
    cur.execute(query, params or None)
    result, status = None, []
    while True:
        if cur.description:
            result = ([c.name for c in cur.description], cur.fetchall())
        else:
            status.append(cur.statusmessage or "")
        if not cur.nextset():
            break
    return result or "\n".join(status)


# --- SPARQL --------------------------------------------------------------------
_UPDATE = re.compile(r"\b(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|COPY|MOVE|ADD)\b", re.I)
_QUERY = re.compile(r"\b(SELECT|ASK|CONSTRUCT|DESCRIBE)\b", re.I)


def _verb(query):
    """First keyword after comments, PREFIX and WITH lines."""
    body = re.sub(r"<[^>]*>|\"[^\"]*\"|#[^\n]*", " ", re.sub(r"<[^>\s]*>", " ", query))
    body = re.sub(r"(?i)\bPREFIX\s+\S*:\s*", " ", body)
    u, q = _UPDATE.search(body), _QUERY.search(body)
    if u and (not q or u.start() < q.start()):
        return "UPDATE"
    return q.group(1).upper() if q else "UPDATE"


def _number(term):
    dt = term.get("datatype", "").rsplit("#", 1)[-1]
    v = term["value"]
    if dt in ("integer", "int", "long"):
        return int(v)
    if dt == "decimal":
        return Decimal(v)
    if dt in ("double", "float"):
        return float(v)
    if dt == "boolean":
        return v == "true"
    return None


def _term(t):
    """RDF term (SPARQL JSON) -> Python value; IRIs of the tutorial become :name."""
    if t["type"] == "uri":
        v = t["value"]
        for ns, p in (("http://example.org/uni#", ":"), ("http://example.org/jobs#", "job:"),
                      ("http://www.w3.org/2000/01/rdf-schema#", "rdfs:"),
                      ("http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdf:")):
            if v.startswith(ns):
                return p + v[len(ns):]
        return v
    if t["type"] == "bnode":
        return "_:" + t["value"]
    if t["type"] == "triple":
        x = t["value"]
        return "<<( " + " ".join(str(_term(x[k])) for k in ("subject", "predicate", "object")) + " )>>"
    n = _number(t)
    if n is not None:
        return n
    return t["value"] + ("@" + t["xml:lang"] if "xml:lang" in t else "")


def run_sparql(query, ds="uni"):
    import requests
    m = re.search(r"(?m)^#\s*dataset:\s*/?(\w+)", query)
    ds = m.group(1) if m else ds
    verb = _verb(query)
    if verb == "UPDATE":
        r = requests.post(f"{FUSEKI}/{ds}/update", data=query.encode(),
                          headers={"Content-Type": "application/sparql-update"}, timeout=120)
        if not r.ok:
            raise RuntimeError(r.text.strip())
        return "Update succeeded"
    accept = "text/turtle" if verb in ("CONSTRUCT", "DESCRIBE") else "application/sparql-results+json"
    r = requests.post(f"{FUSEKI}/{ds}/sparql", data=query.encode(), timeout=120,
                      headers={"Content-Type": "application/sparql-query", "Accept": accept})
    if not r.ok:
        raise RuntimeError(r.text.strip())
    r.encoding = "utf-8"
    if verb in ("CONSTRUCT", "DESCRIBE"):
        return r.text.strip()
    d = r.json()
    if "boolean" in d:
        return d["boolean"]
    cols = d["head"]["vars"]
    return cols, [tuple(_term(b[v]) if v in b else None for v in cols) for b in d["results"]["bindings"]]


# --- Cypher --------------------------------------------------------------------
def neo():
    """The Neo4j driver."""
    if "neo" not in _conn:
        from neo4j import GraphDatabase
        _conn["neo"] = GraphDatabase.driver(
            f"bolt://{HOST}:{os.environ.get('NEO4J_BOLT_PORT', '7687')}",
            auth=("neo4j", PASSWORD), notifications_min_severity="OFF")
    return _conn["neo"]


def _statements(text):
    """Split a script at semicolons that end a line."""
    parts = [p.strip() for p in re.split(r";[ \t]*(?:\n|$)", text)]
    return [p for p in parts if re.sub(r"(?m)^\s*//.*$", "", p).strip()]


def _graph_value(v):
    from neo4j.graph import Node, Path as GPath, Relationship
    if isinstance(v, Node):
        name = v.get("id", v.get("name", ""))
        return f"(:{':'.join(sorted(v.labels))} {name})"
    if isinstance(v, Relationship):
        return f"[:{v.type}]"
    if isinstance(v, GPath):
        out = str(v.nodes[0].get("id", ""))
        for rel, node in zip(v.relationships, v.nodes[1:]):
            fwd = rel.end_node.element_id == node.element_id
            out += (f"-[:{rel.type}]->" if fwd else f"<-[:{rel.type}]-") + str(node.get("id", ""))
        return out
    if isinstance(v, list):
        return [_graph_value(x) for x in v]
    if isinstance(v, dict):
        return {k: _graph_value(x) for k, x in v.items()}
    return v


def _plan_lines(plan, depth=0, lines=None):
    lines = [] if lines is None else lines
    a = plan.get("args", {})
    info = f"  rows={plan.get('rows', a.get('Rows', '?'))} dbHits={plan['dbHits']}" if "dbHits" in plan \
        else f"  estimated rows={round(a.get('EstimatedRows', 0))}"
    detail = a.get("Details", "")
    lines.append("  " * depth + plan["operatorType"].split("@")[0] + info + (f"   {detail}" if detail else ""))
    for c in plan.get("children", []):
        _plan_lines(c, depth + 1, lines)
    return lines


def run_cypher(query, params=None):
    """Run one or more statements; return the last result table, a plan, or counters."""
    result, counters = None, {}
    with neo().session() as s:
        for stmt in _statements(query):
            res = s.run(stmt, params or {})
            cols = res.keys()
            rows = [tuple(_graph_value(v) for v in r.values()) for r in res]
            summary = res.consume()
            plan = summary.profile or summary.plan
            if plan:
                result = "\n".join(_plan_lines(plan))
            elif cols:
                result = (list(cols), rows)
            for k, v in vars(summary.counters).items():
                if isinstance(v, int) and not isinstance(v, bool) and v and not k.startswith("_"):
                    counters[k] = counters.get(k, 0) + v
    if result is not None:
        return result
    return ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in counters.items()) or "no changes"


# --- notebook front ends ---------------------------------------------------------
def _frame(result):
    if isinstance(result, tuple):
        df = pd.DataFrame(result[1], columns=result[0])
        for c in df.columns:   # exact decimals are nicer to compute with as floats
            if df[c].map(lambda v: isinstance(v, Decimal)).any():
                df[c] = df[c].astype(float)
        return df
    if isinstance(result, str):
        print(result)
        return None
    return result


def sql(query, port=None, **params):
    if not _skip("sql"):
        return _frame(run_sql(query, params, port))


def sparql(query, ds="uni"):
    if not _skip("sparql"):
        return _frame(run_sparql(query, ds))


def cypher(query, **params):
    if not _skip("cypher"):
        return _frame(run_cypher(query, params))


def show_plan(df):
    """Print a PostgreSQL plan (one text column) without truncation."""
    if df is not None:
        print("\n".join(df.iloc[:, 0]))


# --- loading ---------------------------------------------------------------------
def _put(ds, file):
    import requests
    requests.post(f"{FUSEKI}/{ds}/update", data="CLEAR ALL", timeout=60,
                  headers={"Content-Type": "application/sparql-update"}).raise_for_status()
    requests.put(f"{FUSEKI}/{ds}/data?default", data=(ROOT / "data" / file).read_bytes(), timeout=120,
                 headers={"Content-Type": "text/turtle"}).raise_for_status()


def clear_neo4j(big=False):
    """Delete the small graph (and with big=True the generated one), constraints and indexes."""
    keep = "" if big else "WHERE NOT n:BigStudent AND NOT n:BigCourse"
    run_cypher(f"MATCH (n) {keep} CALL (n) {{ DETACH DELETE n }} IN TRANSACTIONS OF 5000 ROWS")
    for kind in ("CONSTRAINT", "INDEX"):   # constraints first: they own indexes
        _, rows = run_cypher(f"SHOW {kind} YIELD name, type WHERE type <> 'LOOKUP' RETURN name")
        for (name,) in rows:
            if big or not name.startswith("big_"):
                run_cypher(f"DROP {kind} `{name}` IF EXISTS")


def reset_one(lang, empty=False):
    """Restore the small data set in one server."""
    if lang == "sql":
        run_sql("DROP SCHEMA IF EXISTS uni CASCADE; CREATE SCHEMA uni;" if empty
                else (ROOT / "data/uni.sql").read_text())
        run_sql("SET search_path = uni, public")
    elif lang == "sparql":
        if empty:
            run_sparql("CLEAR ALL")
        else:
            _put("uni", "uni.ttl")
    else:
        clear_neo4j()
        if not empty:
            run_cypher((ROOT / "data/uni.cypher").read_text())


def reset(empty=False):
    """Restore the small data set (or, with empty=True, start with empty databases)."""
    langs = [l for l in LANGS if l in _selected]
    for lang in langs:
        reset_one(lang, empty)
    print("small data set", "removed from:" if empty else "loaded in:", ", ".join(langs))


def load_big():
    """Load the generated data set (about 20,000 enrollments); takes a few seconds."""
    if "sql" in _selected:
        run_sql((ROOT / "data/big.sql").read_text())
    if "sparql" in _selected:
        _put("big", "big/big.ttl")
    if "cypher" in _selected:
        clear_neo4j(big=False)
        run_cypher("MATCH (n:BigStudent|BigCourse) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS")
        for (name,) in run_cypher("SHOW INDEXES YIELD name, owningConstraint WHERE name STARTS WITH 'big_' "
                                  "AND owningConstraint IS NULL RETURN name")[1]:
            run_cypher(f"DROP INDEX `{name}`")
        run_cypher((ROOT / "data/big.cypher").read_text())
        run_cypher((ROOT / "data/uni.cypher").read_text())
    print("big data set loaded in:", ", ".join(l for l in LANGS if l in _selected))
