#!/usr/bin/env python3
"""Regression tests for the dependency-free llms generator."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("generate-llms.py")
SPEC = importlib.util.spec_from_file_location("generate_llms", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class GeneratorTests(unittest.TestCase):
    def test_parses_all_indexed_specs_and_renders_metadata(self) -> None:
        entries = MODULE.parse_index(Path("index.md"))
        self.assertGreaterEqual(len(entries), 20)
        output = MODULE.render(entries, base_url="https://example.test/specs/", generated_from="index.md")
        self.assertIn("### Agent OSI Model", output)
        self.assertIn("- Version: 1.0.0", output)
        self.assertIn("https://example.test/specs/agent-osi-model.md", output)
        self.assertEqual(output.count("### "), len(entries))

    def test_rejects_non_markdown_index_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.md"
            path.write_text(
                "| Layer | Spec | Version | Status |\n"
                "|---|---|---|---|\n"
                "| L1 | [Broken](broken.json) | 1.0.0 | Draft |\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                MODULE.parse_index(path)


if __name__ == "__main__":
    unittest.main()
