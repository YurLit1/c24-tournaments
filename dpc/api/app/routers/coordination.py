from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..core.auth import require_token
from ..schemas import AssignmentIn, GenerationIn
from ..services import coordination

router = APIRouter(dependencies=[Depends(require_token)])


@router.get("/v1/coordinator")
async def coordinator() -> dict[str, Any]:
    return await coordination.owner()


@router.get("/v1/history")
async def history(limit: Annotated[int, Query(ge=1, le=1000)] = 200) -> JSONResponse:
    return JSONResponse(jsonable_encoder(await coordination.history(limit)))


@router.get("/v1/history/check")
async def history_check() -> dict[str, Any]:
    return await coordination.check()


@router.post("/internal/generations", status_code=201)
async def register(body: GenerationIn) -> JSONResponse:
    return JSONResponse(await coordination.register(body.owner, body.generation), status_code=201)


@router.post("/internal/assignments")
async def assign(body: AssignmentIn) -> JSONResponse:
    decision = await coordination.assign(body.owner, body.generation, body.player_id, body.match_id)
    return JSONResponse(decision, status_code=200 if decision["accepted"] else 409)
