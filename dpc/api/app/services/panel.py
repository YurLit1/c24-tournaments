import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..core import config, db
from ..core.problems import Problem

WINDOW = timedelta(hours=1)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def window_of(moment: datetime) -> datetime:
    return EPOCH + ((moment - EPOCH) // WINDOW) * WINDOW


async def streamed() -> dict[str, Any]:
    async with db.connection() as conn:
        cur = await conn.execute(
            "SELECT hero, window_start, window_end, wins, batch_id, written_at FROM panel_window "
            "ORDER BY window_start, hero")
        rows = await cur.fetchall()
        cur = await conn.execute("SELECT last_batch_id FROM panel_state WHERE id = 1")
        state = await cur.fetchone()
    windows = [{"hero": r["hero"], "window_start": iso(r["window_start"]), "window_end": iso(r["window_end"]),
                "wins": r["wins"], "batch_id": r["batch_id"], "written_at": iso(r["written_at"])} for r in rows]
    return {"windows": windows, "last_batch_id": state["last_batch_id"] if state else None}


def batch() -> dict[str, Any]:
    path = Path(config.DATA_DIR) / "events.jsonl"
    if not path.exists():
        raise Problem(503, "events-not-ready", "Events are not ready", "The event set is still being prepared",
                      headers={"Retry-After": "5"})
    seen: set[str] = set()
    wins: dict[tuple[str, datetime], int] = defaultdict(int)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event["event_id"] in seen or event["hero"] == "tick":
            continue
        seen.add(event["event_id"])
        start = window_of(datetime.fromisoformat(event["event_time"].replace("Z", "+00:00")))
        wins[(event["hero"], start)] += 1 if event["won"] else 0
    windows = [{"hero": hero, "window_start": iso(start), "window_end": iso(start + WINDOW), "wins": count}
               for (hero, start), count in sorted(wins.items(), key=lambda item: (item[0][1], item[0][0]))]
    return {"windows": windows}
