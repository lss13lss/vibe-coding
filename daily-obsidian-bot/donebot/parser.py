from __future__ import annotations


SUPPORTED_PREFIXES = ("完成：", "完成:", "done:", "DONE:")


def parse_completion_text(text: str) -> str | None:
    normalized = text.strip()
    for prefix in SUPPORTED_PREFIXES:
        if normalized.startswith(prefix):
            content = normalized[len(prefix) :].strip()
            return content or None
    return None
