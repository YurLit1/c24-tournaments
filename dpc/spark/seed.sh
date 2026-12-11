#!/bin/sh
set -eu
mkdir -p /data/spark-events /data/reports/runs
cd /tools/generator

if [ ! -f /data/.seeded-history ]; then
  python generate_history.py spec.c24.json --out /data --extend columns_c24.py
  python /jobs/reference.py --facts /data/history --dim /data/modes --out /data/reports/reference.json
  touch /data/.seeded-history
fi

echo "data prepared"
