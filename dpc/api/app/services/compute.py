import asyncio
import uuid
from typing import Any

from ..schemas import ComputeIn
from . import integral

_jobs: dict[str, dict[str, Any]] = {}


async def run(body: ComputeIn) -> dict[str, Any]:
    result = await asyncio.to_thread(integral.run, body.a, body.b, body.n, body.workers,
                                     body.method, body.order, body.mode, body.pool)
    job = {"id": str(uuid.uuid4()), "state": "done", "result": result}
    _jobs[job["id"]] = job
    return job


def get(job_id: str) -> dict[str, Any] | None:
    return _jobs.get(job_id)
