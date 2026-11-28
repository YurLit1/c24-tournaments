import asyncio
import random
import time


def _verdict(match_id: str) -> tuple[float, bool]:
    rnd = random.Random(match_id)
    return rnd.uniform(0.1, 0.5), rnd.random() > 0.05


def verify(match_id: str) -> bool:
    delay, confirmed = _verdict(match_id)
    time.sleep(delay)
    return confirmed


async def verify_async(match_id: str) -> bool:
    delay, confirmed = _verdict(match_id)
    await asyncio.sleep(delay)
    return confirmed
