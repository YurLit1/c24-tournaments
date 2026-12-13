import base64
from typing import Any

import httpx
from psycopg import errors

from ..core import config, db
from ..core.jsonlog import log
from ..core.problems import Problem
from ..repositories import coordination


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


async def owner() -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=2) as client:
        reply = await client.post(f"{config.ETCD_URL}/v3/kv/range", json={"key": _b64(config.ROLE_KEY)})
    reply.raise_for_status()
    kvs = reply.json().get("kvs", [])
    if not kvs:
        return {"role": config.ROLE, "owner": None, "generation": None}
    kv = kvs[0]
    return {"role": config.ROLE, "owner": base64.b64decode(kv.get("value", "")).decode(),
            "generation": int(kv["create_revision"])}


async def register(owner_name: str, generation: int) -> dict[str, Any]:
    async with db.connection() as conn:
        async with conn.transaction():
            await coordination.lock_role(conn, config.ROLE)
            current = await coordination.current_generation(conn, config.ROLE)
            if current is not None and generation <= current["generation"]:
                raise Problem(409, "stale-generation", "Generation is not newer than the registered one",
                              f"registered {current['generation']}, got {generation}")
            await coordination.register(conn, config.ROLE, generation, owner_name)
    log("generation.registered", owner=owner_name, generation=generation)
    return {"role": config.ROLE, "owner": owner_name, "generation": generation}


async def assign(owner_name: str, generation: int, player_id: str, match_id: str) -> dict[str, Any]:
    async with db.connection() as conn:
        async with conn.transaction():
            await coordination.lock_role(conn, config.ROLE)
            current = await coordination.current_generation(conn, config.ROLE)
            reason = None
            if config.FENCING:
                if current is None:
                    reason = "generation is not registered"
                elif generation != current["generation"]:
                    reason = f"generation {generation} is not the current {current['generation']}"
            if reason is None:
                try:
                    async with conn.transaction():
                        await coordination.assign(conn, config.ROLE, generation, owner_name, player_id, match_id)
                except errors.ForeignKeyViolation:
                    raise Problem(422, "unknown-player", "Unknown player", f"No player {player_id}")
            entry = await coordination.record(conn, config.ROLE, owner_name, generation, player_id, match_id,
                                              reason is None, reason)
    log("assignment.decided", owner=owner_name, generation=generation, player_id=player_id, accepted=reason is None)
    return {"id": entry["id"], "accepted": reason is None, "reason": reason, "generation": generation}


async def history(limit: int) -> dict[str, Any]:
    async with db.connection() as conn:
        items = await coordination.history(conn, config.ROLE, limit)
        gens = await coordination.generations(conn, config.ROLE)
    return {"role": config.ROLE, "generations": gens, "items": items}


async def check() -> dict[str, Any]:
    async with db.connection() as conn:
        stale = await coordination.stale_accepted(conn, config.ROLE)
        accepted = await coordination.accepted_count(conn, config.ROLE)
        gens = await coordination.generations(conn, config.ROLE)
    return {"ok": stale == 0, "stale_accepted": stale, "accepted": accepted, "generations": len(gens)}
