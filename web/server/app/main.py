import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core import config, db, draining, lifecycle, metrics, middleware, problems
from .core.jsonlog import log
from .routers import auth, matches, operations, registrations, service
from .services import idempotency


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.open_pool()
    lifecycle.install_sigterm(asyncio.get_running_loop())
    cleanup = asyncio.create_task(idempotency.cleanup_loop())

    log("app.started")
    yield

    cleanup.cancel()
    await db.close_pool()

    log("app.stopped")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
draining.install(app)
middleware.install(app)
problems.install(app)
for router in (service.router, metrics.router, auth.router, registrations.router, matches.router, operations.router):
    app.include_router(router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(config.CLIENT_ORIGINS),
    allow_methods=["*"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID"],
    expose_headers=["Location", "X-Request-ID", "X-Instance", "Idempotent-Replayed", "Retry-After"],
)
