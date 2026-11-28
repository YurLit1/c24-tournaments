from typing import Any

from psycopg import AsyncConnection


async def by_session(conn: AsyncConnection, token_hash: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "SELECT u.id, u.name, u.role FROM session s JOIN app_user u ON u.id = s.user_id "
        "WHERE s.token_hash = %s AND s.expires_at > now()", (token_hash,))
    return await cur.fetchone()


async def by_credentials(conn: AsyncConnection, login: str, password: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "SELECT id FROM app_user WHERE login = %s AND password_hash = crypt(%s, password_hash)",
        (login, password))
    return await cur.fetchone()


async def create_session(conn: AsyncConnection, token_hash: str, user_id: str, ttl_hours: int) -> dict[str, Any]:
    await conn.execute("DELETE FROM session WHERE user_id = %s AND expires_at <= now()", (user_id,))
    cur = await conn.execute(
        "INSERT INTO session (token_hash, user_id, expires_at) "
        "VALUES (%s, %s, now() + make_interval(hours => %s)) RETURNING expires_at",
        (token_hash, user_id, ttl_hours))
    return await cur.fetchone()


async def delete_session(conn: AsyncConnection, token_hash: str) -> None:
    await conn.execute("DELETE FROM session WHERE token_hash = %s", (token_hash,))
