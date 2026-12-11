"""The 2024p sector workbook and the national education totals."""

import csv
import unittest
from pathlib import Path

from pipeline.parse.nesdc_xlsx import parse_gpp_xlsx

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "pipeline" / "vendor"


class SectorGppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.provinces = parse_gpp_xlsx(VENDOR / "gpp_2024p.xlsx")

    def test_all_provinces_have_2024_sectors(self):
        self.assertEqual(len(self.provinces), 77)
        khon = self.provinces["ขอนแก่น"]["years"]["2024p"]
        self.assertAlmostEqual(khon["gpp_million"], 238726.549439, places=3)
        self.assertEqual(len(khon["sectors"]), 19)
        self.assertAlmostEqual(sum(khon["sectors"].values()), khon["gpp_million"], places=2)

    def test_published_per_capita_matches_the_division(self):
        bkk = self.provinces["กรุงเทพมหานคร"]["years"]["2024p"]
        implied = bkk["gpp_million"] * 1_000_000 / (bkk["pop_thousands"] * 1000)
        self.assertAlmostEqual(implied, bkk["per_capita"], places=0)

    def test_chain_volume_is_not_the_current_price_block(self):
        # Current-price agriculture and the chain-volume block are different numbers.
        # The parser keeps the current-price year labels, including 2024p.
        years = self.provinces["ภูเก็ต"]["years"]
        self.assertIn("2024p", years)
        self.assertIn("2022r", years)
        self.assertGreater(years["2024p"]["gpp_million"], 0)


class MoeNationalTest(unittest.TestCase):
    def test_bangkok_plus_the_rest_equals_the_kingdom(self):
        with open(VENDOR / "moe_formal_2568.csv", newline="", encoding="utf-8") as f:
            rows = {r["scope"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(rows), {"kingdom", "bangkok", "other_provinces"})
        for key in ("institutions", "teachers", "students"):
            self.assertEqual(int(rows["bangkok"][key]) + int(rows["other_provinces"][key]), int(rows["kingdom"][key]))
        self.assertEqual(int(rows["kingdom"]["students"]), 12_933_467)


if __name__ == "__main__":
    unittest.main()
