import json
import uuid
from typing import Any

from fastapi.encoders import jsonable_encoder
from psycopg import AsyncConnection, errors

from ..core import db
from ..core.problems import Problem
from ..repositories import operations, registrations
from . import events, idempotency
from .registrations import Outcome

OPERATION = "pay-registration"
RETRY_AFTER_S = 2


async def _start(conn: AsyncConnection, user_id: str, registration_id: str) -> dict[str, Any]:
    reg = await registrations.for_payment(conn, registration_id, user_id)
    if reg is None:
        raise Problem(404, "registration-not-found", "Registration not found", f"No registration {registration_id}")
    if reg["status"] != "held":
        raise Problem(409, "registration-not-held", "Registration is not waiting for payment",
                      f"Registration is {reg['status']}")
    op_id = f"op-{uuid.uuid4()}"
    try:
        op = await operations.create_payment(conn, op_id, user_id, registration_id)
    except errors.UniqueViolation:
        raise Problem(409, "payment-in-progress", "Payment in progress",
                      "Another payment of this registration is not finished yet")
    await events.domain(conn, "payment.requested", "registration", registration_id, reg["version"], {
        "operation_id": op_id, "registration_id": registration_id, "user_id": user_id,
        "amount_minor": reg["fee_minor"], "currency": reg["currency"].strip()})
    return op


async def start(user_id: str, registration_id: str, key: str | None, path: str) -> Outcome:
    key = idempotency.check_key(key)
    request_hash = idempotency.fingerprint({"registration_id": registration_id})
    async with db.connection() as conn:
        async with conn.transaction():
            saved = await idempotency.claim(conn, user_id, OPERATION, key, request_hash)
            if saved is not None:
                return Outcome(saved["status_code"], saved["location"], saved["response"], True)
            try:
                async with conn.transaction():
                    op = await _start(conn, user_id, registration_id)
                status_code, location, response = 202, f"/v1/operations/{op['id']}", jsonable_encoder(op)
            except Problem as problem:
                status_code, location = problem.status, None
                response = json.loads(problem.response(path).body)
            await idempotency.finish(conn, user_id, OPERATION, key, status_code, location, response)
    return Outcome(status_code, location, response, False)


async def get_operation(user_id: str, op_id: str) -> dict[str, Any]:
    async with db.connection() as conn:
        op = await operations.get_own(conn, op_id, user_id)
    if op is None:
        raise Problem(404, "operation-not-found", "Operation not found", f"No operation {op_id}")
    return op
