"""О4.2: win share by mode, hero and rank. History is joined with the mode reference table.

    POST http://spark-runner:8000/jobs
    {"script": "report.py", "args": ["--facts", "/data/history", "--dim", "/data/modes",
                                     "--out", "/data/reports/runs/{run}"]}
"""

import argparse
import os
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F


def session() -> SparkSession:
    return (
        SparkSession.builder.appName("report")
        .config("spark.sql.adaptive.enabled", os.environ.get("SPARK_AQE", "on") == "on")
        .config("spark.sql.adaptive.skewJoin.enabled", os.environ.get("SPARK_AQE", "on") == "on")
        .config("spark.sql.autoBroadcastJoinThreshold", os.environ.get("BROADCAST_THRESHOLD", "10m"))
        .getOrCreate()
    )


def build(facts: DataFrame, dim: DataFrame) -> DataFrame:
    return (
        facts.join(dim, "mode_id")
        .groupBy(F.col("mode_name").alias("mode"), "hero", "rank")
        .agg(F.count(F.lit(1)).alias("games"), F.sum(F.col("won").cast("long")).alias("wins"))
        .withColumn("win_share", F.col("wins") / F.col("games"))
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--facts", required=True)
    parser.add_argument("--dim", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--partitions", type=int, default=0)
    args = parser.parse_args()

    spark = session()
    if args.partitions:
        spark.conf.set("spark.sql.shuffle.partitions", args.partitions)

    report = build(spark.read.parquet(args.facts), spark.read.parquet(args.dim))
    report.write.mode("error").json(args.out)

    out = Path(args.out)
    (out / "_plan.txt").write_text(report._jdf.queryExecution().executedPlan().toString(), encoding="utf-8")
    print(f"report written to {out}")
    spark.stop()


if __name__ == "__main__":
    main()
