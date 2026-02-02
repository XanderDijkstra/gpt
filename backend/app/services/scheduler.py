"""APScheduler-based polling scheduler for periodic Doffin API checks."""

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.services.pipeline import run_pipeline

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
_last_run: datetime | None = None
_last_result: dict | None = None


async def _scheduled_poll():
    """Wrapper executed by the scheduler."""
    global _last_run, _last_result
    logger.info("Scheduled poll triggered at %s", datetime.utcnow().isoformat())
    try:
        _last_result = await run_pipeline()
        _last_run = datetime.utcnow()
        logger.info("Scheduled poll completed: %s", _last_result)
    except Exception as exc:
        logger.error("Scheduled poll failed: %s", exc)
        _last_result = {"error": str(exc)}


def start_scheduler():
    """Start the background polling scheduler."""
    global _scheduler
    if _scheduler is not None:
        return

    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _scheduled_poll,
        trigger=IntervalTrigger(hours=settings.poll_interval_hours),
        id="doffin_poll",
        name="Poll Doffin API for new tenders",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "Scheduler started: polling every %d hours", settings.poll_interval_hours
    )


def stop_scheduler():
    """Stop the background polling scheduler."""
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped")


def get_scheduler_status() -> dict:
    """Return current scheduler status."""
    next_run = None
    if _scheduler:
        job = _scheduler.get_job("doffin_poll")
        if job and job.next_run_time:
            next_run = job.next_run_time

    return {
        "running": _scheduler is not None and _scheduler.running,
        "last_run": _last_run,
        "next_run": next_run,
        "last_result": _last_result,
        "interval_hours": settings.poll_interval_hours,
    }
