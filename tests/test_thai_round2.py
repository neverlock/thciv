"""Parsers for the round-2 Thai tables. Numbers are the publisher's, including n.a. as null."""

import csv
import unittest
from pathlib import Path

from pipeline.parse.nso_lfs import parse_lfs, yield_workers
from pipeline.parse.thaiall import match_institution, parse_thaiall

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "pipeline" / "vendor"


class LabourForceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = parse_lfs((VENDOR / "nso_lfs_q4_2568.md").read_text(encoding="utf-8"))

    def test_province_count_and_kingdom(self):
        self.assertEqual(len(self.doc["provinces"]), 77)
        self.assertEqual(self.doc["kingdom"]["employed"], 39_752_795)
        self.assertEqual(self.doc["kingdom"]["unemployment_percent"], 0.7)
        self.assertEqual(yield_workers(self.doc["kingdom"])["food"], 11_481_074)

    def test_na_is_null_not_zero(self):
        samut = self.doc["provinces"]["สมุทรปราการ"]
        self.assertIsNone(samut["mining"])
        self.assertEqual(samut["manufacturing"], 600_284)
        # Production needs mining, manufacturing and construction. Mining is unpublished.
        self.assertIsNone(yield_workers(samut)["production"])
        self.assertEqual(yield_workers(samut)["food"], 49_315)

    def test_bangkok_rate_is_percent(self):
        bkk = self.doc["provinces"]["กรุงเทพมหานคร"]
        self.assertEqual(bkk["unemployment_percent"], 0.8)
        self.assertEqual(bkk["employed"], 5_654_248)
        self.assertEqual(round(bkk["unemployment_percent"] / 100, 5), 0.008)

    def test_broken_glyph_is_repaired(self):
        self.assertEqual(self.doc["provinces"]["กำแพงเพชร"]["employed"], 433_709)
        self.assertNotIn("กาแพงเพชร", self.doc["provinces"])

    def test_unpublished_rate_stays_null(self):
        self.assertIsNone(self.doc["provinces"]["สมุทรสาคร"]["unemployment_percent"])


class IncomeTest(unittest.TestCase):
    def test_seventy_seven_provinces(self):
        with open(VENDOR / "ses_income_2023.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 77)
        self.assertEqual(len({r["province"] for r in rows}), 77)
        bangkok = next(r for r in rows if r["province"] == "กรุงเทพมหานคร")
        self.assertEqual(int(bangkok["income_baht_2023"]), 40051)
        self.assertNotIn("region", rows[0])


class AirportTest(unittest.TestCase):
    def test_six_aot_airports(self):
        with open(VENDOR / "aot_passengers_2025.csv", newline="", encoding="utf-8") as f:
            rows = {r["iata"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(rows), {"BKK", "DMK", "CNX", "HKT", "HDY", "CEI"})
        self.assertEqual(int(rows["BKK"]["passengers_2025"]), 62_902_183)
        self.assertEqual(int(rows["HDY"]["passengers_2025"]), 270_360 + 3_035_301)
        self.assertEqual(int(rows["DMK"]["passengers_2025"]), 31_650_816)


class UniversityTest(unittest.TestCase):
    def test_list_and_ranking_join(self):
        html = (VENDOR / "thaiall_universities.html").read_text(encoding="utf-8")
        rows = parse_thaiall(html)
        self.assertEqual(len(rows), 390)
        with open(VENDOR / "qs_thailand_2026.csv", newline="", encoding="utf-8") as f:
            ranking = list(csv.DictReader(f))
        self.assertEqual([int(r["rank"]) for r in ranking], list(range(1, 11)))
        first = match_institution(rows, ranking[0]["match"])
        self.assertEqual(first["name"], "จุฬาลงกรณ์มหาวิทยาลัย")
        self.assertEqual(first["province"], "กรุงเทพมหานคร")
        kmitl = match_institution(rows, ranking[8]["match"])
        self.assertIn("ลาดกระบัง", kmitl["name"])
        self.assertEqual(kmitl["province"], "กรุงเทพมหานคร")
        mahidol = match_institution(rows, "มหาวิทยาลัยมหิดล")
        self.assertEqual(mahidol["province"], "นครปฐม")


if __name__ == "__main__":
    unittest.main()
