#!/usr/bin/env python3
"""Language selection and side-by-side examples for the DokuWiki export (a filter).

    dokuwiki-language.py before LANG              Markdown -> Markdown
    dokuwiki-language.py after LANG NAMESPACE PAGE   DokuWiki -> DokuWiki

LANG is all, sql, sparql or cypher. "before" keeps what belongs to LANG, with the
rules of tools/hugo/static/languages.js:
    heading with a coloured square     the section up to the next heading of that level
    heading with the scales sign       comparison; left out when one language is chosen
    paragraph, list item, table row that starts with squares
    table column headed SQL, SPARQL or Cypher
    code block fenced as sql, sparql, cypher, with the output block after it
"after" puts adjacent examples into the columns of a table, adds links to the other
versions of the page, and protects inline code from DokuWiki's typography.
"""
import re
import sys

SQUARE = {"🟦": "sql", "🟩": "sparql", "🟧": "cypher"}
NAME = {"sql": "SQL", "sparql": "SPARQL", "cypher": "Cypher"}
PIPE = "\ue000"     # an escaped | inside a Markdown table cell


def squares(text):
    return {SQUARE[c] for c in text if c in SQUARE}


def leading(text):
    m = re.match(r"[\s*+-]*([🟦🟩🟧]+)", text)
    return squares(m.group(1)) if m else set()


def table(rows, lang):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    keep = []
    for i, h in enumerate(cells[0]):
        m = re.match(r"[🟦🟩🟧\s]*(SQL|SPARQL|Cypher)\b", h)
        keep.append(lang == "all" or not m or m.group(1).lower() == lang)
    out = []
    for n, r in enumerate(cells):
        own = leading(r[0]) if n > 1 else set()
        if lang != "all" and own and lang not in own:
            continue
        # DokuWiki reads an empty cell as a column span, so give it a blank
        out.append("| " + " | ".join(c or "\u00a0" for c, k in zip(r, keep) if k) + " |")
    return out


def before(text, lang):
    lines, out, stack, i = text.replace("\\|", PIPE).split("\n"), [], [], 0
    last_kept = True
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(#{1,6})\s", line)
        if m:
            while stack and stack[-1][0] >= len(m.group(1)):
                stack.pop()
            own = {"compare"} if "⚖" in line else squares(line)
            if own:
                stack.append((len(m.group(1)), own))
        shown = lang == "all" or not stack or lang in stack[-1][1]
        block = [line]
        i += 1
        if line.startswith("```"):
            while not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            block.append(lines[i])
            i += 1
            info = line[3:].split()
            code = info[0] if info else ""
            if code in NAME:
                last_kept = lang in ("all", code)
                shown = shown and last_kept
            elif code == "output":
                shown = shown and last_kept
            else:
                last_kept = True
            block[0] = "```" + code
        elif line.startswith("|"):
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            block = table(block, lang)
        elif line.strip() and not m:
            item = re.match(r"^\s*([-*+]|\d+\.)\s", line)
            while i < len(lines) and lines[i].strip() and not re.match(r"^(```|\||#|\s*([-*+]|\d+\.)\s)", lines[i]):
                block.append(lines[i])
                i += 1
            own = leading(line if not item else line[item.end():])
            shown = shown and (lang == "all" or not own or lang in own)
        if shown:
            out += block
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def after(text, lang, namespace, page):
    code = r"<code (?:%s)>\n.*?\n</code>\n"
    run = re.compile(r"(?:^" + code % "sql|sparql|cypher" + r"(?:\n?^" + code % "output" + r")?)+", re.M | re.S)

    def columns(m):
        parts = re.findall(r"<code (sql|sparql|cypher)>\n(.*?)\n</code>\n(?:\n?<code output>\n(.*?)\n</code>\n)?", m.group(0), re.S)
        langs = [p[0] for p in parts]
        if len(parts) < 2 or len(set(langs)) < len(parts):
            return m.group(0)
        cell = [f"<code {l}>\n{c}\n</code>" + (f"Result:<code text>\n{o}\n</code>" if o else "") for l, c, o in parts]
        return "^ " + " ^ ".join(NAME[l] for l in langs) + " ^\n| " + " | ".join(cell) + " |\n"

    # protect code blocks while the running text is changed
    text = run.sub(columns, text).replace("<code output>", "<code text>")
    parts = re.split(r"(<code\b[^>]*>\n.*?\n</code>)", text, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"(\[\[[^\]|]*\|)''(.+?)''\]\]", r"\1\2]]", parts[i])   # no markup in link labels
        parts[i] = re.sub(r"''(.+?)''(?!')", lambda m: "''%%" + m.group(1) + "%%''", parts[i])
        parts[i] = parts[i].replace(PIPE, "|")
    text = "".join(parts).replace(PIPE, "|")

    links = []
    for v, label in [("all", "all languages")] + [(k, f"{n} only") for k, n in NAME.items()]:
        target = f"{namespace}:{page}" if v == "all" else f"{namespace}:{v}:{page}"
        links.append(f"**{label}**" if v == lang else f"[[{target}|{label}]]")
    head, sep, rest = text.partition(" ======\n")
    return head + sep + "\nThis page for: " + " · ".join(links) + "\n" + rest


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("before", "after"):
        sys.exit(__doc__)
    source = sys.stdin.read()
    sys.stdout.write(before(source, sys.argv[2]) if sys.argv[1] == "before" else after(source, *sys.argv[2:5]))
