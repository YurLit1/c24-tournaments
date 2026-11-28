from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..core import config
from ..core.auth import require_token
from ..core.problems import Problem
from ..services import rating

router = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])


@router.get("/player-rating/{player_id}")
async def player_rating(player_id: str) -> JSONResponse:
    state = await rating.player_state(player_id)
    if state is None:
        raise Problem(404, "player-not-found", "Player not found", f"No rating for player {player_id}")
    return JSONResponse(jsonable_encoder(state))


@router.get("/season-awards")
async def season_awards(season: str = config.SEASON) -> JSONResponse:
    items = await rating.season_awards(season)
    return JSONResponse(jsonable_encoder({"season": season, "count": len(items), "items": items}))
