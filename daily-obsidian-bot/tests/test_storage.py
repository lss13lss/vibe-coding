from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from donebot.storage import CompletionStore


def test_store_round_trip(tmp_path: Path) -> None:
    tz = ZoneInfo("Asia/Shanghai")
    store = CompletionStore(tmp_path / "completions.db")
    store.initialize()

    completed_at = datetime(2026, 4, 9, 10, 30, tzinfo=tz)
    entry, created = store.add_completion(
        content="修复飞书接入",
        completed_at=completed_at,
        source="feishu",
        user_id="u1",
        chat_id="c1",
        message_id="m1",
    )
    assert created is True

    rows = store.list_between(
        start_at=completed_at - timedelta(minutes=1),
        end_at=completed_at + timedelta(minutes=1),
    )

    assert entry.id == rows[0].id
    assert rows[0].content == "修复飞书接入"


def test_store_deduplicates_message_id(tmp_path: Path) -> None:
    tz = ZoneInfo("Asia/Shanghai")
    store = CompletionStore(tmp_path / "completions.db")
    store.initialize()

    first, first_created = store.add_completion(
        content="第一次记录",
        completed_at=datetime(2026, 4, 9, 10, 30, tzinfo=tz),
        source="feishu",
        user_id="u1",
        chat_id="c1",
        message_id="same-id",
    )
    second, second_created = store.add_completion(
        content="不会重复插入",
        completed_at=datetime(2026, 4, 9, 10, 31, tzinfo=tz),
        source="feishu",
        user_id="u1",
        chat_id="c1",
        message_id="same-id",
    )

    assert first_created is True
    assert second_created is False
    assert second.id == first.id
    assert second.content == "第一次记录"
