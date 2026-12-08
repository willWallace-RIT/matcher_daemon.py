#!/usr/bin/env python3
import argparse
import json
import signal
import sys
import time
from pathlib import Path

RUNNING = True


def handle_signal(signum, frame):
    global RUNNING
    RUNNING = False


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_user(user: dict, required_fields: list[str]) -> bool:
    return isinstance(user, dict) and all(field in user for field in required_fields)


def is_match(user: dict, rules: dict) -> bool:
    if "active" in rules and user.get("active") is not rules["active"]:
        return False
    if "role" in rules and user.get("role") != rules["role"]:
        return False
    if "min_clearance" in rules:
        try:
            if float(user.get("clearance", -1)) < float(rules["min_clearance"]):
                return False
        except (TypeError, ValueError):
            return False
    return True


def extract_users(payload) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("users"), list):
        return payload["users"]
    return []


def run_loop(schema_path: Path, user_files: list[Path], interval: float):
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    while RUNNING:
        try:
            schema = load_json(schema_path)
            required_fields = schema.get("required_fields", [])
            rules = schema.get("match_rules", {})

            for user_file in user_files:
                if not user_file.exists():
                    continue
                data = load_json(user_file)
                for user in extract_users(data):
                    if validate_user(user, required_fields) and is_match(user, rules):
                        print("match and shutdown", flush=True)
                        sys.exit(0)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[warn] {exc}", file=sys.stderr, flush=True)

        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Continuous user-set schema matcher.")
    parser.add_argument("--schema", required=True, type=Path, help="Path to schema JSON")
    parser.add_argument(
        "--users",
        required=True,
        nargs="+",
        type=Path,
        help="One or more user set JSON files",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Polling interval in seconds (default: 2.0)",
    )
    args = parser.parse_args()
    run_loop(args.schema, args.users, args.interval)


if __name__ == "__main__":
    main()
