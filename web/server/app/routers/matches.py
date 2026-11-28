from typing import Any

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..schemas import MatchResult
from ..services import matches
from .deps import staff

router = APIRouter(prefix="/v1")


@router.post("/matches/{match_id}/result")
async def record_result(match_id: str, body: MatchResult, _: dict[str, Any] = Depends(staff)) -> JSONResponse:
    return JSONResponse(jsonable_encoder(await matches.record_result(match_id, body.winner_reg_id)))
