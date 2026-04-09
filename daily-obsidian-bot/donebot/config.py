from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values, load_dotenv


class ConfigError(ValueError):
    """Raised when environment configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    database_path: Path
    obsidian_root: Path
    daily_note_time: time
    timezone: ZoneInfo
    openclaw_log_path: Path
    openclaw_config_path: Path


def _must_get(name: str, env: dict[str, str]) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"Missing required env var: {name}")
    return value


def _parse_time(raw: str) -> time:
    parts = raw.split(":")
    if len(parts) != 2:
        raise ConfigError("DAILY_NOTE_TIME must be HH:MM")
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        return time(hour=hour, minute=minute)
    except ValueError as exc:
        raise ConfigError("DAILY_NOTE_TIME must be HH:MM") from exc


def load_settings(env_file: str | None = None) -> Settings:
    if env_file is None:
        load_dotenv()
        env = dict(os.environ)
    else:
        env = {k: str(v) for k, v in dotenv_values(env_file).items() if v is not None}

    db_path = Path(env.get("DATABASE_PATH", "./data/completions.db")).expanduser()
    obsidian_root = Path(_must_get("OBSIDIAN_ROOT", env)).expanduser()
    daily_note_time = _parse_time(env.get("DAILY_NOTE_TIME", "00:00"))
    timezone_name = env.get("TIMEZONE", "Asia/Shanghai").strip() or "Asia/Shanghai"

    try:
        timezone = ZoneInfo(timezone_name)
    except Exception as exc:
        raise ConfigError(f"Invalid TIMEZONE: {timezone_name}") from exc

    return Settings(
        database_path=db_path,
        obsidian_root=obsidian_root,
        daily_note_time=daily_note_time,
        timezone=timezone,
        openclaw_log_path=Path(
            env.get("OPENCLAW_LOG_PATH", "~/.openclaw/logs/gateway.log")
        ).expanduser(),
        openclaw_config_path=Path(
            env.get("OPENCLAW_CONFIG_PATH", "~/.openclaw/openclaw.json")
        ).expanduser(),
    )
