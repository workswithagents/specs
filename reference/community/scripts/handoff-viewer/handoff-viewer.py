#!/usr/bin/env python3
"""Display the active handoffs reported by a WWA agent."""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


DEFAULT_AGENT_URL = "http://localhost:8787"
DEFAULT_REFRESH_SECONDS = 5.0


@dataclass(frozen=True)
class HandoffStatus:
    handoff_id: str
    task_id: str
    sender: str
    status: str
    age: str


def endpoint_url(agent_url: str, path: str) -> str:
    return urljoin(agent_url.rstrip("/") + "/", path.lstrip("/"))


def request_json(url: str, timeout: float, payload: dict[str, Any] | None = None) -> Any:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=body,
        method="POST" if body is not None else "GET",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "wwa-handoff-viewer/1.0",
        },
    )
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 - explicit CLI endpoint
        return json.load(response)


def build_handoff_query() -> dict[str, Any]:
    message_id = str(uuid.uuid4())
    return {
        "version": "1.0",
        "message_id": message_id,
        "correlation_id": message_id,
        "sender": {"agent_id": "wwa-handoff-viewer"},
        "recipient": {"agent_id": "*", "channel": "handoff"},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": 10,
        "message": {
            "type": "request",
            "intent": "query",
            "payload": {
                "query": "handoff",
                "resource": "active_handoffs",
                "status": "active",
            },
        },
    }


def _records(payload: Any) -> list[dict[str, Any]]:
    """Find handoff records in the documented response or common wrappers."""

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []

    records: list[dict[str, Any]] = []
    for key in ("handoffs", "active_handoffs", "items", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            records.extend(item for item in value if isinstance(item, dict))
    for key in ("data", "result", "message", "payload"):
        records.extend(_records(payload.get(key)))
    return records


def _value(record: dict[str, Any], *keys: str, default: str = "-") -> str:
    for key in keys:
        value = record.get(key)
        if isinstance(value, (str, int, float)) and str(value):
            return str(value)
    return default


def _sender(record: dict[str, Any]) -> str:
    sender = record.get("sender")
    if isinstance(sender, dict):
        return _value(sender, "agent_id", "id", "name")
    return _value(record, "sender", "sender_id", "from")


def _timestamp(record: dict[str, Any]) -> datetime | None:
    for key in ("created_at", "started_at", "timestamp", "updated_at"):
        value = record.get(key)
        if not isinstance(value, str):
            continue
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def format_age(record: dict[str, Any], now: datetime | None = None) -> str:
    age_seconds = record.get("age_seconds")
    if isinstance(age_seconds, (int, float)) and age_seconds >= 0:
        seconds = int(age_seconds)
    else:
        timestamp = _timestamp(record)
        if timestamp is None:
            return _value(record, "age", default="-")
        current = now or datetime.now(timezone.utc)
        seconds = max(0, int((current - timestamp).total_seconds()))

    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def normalize_handoffs(payload: Any, now: datetime | None = None) -> list[HandoffStatus]:
    """Convert health/query records into the stable table shape."""

    normalized: list[HandoffStatus] = []
    seen: set[str] = set()
    for record in _records(payload):
        handoff_id = _value(record, "handoff_id", "id")
        task_id = _value(record, "task_id", "task")
        key = handoff_id if handoff_id != "-" else f"{task_id}:{len(normalized)}"
        if key in seen:
            continue
        seen.add(key)
        normalized.append(
            HandoffStatus(
                handoff_id=handoff_id,
                task_id=task_id,
                sender=_sender(record),
                status=_value(record, "status", "state", default="unknown"),
                age=format_age(record, now),
            )
        )
    return normalized


def active_handoff_count(health: Any) -> str:
    if isinstance(health, dict):
        value = health.get("active_handoffs", health.get("handoff_count"))
        if isinstance(value, (int, float)):
            return str(int(value))
        if isinstance(value, list):
            return str(len(value))
    return str(len(_records(health)))


def peer_count(health: Any) -> int:
    if not isinstance(health, dict):
        return 0
    for key in ("peers", "peer_list"):
        value = health.get(key)
        if isinstance(value, list):
            return len(value)
    return 0


def render_table(rows: list[HandoffStatus]) -> str:
    columns = [
        ("HANDOFF_ID", "handoff_id"),
        ("TASK_ID", "task_id"),
        ("SENDER", "sender"),
        ("STATUS", "status"),
        ("AGE", "age"),
    ]
    widths = {
        label: max(len(label), *(len(getattr(row, key)) for row in rows))
        for label, key in columns
    }
    header = "  ".join(f"{label:<{widths[label]}}" for label, _ in columns)
    divider = "  ".join("-" * widths[label] for label, _ in columns)
    values = [
        "  ".join(f"{getattr(row, key):<{widths[label]}}" for label, key in columns)
        for row in rows
    ]
    return "\n".join([header, divider, *values])


def fetch_snapshot(agent_url: str, timeout: float) -> tuple[Any, list[HandoffStatus], str | None]:
    health = request_json(endpoint_url(agent_url, "/health"), timeout)
    records: list[dict[str, Any]] = []
    error: str | None = None
    try:
        response = request_json(endpoint_url(agent_url, "/iacp/message"), timeout, build_handoff_query())
        records = _records(response)
    except (HTTPError, TimeoutError, URLError, OSError, ValueError) as exc:
        error = f"handoff query unavailable: {exc}"

    # Query data wins over the health summary, but health records still make a
    # useful fallback for agents that only expose the count/list endpoint.
    rows = normalize_handoffs(records or health)
    return health, rows, error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent-url", default=DEFAULT_AGENT_URL, help=f"agent base URL (default: {DEFAULT_AGENT_URL})")
    parser.add_argument("--refresh", type=float, default=DEFAULT_REFRESH_SECONDS, help="refresh interval in seconds")
    parser.add_argument("--timeout", type=float, default=5.0, help="per-request timeout in seconds")
    parser.add_argument("--once", action="store_true", help="render one snapshot and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.refresh <= 0 or args.timeout <= 0:
        print("handoff-viewer: --refresh and --timeout must be greater than zero", file=sys.stderr)
        return 2

    first = True
    try:
        while True:
            try:
                health, rows, error = fetch_snapshot(args.agent_url, args.timeout)
            except (HTTPError, TimeoutError, URLError, OSError, ValueError) as exc:
                health, rows, error = {}, [], f"agent unavailable: {exc}"

            if not first and sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            first = False
            print(f"Active handoffs: {active_handoff_count(health)} | Peers: {peer_count(health)}")
            print(render_table(rows))
            if error:
                print(f"\nWarning: {error}", file=sys.stderr)
            if args.once:
                return 0
            time.sleep(args.refresh)
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
