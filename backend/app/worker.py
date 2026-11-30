"""Background worker (stage 1 placeholder: stays up and exits cleanly on SIGTERM).
Stage 2 adds: PDF assembly, OCR, 90-day purges, board-thread purges,
held-item alerts every PUBLISH_ALERT_REPEAT_HOURS, webhook retries."""
import asyncio
import logging
import signal

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("worker")


async def main() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    log.info("worker started")
    await stop.wait()
    log.info("worker stopped cleanly")


if __name__ == "__main__":
    asyncio.run(main())
