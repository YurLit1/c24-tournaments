from typing import Any
from uuid import UUID

from psycopg import AsyncConnection

from ..schemas import MatchResultIn

COLUMNS = "id, match_id, winner_id, loser_id, state, reason, created_at, updated_at"


async def create(conn: AsyncConnection, request_id: UUID, body: MatchResultIn) -> None:
    await conn.execute(
        "INSERT INTO match_result_request (id, match_id, winner_id, loser_id, state) "
        "VALUES (%s, %s, %s, %s, 'queued')",
        (request_id, body.match_id, body.winner_id, body.loser_id))


async def delete(conn: AsyncConnection, request_id: UUID) -> None:
    await conn.execute("DELETE FROM match_result_request WHERE id = %s", (request_id,))


async def get(conn: AsyncConnection, request_id: UUID) -> dict[str, Any] | None:
    cur = await conn.execute(f"SELECT {COLUMNS} FROM match_result_request WHERE id = %s", (request_id,))
    return await cur.fetchone()


async def set_state(conn: AsyncConnection, request_id: UUID, state: str, reason: str | None = None) -> None:
    await conn.execute(
        "UPDATE match_result_request SET state = %s, reason = %s, updated_at = now() WHERE id = %s",
        (state, reason, request_id))
