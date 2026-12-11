"""The overview map draws every province name, all at one font size."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProvinceLabelRenderTest(unittest.TestCase):
    def test_overview_draws_all_77_at_one_size(self):
        if not Path("/usr/local/bin/google-chrome").exists() or not Path("/tmp/node_modules/puppeteer-core").exists():
            self.skipTest("headless Chrome is not available")
        if shutil.which("node") is None:
            self.skipTest("node is not available")
        proc = subprocess.run(
            ["node", "tests/count_province_labels.js"],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        report = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(report["overview"]["unique"], 77)
        self.assertEqual(report["overview"]["missing"], [])
        self.assertEqual(len(report["overview"]["drawnFonts"]), 1, report)
        self.assertTrue(report["zoom"]["hasKhonKaen"])
        self.assertEqual(len(report["zoom"]["drawnFonts"]), 1, report)
        self.assertGreater(report["zoom"]["listed"], 1)
        self.assertLess(report["zoom"]["listed"], 77)


if __name__ == "__main__":
    unittest.main()
