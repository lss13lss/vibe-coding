from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CompletionEntry:
    id: int
    content: str
    completed_at: datetime
    source: str
    user_id: str
    chat_id: str
    message_id: str | None
    created_at: datetime
