from datetime import datetime
from zoneinfo import ZoneInfo

from donebot.models import CompletionEntry
from donebot.obsidian import build_daily_note


def test_build_daily_note_renders_entries() -> None:
    tz = ZoneInfo("Asia/Shanghai")
    entries = [
        CompletionEntry(
            id=1,
            content="写完日报机器人",
            completed_at=datetime(2026, 4, 9, 9, 12, tzinfo=tz),
            source="feishu",
            user_id="u1",
            chat_id="c1",
            message_id="m1",
            created_at=datetime(2026, 4, 9, 9, 12, tzinfo=tz),
        )
    ]

    note = build_daily_note(target_date=datetime(2026, 4, 9, tzinfo=tz).date(), entries=entries)

    assert "# 2026-04-09 日报" in note
    assert "- [09:12] 写完日报机器人" in note
    assert "自动生成于 openclaw" in note
