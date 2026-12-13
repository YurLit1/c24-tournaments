"""Readiness state of the process, shared by /ready, the middleware and the shutdown code.

On SIGTERM the process first drains: /ready answers 503, new work is refused with 503 and
Retry-After, started requests finish. After DRAIN_S the original uvicorn handler stops the server.
"""

import asyncio
import signal
from collections.abc import Callable

from . import config
from .jsonlog import log

_draining = False
_hooks: list[Callable[[], None]] = []


def start_draining() -> None:
    global _draining
    if _draining:
        return
    _draining = True
    log("process.draining", drain_s=config.DRAIN_S)
    for hook in _hooks:
        hook()


def is_draining() -> bool:
    return _draining


def on_drain(hook: Callable[[], None]) -> None:
    _hooks.append(hook)


def install_sigterm(loop: asyncio.AbstractEventLoop) -> None:
    stop_server = signal.getsignal(signal.SIGTERM)

    def handler(sig: int, frame: object) -> None:
        if _draining:
            return
        loop.call_soon_threadsafe(start_draining)
        if callable(stop_server):
            loop.call_soon_threadsafe(loop.call_later, config.DRAIN_S, stop_server, sig, frame)

    signal.signal(signal.SIGTERM, handler)
