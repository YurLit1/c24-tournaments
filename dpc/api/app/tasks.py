import os
import socket

import httpx
import ray

from .core import config
from .core.faults import fault
from .core.jsonlog import log
from .services import game_server


@ray.remote(max_retries=config.TASK_RETRIES, retry_exceptions=False)
def process_match(request_id: str, match_id: str, winner_id: str, loser_id: str, season: str) -> dict:
    executor = f"{config.INSTANCE}@{socket.gethostname()}:{os.getpid()}"
    log("task.started", request_id=request_id, match_id=match_id, executor=executor)
    if not game_server.verify(match_id):
        return {"verified": False, "pid": os.getpid()}
    effect = {"request_id": request_id, "match_id": match_id, "winner_id": winner_id,
              "loser_id": loser_id, "season": season, "executor": executor}
    reply = httpx.post(f"{config.RECEIVER_URL}/internal/effects", json=effect,
                       headers={"Authorization": f"Bearer {config.API_TOKEN}"}, timeout=30)
    reply.raise_for_status()
    decision = reply.json()
    fault("after_effect_before_ack")
    return {"verified": True, "decision": decision, "pid": os.getpid()}
