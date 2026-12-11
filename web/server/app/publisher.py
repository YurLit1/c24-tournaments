import asyncio

from aiokafka import AIOKafkaProducer

from .core import background, broker, config, db
from .core.faults import fault
from .core.jsonlog import log
from .repositories import outbox
from .services import events


async def publish_batch(producer: AIOKafkaProducer) -> int:
    async with db.connection() as conn:
        async with conn.transaction():
            rows = await outbox.take_batch(conn, config.OUTBOX_BATCH)
            if not rows:
                return 0
            fault("publisher_before_send")
            for row in rows:
                await broker.send(producer, row["topic"], row["entity_id"], events.envelope(row))
            await outbox.mark_published(conn, [row["seq"] for row in rows])
    for row in rows:
        log("outbox.published", event_id=str(row["id"]), type=row["type"], key=row["entity_id"], topic=row["topic"])
    return len(rows)


async def main(stop: asyncio.Event) -> None:
    await db.open_pool(size=2)
    producer = None
    try:
        while not stop.is_set():
            try:
                if producer is None:
                    producer = await broker.start_producer()
                sent = await publish_batch(producer)
            except Exception as exc:
                log("outbox.publish_failed", error=type(exc).__name__, detail=str(exc)[:200])
                sent = 0
                await asyncio.sleep(1)
            if sent < config.OUTBOX_BATCH:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=config.OUTBOX_POLL_S)
                except TimeoutError:
                    pass
    finally:
        if producer is not None:
            await producer.stop()
        await db.close_pool()


if __name__ == "__main__":
    background.run(main)
