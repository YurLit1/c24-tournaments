import json
from pathlib import Path
from typing import Any

import httpx

from ..core import config
from ..core.problems import Problem

_current: dict[str, Any] = {}


def _data(*parts: str) -> Path:
    return Path(config.DATA_DIR).joinpath(*parts)


async def refresh() -> dict[str, Any]:
    body = {"script": "report.py",
            "args": ["--facts", str(_data("history")), "--dim", str(_data("modes")),
                     "--out", str(_data("reports", "runs", "{run}"))]}
    async with httpx.AsyncClient(timeout=10) as client:
        reply = await client.post(f"{config.RUNNER_URL}/jobs", json=body)
    if reply.status_code == 409:
        raise Problem(409, "report-running", "Report is already running", "Wait for the current run to finish")
    reply.raise_for_status()
    job = reply.json()
    _current.clear()
    _current["run"] = job["run"]
    return {"run": job["run"], "state": "running"}


def _read_rows(folder: Path) -> list[dict[str, Any]]:
    rows = []
    for part in sorted(folder.glob("part-*.json")):
        for line in part.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


async def current() -> dict[str, Any]:
    run = _current.get("run")
    if run is None:
        return {"run": None, "state": "none", "rows": []}
    async with httpx.AsyncClient(timeout=10) as client:
        reply = await client.get(f"{config.RUNNER_URL}/jobs/{run}")
    reply.raise_for_status()
    state = reply.json()["state"]
    rows = _read_rows(_data("reports", "runs", run)) if state == "done" else []
    return {"run": run, "state": state, "rows": rows}


def reference() -> dict[str, Any]:
    path = _data("reports", "reference.json")
    if not path.exists():
        raise Problem(503, "reference-not-ready", "Reference is not ready", "The data set is still being prepared",
                      headers={"Retry-After": "5"})
    return {"state": "done", **json.loads(path.read_text(encoding="utf-8"))}
