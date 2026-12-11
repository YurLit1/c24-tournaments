from typing import Any

from psycopg import AsyncConnection


async def create(conn: AsyncConnection, ticket_hash: str, user_id: str, session_hash: str,
                 ttl_s: int) -> dict[str, Any]:
    await conn.execute("DELETE FROM ws_ticket WHERE expires_at < now() - interval '1 hour'")
    cur = await conn.execute(
        "INSERT INTO ws_ticket (ticket_hash, user_id, session_hash, expires_at) "
        "VALUES (%s, %s, %s, now() + make_interval(secs => %s)) RETURNING expires_at",
        (ticket_hash, user_id, session_hash, ttl_s))
    return await cur.fetchone()


async def redeem(conn: AsyncConnection, ticket_hash: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "UPDATE ws_ticket t SET used_at = clock_timestamp() "
        "WHERE t.ticket_hash = %s AND t.used_at IS NULL AND t.expires_at > clock_timestamp() "
        "AND EXISTS (SELECT 1 FROM session s WHERE s.token_hash = t.session_hash AND s.expires_at > now()) "
        "RETURNING t.user_id, t.session_hash", (ticket_hash,))
    return await cur.fetchone()


async def live_sessions(conn: AsyncConnection, session_hashes: list[str]) -> set[str]:
    cur = await conn.execute("SELECT token_hash FROM session WHERE token_hash = ANY(%s) AND expires_at > now()",
                             (session_hashes,))
    return {row["token_hash"] for row in await cur.fetchall()}
