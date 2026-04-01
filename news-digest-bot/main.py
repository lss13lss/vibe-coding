from __future__ import annotations

import argparse

from newsbot.app import run_once, run_schedule


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Daily news digest bot")
    parser.add_argument("--env-file", default=None, help="Path to .env file")
    parser.add_argument("--schedule", action="store_true", help="Run in daily schedule mode")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.schedule:
        run_schedule(env_file=args.env_file)
    else:
        run_once(env_file=args.env_file)


if __name__ == "__main__":
    main()
