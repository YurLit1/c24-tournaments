#!/bin/sh
set -eu
mkdir -p /data/spark-events /data/reports/runs
cd /tools/generator

if [ ! -f /data/.seeded-history ]; then
  python generate_history.py spec.c24.json --out /data --extend columns_c24.py
  python /jobs/reference.py --facts /data/history --dim /data/modes --out /data/reports/reference.json
  touch /data/.seeded-history
fi

if [ ! -f /data/.seeded-events ]; then
  python generate_events.py events.c24.json --scenario normal --out /data/events.jsonl --extend columns_c24.py
  python /tools/jsonl_to_kafka.py /data/events.jsonl "$EVENTS_TOPIC" --key hero --bootstrap "$KAFKA_BOOTSTRAP"
  touch /data/.seeded-events
fi
echo "data prepared"
