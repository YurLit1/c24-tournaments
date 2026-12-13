from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ..core.auth import require_token
from ..services import panel, reports

router = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])


@router.post("/reports/main/refresh", status_code=202)
async def refresh() -> JSONResponse:
    return JSONResponse(await reports.refresh(), status_code=202, headers={"Location": "/v1/reports/main"})


@router.get("/reports/main")
async def report() -> dict[str, Any]:
    return await reports.current()


@router.get("/reports/main/reference")
async def reference() -> dict[str, Any]:
    return reports.reference()


@router.get("/panel")
async def stream_panel() -> dict[str, Any]:
    return await panel.streamed()


@router.get("/panel/batch")
async def batch_panel() -> dict[str, Any]:
    return panel.batch()
