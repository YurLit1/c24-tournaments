import hashlib
import secrets
from typing import Any

from ..core import db
from ..core.problems import Problem
from ..repositories import users
from . import events

TOKEN_TTL_HOURS = 8


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized(detail: str) -> Problem:
    return Problem(401, "unauthorized", "Unauthorized", detail, headers={"WWW-Authenticate": "Bearer"})


async def login(login: str, password: str) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    async with db.connection() as conn:
        async with conn.transaction():
            user = await users.by_credentials(conn, login, password)
            if user is None:
                raise unauthorized("Wrong login or password")
            session = await users.create_session(conn, token_hash(token), user["id"], TOKEN_TTL_HOURS)
    return {"access_token": token, "token_type": "Bearer", "expires_at": session["expires_at"]}


async def logout(token: str, user_id: str) -> None:
    session = token_hash(token)
    async with db.connection() as conn:
        async with conn.transaction():
            await users.delete_session(conn, session)
            await events.session_revoked(conn, user_id, session)


async def user_by_token(token: str) -> dict[str, Any]:
    async with db.connection() as conn:
        user = await users.by_session(conn, token_hash(token))
    if user is None:
        raise unauthorized("Token is unknown or expired")
    return user
