from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse

from ..core.auth import require_token
from ..core.problems import Problem
from ..schemas import ComputeIn
from ..services import compute

router = APIRouter(prefix="/v1/compute", dependencies=[Depends(require_token)])


@router.post("")
async def start(body: ComputeIn) -> JSONResponse:
    job = await compute.run(body)
    return JSONResponse(job, headers={"Location": f"/v1/compute/{job['id']}"})


@router.get("/{job_id}")
async def get(job_id: Annotated[str, Path(max_length=64)]) -> JSONResponse:
    job = compute.get(job_id)
    if job is None:
        raise Problem(404, "compute-job-not-found", "Compute job not found", f"No compute job {job_id}")
    return JSONResponse(job)
