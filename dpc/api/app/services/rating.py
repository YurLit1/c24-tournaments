import asyncio
from typing import Any
from uuid import UUID

from ..core import config, db
from ..repositories import ratings

START_RATING = 1500
RACE_WINDOW_S = 0.02


def elo_delta(r_win: int, r_lose: int, k: int = 32) -> int:
    expected = 1 / (1 + 10 ** ((r_lose - r_win) / 400))
    return max(1, round(k * (1 - expected)))


def _decision(row: dict[str, Any], repeat: bool) -> dict[str, Any]:
    return {"request_id": str(row["request_id"]), "match_id": row["match_id"],
            "delta": row["delta"], "awarded": row["awarded"], "repeat": repeat}


async def apply_effect(request_id: UUID, match_id: str, winner_id: str, loser_id: str, season: str) -> dict[str, Any]:
    locked = config.RESOURCE_MODE == "locked"
    async with db.connection() as conn:
        async with conn.transaction():
            if not await ratings.claim_match(conn, match_id, request_id):
                return _decision(await ratings.decision(conn, match_id), repeat=True)
            rows = await ratings.players(conn, [winner_id, loser_id], lock=locked)
            if not locked:
                await asyncio.sleep(RACE_WINDOW_S)
            delta = elo_delta(rows[winner_id]["rating"], rows[loser_id]["rating"])
            for player_id, change in sorted(((winner_id, delta), (loser_id, -delta))):
                row = rows[player_id]
                await ratings.set_rating(conn, player_id, row["rating"] + change, row["version"] + 1)
            awarded = await ratings.award(conn, winner_id, season, match_id, request_id)
            saved = await ratings.save_decision(conn, match_id, delta, awarded)
    return _decision(saved, repeat=False)


async def player_state(player_id: str) -> dict[str, Any] | None:
    async with db.connection() as conn:
        return await ratings.state(conn, player_id, START_RATING)


async def season_awards(season: str) -> list[dict[str, Any]]:
    async with db.connection() as conn:
        return await ratings.awards(conn, season)
