from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from newsbot.models import NewsItem


class SourceError(RuntimeError):
    """Raised when a source failed to fetch."""


class BaseSource(ABC):
    name: str

    @abstractmethod
    def fetch(self, client: httpx.Client) -> list[NewsItem]:
        raise NotImplementedError
