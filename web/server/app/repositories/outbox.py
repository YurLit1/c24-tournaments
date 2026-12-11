import uuid
from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb


async def add(conn: AsyncConnection, topic: str, type_: str, entity_type: str, entity_id: str,
              entity_version: int, data: dict[str, Any]) -> str:
    event_id = str(uuid.uuid4())
    await conn.execute(
        "INSERT INTO outbox (id, topic, type, entity_type, entity_id, entity_version, data) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (event_id, topic, type_, entity_type, entity_id, entity_version, Jsonb(data)))
    return event_id


async def take_batch(conn: AsyncConnection, limit: int) -> list[dict[str, Any]]:
    cur = await conn.execute(
        "SELECT seq, id, topic, type, entity_type, entity_id, entity_version, data, occurred_at FROM outbox "
        "WHERE published_at IS NULL ORDER BY seq LIMIT %s FOR UPDATE SKIP LOCKED", (limit,))
    return await cur.fetchall()


async def mark_published(conn: AsyncConnection, seqs: list[int]) -> None:
    await conn.execute("UPDATE outbox SET published_at = now() WHERE seq = ANY(%s)", (seqs,))
