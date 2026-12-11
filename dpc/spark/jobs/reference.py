"""О4.3: the same report without Spark, row by row with pyarrow, for comparison by keys.

    python /jobs/reference.py --facts /data/history --dim /data/modes --out /data/reports/reference.json
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--facts", required=True)
    parser.add_argument("--dim", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    modes = {}
    for row in pq.read_table(args.dim).to_pylist():
        modes[row["mode_id"]] = row["mode_name"]

    games: dict[tuple[str, str, str], int] = defaultdict(int)
    wins: dict[tuple[str, str, str], int] = defaultdict(int)
    for batch in pq.ParquetDataset(args.facts).read(columns=["mode_id", "hero", "rank", "won"]).to_batches():
        for row in batch.to_pylist():
            if row["mode_id"] not in modes:
                continue
            key = (modes[row["mode_id"]], row["hero"], row["rank"])
            games[key] += 1
            wins[key] += int(row["won"])

    rows = []
    for key in sorted(games):
        mode, hero, rank = key
        rows.append({"mode": mode, "hero": hero, "rank": rank, "games": games[key], "wins": wins[key],
                     "win_share": wins[key] / games[key]})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    print(f"reference: {len(rows)} groups written to {out}")


if __name__ == "__main__":
    main()
