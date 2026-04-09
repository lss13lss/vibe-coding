from __future__ import annotations

import argparse

from donebot.app import export_yesterday_report, ingest_completion, run_feishu_watch, run_schedule


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Completion logger for Obsidian daily reports")
    parser.add_argument("--env-file", default=None, help="Path to .env file")

    subparsers = parser.add_subparsers(dest="command", required=True)

    record_parser = subparsers.add_parser("record", help="Record one completion item")
    record_parser.add_argument("--text", required=True, help="Incoming message text")
    record_parser.add_argument("--user-id", required=True, help="Source user id")
    record_parser.add_argument("--chat-id", required=True, help="Source chat id")
    record_parser.add_argument("--source", default="feishu", help="Message source")
    record_parser.add_argument("--message-id", default=None, help="Optional source message id")

    subparsers.add_parser("export-yesterday", help="Export yesterday's report to Obsidian")
    subparsers.add_parser("schedule", help="Run the midnight scheduler")
    subparsers.add_parser("watch-feishu-log", help="Watch OpenClaw Feishu DM logs and record completions")

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.command == "record":
        result = ingest_completion(
            text=args.text,
            user_id=args.user_id,
            chat_id=args.chat_id,
            source=args.source,
            message_id=args.message_id,
            env_file=args.env_file,
        )
        if result is None:
            print("ignored: message does not match completion format")
            return
        entry, created = result
        if not created:
            print(f"duplicate: {entry.completed_at.isoformat()} {entry.content}")
            return
        print(f"recorded: {entry.completed_at.isoformat()} {entry.content}")
        return

    if args.command == "export-yesterday":
        path = export_yesterday_report(env_file=args.env_file)
        print(f"exported: {path}")
        return

    if args.command == "schedule":
        run_schedule(env_file=args.env_file)
        return

    if args.command == "watch-feishu-log":
        run_feishu_watch(env_file=args.env_file)
        return

    raise ValueError(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    main()
