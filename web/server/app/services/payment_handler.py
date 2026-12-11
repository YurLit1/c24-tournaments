import asyncio
import random
from typing import Any

import httpx

from ..core import config, db
from ..core.faults import fault
from ..core.jsonlog import log
from ..repositories import operations, registrations
from . import events

HANDLER = "payment-handler"


class Stopping(Exception):
    pass


async def _charge(client: httpx.AsyncClient, stop: asyncio.Event, op_id: str, body: dict[str, Any]) -> dict[str, Any]:
    pause = 0.5
    while True:
        async with db.connection() as conn:
            await operations.count_attempt(conn, op_id)
        retry_after = 0.0
        try:
            reply = await client.post(config.EXTERNAL_URL + config.EXTERNAL_ROUTE, json=body,
                                      headers={"Idempotency-Key": op_id}, timeout=config.EXTERNAL_TIMEOUT_S)
            if reply.status_code == 200 and reply.json().get("status") in ("accepted", "rejected"):
                return reply.json()
            if reply.status_code < 500:
                raise RuntimeError(f"payment gateway refused the request: {reply.status_code}")
            retry_after = float(reply.headers.get("Retry-After") or 0)
            log("external.unavailable", operation_id=op_id, status=reply.status_code)
        except httpx.TransportError as exc:
            log("external.unavailable", operation_id=op_id, error=type(exc).__name__)
        wait = max(retry_after, random.uniform(0, pause))
        pause = min(pause * 2, config.EXTERNAL_RETRY_MAX_S)
        try:
            await asyncio.wait_for(stop.wait(), timeout=wait)
            raise Stopping
        except TimeoutError:
            pass


async def handle(event: dict[str, Any], client: httpx.AsyncClient, stop: asyncio.Event) -> None:
    if event.get("type") != "payment.requested":
        return
    event_id, data = event["id"], event["data"]
    op_id = data["operation_id"]

    async with db.connection() as conn:
        if await operations.was_processed(conn, HANDLER, event_id):
            log("event.duplicate", event_id=event_id, operation_id=op_id)
            return
        await operations.start(conn, op_id)

    outcome = await _charge(client, stop, op_id, {
        "operation_id": op_id, "registration_id": data["registration_id"],
        "amount_minor": data["amount_minor"], "currency": data["currency"]})
    log("external.final", operation_id=op_id, status=outcome["status"])
    fault("after_external_before_commit")

    async with db.connection() as conn:
        async with conn.transaction():
            if not await operations.mark_processed(conn, HANDLER, event_id):
                return
            op = await operations.lock(conn, op_id)
            if op is None or op["status"] in ("succeeded", "failed"):
                return
            user_id = op["user_id"]
            if outcome["status"] == "accepted":
                reg = await registrations.confirm(conn, data["registration_id"])
                if reg is not None:
                    result = {"registration_id": reg["id"], "registration_status": reg["status"],
                              "paid_minor": data["amount_minor"], "currency": data["currency"],
                              "effect_id": outcome.get("effect_id")}
                    await operations.finish(conn, op_id, "succeeded", result, None)
                    await events.domain(conn, "fee.paid", "registration", reg["id"], reg["version"],
                                        {**result, "operation_id": op_id, "user_id": user_id})
                    await events.notify(conn, user_id, "registration.confirmed", {**result, "operation_id": op_id},
                                        event_id)
                    log("operation.finished", operation_id=op_id, status="succeeded")
                    return
                error = {"code": "registration-not-held", "reason": "registration is no longer waiting for payment"}
            else:
                error = {"code": "payment-rejected", "reason": outcome.get("reason", "rejected by the payment gateway")}
            await operations.finish(conn, op_id, "failed", None, error)
            await events.notify(conn, user_id, "payment.rejected",
                                {"operation_id": op_id, "registration_id": data["registration_id"], **error}, event_id)
    log("operation.finished", operation_id=op_id, status="failed")
