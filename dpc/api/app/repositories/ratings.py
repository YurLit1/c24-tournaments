from typing import Any
from uuid import UUID

from psycopg import AsyncConnection

DECISION = "match_id, request_id, delta, awarded"


async def claim_match(conn: AsyncConnection, match_id: str, request_id: UUID) -> bool:
    cur = await conn.execute(
        "INSERT INTO match_result_applied (match_id, request_id) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING RETURNING 1", (match_id, request_id))
    return await cur.fetchone() is not None


async def decision(conn: AsyncConnection, match_id: str) -> dict[str, Any]:
    cur = await conn.execute(f"SELECT {DECISION} FROM match_result_applied WHERE match_id = %s", (match_id,))
    return await cur.fetchone()


async def save_decision(conn: AsyncConnection, match_id: str, delta: int, awarded: bool) -> dict[str, Any]:
    cur = await conn.execute(
        f"UPDATE match_result_applied SET delta = %s, awarded = %s WHERE match_id = %s RETURNING {DECISION}",
        (delta, awarded, match_id))
    return await cur.fetchone()


async def players(conn: AsyncConnection, player_ids: list[str], lock: bool) -> dict[str, dict[str, Any]]:
    query = "SELECT player_id, rating, version FROM player_rating WHERE player_id = ANY(%s) ORDER BY player_id"
    cur = await conn.execute(query + (" FOR UPDATE" if lock else ""), (player_ids,))
    return {row["player_id"]: row for row in await cur.fetchall()}


async def set_rating(conn: AsyncConnection, player_id: str, rating: int, version: int) -> None:
    await conn.execute("UPDATE player_rating SET rating = %s, version = %s WHERE player_id = %s",
                       (rating, version, player_id))


async def award(conn: AsyncConnection, player_id: str, season: str, match_id: str, request_id: UUID) -> bool:
    cur = await conn.execute(
        "INSERT INTO season_award (player_id, season, match_id, request_id) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT DO NOTHING RETURNING 1", (player_id, season, match_id, request_id))
    return await cur.fetchone() is not None


async def state(conn: AsyncConnection, player_id: str, start_rating: int) -> dict[str, Any] | None:
    cur = await conn.execute(
        "SELECT p.player_id, p.rating, p.version, "
        "  (SELECT sum(rating) FROM player_rating) = %s * (SELECT count(*) FROM player_rating) "
        "  AND (SELECT sum(version) FROM player_rating) = 2 * (SELECT count(*) FROM match_result_applied) "
        "  AS invariant_ok "
        "FROM player_rating p WHERE p.player_id = %s", (start_rating, player_id))
    return await cur.fetchone()


async def awards(conn: AsyncConnection, season: str) -> list[dict[str, Any]]:
    cur = await conn.execute(
        "SELECT player_id, season, match_id, request_id, awarded_at FROM season_award "
        "WHERE season = %s ORDER BY awarded_at, player_id", (season,))
    return await cur.fetchall()
