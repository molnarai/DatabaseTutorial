#!/usr/bin/env bash
# Load tutorial data into the running containers. Needs only Docker.
#   tools/load-data.sh                 small data set into all three servers
#   tools/load-data.sh big             generated data set (chapters 4 and 5)
#   tools/load-data.sh uni sql cypher  small data set, only some languages
# The target data set is replaced.
set -euo pipefail
cd "$(dirname "$0")/.."
set_name="${1:-uni}"; [[ $# -gt 0 ]] && shift
[[ "$set_name" == uni || "$set_name" == big ]] || { sed -n '2,6p' "$0"; exit 2; }
langs=("$@"); [[ ${#langs[@]} -gt 0 ]] || langs=(sql sparql cypher)
for l in "${langs[@]}"; do
  case "$l" in
    sql) docker compose exec -T postgres psql -q -v ON_ERROR_STOP=1 -U tutor -d tutorial -f "/data/$set_name.sql" ;;
    sparql)
      file=uni.ttl; [[ "$set_name" == big ]] && file=big/big.ttl
      docker compose exec -T fuseki curl -fsS -d 'update=CLEAR ALL' -o /dev/null "http://localhost:3030/$set_name/update"
      docker compose exec -T fuseki curl -fsS -X PUT -H 'Content-Type: text/turtle' --data-binary "@/data/$file" \
        -o /dev/null "http://localhost:3030/$set_name/data?default" ;;
    cypher)
      label='Student|Course|Instructor'; [[ "$set_name" == big ]] && label='BigStudent|BigCourse'
      cs() { docker compose exec -T neo4j cypher-shell -u neo4j -p tutorial-pw "$@"; }
      cs "MATCH (n:$label) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS"
      cs -f "/import/$set_name.cypher" ;;
    *) echo "unknown language: $l" >&2; exit 2 ;;
  esac
  echo "loaded $set_name: $l"
done
