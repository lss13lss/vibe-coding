from __future__ import annotations

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from newsbot.config import Settings


def run_daily(settings: Settings, job_func) -> None:
    scheduler = BlockingScheduler(timezone=settings.timezone)
    trigger = CronTrigger(hour=settings.send_time.hour, minute=settings.send_time.minute)
    scheduler.add_job(job_func, trigger=trigger, id="daily_news_job", replace_existing=True)
    scheduler.start()
