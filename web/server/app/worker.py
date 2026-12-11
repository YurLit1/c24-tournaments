import asyncio
import json

import httpx
from aiokafka import AIOKafkaConsumer

from .core import background, config, db
from .core.jsonlog import log
from .services import payment_handler


async def _consume(stop: asyncio.Event, client: httpx.AsyncClient) -> None:
    consumer = AIOKafkaConsumer(config.EVENTS_TOPIC, bootstrap_servers=config.KAFKA_BOOTSTRAP,
                                group_id=config.GROUP_ID, enable_auto_commit=False, auto_offset_reset="earliest")
    await consumer.start()
    try:
        while not stop.is_set():
            batches = await consumer.getmany(timeout_ms=500, max_records=1)
            for records in batches.values():
                for record in records:
                    try:
                        event = json.loads(record.value)
                    except ValueError:
                        log("event.invalid", partition=record.partition, offset=record.offset)
                        await consumer.commit()
                        continue
                    await payment_handler.handle(event, client, stop)
                    await consumer.commit()
    finally:
        await consumer.stop()


async def main(stop: asyncio.Event) -> None:
    await db.open_pool(size=3)
    async with httpx.AsyncClient() as client:
        while not stop.is_set():
            try:
                await _consume(stop, client)
            except payment_handler.Stopping:
                break
            except Exception as exc:
                log("worker.error", error=type(exc).__name__, detail=str(exc)[:200])
                await asyncio.sleep(2)
    await db.close_pool()


if __name__ == "__main__":
    background.run(main)
