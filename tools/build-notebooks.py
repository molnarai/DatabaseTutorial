#!/usr/bin/env python3
"""Build the Python and Julia notebooks from notebooks/src/*.md.

    tools/build-notebooks.py                  write the notebooks without outputs
    tools/build-notebooks.py --run            also run them and store the outputs
    tools/build-notebooks.py --run 03 04      only some chapters
    tools/build-notebooks.py --run --host julia

One source gives two notebooks with the same text and the same queries. In a source,
    ```sql, ```sparql, ```cypher    become a query cell (error: it is expected to fail)
    ```python, ```julia             become a cell in that notebook only
    ```exercise                     becomes an empty cell with a comment
    a line starting with @python or @julia belongs to that notebook only
Python chapters and Julia chapters use the same databases, so notebooks run one after another.
"""
import argparse
import re
import sys
import time
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "notebooks/src"
KERNEL = {"python": {"name": "python3", "display_name": "Python 3", "language": "python"},
          "julia": {"name": "julia-1.11", "display_name": "Julia 1.11", "language": "julia"}}
SETUP = {
    "python": 'from tutorial import *\n\n# Remove the languages you do not want. Their cells are skipped.\nuse("sql", "sparql", "cypher")',
    "julia": 'using Pkg; Pkg.activate(@__DIR__; io = devnull)\ninclude("Tutorial.jl"); using .Tutorial\n\n'
             '# Remove the languages you do not want. Their cells are skipped.\nuse("sql", "sparql", "cypher")',
}


def query_cell(host, lang, code):
    if host == "julia":
        return f'{lang}"""\n{code}\n"""'
    raw = "r" if "\\" in code else ""
    return f'{lang}({raw}"""\n{code}\n""")'


def build(path, host):
    text = path.read_text()
    cells, prose = [], []

    def flush():
        block = "\n".join(prose).strip()
        if block:
            cells.append(new_markdown_cell(block))
        prose.clear()

    lines = iter(text.split("\n"))
    for line in lines:
        m = re.match(r"^```(\w+)(.*)$", line)
        if not m:
            m2 = re.match(r"^@(python|julia) (.*)$", line)
            if m2:
                if m2.group(1) == host:
                    prose.append(m2.group(2))
            else:
                prose.append(line)
            continue
        kind, flags, body = m.group(1), m.group(2).split(), []
        for l in lines:
            if l.startswith("```"):
                break
            body.append(l)
        code = "\n".join(body)
        if kind in ("python", "julia") and kind != host:
            continue
        if kind == "setup":
            code = SETUP[host]
        elif kind in ("sql", "sparql", "cypher"):
            code = query_cell(host, kind, code)
        elif kind == "exercise":
            code = "\n".join("# " + l for l in body) + "\n"
        elif kind != host:                      # any other fence stays in the text
            prose.extend([line, code, "```"])
            continue
        flush()
        cell = new_code_cell(code)
        if "error" in flags:
            cell.metadata["tags"] = ["raises-exception"]
        cells.append(cell)
    flush()
    nb = new_notebook(cells=cells, metadata={"kernelspec": KERNEL[host], "language_info": {"name": host}})
    for i, c in enumerate(nb.cells):
        c["id"] = f"{path.stem[:2]}-{i:03d}"
    return nb


def run(nb, folder):
    from nbclient import NotebookClient
    client = NotebookClient(nb, timeout=300, startup_timeout=120, resources={"metadata": {"path": str(folder)}})
    client.execute()
    for c in nb.cells:                      # drop start-up messages of the kernel
        if "outputs" in c:
            merged = []                     # the kernels split printed text at random places
            for o in c["outputs"]:
                if "Precompiling" in o.get("text", ""):
                    continue
                if merged and o.output_type == "stream" == merged[-1].output_type and o.name == merged[-1].name:
                    merged[-1]["text"] += o["text"]
                else:
                    merged.append(o)
            c["outputs"] = merged
        if "raises-exception" in c.metadata.get("tags", []) and c.outputs \
                and not any(o.output_type == "error" for o in c.outputs):
            raise RuntimeError(f"expected an error, but the cell succeeded:\n{c.source}")
    for c in nb.cells:                      # keep diffs small
        c.metadata.pop("execution", None)
        for o in c.get("outputs", []):
            if o.output_type == "error":
                o["traceback"] = [f"{o.ename}: {o.evalue}"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chapters", nargs="*")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--host", action="append", choices=list(KERNEL))
    a = ap.parse_args()
    failed = 0
    for path in sorted(SRC.glob("*.md")):
        if a.chapters and path.name[:2] not in a.chapters:
            continue
        for host in a.host or list(KERNEL):
            nb, folder, t = build(path, host), ROOT / "notebooks" / host, time.time()
            status = "built"
            if a.run:
                try:
                    run(nb, folder)
                    status = f"ran in {time.time() - t:.0f} s"
                except Exception as e:  # noqa: BLE001 - report and go on with the next notebook
                    failed += 1
                    status = f"FAILED: {str(e)[-1500:]}"
            nbformat.write(nb, folder / f"{path.stem}.ipynb")
            print(f"{host}/{path.stem}: {status}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
