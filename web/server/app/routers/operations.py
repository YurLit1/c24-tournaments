from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Path, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..core.problems import MEDIA_TYPE
from ..schemas import ID
from ..services import payments, tickets
from .deps import bearer_token, current_user

router = APIRouter(prefix="/v1")

FINAL = {"succeeded", "failed"}


@router.post("/registrations/{registration_id}/payments", status_code=202)
async def pay(request: Request, registration_id: Annotated[str, Path(max_length=64, pattern=ID)],
              user: dict[str, Any] = Depends(current_user),
              idempotency_key: str | None = Header(default=None)) -> JSONResponse:
    outcome = await payments.start(user["id"], registration_id, idempotency_key, request.url.path)
    headers = {}
    if outcome.location:
        headers["Location"] = outcome.location
    if outcome.status_code == 202:
        headers["Retry-After"] = str(payments.RETRY_AFTER_S)
    if outcome.replayed:
        headers["Idempotent-Replayed"] = "true"
    media_type = MEDIA_TYPE if outcome.status_code >= 400 else "application/json"
    return JSONResponse(outcome.body, status_code=outcome.status_code, headers=headers, media_type=media_type)


@router.get("/operations/{op_id}")
async def operation(op_id: Annotated[str, Path(max_length=64, pattern=ID)],
                    user: dict[str, Any] = Depends(current_user)) -> JSONResponse:
    op = await payments.get_operation(user["id"], op_id)
    headers = {} if op["status"] in FINAL else {"Retry-After": str(payments.RETRY_AFTER_S)}
    return JSONResponse(jsonable_encoder(op), headers=headers)


@router.post("/ws-tickets", status_code=201)
async def ws_ticket(token: str = Depends(bearer_token), user: dict[str, Any] = Depends(current_user)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(await tickets.issue(user["id"], token)), status_code=201,
                        headers={"Cache-Control": "no-store"})
