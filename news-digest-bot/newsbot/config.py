from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo

from dotenv import dotenv_values, load_dotenv


class ConfigError(ValueError):
    """Raised when environment configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    smtp_host: str
    smtp_port: int
    smtp_use_tls: bool
    smtp_username: str
    smtp_password: str
    email_from: str
    email_to: list[str]
    send_time: time
    timezone: ZoneInfo
    db_path: str
    preferred_topics: list[str]
    excluded_keywords: list[str]
    source_allowlist: list[str]


def _must_get(name: str, env: dict[str, str]) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Missing required env var: {name}")
    return value


def _parse_bool(name: str, env: dict[str, str], default: bool = True) -> bool:
    raw = env.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"Invalid bool for {name}: {raw}")


def _parse_send_time(raw: str) -> time:
    parts = raw.split(":")
    if len(parts) != 2:
        raise ConfigError("SEND_TIME must be HH:MM")
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        return time(hour=hour, minute=minute)
    except ValueError as exc:
        raise ConfigError("SEND_TIME must be HH:MM") from exc


def _parse_list(raw: str | None) -> list[str]:
    if raw is None:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def load_settings(env_file: str | None = None) -> Settings:
    if env_file is None:
        load_dotenv()
        env = dict(os.environ)
    else:
        env = {k: str(v) for k, v in dotenv_values(env_file).items() if v is not None}

    smtp_host = _must_get("SMTP_HOST", env)
    smtp_port = int(env.get("SMTP_PORT", "587"))
    smtp_use_tls = _parse_bool("SMTP_USE_TLS", env, default=True)
    smtp_username = _must_get("SMTP_USERNAME", env)
    smtp_password = _must_get("SMTP_PASSWORD", env)
    email_from = env.get("EMAIL_FROM", smtp_username).strip() or smtp_username

    email_to_raw = _must_get("EMAIL_TO", env)
    email_to = [item.strip() for item in email_to_raw.split(",") if item.strip()]
    if not email_to:
        raise ConfigError("EMAIL_TO must contain at least one email")

    send_time = _parse_send_time(_must_get("SEND_TIME", env))

    timezone_name = env.get("TIMEZONE", "Asia/Shanghai").strip() or "Asia/Shanghai"
    try:
        tz = ZoneInfo(timezone_name)
    except Exception as exc:
        raise ConfigError(f"Invalid TIMEZONE: {timezone_name}") from exc

    db_path = env.get("DB_PATH", "data/newsbot.sqlite3").strip() or "data/newsbot.sqlite3"
    preferred_topics = _parse_list(env.get("PREFERRED_TOPICS"))
    excluded_keywords = _parse_list(env.get("EXCLUDED_KEYWORDS"))
    source_allowlist = _parse_list(env.get("SOURCE_ALLOWLIST"))

    return Settings(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_use_tls=smtp_use_tls,
        smtp_username=smtp_username,
        smtp_password=smtp_password,
        email_from=email_from,
        email_to=email_to,
        send_time=send_time,
        timezone=tz,
        db_path=db_path,
        preferred_topics=preferred_topics,
        excluded_keywords=excluded_keywords,
        source_allowlist=source_allowlist,
    )
