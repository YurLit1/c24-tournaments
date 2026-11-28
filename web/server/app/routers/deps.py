from typing import Any

from fastapi import Depends, Header

from ..core.problems import Problem
from ..services import auth


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise auth.unauthorized("Authorization: Bearer <token> is required")
    return token.strip()


async def current_user(token: str = Depends(bearer_token)) -> dict[str, Any]:
    return await auth.user_by_token(token)


async def staff(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    if user["role"] != "staff":
        raise Problem(403, "forbidden", "Forbidden", "This action requires the staff role")
    return user
