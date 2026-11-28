from typing import Any

from fastapi import APIRouter, Depends, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..core.problems import MEDIA_TYPE
from ..schemas import RegistrationCreate, RegistrationUpdate
from ..services import registrations
from .deps import current_user

router = APIRouter(prefix="/v1")


@router.get("/tournaments")
async def list_tournaments() -> JSONResponse:
    return JSONResponse(jsonable_encoder({"items": await registrations.list_tournaments()}))


@router.post("/registrations", status_code=201)
async def create_registration(request: Request, body: RegistrationCreate,
                              user: dict[str, Any] = Depends(current_user),
                              idempotency_key: str | None = Header(default=None)) -> JSONResponse:
    outcome = await registrations.create(user["id"], body, idempotency_key, request.url.path)
    headers = {}
    if outcome.location:
        headers["Location"] = outcome.location
    if outcome.replayed:
        headers["Idempotent-Replayed"] = "true"
    media_type = MEDIA_TYPE if outcome.status_code >= 400 else "application/json"
    return JSONResponse(outcome.body, status_code=outcome.status_code, headers=headers, media_type=media_type)


@router.get("/registrations/{registration_id}")
async def get_registration(registration_id: str, user: dict[str, Any] = Depends(current_user)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(await registrations.get_own(user["id"], registration_id)))


@router.patch("/registrations/{registration_id}")
async def update_registration(registration_id: str, body: RegistrationUpdate,
                              user: dict[str, Any] = Depends(current_user)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(await registrations.update(user["id"], registration_id, body)))
