from __future__ import annotations

from dataclasses import dataclass

import httpx

from newsbot.models import NewsItem
from newsbot.sources.base import BaseSource


@dataclass
class CollectResult:
    items: list[NewsItem]
    errors: list[str]


class SourceCollector:
    def __init__(self, sources: list[BaseSource], timeout: float = 10.0) -> None:
        self.sources = sources
        self.timeout = timeout

    def run(self) -> CollectResult:
        items: list[NewsItem] = []
        errors: list[str] = []

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        }

        with httpx.Client(timeout=self.timeout, headers=headers, follow_redirects=True) as client:
            for source in self.sources:
                try:
                    fetched = source.fetch(client)
                    items.extend(fetched)
                except Exception as exc:
                    errors.append(f"{source.name}: {exc}")

        return CollectResult(items=items, errors=errors)
