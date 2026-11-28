#!/bin/sh
set -eu
BASE=${BASE:-http://localhost:8000}
N=${N:-24000000}
RUNS=${RUNS:-5}
POOL=${POOL:-fresh}

echo "workers,seconds"
for p in 1 2 4; do
  for _ in $(seq "$RUNS"); do
    curl -s -X POST "$BASE/v1/compute" -H "Authorization: Bearer ${API_TOKEN:-dev-token}" \
      -H "Content-Type: application/json" -d "{\"n\":$N,\"workers\":$p,\"pool\":\"$POOL\"}" \
      | grep -o '"wall_s":[0-9.]*' | cut -d: -f2 | sed "s/^/$p,/"
  done
done
