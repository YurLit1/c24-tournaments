"""О5.2, О5.4: wins per hero in fixed 1-hour event-time windows from the topic match-results.

Runs as the service stream. Only finalized windows are written (append mode after the watermark).
Restart keeps the checkpoint in /data: docker compose kill stream && docker compose up -d stream
"""

import os

import psycopg
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, StringType, StructField, StructType

CHECKPOINT = "/data/checkpoints/stream"
WINDOW = os.environ.get("WINDOW", "1 hour")
WATERMARK_MINUTES = int(os.environ.get("WATERMARK_MINUTES", "10"))

SCHEMA = StructType([
    StructField("event_id", StringType()),
    StructField("event_time", StringType()),
    StructField("match_id", StringType()),
    StructField("hero", StringType()),
    StructField("won", BooleanType()),
])

UPSERT = (
    "INSERT INTO panel_window (hero, window_start, window_end, wins, batch_id) VALUES (%s, %s, %s, %s, %s) "
    "ON CONFLICT (hero, window_start) DO UPDATE SET window_end = EXCLUDED.window_end, wins = EXCLUDED.wins, "
    "batch_id = EXCLUDED.batch_id, written_at = now()"
)


def write_batch(batch: DataFrame, batch_id: int) -> None:
    rows = [(r["hero"], r["window_start"], r["window_end"], r["wins"], batch_id) for r in batch.toLocalIterator()]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            if rows:
                cur.executemany(UPSERT, rows)
            cur.execute("UPDATE panel_state SET last_batch_id = %s, updated_at = now() WHERE id = 1", (batch_id,))
    print(f"batch {batch_id}: {len(rows)} finalized windows", flush=True)


def main() -> None:
    spark = SparkSession.builder.appName("stream").getOrCreate()
    events = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092"))
        .option("subscribe", os.environ.get("EVENTS_TOPIC", "match-results"))
        .option("startingOffsets", "earliest")
        .load()
        .select(F.from_json(F.col("value").cast("string"), SCHEMA).alias("e"))
        .select("e.*")
        .withColumn("event_time", F.to_timestamp("event_time"))
        .withWatermark("event_time", f"{WATERMARK_MINUTES} minutes")
        .dropDuplicatesWithinWatermark(["event_id"])
        .where(F.col("hero") != "tick")
    )
    windows = (
        events.groupBy(F.window("event_time", WINDOW), "hero")
        .agg(F.sum(F.when(F.col("won"), 1).otherwise(0)).alias("wins"))
        .select("hero", F.col("window.start").alias("window_start"), F.col("window.end").alias("window_end"), "wins")
    )
    query = (
        windows.writeStream.outputMode("append")
        .option("checkpointLocation", CHECKPOINT)
        .foreachBatch(write_batch)
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
