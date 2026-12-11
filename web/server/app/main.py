import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core import config, db, metrics, middleware, problems
from .core.jsonlog import log
from .routers import auth, matches, operations, registrations, service
from .services import idempotency


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.open_pool()
    cleanup = asyncio.create_task(idempotency.cleanup_loop())

    log("app.started")
    yield

    cleanup.cancel()
    await db.close_pool()

    log("app.stopped")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
middleware.install(app)
problems.install(app)
for router in (service.router, metrics.router, auth.router, registrations.router, matches.router, operations.router):
    app.include_router(router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.CLIENT_ORIGIN, config.CLIENT_ORIGIN.replace("localhost", "127.0.0.1")],
    allow_methods=["*"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"],
    expose_headers=["Location", "X-Request-ID", "X-Instance", "Idempotent-Replayed", "Retry-After"],
)
