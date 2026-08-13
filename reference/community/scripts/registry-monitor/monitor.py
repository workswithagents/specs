#!/usr/bin/env python3
"""Inspect registry entries and probe each advertised agent's health endpoint."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


DEFAULT_REGISTRY = "https://registry.workswithagents.dev"


@dataclass(frozen=True)
class AgentStatus:
    agent_id: str
    status: str
    capabilities: str
    load: str
    endpoint: str = ""
    detail: str = ""


def get_json(url: str, timeout: float) -> Any:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "wwa-registry-monitor/1.0"})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 - URL is an explicit CLI input
        return json.load(response)


def registry_agents(payload: Any) -> list[dict[str, Any]]:
    """Accept the documented ``{"agents": [...]}`` form and plain lists."""

    if isinstance(payload, list):
        candidates = payload
    elif isinstance(payload, dict):
        candidates = payload.get("agents", payload.get("data", []))
    else:
        candidates = []
    return [candidate for candidate in candidates if isinstance(candidate, dict)]


def endpoint_for(agent: dict[str, Any]) -> str:
    for key in ("endpoint", "url", "agent_url", "base_url"):
        value = agent.get(key)
        if isinstance(value, str) and value.strip():
            return value.rstrip("/")
    return ""


def capability_summary(agent: dict[str, Any]) -> str:
    capabilities = agent.get("capabilities", [])
    if isinstance(capabilities, dict):
        capabilities = capabilities.get("items", capabilities.keys())
    if isinstance(capabilities, str):
        return capabilities
    if isinstance(capabilities, list):
        names = []
        for capability in capabilities:
            if isinstance(capability, str):
                names.append(capability)
            elif isinstance(capability, dict) and isinstance(capability.get("name"), str):
                names.append(capability["name"])
        return ",".join(names) if names else "-"
    return "-"


def load_value(health: Any) -> str:
    if not isinstance(health, dict):
        return "-"
    value = health.get("load", health.get("load_factor", health.get("utilization")))
    if value is None and isinstance(health.get("status"), dict):
        value = health["status"].get("load")
    return str(value) if value is not None else "-"


def probe_agent(agent: dict[str, Any], timeout: float) -> AgentStatus:
    agent_id = str(agent.get("agent_id", agent.get("id", "unknown")))
    endpoint = endpoint_for(agent)
    capabilities = capability_summary(agent)
    if not endpoint:
        return AgentStatus(agent_id, "unknown", capabilities, "-", detail="no endpoint advertised")

    try:
        health = get_json(urljoin(endpoint + "/", "health"), timeout)
    except HTTPError as error:
        return AgentStatus(agent_id, "dead", capabilities, "-", endpoint, f"HTTP {error.code}")
    except (TimeoutError, URLError, OSError, ValueError) as error:
        return AgentStatus(agent_id, "dead", capabilities, "-", endpoint, str(error))

    reported = health.get("status") if isinstance(health, dict) else None
    status = str(reported) if isinstance(reported, str) and reported else "alive"
    return AgentStatus(agent_id, status, capabilities, load_value(health), endpoint)


def render_table(results: list[AgentStatus]) -> str:
    columns = [("AGENT_ID", "agent_id"), ("STATUS", "status"), ("CAPABILITIES", "capabilities"), ("LOAD", "load")]
    widths = {header: max(len(header), *(len(getattr(result, key)) for result in results)) for header, key in columns}
    header = "  ".join(f"{label:<{widths[label]}}" for label, _ in columns)
    divider = "  ".join("-" * widths[label] for label, _ in columns)
    rows = [header, divider]
    rows.extend("  ".join(f"{getattr(result, key):<{widths[label]}}" for label, key in columns) for result in results)
    return "\n".join(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default=DEFAULT_REGISTRY, help=f"registry base URL (default: {DEFAULT_REGISTRY})")
    parser.add_argument("--timeout", type=float, default=5.0, help="per-request timeout in seconds (default: 5)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit machine-readable JSON instead of a table")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.timeout <= 0:
        print("monitor: --timeout must be greater than zero", file=sys.stderr)
        return 2
    registry_url = args.registry.rstrip("/")
    try:
        agents = registry_agents(get_json(f"{registry_url}/v1/identity", args.timeout))
    except (HTTPError, TimeoutError, URLError, OSError, ValueError) as error:
        print(f"monitor: registry unavailable: {error}", file=sys.stderr)
        return 1

    results = [probe_agent(agent, args.timeout) for agent in agents]
    if args.as_json:
        print(json.dumps([asdict(result) for result in results], indent=2))
    else:
        print(render_table(results) if results else "No agents registered.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
