"""Settings from environment variables: one image runs api, ray-head and ray-worker."""

import os


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


INSTANCE = os.environ.get("INSTANCE", "api")

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://app:app@localhost:5433/app")
POOL_MIN = _int("POOL_MIN", 1)
POOL_SIZE = _int("POOL_SIZE", 10)
POOL_TIMEOUT_S = _float("POOL_TIMEOUT_S", 2.0)
STATEMENT_TIMEOUT_MS = _int("STATEMENT_TIMEOUT_MS", 5000)

API_TOKEN = os.environ.get("API_TOKEN", "dev-token")
CLIENT_ORIGIN = os.environ.get("CLIENT_ORIGIN", "http://localhost:8083")

RAY_ADDRESS = os.environ.get("RAY_ADDRESS", "ray://localhost:10001")
RAY_TIMEOUT_S = _float("RAY_TIMEOUT_S", 120)
TASK_RETRIES = _int("TASK_RETRIES", 3)
RESUBMITS = _int("RESUBMITS", 3)
RECEIVER_URL = os.environ.get("RECEIVER_URL", "http://localhost:8000")

QUEUE_CAPACITY = _int("QUEUE_CAPACITY", 50)
WORKERS = _int("WORKERS", 4)
RESOURCE_MODE = os.environ.get("RESOURCE_MODE", "locked")
EXECUTION = os.environ.get("EXECUTION", "local")
SEASON = os.environ.get("SEASON", "2026-autumn")

PROBLEM_BASE = os.environ.get("PROBLEM_BASE", "https://example.edu/problems/")

FAULTS = os.environ.get("FAULTS", "off") == "on"
FAULT_DIR = os.environ.get("FAULT_DIR", "/faults")

RUNNER_URL = os.environ.get("RUNNER_URL", "http://localhost:8280")
DATA_DIR = os.environ.get("DATA_DIR", "/data")

ETCD_URL = os.environ.get("ETCD_URL", "http://localhost:2379")
ROLE = os.environ.get("ROLE", "matchmaker-eu")
ROLE_KEY = os.environ.get("ROLE_KEY", "/roles/matchmaker-eu")
FENCING = os.environ.get("FENCING", "on") == "on"
