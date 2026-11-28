from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..core.auth import require_token
from ..core.problems import Problem
from ..schemas import MatchResultIn
from ..services import intake

router = APIRouter(prefix="/v1/match-results", dependencies=[Depends(require_token)])


@router.post("", status_code=202)
async def submit(body: MatchResultIn) -> JSONResponse:
    request_id = await intake.submit(body)
    return JSONResponse({"id": str(request_id), "state": "queued"}, status_code=202,
                        headers={"Location": f"/v1/match-results/{request_id}"})


@router.get("/{request_id}")
async def get(request_id: UUID) -> JSONResponse:
    request = await intake.get(request_id)
    if request is None:
        raise Problem(404, "request-not-found", "Request not found", f"No match result request {request_id}")
    return JSONResponse(jsonable_encoder(request))
