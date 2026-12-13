"""Regional matchmaker (DPC lab 6), services coordinator-a and coordinator-b: `python main.py`.

The role key lives on an etcd lease with TTL LEASE_TTL_S, renewed every TTL/3. The generation is the
create_revision of the role key. The owner registers it on the resource and sends it with every
player-to-match assignment; the resource, not the coordinator, accepts or rejects the write.
"""

import json
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime

from etcd import Etcd, b64

INSTANCE = os.environ.get("INSTANCE", "coordinator")
ETCD_URL = os.environ.get("ETCD_URL", "http://localhost:2379")
API_URL = os.environ.get("API_URL", "http://localhost:8000")
API_TOKEN = os.environ.get("API_TOKEN", "dev-token")
ROLE_KEY = os.environ.get("ROLE_KEY", "/roles/matchmaker-eu")
LEASE_TTL_S = int(os.environ.get("LEASE_TTL_S", "5"))
ASSIGN_EVERY_S = float(os.environ.get("ASSIGN_EVERY_S", "1"))
PLAYERS = ["u-player1", "u-player2", "u-player3"]

stop = threading.Event()


def log(event: str, **fields: object) -> None:
    line = {"time": datetime.now(UTC).isoformat(timespec="milliseconds"), "instance": INSTANCE, "event": event}
    sys.stdout.write(json.dumps({**line, **fields}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def api(path: str, body: dict) -> tuple[int, dict]:
    request = urllib.request.Request(API_URL + path, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {API_TOKEN}"})
    try:
        with urllib.request.urlopen(request, timeout=3) as reply:
            return reply.status, json.loads(reply.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")
    except OSError:
        return 0, {}


def try_acquire(client: Etcd) -> tuple[str, int] | None:
    lease = client.grant(LEASE_TTL_S)
    reply = client.txn(
        compare=[{"key": b64(ROLE_KEY), "target": "CREATE", "create_revision": "0", "result": "EQUAL"}],
        success=[{"request_put": {"key": b64(ROLE_KEY), "value": b64(INSTANCE), "lease": lease}}],
    )
    if not reply.get("succeeded"):
        client.revoke(lease)
        return None
    return lease, int(reply["header"]["revision"])


def renew(client: Etcd, lease: str) -> bool:
    try:
        return client.keepalive(lease) > 0
    except OSError:
        return False


def hold(client: Etcd, lease: str, generation: int) -> None:
    last_renew = time.monotonic()
    registered = False
    number = 0
    while not stop.is_set():
        now = time.monotonic()
        if now - last_renew >= LEASE_TTL_S / 3:
            if not renew(client, lease):
                log("role.lost", generation=generation)
                return
            last_renew = now
        if not registered:
            status, _ = api("/internal/generations", {"owner": INSTANCE, "generation": generation})
            log("generation.register", generation=generation, status=status)
            if status == 409:
                log("role.lost", generation=generation, reason="newer generation registered")
                return
            registered = status == 201
            if not registered:
                stop.wait(0.5)
                continue
        number += 1
        player = PLAYERS[number % len(PLAYERS)]
        status, body = api("/internal/assignments", {"owner": INSTANCE, "generation": generation,
                                                      "player_id": player, "match_id": f"m-g{generation}-{number}"})
        if status != 200:
            log("assignment.rejected", generation=generation, status=status, reason=body.get("reason"))
        stop.wait(ASSIGN_EVERY_S)
    try:
        client.revoke(lease)
        log("role.released", generation=generation)
    except OSError:
        pass


def main() -> None:
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    client = Etcd(ETCD_URL)
    log("coordinator.started", lease_ttl_s=LEASE_TTL_S, role_key=ROLE_KEY)
    while not stop.is_set():
        try:
            taken = try_acquire(client)
        except OSError as exc:
            log("etcd.unavailable", error=type(exc).__name__)
            stop.wait(1)
            continue
        if taken is None:
            stop.wait(0.5)
            continue
        lease, generation = taken
        log("role.acquired", generation=generation)
        hold(client, lease, generation)
    log("coordinator.stopped")


if __name__ == "__main__":
    main()
