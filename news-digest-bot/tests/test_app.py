from datetime import time
from zoneinfo import ZoneInfo

from newsbot.app import execute_once
from newsbot.config import Settings
from newsbot.models import NewsItem
from newsbot.sources.collector import CollectResult


def make_settings(db_path: str = ":memory:") -> Settings:
    return Settings(
        smtp_host="smtp.test.com",
        smtp_port=587,
        smtp_use_tls=False,
        smtp_username="u@test.com",
        smtp_password="p",
        email_from="u@test.com",
        email_to=["a@test.com"],
        send_time=time(8, 0),
        timezone=ZoneInfo("Asia/Shanghai"),
        db_path=db_path,
        preferred_topics=["AI"],
        excluded_keywords=[],
        source_allowlist=[],
    )


def test_execute_once(monkeypatch, tmp_path):
    class FakeCollector:
        def __init__(self, sources):
            self.sources = sources

        def run(self):
            return CollectResult(
                items=[
                    NewsItem(title="AI 新模型", url="https://a.com", source="Hacker News"),
                    NewsItem(title="AI 新模型", url="https://a.com", source="微博热搜"),
                ],
                errors=["百度热搜: fail"],
            )

    sent = {}

    class FakeNotifier:
        def __init__(self, settings):
            self.settings = settings

        def send(self, subject, text_body, html_body=None):
            sent["subject"] = subject
            sent["text"] = text_body
            sent["html"] = html_body

    monkeypatch.setattr("newsbot.app.SourceCollector", FakeCollector)
    monkeypatch.setattr("newsbot.app.EmailNotifier", FakeNotifier)

    db_path = str(tmp_path / "newsbot.sqlite3")
    count, err_count = execute_once(make_settings(db_path))

    assert count == 1
    assert err_count == 1
    assert "每日热点简报" in sent["subject"]
    assert "今日热点摘要" in sent["text"]
