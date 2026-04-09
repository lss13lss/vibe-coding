from __future__ import annotations

from datetime import datetime, time, timedelta
from pathlib import Path

from donebot.config import Settings, load_settings
from donebot.feishu_bridge import build_feishu_messenger, watch_feishu_log
from donebot.models import CompletionEntry
from donebot.obsidian import build_daily_note, write_daily_note
from donebot.parser import parse_completion_text
from donebot.scheduler import run_daily
from donebot.storage import CompletionStore


def _build_store(settings: Settings) -> CompletionStore:
    store = CompletionStore(settings.database_path)
    store.initialize()
    return store


def ingest_completion(
    *,
    text: str,
    user_id: str,
    chat_id: str,
    source: str,
    message_id: str | None = None,
    env_file: str | None = None,
) -> tuple[CompletionEntry, bool] | None:
    settings = load_settings(env_file=env_file)
    content = parse_completion_text(text)
    if content is None:
        return None

    store = _build_store(settings)
    now = datetime.now(settings.timezone)
    return store.add_completion(
        content=content,
        completed_at=now,
        source=source,
        user_id=user_id,
        chat_id=chat_id,
        message_id=message_id,
    )


def export_yesterday_report(env_file: str | None = None) -> Path:
    settings = load_settings(env_file=env_file)
    store = _build_store(settings)

    now = datetime.now(settings.timezone)
    target_date = (now - timedelta(days=1)).date()
    start_at = datetime.combine(target_date, time.min, tzinfo=settings.timezone)
    end_at = start_at + timedelta(days=1)

    entries = store.list_between(start_at=start_at, end_at=end_at)
    content = build_daily_note(target_date, entries)
    return write_daily_note(
        obsidian_root=settings.obsidian_root,
        target_date=target_date,
        content=content,
    )


def run_schedule(env_file: str | None = None) -> None:
    settings = load_settings(env_file=env_file)

    def job() -> None:
        export_yesterday_report(env_file=env_file)

    run_daily(settings=settings, job_func=job)


def run_feishu_watch(env_file: str | None = None) -> None:
    settings = load_settings(env_file=env_file)
    messenger = build_feishu_messenger(settings.openclaw_config_path)
    watch_feishu_log(
        log_path=settings.openclaw_log_path,
        env_file=env_file,
        messenger=messenger,
    )
