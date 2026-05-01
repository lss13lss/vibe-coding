from pathlib import Path

import pytest

from newsbot.config import ConfigError, load_settings


def write_env(tmp_path: Path, content: str) -> str:
    env_file = tmp_path / ".env"
    env_file.write_text(content, encoding="utf-8")
    return str(env_file)


def test_load_settings_success(tmp_path):
    env_file = write_env(
        tmp_path,
        "\n".join(
            [
                "SMTP_HOST=smtp.test.com",
                "SMTP_PORT=465",
                "SMTP_USE_TLS=false",
                "SMTP_USERNAME=sender@test.com",
                "SMTP_PASSWORD=secret",
                "EMAIL_TO=a@test.com,b@test.com",
                "SEND_TIME=09:30",
                "TIMEZONE=Asia/Shanghai",
                "DB_PATH=/tmp/newsbot-test.sqlite3",
                "PREFERRED_TOPICS=AI,创业",
                "EXCLUDED_KEYWORDS=明星,综艺",
                "SOURCE_ALLOWLIST=微博热搜,Hacker News",
            ]
        ),
    )

    settings = load_settings(env_file)

    assert settings.smtp_host == "smtp.test.com"
    assert settings.smtp_port == 465
    assert settings.smtp_use_tls is False
    assert settings.email_from == "sender@test.com"
    assert settings.email_to == ["a@test.com", "b@test.com"]
    assert settings.send_time.hour == 9
    assert settings.send_time.minute == 30
    assert settings.db_path == "/tmp/newsbot-test.sqlite3"
    assert settings.preferred_topics == ["AI", "创业"]
    assert settings.excluded_keywords == ["明星", "综艺"]
    assert settings.source_allowlist == ["微博热搜", "Hacker News"]


def test_load_settings_missing_required(tmp_path):
    env_file = write_env(tmp_path, "SMTP_HOST=smtp.test.com")

    with pytest.raises(ConfigError):
        load_settings(env_file)


def test_load_settings_invalid_time(tmp_path):
    env_file = write_env(
        tmp_path,
        "\n".join(
            [
                "SMTP_HOST=smtp.test.com",
                "SMTP_USERNAME=sender@test.com",
                "SMTP_PASSWORD=secret",
                "EMAIL_TO=a@test.com",
                "SEND_TIME=bad",
            ]
        ),
    )

    with pytest.raises(ConfigError):
        load_settings(env_file)
