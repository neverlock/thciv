"""Province and district labels are Thai names, never a bare code."""

import json
import unittest
from pathlib import Path

from pipeline.check import _check_place_names, _has_thai, _numeric_label

ROOT = Path(__file__).resolve().parents[1]


class PlaceNameTest(unittest.TestCase):
    def test_world_labels_are_thai(self):
        world = json.loads((ROOT / "web/data/world.json").read_text())
        states, counties = world["states"], world["counties"]
        self.assertEqual(len(states), 77)
        self.assertTrue(all(_has_thai(s["name"]) and not _numeric_label(s["name"]) for s in states))
        self.assertTrue(all(s["name"] != s["fips"] and s["name"] != s["abbr"] for s in states))
        self.assertTrue(all(_has_thai(c["name"]) and not _numeric_label(c["name"]) for c in counties))

        class R:
            def __init__(self):
                self.fails = []
            def fail(self, msg):
                self.fails.append(msg)

        report = R()
        _check_place_names(report, states, counties)
        self.assertEqual(report.fails, [])

    def test_numeric_code_is_not_a_name(self):
        self.assertTrue(_numeric_label("10"))
        self.assertFalse(_numeric_label("เลย"))
        self.assertTrue(_has_thai("กรุงเทพมหานคร"))
        self.assertFalse(_has_thai("10"))


if __name__ == "__main__":
    unittest.main()
