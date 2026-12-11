import hashlib
import secrets
from typing import Any

from ..core import config, db
from ..repositories import tickets
from .auth import token_hash


def ticket_hash(ticket: str) -> str:
    return hashlib.sha256(ticket.encode()).hexdigest()


async def issue(user_id: str, session_token: str) -> dict[str, Any]:
    ticket = secrets.token_urlsafe(32)
    async with db.connection() as conn:
        row = await tickets.create(conn, ticket_hash(ticket), user_id, token_hash(session_token), config.WS_TICKET_TTL_S)
    return {"ticket": ticket, "expires_at": row["expires_at"], "url": f"/v1/ws?ticket={ticket}"}


async def redeem(ticket: str | None) -> dict[str, Any] | None:
    if not ticket or len(ticket) > 128:
        return None
    async with db.connection() as conn:
        return await tickets.redeem(conn, ticket_hash(ticket))


async def live_sessions(session_hashes: list[str]) -> set[str]:
    async with db.connection() as conn:
        return await tickets.live_sessions(conn, session_hashes)
