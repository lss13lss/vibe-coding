from __future__ import annotations

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from donebot.config import Settings


def run_daily(settings: Settings, job_func) -> None:
    scheduler = BlockingScheduler(timezone=settings.timezone)
    trigger = CronTrigger(
        hour=settings.daily_note_time.hour,
        minute=settings.daily_note_time.minute,
    )
    scheduler.add_job(job_func, trigger=trigger, id="obsidian_daily_report", replace_existing=True)
    scheduler.start()
