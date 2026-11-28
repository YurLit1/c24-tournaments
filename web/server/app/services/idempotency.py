import asyncio
import hashlib
import json
from typing import Any

import psycopg
from psycopg import AsyncConnection, errors

from ..core import db
from ..core.jsonlog import log
from ..core.problems import Problem
from ..repositories import idempotency

TTL_HOURS = 24
WAIT_MS = 500
CLEANUP_BATCH = 500
CLEANUP_PERIOD_S = 30


def check_key(key: str | None) -> str:
    if key is None:
        raise Problem(400, "idempotency-key-required", "Idempotency-Key header is required")
    if not 8 <= len(key) <= 128:
        raise Problem(400, "idempotency-key-invalid", "Idempotency-Key must be 8 to 128 characters long")
    return key


def fingerprint(body: dict[str, Any]) -> str:
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def claim(conn: AsyncConnection, user_id: str, operation: str, key: str,
                request_hash: str) -> dict[str, Any] | None:
    try:
        mine = await idempotency.claim(conn, user_id, operation, key, request_hash, TTL_HOURS, WAIT_MS)
    except errors.LockNotAvailable:
        raise Problem(409, "request-in-progress", "Request in progress",
                      "A request with this Idempotency-Key is still being processed",
                      headers={"Retry-After": "1"})
    if mine:
        return None
    saved = await idempotency.saved(conn, user_id, operation, key)
    if saved["request_hash"] != request_hash:
        raise Problem(422, "idempotency-key-reused", "Idempotency-Key reused",
                      "This Idempotency-Key was used with a different request body")
    return saved


async def finish(conn: AsyncConnection, user_id: str, operation: str, key: str,
                 status_code: int, location: str | None, response: Any) -> None:
    await idempotency.finish(conn, user_id, operation, key, status_code, location, response)


async def cleanup() -> int:
    total = 0
    while True:
        async with db.connection() as conn:
            deleted = await idempotency.delete_expired(conn, CLEANUP_BATCH)
        total += deleted
        if deleted < CLEANUP_BATCH:
            return total


async def cleanup_loop() -> None:
    while True:
        try:
            deleted = await cleanup()
            if deleted:
                log("idempotency.cleanup", deleted=deleted)
        except (psycopg.Error, OSError) as exc:
            log("idempotency.cleanup_failed", error=type(exc).__name__)
        await asyncio.sleep(CLEANUP_PERIOD_S)
