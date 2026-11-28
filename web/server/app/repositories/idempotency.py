from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Json


async def claim(conn: AsyncConnection, user_id: str, operation: str, key: str, request_hash: str,
                ttl_hours: int, wait_ms: int) -> bool:
    await conn.execute(f"SET LOCAL lock_timeout = '{wait_ms}ms'")
    cur = await conn.execute(
        "INSERT INTO idempotency_key (user_id, operation, key, request_hash, state, expires_at) "
        "VALUES (%s, %s, %s, %s, 'processing', now() + make_interval(hours => %s)) "
        "ON CONFLICT (user_id, operation, key) DO UPDATE SET "
        "request_hash = EXCLUDED.request_hash, state = 'processing', status_code = NULL, "
        "location = NULL, response = NULL, created_at = now(), expires_at = EXCLUDED.expires_at "
        "WHERE idempotency_key.expires_at <= now() "
        "RETURNING key", (user_id, operation, key, request_hash, ttl_hours))
    mine = await cur.fetchone()
    await conn.execute("SET LOCAL lock_timeout = 0")
    return mine is not None


async def saved(conn: AsyncConnection, user_id: str, operation: str, key: str) -> dict[str, Any]:
    cur = await conn.execute(
        "SELECT request_hash, status_code, location, response FROM idempotency_key "
        "WHERE user_id = %s AND operation = %s AND key = %s", (user_id, operation, key))
    return await cur.fetchone()


async def finish(conn: AsyncConnection, user_id: str, operation: str, key: str,
                 status_code: int, location: str | None, response: Any) -> None:
    await conn.execute(
        "UPDATE idempotency_key SET state = 'done', status_code = %s, location = %s, response = %s "
        "WHERE user_id = %s AND operation = %s AND key = %s",
        (status_code, location, Json(response), user_id, operation, key))


async def delete_expired(conn: AsyncConnection, batch: int) -> int:
    cur = await conn.execute(
        "DELETE FROM idempotency_key WHERE (user_id, operation, key) IN ("
        "SELECT user_id, operation, key FROM idempotency_key WHERE expires_at <= now() "
        "ORDER BY expires_at LIMIT %s FOR UPDATE SKIP LOCKED)", (batch,))
    return cur.rowcount
