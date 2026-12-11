from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

COLUMNS = "id, kind, registration_id, status, version, attempts, result, error, created_at, updated_at"


async def create_payment(conn: AsyncConnection, op_id: str, user_id: str, registration_id: str) -> dict[str, Any]:
    cur = await conn.execute(
        "INSERT INTO operation (id, kind, user_id, registration_id, status) VALUES (%s, 'payment', %s, %s, 'pending') "
        f"RETURNING {COLUMNS}", (op_id, user_id, registration_id))
    return await cur.fetchone()


async def get_own(conn: AsyncConnection, op_id: str, user_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(f"SELECT {COLUMNS} FROM operation WHERE id = %s AND user_id = %s", (op_id, user_id))
    return await cur.fetchone()


async def lock(conn: AsyncConnection, op_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(f"SELECT {COLUMNS}, user_id FROM operation WHERE id = %s FOR UPDATE", (op_id,))
    return await cur.fetchone()


async def start(conn: AsyncConnection, op_id: str) -> None:
    await conn.execute(
        "UPDATE operation SET status = 'running', version = version + 1, updated_at = now() "
        "WHERE id = %s AND status = 'pending'", (op_id,))


async def count_attempt(conn: AsyncConnection, op_id: str) -> None:
    await conn.execute("UPDATE operation SET attempts = attempts + 1 WHERE id = %s", (op_id,))


async def finish(conn: AsyncConnection, op_id: str, status: str, result: dict[str, Any] | None,
                 error: dict[str, Any] | None) -> None:
    await conn.execute(
        "UPDATE operation SET status = %s, result = %s, error = %s, version = version + 1, updated_at = now() "
        "WHERE id = %s",
        (status, Jsonb(result) if result is not None else None, Jsonb(error) if error is not None else None, op_id))


async def mark_processed(conn: AsyncConnection, handler: str, event_id: str) -> bool:
    cur = await conn.execute(
        "INSERT INTO processed_message (handler, event_id) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING 1",
        (handler, event_id))
    return await cur.fetchone() is not None


async def was_processed(conn: AsyncConnection, handler: str, event_id: str) -> bool:
    cur = await conn.execute("SELECT 1 FROM processed_message WHERE handler = %s AND event_id = %s",
                             (handler, event_id))
    return await cur.fetchone() is not None
