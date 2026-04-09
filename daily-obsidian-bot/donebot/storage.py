from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable

from donebot.models import CompletionEntry


class CompletionStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS completions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    source TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    chat_id TEXT NOT NULL,
                    message_id TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_completions_message_id
                ON completions (source, message_id)
                WHERE message_id IS NOT NULL
                """
            )
            conn.commit()

    def add_completion(
        self,
        *,
        content: str,
        completed_at: datetime,
        source: str,
        user_id: str,
        chat_id: str,
        message_id: str | None,
    ) -> CompletionEntry:
        now = datetime.now(tz=completed_at.tzinfo)
        with sqlite3.connect(self.db_path) as conn:
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO completions (
                        content,
                        completed_at,
                        source,
                        user_id,
                        chat_id,
                        message_id,
                        created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        content,
                        completed_at.isoformat(),
                        source,
                        user_id,
                        chat_id,
                        message_id,
                        now.isoformat(),
                    ),
                )
                conn.commit()
                entry_id = int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                if message_id is None:
                    raise
                existing = self.get_by_source_and_message_id(source=source, message_id=message_id)
                if existing is None:
                    raise
                return existing, False

        return CompletionEntry(
            id=entry_id,
            content=content,
            completed_at=completed_at,
            source=source,
            user_id=user_id,
            chat_id=chat_id,
            message_id=message_id,
            created_at=now,
        ), True

    def get_by_source_and_message_id(
        self,
        *,
        source: str,
        message_id: str,
    ) -> CompletionEntry | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT id, content, completed_at, source, user_id, chat_id, message_id, created_at
                FROM completions
                WHERE source = ? AND message_id = ?
                """,
                (source, message_id),
            ).fetchone()

        if row is None:
            return None
        return self._row_to_entry(row)

    def list_between(self, *, start_at: datetime, end_at: datetime) -> list[CompletionEntry]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, content, completed_at, source, user_id, chat_id, message_id, created_at
                FROM completions
                WHERE completed_at >= ? AND completed_at < ?
                ORDER BY completed_at ASC, id ASC
                """,
                (start_at.isoformat(), end_at.isoformat()),
            ).fetchall()

        return [self._row_to_entry(row) for row in rows]

    def _row_to_entry(self, row: Iterable[object]) -> CompletionEntry:
        (
            entry_id,
            content,
            completed_at,
            source,
            user_id,
            chat_id,
            message_id,
            created_at,
        ) = row
        return CompletionEntry(
            id=int(entry_id),
            content=str(content),
            completed_at=datetime.fromisoformat(str(completed_at)),
            source=str(source),
            user_id=str(user_id),
            chat_id=str(chat_id),
            message_id=str(message_id) if message_id is not None else None,
            created_at=datetime.fromisoformat(str(created_at)),
        )
