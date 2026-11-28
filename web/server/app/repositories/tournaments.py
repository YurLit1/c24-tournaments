from typing import Any

from psycopg import AsyncConnection


async def list_all(conn: AsyncConnection) -> list[dict[str, Any]]:
    cur = await conn.execute(
        "SELECT id, game, starts_at, time_zone, slots, available, fee_minor, currency, registration_open "
        "FROM tournament ORDER BY starts_at, id")
    return await cur.fetchall()


async def take_slot(conn: AsyncConnection, tournament_id: str) -> bool:
    cur = await conn.execute(
        "UPDATE tournament SET available = available - 1 "
        "WHERE id = %s AND registration_open AND available > 0 AND starts_at > now() "
        "RETURNING id", (tournament_id,))
    return await cur.fetchone() is not None


async def exists(conn: AsyncConnection, tournament_id: str) -> bool:
    cur = await conn.execute("SELECT 1 FROM tournament WHERE id = %s", (tournament_id,))
    return await cur.fetchone() is not None
