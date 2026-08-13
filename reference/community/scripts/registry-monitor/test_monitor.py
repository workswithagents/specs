#!/usr/bin/env python3
"""Unit tests for registry response normalization and dead-agent handling."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("monitor.py")
SPEC = importlib.util.spec_from_file_location("registry_monitor", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class MonitorTests(unittest.TestCase):
    def test_registry_payload_and_capabilities_are_normalized(self) -> None:
        agents = MODULE.registry_agents({"agents": [{"agent_id": "a", "capabilities": [{"name": "handoff"}]}]})
        self.assertEqual(agents[0]["agent_id"], "a")
        self.assertEqual(MODULE.capability_summary(agents[0]), "handoff")

    def test_dead_agent_does_not_raise(self) -> None:
        agent = {"agent_id": "offline", "endpoint": "http://127.0.0.1:9", "capabilities": ["query"]}
        with patch.object(MODULE, "get_json", side_effect=OSError("connection refused")):
            result = MODULE.probe_agent(agent, timeout=0.1)
        self.assertEqual(result.status, "dead")
        self.assertEqual(result.capabilities, "query")

    def test_table_has_required_columns(self) -> None:
        result = MODULE.AgentStatus("a", "alive", "handoff", "0.1")
        table = MODULE.render_table([result])
        for column in ("AGENT_ID", "STATUS", "CAPABILITIES", "LOAD"):
            self.assertIn(column, table)


if __name__ == "__main__":
    unittest.main()
