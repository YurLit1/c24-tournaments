from typing import Any

from psycopg import AsyncConnection


async def lock_role(conn: AsyncConnection, role: str) -> None:
    await conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (role,))


async def current_generation(conn: AsyncConnection, role: str) -> dict[str, Any] | None:
    cur = await conn.execute(
        "SELECT generation, owner, registered_at FROM role_generation WHERE role = %s "
        "ORDER BY generation DESC LIMIT 1", (role,))
    return await cur.fetchone()


async def register(conn: AsyncConnection, role: str, generation: int, owner: str) -> None:
    await conn.execute("INSERT INTO role_generation (role, generation, owner) VALUES (%s, %s, %s)",
                       (role, generation, owner))


async def assign(conn: AsyncConnection, role: str, generation: int, owner: str, player_id: str,
                 match_id: str) -> None:
    await conn.execute(
        "INSERT INTO match_assignment (player_id, match_id, role, generation, owner) VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT (player_id) DO UPDATE SET match_id = EXCLUDED.match_id, role = EXCLUDED.role, "
        "generation = EXCLUDED.generation, owner = EXCLUDED.owner, assigned_at = clock_timestamp()",
        (player_id, match_id, role, generation, owner))


async def record(conn: AsyncConnection, role: str, owner: str, generation: int, player_id: str, match_id: str,
                 accepted: bool, reason: str | None) -> dict[str, Any]:
    cur = await conn.execute(
        "INSERT INTO operation_history (role, owner, generation, player_id, match_id, accepted, reason) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, at",
        (role, owner, generation, player_id, match_id, accepted, reason))
    return await cur.fetchone()


async def history(conn: AsyncConnection, role: str, limit: int) -> list[dict[str, Any]]:
    cur = await conn.execute(
        "SELECT id, owner, generation, player_id, match_id, accepted, reason, at FROM operation_history "
        "WHERE role = %s ORDER BY id DESC LIMIT %s", (role, limit))
    return await cur.fetchall()


async def generations(conn: AsyncConnection, role: str) -> list[dict[str, Any]]:
    cur = await conn.execute(
        "SELECT generation, owner, registered_at FROM role_generation WHERE role = %s ORDER BY generation", (role,))
    return await cur.fetchall()


async def stale_accepted(conn: AsyncConnection, role: str) -> int:
    cur = await conn.execute(
        "SELECT count(*) AS n FROM operation_history h WHERE h.role = %s AND h.accepted AND EXISTS ("
        "SELECT 1 FROM role_generation g WHERE g.role = h.role AND g.generation > h.generation "
        "AND g.registered_at < h.at)", (role,))
    return (await cur.fetchone())["n"]


async def accepted_count(conn: AsyncConnection, role: str) -> int:
    cur = await conn.execute("SELECT count(*) AS n FROM operation_history WHERE role = %s AND accepted", (role,))
    return (await cur.fetchone())["n"]
