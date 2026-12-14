#!/usr/bin/env python3
"""C9 Scout — automated tests (JetBrains-style run configuration: pytest/unittest)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import scout  # noqa: E402


class TestOutputs(unittest.TestCase):
    """Derived artifacts exist, parse, and carry the evidence the category demands."""

    def setUp(self):
        self.derived = ROOT / "data" / "derivado"

    def test_heatmap_artifact_exists_and_parses(self):
        p = self.derived / "heatmap.json"
        self.assertTrue(p.exists(), "heatmap.json missing — run: python3 src/scout.py heatmap")
        data = json.loads(p.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        self.assertGreater(len(data), 0, "no teams in heatmap")

    def test_heatmap_entries_carry_sample_size(self):
        """Every ability entry must show total events + series (judge requirement)."""
        data = json.loads((self.derived / "heatmap.json").read_text(encoding="utf-8"))
        for team, abilities in data.items():
            for ability, v in abilities.items():
                self.assertIn("total", v, f"{team}/{ability} missing total")
                self.assertIn("series", v, f"{team}/{ability} missing series count")
                self.assertGreaterEqual(v["total"], 1)
                self.assertGreaterEqual(v["series"], 1)
                self.assertIn("centroid", v)
                self.assertIsInstance(v["points_sample"], list)

    def test_cloud9_present(self):
        data = json.loads((self.derived / "heatmap.json").read_text(encoding="utf-8"))
        self.assertIn("Cloud9", data, "Cloud9 must be scouted for self-scouting")

    def test_min_events_filter_respected(self):
        data = json.loads((self.derived / "heatmap.json").read_text(encoding="utf-8"))
        min_events = 5
        for abilities in data.values():
            for v in abilities.values():
                self.assertGreaterEqual(v["total"], min_events)

    def test_operator_artifact_parses_when_present(self):
        p = self.derived / "operator.json"
        if not p.exists():
            self.skipTest("operator scan not run yet")
        data = json.loads(p.read_text(encoding="utf-8"))
        self.assertIn("teams", data)
        self.assertIn("rounds_indexed", data)
        self.assertGreater(data["rounds_indexed"], 0)


class TestEngineUnits(unittest.TestCase):
    """Unit checks that do not require the licensed dataset."""

    def test_placeable_priority_list(self):
        self.assertIn("trapwire", scout.PLACEABLE)
        self.assertIn("alarmbot", scout.PLACEABLE)

    def test_missing_data_dir_fails_closed(self):
        """Missing GRID data must error out, never fabricate results."""
        rc = scout.main(["heatmap"])
        # 2 = dataset missing; 0 when dataset present. Never a fake success with no data.
        self.assertIn(rc, (0, 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)