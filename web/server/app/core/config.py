"""Settings from environment variables (compose.yaml)."""

import os


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


INSTANCE = os.environ.get("INSTANCE", "local")

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5432/app")
POOL_MIN = _int("POOL_MIN", 1)
POOL_SIZE = _int("POOL_SIZE", 10)
POOL_TIMEOUT_S = _float("POOL_TIMEOUT_S", 2.0)
STATEMENT_TIMEOUT_MS = _int("STATEMENT_TIMEOUT_MS", 2000)

CLIENT_ORIGIN = os.environ.get("CLIENT_ORIGIN", "http://localhost:8081")

PROBLEM_BASE = os.environ.get("PROBLEM_BASE", "https://example.edu/problems/")
CLIENT_ORIGINS = {CLIENT_ORIGIN, CLIENT_ORIGIN.replace("localhost", "127.0.0.1")}

KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9094")
GROUP_ID = os.environ.get("GROUP_ID", INSTANCE)
EVENTS_TOPIC = os.environ.get("EVENTS_TOPIC", "domain-events")
NOTIFICATIONS_TOPIC = os.environ.get("NOTIFICATIONS_TOPIC", "notifications")
OUTBOX_BATCH = _int("OUTBOX_BATCH", 100)
OUTBOX_POLL_S = _float("OUTBOX_POLL_S", 0.2)

EXTERNAL_URL = os.environ.get("EXTERNAL_URL", "http://localhost:8090")
EXTERNAL_ROUTE = os.environ.get("EXTERNAL_ROUTE", "/charge")
EXTERNAL_TIMEOUT_S = _float("EXTERNAL_TIMEOUT_S", 10.0)
EXTERNAL_RETRY_MAX_S = _float("EXTERNAL_RETRY_MAX_S", 8.0)

WS_TICKET_TTL_S = _int("WS_TICKET_TTL_S", 30)
DRAIN_S = _float("DRAIN_S", 5.0)
FEATURE_TEAMS = os.environ.get("FEATURE_TEAMS", "off") == "on"

FAULTS = os.environ.get("FAULTS", "off") == "on"
FAULT_DIR = os.environ.get("FAULT_DIR", "/faults")
