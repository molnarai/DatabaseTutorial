#!/usr/bin/env bash
# Convert docs/*.md into DokuWiki pages for the ARC wiki and (optionally) commit and push them.
#
#   tools/publish-dokuwiki.sh                     convert the working tree's docs/
#   tools/publish-dokuwiki.sh --ref main          convert docs/ as committed in a ref
#   tools/publish-dokuwiki.sh --commit            also commit and push the wiki content repo
#
# The conversion itself is done by ~/bin/dokuwiki-converter (Markdown -> DokuWiki).
# Around it this script
#   - writes every page four times: complete, and in <namespace>:sql, :sparql, :cypher with one
#     language only; examples in several languages become table columns (tools/dokuwiki-language.py),
#   - drops the YAML front matter,
#   - rewrites links between chapters (01-intro-julia.md#x -> tutorials:databases:01-intro-julia#x),
#   - links notebook names to the notebook on GitHub,
#   - renders ```mermaid diagrams to PNG images in media/<namespace>/ (tools/dokuwiki-mermaid.py,
#     mermaid-cli via npx on first use) and shows them as {{tutorials:databases:...png}}.
# Formulas ($...$, $$...$$) are left as they are, for the DokuWiki "mathjax" plugin.
#
# Settings (environment variables):
#   DOKUWIKI_CONVERTER   default ~/bin/dokuwiki-converter
#   DOKUWIKI_REPO        default ~/AnalyticsResearchCluster/dokuwiki-arc-content
#   DOKUWIKI_NAMESPACE   default tutorials:databases
#   NOTEBOOK_URL         default https://github.com/molnarai/DatabaseTutorial/blob/main/notebooks
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
converter="${DOKUWIKI_CONVERTER:-$HOME/bin/dokuwiki-converter}"
wiki_repo="${DOKUWIKI_REPO:-$HOME/AnalyticsResearchCluster/dokuwiki-arc-content}"
namespace="${DOKUWIKI_NAMESPACE:-tutorials:databases}"
notebook_url="${NOTEBOOK_URL:-https://github.com/molnarai/DatabaseTutorial/blob/main/notebooks}"
out="$wiki_repo/pages/${namespace//://}"
media="$wiki_repo/media/${namespace//://}"

ref=""
commit=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --ref)    ref="$2"; shift 2 ;;
    --commit) commit=true; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "publish-dokuwiki: unknown argument '$1'" >&2; exit 2 ;;
  esac
done

[[ -x "$converter" ]] || { echo "publish-dokuwiki: converter not found: $converter" >&2; exit 1; }
[[ -d "$wiki_repo/.git" ]] || { echo "publish-dokuwiki: not a git repo: $wiki_repo" >&2; exit 1; }

# Source documents: the working tree, or docs/ as committed in --ref.
src="$root/docs"
tmp=""
if [[ -n "$ref" ]]; then
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  git -C "$root" archive "$ref" docs | tar -x -C "$tmp"
  src="$tmp/docs"
fi

# Bring the wiki repo up to date first: the wiki server commits page edits to it.
if $commit; then
  git -C "$wiki_repo" pull --rebase --autostash --quiet
fi

# This namespace is generated: remove old pages so renamed or deleted chapters disappear.
# Each chapter is written four times: complete, and once for each language in a sub-namespace.
variants=(all sql sparql cypher)
for v in "${variants[@]}"; do
  if [[ "$v" == all ]]; then dir="$out"; ns="$namespace"; else dir="$out/$v"; ns="$namespace:$v"; fi
  mkdir -p "$dir"
  rm -f "$dir"/*.txt
  for f in "$src"/*.md; do
    name="$(basename "$f" .md | tr '[:upper:]' '[:lower:]')"
    [[ "$name" == "_index" ]] && name="start"
    NS="$ns" NB="$notebook_url" perl -0pe '
        s/\A---\n.*?\n---\n\n?//s;                                       # front matter
        s{\]\(([A-Za-z0-9_-]+)\.md(\#[^)\s]*)?\)}{
            my $p = lc($1); $p = "start" if $p eq "_index";
            "](" . $ENV{NS} . ":" . $p . lc($2 // "") . ")"
        }ge;                                                              # chapter links
        s{`(?:notebooks/)?([A-Za-z0-9_./-]+\.ipynb)`}{[`notebooks/$1`]($ENV{NB}/$1)}g;   # notebooks
      ' "$f" \
    | "$root/tools/dokuwiki-language.py" before "$v" \
    | "$converter" --to-dokuwiki \
    | "$root/tools/dokuwiki-language.py" after "$v" "$namespace" "$name" \
    | "$root/tools/dokuwiki-mermaid.py" "$name" "$namespace" "$media" \
    > "$dir/$name.txt"
    echo "$dir/$name.txt"
  done
done

# Remove diagram images that no page uses any more (only files named <page>-<hash>.png).
if [[ -d "$media" ]]; then
  for img in "$media"/*-??????????.png; do
    [[ -e "$img" ]] || continue
    grep -rqF ":$(basename "$img")?" "$out" || rm -f "$img"
  done
fi

if $commit; then
  cd "$wiki_repo"
  rel="pages/${namespace//://}"
  mrel="media/${namespace//://}"
  git add -A -- "$rel" "$mrel"
  if git diff --cached --quiet -- "$rel" "$mrel"; then
    echo "publish-dokuwiki: no changes in $rel"
  else
    source_rev="$(git -C "$root" rev-parse --short "${ref:-HEAD}")"
    git commit --quiet -m "Update Declarative Query Languages ($namespace) from molnarai/DatabaseTutorial@$source_rev" -- "$rel" "$mrel"
    git push --quiet origin HEAD
    echo "publish-dokuwiki: committed and pushed $rel"
  fi
fi
