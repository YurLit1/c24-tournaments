#!/bin/sh
set -eu
mkdir -p /data/spark-events /data/reports/runs

if [ -f /data/.seeded ]; then
  echo "data already prepared"
  exit 0
fi

cd /tools/generator
python generate_history.py spec.c24.json --out /data --extend columns_c24.py
python /jobs/reference.py --facts /data/history --dim /data/modes --out /data/reports/reference.json
python generate_events.py events.c24.json --scenario normal --out /data/events.jsonl --extend columns_c24.py
python /tools/jsonl_to_kafka.py /data/events.jsonl "$EVENTS_TOPIC" --key hero --bootstrap "$KAFKA_BOOTSTRAP"
touch /data/.seeded
echo "data prepared"
