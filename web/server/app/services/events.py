from datetime import datetime
from typing import Any

from psycopg import AsyncConnection

from ..core import config
from ..repositories import outbox


async def domain(conn: AsyncConnection, type_: str, entity_type: str, entity_id: str, version: int,
                 data: dict[str, Any]) -> str:
    return await outbox.add(conn, config.EVENTS_TOPIC, type_, entity_type, entity_id, version, data)


def envelope(row: dict[str, Any]) -> dict[str, Any]:
    occurred: datetime = row["occurred_at"]
    return {"id": str(row["id"]), "type": row["type"], "entity_type": row["entity_type"],
            "entity_id": row["entity_id"], "entity_version": row["entity_version"],
            "time": occurred.isoformat(), "data": row["data"]}
