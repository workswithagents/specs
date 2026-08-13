#!/usr/bin/env python3
"""Tests for the handoff viewer without requiring a running agent."""

import importlib.util
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("handoff-viewer.py")
SPEC = importlib.util.spec_from_file_location("handoff_viewer", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class HandoffViewerTests(unittest.TestCase):
    def test_query_uses_iacp_query_envelope(self) -> None:
        query = MODULE.build_handoff_query()
        self.assertEqual(query["message"]["intent"], "query")
        self.assertEqual(query["message"]["payload"]["resource"], "active_handoffs")
        self.assertEqual(query["recipient"]["channel"], "handoff")

    def test_nested_response_is_normalized_and_age_is_humanized(self) -> None:
        now = datetime(2026, 8, 13, 12, 0, tzinfo=timezone.utc)
        rows = MODULE.normalize_handoffs(
            {
                "data": {
                    "handoffs": [
                        {
                            "handoff_id": "h-1",
                            "task_id": "t-1",
                            "sender": {"agent_id": "builder"},
                            "status": "in_progress",
                            "started_at": "2026-08-13T11:58:00Z",
                        }
                    ]
                }
            },
            now,
        )
        self.assertEqual(rows[0].sender, "builder")
        self.assertEqual(rows[0].age, "2m 0s")

    def test_render_table_has_required_columns(self) -> None:
        row = MODULE.HandoffStatus("h-1", "t-1", "builder", "queued", "3s")
        table = MODULE.render_table([row])
        for column in ("HANDOFF_ID", "TASK_ID", "SENDER", "STATUS", "AGE"):
            self.assertIn(column, table)

    def test_snapshot_queries_health_and_iacp(self) -> None:
        health = {"active_handoffs": 1, "peers": [{"agent_id": "peer"}]}
        response = {"payload": {"handoffs": [{"handoff_id": "h-1", "task_id": "t-1", "status": "queued"}]}}
        with patch.object(MODULE, "request_json", side_effect=[health, response]) as request:
            returned_health, rows, error = MODULE.fetch_snapshot("http://agent:8787", 1)

        self.assertIs(returned_health, health)
        self.assertEqual(rows[0].handoff_id, "h-1")
        self.assertIsNone(error)
        self.assertTrue(request.call_args_list[0].args[0].endswith("/health"))
        self.assertTrue(request.call_args_list[1].args[0].endswith("/iacp/message"))

    def test_invalid_refresh_is_rejected(self) -> None:
        self.assertEqual(MODULE.main(["--once", "--refresh", "0"]), 2)


if __name__ == "__main__":
    unittest.main()
