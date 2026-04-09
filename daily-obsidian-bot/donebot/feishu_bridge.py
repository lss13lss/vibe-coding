from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path

from donebot.feishu import FeishuCredentials, FeishuMessenger


LOGGER = logging.getLogger(__name__)

FEISHU_DM_PATTERN = re.compile(
    r"Feishu\[default\] DM from (?P<user_id>[^:]+): (?P<text>.+)$"
)


@dataclass(frozen=True)
class FeishuLogEvent:
    user_id: str
    text: str
    message_id: str


def build_feishu_messenger(openclaw_config_path: Path) -> FeishuMessenger:
    config = json.loads(openclaw_config_path.read_text(encoding="utf-8"))
    feishu_config = config["channels"]["feishu"]
    credentials = FeishuCredentials(
        app_id=str(feishu_config["appId"]),
        app_secret=str(feishu_config["appSecret"]),
    )
    return FeishuMessenger(credentials)


def parse_feishu_dm_line(line: str) -> FeishuLogEvent | None:
    match = FEISHU_DM_PATTERN.search(line.strip())
    if match is None:
        return None
    digest = hashlib.sha1(line.encode("utf-8")).hexdigest()
    return FeishuLogEvent(
        user_id=match.group("user_id").strip(),
        text=match.group("text").strip(),
        message_id=f"gateway-log:{digest}",
    )


def process_feishu_log_line(
    *,
    line: str,
    env_file: str | None,
    messenger: FeishuMessenger,
) -> bool:
    from donebot.app import ingest_completion

    event = parse_feishu_dm_line(line)
    if event is None:
        return False

    entry, created = ingest_completion(
        text=event.text,
        user_id=event.user_id,
        chat_id=f"feishu:direct:{event.user_id}",
        source="feishu",
        message_id=event.message_id,
        env_file=env_file,
    )
    if entry is None:
        return False
    if not created:
        LOGGER.info("ignored duplicate completion line for %s", event.user_id)
        return False

    reply = f"已记录：{entry.completed_at.isoformat()} {entry.content}"
    messenger.send_text(open_id=event.user_id, text=reply)
    LOGGER.info("recorded completion for %s", event.user_id)
    return True


def watch_feishu_log(
    *,
    log_path: Path,
    env_file: str | None,
    messenger: FeishuMessenger,
) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    LOGGER.info("watching %s", log_path)

    with log_path.open("r", encoding="utf-8", errors="replace") as handle:
        handle.seek(0, 2)
        while True:
            line = handle.readline()
            if line:
                try:
                    process_feishu_log_line(line=line, env_file=env_file, messenger=messenger)
                except Exception:
                    LOGGER.exception("failed to process gateway log line")
                continue

            time.sleep(0.5)
            try:
                current_size = log_path.stat().st_size
            except FileNotFoundError:
                continue
            if handle.tell() > current_size:
                handle.seek(0)
