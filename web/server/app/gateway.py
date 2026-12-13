import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from aiokafka.structs import ConsumerRecord
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .core import broker, config, db, lifecycle, metrics, middleware, problems
from .core.jsonlog import log
from .routers import service
from .services import tickets

SESSION_CHECK_S = 10
CLOSE_STEP_S = 0.05


class Connection:
    def __init__(self, socket: WebSocket, user_id: str, session_hash: str) -> None:
        self.socket = socket
        self.user_id = user_id
        self.session_hash = session_hash
        self.closed = False

    async def send(self, message: dict[str, Any]) -> None:
        if self.closed:
            return
        try:
            await self.socket.send_text(json.dumps(message, ensure_ascii=False))
        except Exception:
            self.closed = True

    async def close(self, code: int, reason: str) -> None:
        if self.closed:
            return
        self.closed = True
        with contextlib.suppress(Exception):
            await self.socket.close(code=code, reason=reason)
        log("ws.closed_by_gateway", user_id=self.user_id, code=code, reason=reason)


_by_user: dict[str, set[Connection]] = {}


def _all() -> list[Connection]:
    return [conn for conns in _by_user.values() for conn in conns]


async def on_message(record: ConsumerRecord) -> None:
    try:
        event = json.loads(record.value)
        data = event["data"]
        user_id = data["user_id"]
    except (ValueError, KeyError, TypeError):
        log("gateway.message_invalid", partition=record.partition, offset=record.offset)
        return
    conns = list(_by_user.get(user_id, ()))
    if event["type"] == "session.revoked":
        for conn in conns:
            if conn.session_hash == data["session"]:
                await conn.close(1008, "logged out")
        return
    message = {"type": "notification", "id": data["id"], "kind": data["type"], "data": data["data"],
               "created_at": data["created_at"], "event_id": event["id"]}
    for conn in conns:
        await conn.send(message)
    log("gateway.delivered", user_id=user_id, notification_id=data["id"], connections=len(conns))


async def _read_forever() -> None:
    while True:
        try:
            await broker.consume(config.NOTIFICATIONS_TOPIC, config.GROUP_ID, on_message)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log("gateway.reader_error", error=type(exc).__name__)
            await asyncio.sleep(2)


async def _check_sessions_forever() -> None:
    while True:
        await asyncio.sleep(SESSION_CHECK_S)
        conns = _all()
        if not conns:
            continue
        try:
            alive = await tickets.live_sessions(list({conn.session_hash for conn in conns}))
        except Exception as exc:
            log("gateway.session_check_failed", error=type(exc).__name__)
            continue
        for conn in conns:
            if conn.session_hash not in alive:
                await conn.close(1008, "session ended")


async def _close_all_gradually() -> None:
    for conn in _all():
        await conn.close(1012, "service restart")
        await asyncio.sleep(CLOSE_STEP_S)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.open_pool(size=4)
    loop = asyncio.get_running_loop()
    lifecycle.install_sigterm(loop)
    lifecycle.on_drain(lambda: loop.create_task(_close_all_gradually()))
    tasks = [asyncio.create_task(_read_forever()), asyncio.create_task(_check_sessions_forever())]
    log("gateway.started")

    yield

    await _close_all_gradually()
    for task in tasks:
        task.cancel()
    with contextlib.suppress(asyncio.CancelledError, Exception):
        await asyncio.gather(*tasks)
    await db.close_pool()
    log("gateway.stopped")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
middleware.install(app)
problems.install(app)
app.include_router(service.router)
app.include_router(metrics.router)


@app.websocket("/v1/ws")
async def notifications(socket: WebSocket) -> None:
    origin = socket.headers.get("origin")
    if lifecycle.is_draining():
        await socket.close(code=1012)
        return
    if origin not in config.CLIENT_ORIGINS:
        log("ws.rejected", reason="origin", origin=origin)
        await socket.close(code=1008)
        return
    granted = await tickets.redeem(socket.query_params.get("ticket"))
    if granted is None:
        log("ws.rejected", reason="ticket")
        await socket.close(code=1008)
        return

    await socket.accept()
    conn = Connection(socket, granted["user_id"], granted["session_hash"])
    _by_user.setdefault(conn.user_id, set()).add(conn)
    await conn.send({"type": "hello", "instance": config.INSTANCE, "user_id": conn.user_id})
    log("ws.opened", user_id=conn.user_id, connections=len(_all()))
    try:
        while True:
            await socket.receive_text()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        users = _by_user.get(conn.user_id)
        if users is not None:
            users.discard(conn)
            if not users:
                _by_user.pop(conn.user_id, None)
        log("ws.closed", user_id=conn.user_id, connections=len(_all()))
