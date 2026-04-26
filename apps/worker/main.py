import asyncio
import sys

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from apps.worker.graphs.marketer import run_marketer_for_project
from apps.shared.config import get_settings


log = structlog.get_logger()


async def _tick():
    s = get_settings()
    log.info("marketer.tick.start", slug=s.active_project_slug)
    try:
        run_id = await run_marketer_for_project(
            project_slug=s.active_project_slug,
            target_url=f"https://{s.active_project_slug}.example.com",
        )
        log.info("marketer.tick.done", run_id=str(run_id))
    except Exception as e:
        log.exception("marketer.tick.failed", error=str(e))


async def main():
    s = get_settings()
    scheduler = AsyncIOScheduler()
    minute, hour, day, month, dow = s.marketer_cron.split()
    scheduler.add_job(
        _tick,
        CronTrigger(minute=minute, hour=hour, day=day, month=month, day_of_week=dow),
        id="marketer-cron",
    )
    scheduler.start()
    log.info("worker.started", cron=s.marketer_cron)

    if "--once" in sys.argv:
        await _tick()
        return

    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())
