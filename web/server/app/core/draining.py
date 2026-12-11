from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint

from . import lifecycle
from .problems import MEDIA_TYPE

OPEN = ("/health", "/ready", "/metrics")


async def refuse_new_work(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if lifecycle.is_draining() and not request.url.path.startswith(OPEN):
        return JSONResponse({"type": "https://example.edu/problems/shutting-down", "title": "Instance is shutting down",
                             "status": 503, "instance": request.url.path},
                            status_code=503, headers={"Retry-After": "1"}, media_type=MEDIA_TYPE)
    return await call_next(request)


def install(app: FastAPI) -> None:
    app.middleware("http")(refuse_new_work)
