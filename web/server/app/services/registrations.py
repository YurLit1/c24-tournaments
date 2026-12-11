import json
from typing import Any, NamedTuple

from fastapi.encoders import jsonable_encoder
from psycopg import AsyncConnection, errors

from ..core import config, db
from ..core.problems import Problem
from ..repositories import registrations, tournaments
from ..schemas import RegistrationCreate, RegistrationUpdate
from . import idempotency

HOLD_MINUTES = 15
OPERATION = "create-registration"


class Outcome(NamedTuple):
    status_code: int
    location: str | None
    body: Any
    replayed: bool


async def list_tournaments() -> list[dict[str, Any]]:
    async with db.connection() as conn:
        return await tournaments.list_all(conn)


async def _register(conn: AsyncConnection, user_id: str, body: RegistrationCreate) -> dict[str, Any]:
    if body.team_members and not config.FEATURE_TEAMS:
        raise Problem(422, "teams-disabled", "Team registration is not enabled",
                      "team_members is accepted only when FEATURE_TEAMS=on")
    if not await tournaments.take_slot(conn, body.tournament_id):
        if not await tournaments.exists(conn, body.tournament_id):
            raise Problem(404, "tournament-not-found", "Tournament not found", f"No tournament {body.tournament_id}")
        raise Problem(409, "no-free-slots", "No free slots", "Registration is closed or all slots are taken")
    try:
        return await registrations.create(conn, user_id, body.tournament_id, body.nickname, HOLD_MINUTES,
                                          body.team_members)
    except errors.UniqueViolation:
        raise Problem(409, "nickname-taken", "Nickname is taken",
                      "Another active registration of this tournament uses this nickname")
    except errors.CheckViolation:
        raise Problem(422, "invalid-request", "Invalid request data", "Registration violates a data constraint")


async def create(user_id: str, body: RegistrationCreate, key: str | None, path: str) -> Outcome:
    key = idempotency.check_key(key)
    request_hash = idempotency.fingerprint(body.model_dump(exclude_none=True))
    async with db.connection() as conn:
        async with conn.transaction():
            saved = await idempotency.claim(conn, user_id, OPERATION, key, request_hash)
            if saved is not None:
                return Outcome(saved["status_code"], saved["location"], saved["response"], True)
            try:
                async with conn.transaction():
                    reg = await _register(conn, user_id, body)
                status_code, location, response = 201, f"/v1/registrations/{reg['id']}", jsonable_encoder(reg)
            except Problem as problem:
                status_code, location = problem.status, None
                response = json.loads(problem.response(path).body)
            await idempotency.finish(conn, user_id, OPERATION, key, status_code, location, response)
    return Outcome(status_code, location, response, False)


async def get_own(user_id: str, registration_id: str) -> dict[str, Any]:
    async with db.connection() as conn:
        reg = await registrations.get_own(conn, registration_id, user_id)
    if reg is None:
        raise Problem(404, "registration-not-found", "Registration not found", f"No registration {registration_id}")
    return reg


async def update(user_id: str, registration_id: str, body: RegistrationUpdate) -> dict[str, Any]:
    async with db.connection() as conn:
        async with conn.transaction():
            try:
                reg = await registrations.update_nickname(conn, registration_id, user_id, body.nickname)
            except errors.UniqueViolation:
                raise Problem(409, "nickname-taken", "Nickname is taken",
                              "Another active registration of this tournament uses this nickname")
            if reg is None:
                if not await registrations.owned(conn, registration_id, user_id):
                    raise Problem(404, "registration-not-found", "Registration not found",
                                  f"No registration {registration_id}")
                raise Problem(409, "registration-not-active", "Registration is not active",
                              "Only a held or confirmed registration can be changed")
    return reg
