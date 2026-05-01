from __future__ import annotations

import hashlib
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from newsbot.models import NewsItem
from newsbot.pipeline import normalize_title


class DigestStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        if self.db_path.parent != Path("."):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    item_count INTEGER NOT NULL,
                    error_count INTEGER NOT NULL,
                    error_message TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS news_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    fingerprint TEXT NOT NULL,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    source TEXT NOT NULL,
                    category TEXT NOT NULL,
                    hot INTEGER,
                    relevance_score INTEGER NOT NULL,
                    matched_topics TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS source_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(id)
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_news_fingerprint ON news_items(fingerprint)")

    def record_run(
        self,
        items: list[NewsItem],
        errors: list[str],
        status: str,
        error_message: str | None = None,
    ) -> int:
        run_at = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO runs (run_at, status, item_count, error_count, error_message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (run_at, status, len(items), len(errors), error_message),
            )
            run_id = int(cursor.lastrowid)

            conn.executemany(
                """
                INSERT INTO news_items (
                    run_id, fingerprint, title, url, source, category, hot,
                    relevance_score, matched_topics, fetched_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        fingerprint_item(item),
                        item.title,
                        item.url,
                        item.source,
                        item.category,
                        item.hot,
                        item.relevance_score,
                        ",".join(item.matched_topics),
                        item.fetched_at.isoformat(),
                    )
                    for item in items
                ],
            )
            conn.executemany(
                "INSERT INTO source_errors (run_id, message) VALUES (?, ?)",
                [(run_id, error) for error in errors],
            )
        return run_id


def fingerprint_item(item: NewsItem) -> str:
    raw = f"{normalize_title(item.title)}|{item.url.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
