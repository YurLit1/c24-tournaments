"""О2.1: 200 players register for 64 slots of t-race at the same time through app-a and app-b.

From the project root, after resetting t-race (README, section 7):

    py web/tools/workload/run.py web/tools/workload/race.py \\
        --base a=http://localhost:8001 --base b=http://localhost:8002 \\
        --runs 200 --concurrency 200 --rate 1000 --out runs/race-01
"""

from threading import Barrier
from uuid import uuid4

PLAYERS = 200
_barrier = None


def validate(bases, settings):
    global _barrier
    if not {"a", "b"} <= set(bases):
        raise ValueError("supply --base a=... and --base b=...")
    _barrier = Barrier(PLAYERS, timeout=30)


def scenario(ctx):
    ctx.check(ctx.index < PLAYERS, f"use --runs {PLAYERS} --concurrency {PLAYERS}")
    service = "a" if ctx.index % 2 == 0 else "b"
    login = ctx.request(
        "POST",
        "/v1/auth/login",
        service=service,
        body={"login": f"race{ctx.index + 1:03d}", "password": ctx.settings.get("password", "race-pass")},
        label="login",
    )
    token = login.json()["access_token"]
    _barrier.wait(timeout=min(30, ctx.remaining()))
    ctx.request(
        "POST",
        "/v1/registrations",
        service=service,
        body={"tournament_id": ctx.settings.get("tournament", "t-race"), "nickname": f"racer{ctx.index + 1:03d}"},
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid4())},
        expected=(201, 409),
        label="register",
    )
