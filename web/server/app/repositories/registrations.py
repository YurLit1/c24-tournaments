from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

COLUMNS = "id, tournament_id, nickname, team_members, status, version, created_at, expires_at"


async def create(conn: AsyncConnection, user_id: str, tournament_id: str, nickname: str,
                 hold_minutes: int, team_members: list[str] | None = None) -> dict[str, Any]:
    cur = await conn.execute(
        "INSERT INTO registration (user_id, tournament_id, nickname, team_members, status, expires_at) "
        "VALUES (%s, %s, %s, %s, 'held', now() + make_interval(mins => %s)) "
        f"RETURNING {COLUMNS}",
        (user_id, tournament_id, nickname, Jsonb(team_members) if team_members else None, hold_minutes))
    return await cur.fetchone()


async def get_own(conn: AsyncConnection, registration_id: str, user_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(f"SELECT {COLUMNS} FROM registration WHERE id = %s AND user_id = %s",
                             (registration_id, user_id))
    return await cur.fetchone()


async def update_nickname(conn: AsyncConnection, registration_id: str, user_id: str,
                          nickname: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "UPDATE registration SET nickname = %s, version = version + 1 "
        "WHERE id = %s AND user_id = %s AND status IN ('held', 'confirmed') "
        f"RETURNING {COLUMNS}", (nickname, registration_id, user_id))
    return await cur.fetchone()


async def owned(conn: AsyncConnection, registration_id: str, user_id: str) -> bool:
    cur = await conn.execute("SELECT 1 FROM registration WHERE id = %s AND user_id = %s",
                             (registration_id, user_id))
    return await cur.fetchone() is not None


async def for_payment(conn: AsyncConnection, registration_id: str, user_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "SELECT r.id, r.status, r.version, t.fee_minor, t.currency FROM registration r "
        "JOIN tournament t ON t.id = r.tournament_id WHERE r.id = %s AND r.user_id = %s FOR UPDATE OF r",
        (registration_id, user_id))
    return await cur.fetchone()


async def confirm(conn: AsyncConnection, registration_id: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "UPDATE registration SET status = 'confirmed', version = version + 1 "
        "WHERE id = %s AND status = 'held' RETURNING id, user_id, tournament_id, status, version",
        (registration_id,))
    return await cur.fetchone()
