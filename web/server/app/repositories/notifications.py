from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb


async def add(conn: AsyncConnection, user_id: str, type_: str, data: dict[str, Any],
              event_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "INSERT INTO notification (user_id, type, data, event_id) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT DO NOTHING RETURNING id, user_id, type, data, created_at",
        (user_id, type_, Jsonb(data), event_id))
    return await cur.fetchone()
