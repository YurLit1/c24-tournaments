from datetime import datetime
from typing import Any

from psycopg import AsyncConnection

from ..core import config
from ..repositories import notifications, outbox


async def domain(conn: AsyncConnection, type_: str, entity_type: str, entity_id: str, version: int,
                 data: dict[str, Any]) -> str:
    return await outbox.add(conn, config.EVENTS_TOPIC, type_, entity_type, entity_id, version, data)


async def notify(conn: AsyncConnection, user_id: str, type_: str, data: dict[str, Any], cause_event_id: str) -> None:
    row = await notifications.add(conn, user_id, type_, data, cause_event_id)
    if row is None:
        return
    payload = {"id": row["id"], "user_id": user_id, "type": type_, "data": data,
               "created_at": row["created_at"].isoformat()}
    await outbox.add(conn, config.NOTIFICATIONS_TOPIC, "notification", "user", user_id, row["id"], payload)


async def session_revoked(conn: AsyncConnection, user_id: str, session_hash: str) -> None:
    await outbox.add(conn, config.NOTIFICATIONS_TOPIC, "session.revoked", "user", user_id, 1,
                     {"user_id": user_id, "session": session_hash})


def envelope(row: dict[str, Any]) -> dict[str, Any]:
    occurred: datetime = row["occurred_at"]
    return {"id": str(row["id"]), "type": row["type"], "entity_type": row["entity_type"],
            "entity_id": row["entity_id"], "entity_version": row["entity_version"],
            "time": occurred.isoformat(), "data": row["data"]}
