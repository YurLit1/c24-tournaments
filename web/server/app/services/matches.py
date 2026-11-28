from typing import Any

from ..core import db
from ..core.problems import Problem
from ..repositories import matches


async def record_result(match_id: str, winner_reg_id: str) -> dict[str, Any]:
    async with db.connection() as conn:
        async with conn.transaction():
            match = await matches.finish(conn, match_id, winner_reg_id)
            if match is not None:
                return match
            status = await matches.status(conn, match_id)
    if status is None:
        raise Problem(404, "match-not-found", "Match not found", f"No match {match_id}")
    if status == "finished":
        raise Problem(409, "result-already-recorded", "Result already recorded",
                      "The result of a match is recorded once")
    raise Problem(422, "winner-not-in-match", "Winner is not a participant",
                  "winner_reg_id must be one of the two registrations of the match")
