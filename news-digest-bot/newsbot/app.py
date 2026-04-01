from __future__ import annotations

from datetime import datetime

from newsbot.config import Settings, load_settings
from newsbot.notifiers.email_notifier import EmailNotifier
from newsbot.pipeline import attach_categories, build_chinese_summary, build_html_digest, deduplicate_items
from newsbot.scheduler import run_daily
from newsbot.sources import default_sources
from newsbot.sources.collector import SourceCollector


def execute_once(settings: Settings) -> tuple[int, int]:
    collector = SourceCollector(default_sources())
    result = collector.run()

    items = deduplicate_items(result.items)
    items = attach_categories(items)

    text_summary = build_chinese_summary(items, result.errors)
    html_summary = build_html_digest(items, result.errors)

    now = datetime.now(settings.timezone).strftime("%Y-%m-%d")
    subject = f"每日热点简报 - {now}"

    notifier = EmailNotifier(settings)
    notifier.send(subject=subject, text_body=text_summary, html_body=html_summary)

    return len(items), len(result.errors)


def run_once(env_file: str | None = None) -> None:
    settings = load_settings(env_file=env_file)
    count, err_count = execute_once(settings)
    print(f"done: sent {count} items, {err_count} source errors")


def run_schedule(env_file: str | None = None) -> None:
    settings = load_settings(env_file=env_file)

    def job() -> None:
        execute_once(settings)

    run_daily(settings=settings, job_func=job)
