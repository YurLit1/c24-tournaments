from typing import Any

from fastapi import APIRouter, Depends

from ..core.auth import require_token
from ..core.jsonlog import log
from ..schemas import EffectIn
from ..services import rating

router = APIRouter(prefix="/internal", dependencies=[Depends(require_token)])


@router.post("/effects")
async def receive(body: EffectIn) -> dict[str, Any]:
    decision = await rating.apply_effect(body.request_id, body.match_id, body.winner_id, body.loser_id, body.season)
    log("effect.received", match_id=body.match_id, request_id=str(body.request_id), executor=body.executor,
        repeat=decision["repeat"], awarded=decision["awarded"])
    return decision
