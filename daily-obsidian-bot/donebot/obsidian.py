from __future__ import annotations

from datetime import date
from pathlib import Path

from donebot.models import CompletionEntry


def build_daily_note(target_date: date, entries: list[CompletionEntry]) -> str:
    date_label = target_date.isoformat()
    lines = [
        "---",
        "tags: [日报, 工作记录]",
        f"date: {date_label}",
        "---",
        "",
        f"# {date_label} 日报",
        "",
        "## 今日完成",
    ]

    if entries:
        for entry in entries:
            time_label = entry.completed_at.strftime("%H:%M")
            lines.append(f"- [{time_label}] {entry.content}")
    else:
        lines.append("- 无记录")

    lines.extend(
        [
            "",
            "## 备注",
            "- 自动生成于 openclaw",
            "",
        ]
    )
    return "\n".join(lines)


def build_note_path(obsidian_root: Path, target_date: date) -> Path:
    return obsidian_root / f"{target_date.isoformat()}_date.md"


def write_daily_note(*, obsidian_root: Path, target_date: date, content: str) -> Path:
    note_path = build_note_path(obsidian_root, target_date)
    note_path.parent.mkdir(parents=True, exist_ok=True)
    note_path.write_text(content, encoding="utf-8")
    return note_path
