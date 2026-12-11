from typing import Any

from fastapi import APIRouter, Depends, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..schemas import LoginIn
from ..services import auth
from .deps import bearer_token, current_user

router = APIRouter(prefix="/v1")


@router.post("/auth/login")
async def login(body: LoginIn) -> JSONResponse:
    session = await auth.login(body.login, body.password)
    return JSONResponse(jsonable_encoder(session), headers={"Cache-Control": "no-store"})


@router.post("/auth/logout", status_code=204)
async def logout(token: str = Depends(bearer_token), user: dict[str, Any] = Depends(current_user)) -> Response:
    await auth.logout(token, user["id"])
    return Response(status_code=204)


@router.get("/me")
async def me(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    return user
