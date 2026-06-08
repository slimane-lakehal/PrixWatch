import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from prixwatch.core.config import settings

logger = logging.getLogger(__name__)

_scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    _scheduler.add_job(
        _run_collectors,
        "interval",
        hours=settings.collector_interval_hours,
        id="collect_prices",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started (interval: %dh)", settings.collector_interval_hours)


def stop_scheduler() -> None:
    _scheduler.shutdown(wait=False)


async def _run_collectors() -> None:
    """Run all active collectors and log results."""
    from prixwatch.collectors.fuel import FuelCollector
    from prixwatch.core.database import AsyncSessionLocal

    collectors = [
        FuelCollector(max_stations=5_000),
        # Add more collectors here as the project grows
    ]

    async with AsyncSessionLocal() as session:
        for collector in collectors:
            try:
                count = await collector.run(session)
                logger.info("[%s] saved %d observations", collector.source, count)
            except Exception:
                logger.exception("[%s] collection failed", collector.source)
