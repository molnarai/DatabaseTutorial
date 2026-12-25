#!/usr/bin/env python3
"""Run every query in docs/*.md against the servers and check the printed output.

    tools/test-docs.py                 check all chapters
    tools/test-docs.py 03 06           check some chapters
    tools/test-docs.py --update 03     write the real output into the ```output blocks
    tools/test-docs.py --lang sql      run one language only

A fenced ```sql, ```sparql or ```cypher block is executed. When an ```output block
follows, its text must equal the result. Words after the language change this:
    fresh     restore the small data set for this language first
    no-test   not executed (needs another edition, a shell, or a remote server)
    error     must fail; the output block shows the message
    run       on a bash block: executed in the repository folder, in order with the SPARQL blocks
    volatile  executed, output is not compared (timings, costs, generated ids)
SPARQL goes to dataset /uni unless a line "# dataset: big" names another one.
Every chapter starts from a fresh data set. Languages run in parallel, chapters in order.
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "notebooks/python"))
import tutorial as t  # noqa: E402

MAX_ROWS = 12
FENCE = re.compile(r"^```(sql|sparql|cypher|bash(?= run))([^\n]*)\n(.*?)^```[ \t]*\n(?:(\n?)^```output\n(.*?)^```[ \t]*\n)?", re.M | re.S)
BIG = {"04", "05", "10"}          # chapters that need the generated data set
EMPTY = {"01"}              # chapters that start with empty databases


def cell(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) < 1000 else f"{v:.1f}"
    if isinstance(v, Decimal):
        s = str(v)
        return str(round(v, 3)) if len(s.rpartition(".")[2]) > 3 and "." in s else s
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(cell(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {cell(x)}" for k, x in v.items()) + "}"
    return str(v)


def render(res):
    if isinstance(res, bool):
        return str(res).lower()
    if isinstance(res, str):
        return res.strip()
    cols, rows = res
    if [c.lower() for c in cols] == ["query plan"]:
        return "\n".join(str(r[0]) for r in rows)
    body = [[cell(v) for v in r] for r in rows[:MAX_ROWS]]
    num = [all(isinstance(r[i], (int, float, Decimal)) or r[i] is None for r in rows) and bool(rows) for i in range(len(cols))]
    w = [max([len(c)] + [len(r[i]) for r in body]) for i, c in enumerate(cols)]
    def line(vals):
        return " | ".join(v.rjust(w[i]) if num[i] else v.ljust(w[i]) for i, v in enumerate(vals)).rstrip()
    out = [line(cols), "-+-".join("-" * x for x in w)] + [line(r) for r in body]
    if len(rows) > MAX_ROWS:
        out.append(f"... ({len(rows)} rows)")
    if not rows:
        out.append("(0 rows)")
    return "\n".join(out)


def execute(lang, code):
    if lang == "bash":
        p = subprocess.run(["bash", "-ec", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        if p.returncode:
            raise RuntimeError(p.stderr or p.stdout)
        return p.stdout
    if lang == "sql":
        return t.run_sql(code)
    return t.run_sparql(code) if lang == "sparql" else t.run_cypher(code)


def stream(m):
    """The language whose blocks must run in order with this one."""
    return "sparql" if m.group(1) == "bash" else m.group(1)


def run_language(lang, blocks):
    results = {}
    for i, m in blocks:
        flags = m.group(2).split()
        if "no-test" in flags:
            continue
        if "fresh" in flags:
            t.reset_one(lang)
        try:
            out, failed = render(execute(m.group(1), m.group(3))), False
        except Exception as e:  # noqa: BLE001 - any server error is a result here
            msg = str(getattr(e, "message", None) or e).strip()
            out, failed = "ERROR: " + msg.split("\n")[0].removeprefix("ERROR: "), True
        results[i] = (out, failed)
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chapters", nargs="*")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--lang", action="append", choices=t.LANGS)
    a = ap.parse_args()
    langs = a.lang or list(t.LANGS)
    bad = ran = 0
    for f in sorted((ROOT / "docs").glob("[0-9]*.md")):
        num = f.name[:2]
        if a.chapters and num not in a.chapters:
            continue
        text = f.read_text()
        blocks = [(i, m) for i, m in enumerate(FENCE.finditer(text)) if stream(m) in langs]
        if not blocks:
            continue
        t._selected = set(langs)
        if num in BIG:
            t.load_big()
        t.reset(empty=num in EMPTY)
        with ThreadPoolExecutor(3) as ex:
            parts = ex.map(lambda l: run_language(l, [b for b in blocks if stream(b[1]) == l]), langs)
            res = {k: v for p in parts for k, v in p.items()}
        edits = []
        for i, m in blocks:
            if i not in res:
                continue
            ran += 1
            out, failed = res[i]
            flags = m.group(2).split()
            line = text.count("\n", 0, m.start()) + 1
            if failed != ("error" in flags):
                bad += 1
                print(f"FAIL {f.name}:{line} {m.group(1)}: {out[:600]}")
            elif m.group(5) is not None and out.strip() != m.group(5).strip():
                if a.update:
                    edits.append((m.start(5), m.end(5), out.rstrip() + "\n"))
                elif "volatile" not in flags:
                    bad += 1
                    print(f"DIFF {f.name}:{line} {m.group(1)}\n--- document\n{m.group(5)}--- server\n{out}\n")
        for s, e, new in reversed(edits):
            text = text[:s] + new + text[e:]
        if edits:
            f.write_text(text)
        print(f"{f.name}: {len(res)} blocks run, {len(edits)} outputs written")
    print(f"{ran} blocks, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
