from datetime import time
from zoneinfo import ZoneInfo

from newsbot.config import Settings
from newsbot.notifiers.email_notifier import EmailNotifier


class SMTPStub:
    def __init__(self, host, port, timeout=30):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.started_tls = False
        self.logged_in = None
        self.sent = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def starttls(self):
        self.started_tls = True

    def login(self, username, password):
        self.logged_in = (username, password)

    def send_message(self, msg):
        self.sent = msg


def make_settings() -> Settings:
    return Settings(
        smtp_host="smtp.test.com",
        smtp_port=587,
        smtp_use_tls=True,
        smtp_username="u@test.com",
        smtp_password="p",
        email_from="u@test.com",
        email_to=["a@test.com", "b@test.com"],
        send_time=time(8, 0),
        timezone=ZoneInfo("Asia/Shanghai"),
        db_path=":memory:",
        preferred_topics=[],
        excluded_keywords=[],
        source_allowlist=[],
    )


def test_email_notifier_send(monkeypatch):
    captured = {}

    def smtp_factory(host, port, timeout=30):
        stub = SMTPStub(host, port, timeout)
        captured["stub"] = stub
        return stub

    monkeypatch.setattr("smtplib.SMTP", smtp_factory)

    notifier = EmailNotifier(make_settings())
    notifier.send("日报", "文本内容", "<h1>HTML内容</h1>")

    stub = captured["stub"]
    assert stub.host == "smtp.test.com"
    assert stub.started_tls is True
    assert stub.logged_in == ("u@test.com", "p")
    assert stub.sent["Subject"] == "日报"
