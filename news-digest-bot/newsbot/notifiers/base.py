from __future__ import annotations

from abc import ABC, abstractmethod


class BaseNotifier(ABC):
    @abstractmethod
    def send(self, subject: str, text_body: str, html_body: str | None = None) -> None:
        raise NotImplementedError
