from typing import Any

from psycopg import AsyncConnection

COLUMNS = "id, tournament_id, round, a_reg_id, b_reg_id, winner_reg_id, status, finished_at, version"


async def finish(conn: AsyncConnection, match_id: str, winner_reg_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "UPDATE match SET winner_reg_id = %s, status = 'finished', finished_at = now(), version = version + 1 "
        "WHERE id = %s AND status = 'scheduled' AND %s IN (a_reg_id, b_reg_id) "
        f"RETURNING {COLUMNS}", (winner_reg_id, match_id, winner_reg_id))
    return await cur.fetchone()


async def status(conn: AsyncConnection, match_id: str) -> str | None:
    cur = await conn.execute("SELECT status FROM match WHERE id = %s", (match_id,))
    row = await cur.fetchone()
    return None if row is None else row["status"]
