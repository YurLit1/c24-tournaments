import asyncio
import contextlib
import time
import uuid
from typing import Any

from psycopg import errors

from ..core import config, db, metrics
from ..core.jsonlog import log
from ..core.problems import Problem
from ..repositories import requests
from ..schemas import MatchResultIn
from . import game_server, rating

RETRY_AFTER_S = 1

_queue: asyncio.Queue[tuple[uuid.UUID, MatchResultIn]] | None = None
_workers: list[asyncio.Task[None]] = []
_ray_connect: asyncio.Task[None] | None = None
_ray_ready = asyncio.Event()


def _connect_ray() -> None:
    import ray

    for _ in range(60):
        try:
            ray.init(address=config.RAY_ADDRESS, log_to_driver=True)
            return
        except Exception:
            time.sleep(2)
    raise RuntimeError(f"Ray is not reachable at {config.RAY_ADDRESS}")


def _on_ray_connected(task: asyncio.Task[None]) -> None:
    if task.cancelled() or task.exception() is not None:
        log("ray.unavailable")
        return
    _ray_ready.set()
    log("ray.connected")


async def start() -> None:
    global _queue, _ray_connect
    _queue = asyncio.Queue(maxsize=config.QUEUE_CAPACITY)
    metrics.gauge("queue_length", _queue.qsize)
    metrics.gauge("queue_capacity", lambda: config.QUEUE_CAPACITY)
    metrics.gauge("workers", lambda: sum(not worker.done() for worker in _workers))
    if config.EXECUTION == "ray":
        _ray_connect = asyncio.create_task(asyncio.to_thread(_connect_ray))
        _ray_connect.add_done_callback(_on_ray_connected)
    _workers.extend(asyncio.create_task(_worker()) for _ in range(config.WORKERS))


async def stop() -> None:
    for worker in _workers:
        worker.cancel()
    await asyncio.gather(*_workers, return_exceptions=True)


def _queue_full() -> Problem:
    return Problem(429, "queue-full", "Queue is full", f"Queue capacity {config.QUEUE_CAPACITY} reached, retry later",
                   headers={"Retry-After": str(RETRY_AFTER_S)})


async def submit(body: MatchResultIn) -> uuid.UUID:
    if _queue.full():
        raise _queue_full()
    request_id = uuid.uuid4()
    try:
        async with db.connection() as conn:
            await requests.create(conn, request_id, body)
    except errors.ForeignKeyViolation:
        raise Problem(422, "unknown-player", "Unknown player", "winner_id or loser_id is not a rated player")
    try:
        _queue.put_nowait((request_id, body))
    except asyncio.QueueFull:
        async with db.connection() as conn:
            await requests.delete(conn, request_id)
        raise _queue_full()
    return request_id


async def get(request_id: uuid.UUID) -> dict[str, Any] | None:
    async with db.connection() as conn:
        return await requests.get(conn, request_id)


async def _set_state(request_id: uuid.UUID, state: str, reason: str | None = None) -> None:
    async with db.connection() as conn:
        await requests.set_state(conn, request_id, state, reason)


async def _run_locally(request_id: uuid.UUID, body: MatchResultIn) -> dict[str, Any]:
    if not await game_server.verify_async(body.match_id):
        return {"verified": False}
    decision = await rating.apply_effect(request_id, body.match_id, body.winner_id, body.loser_id, config.SEASON)
    return {"verified": True, "decision": decision}


async def _run_on_ray(request_id: uuid.UUID, body: MatchResultIn) -> dict[str, Any]:
    import ray

    from .. import tasks

    await _ray_ready.wait()
    for attempt in range(1, config.RESUBMITS + 2):
        ref = tasks.process_match.remote(str(request_id), body.match_id, body.winner_id, body.loser_id, config.SEASON)
        try:
            return await asyncio.to_thread(ray.get, ref, timeout=config.RAY_TIMEOUT_S)
        except ray.exceptions.RayError as exc:
            if attempt > config.RESUBMITS:
                raise
            log("task.resubmitted", request_id=str(request_id), attempt=attempt, error=type(exc).__name__)
            await asyncio.sleep(2)
    raise RuntimeError("unreachable")


async def _process(request_id: uuid.UUID, body: MatchResultIn) -> None:
    await _set_state(request_id, "processing")
    run = _run_on_ray if config.EXECUTION == "ray" else _run_locally
    result = await run(request_id, body)
    if not result["verified"]:
        await _set_state(request_id, "rejected", "game server did not confirm the result")
    elif result["decision"]["request_id"] == str(request_id):
        await _set_state(request_id, "done")
    else:
        await _set_state(request_id, "rejected", "result for this match is already recorded")


async def _worker() -> None:
    while True:
        request_id, body = await _queue.get()
        try:
            await _process(request_id, body)
        except Exception as exc:
            log("request.failed", request_id=str(request_id), error=type(exc).__name__)
            with contextlib.suppress(Exception):
                await _set_state(request_id, "failed", repr(exc)[:500])
        finally:
            _queue.task_done()
