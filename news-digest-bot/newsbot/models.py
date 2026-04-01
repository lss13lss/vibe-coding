from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(slots=True)
class NewsItem:
    title: str
    url: str
    source: str
    hot: int | None = None
    summary: str = ""
    category: str = "未分类"
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
