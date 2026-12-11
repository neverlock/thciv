"""Passenger movements at AOT's six airports, calendar 2025 and 2024.

The annual report PDF is blocked from this environment. The six totals were read
from its TOTAL PASSENGERS tables. See pipeline/vendor/EXTRACTION.md.
Other airports stay null.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

URL = "https://www.airportthai.co.th/wp-content/uploads/2026/06/ANNUAL-REPORT-2025.pdf"
FILE = "aot_passengers_2025.csv"
VENDOR = Path(__file__).resolve().parents[1] / "vendor" / FILE
NOTE = (
    "ยอด TOTAL PASSENGERS ปี 2025 และ 2024 จากรายงานประจำปี ทอท. 2568 "
    "นิยามคือขาเข้า+ขาออก+ผู้โดยสารผ่าน หาดใหญ่เป็นผลบวกของตารางระหว่างประเทศกับภายในประเทศ "
    "ดู pipeline/vendor/EXTRACTION.md"
)


class AotPassengers(Source):
    info = SourceInfo(
        id="aot_passengers",
        title="ผู้โดยสารท่าอากาศยานของ ทอท. ปี 2025",
        publisher="บริษัท ท่าอากาศยานไทย จำกัด (มหาชน)",
        homepage="https://www.airportthai.co.th/",
        license="รายงานประจำปีของ ทอท.",
        description="การเคลื่อนไหวผู้โดยสาร (ขาเข้า + ขาออก + ผู้โดยสารผ่าน) ของ 6 ท่าที่ ทอท. บริหาร "
        "ปีปฏิทิน 2025 และ 2024 จากรายงานประจำปี 2025 "
        "ท่าอื่นไม่มีในรายงานนี้ จึงไม่ใส่จำนวนผู้โดยสาร",
        used_for=["จำนวนผู้โดยสารและขนาดไอคอนท่าอากาศยานของ ทอท."],
    )

    def fetch(self, force=False):
        cite_vendor(self.id, FILE, VENDOR, URL, NOTE)

    def process(self):
        rows = []
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                rows.append({
                    "iata": rec["iata"].strip(),
                    "name_th": rec["name_th"].strip(),
                    "passengers_2025": int(rec["passengers_2025"]),
                    "passengers_2024": int(rec["passengers_2024"]),
                })
        codes = {r["iata"] for r in rows}
        if codes != {"BKK", "DMK", "CNX", "HKT", "HDY", "CEI"}:
            raise ValueError(f"AOT table must be the six airports, got {sorted(codes)}")
        by = {r["iata"]: r for r in rows}
        # Hat Yai is the sum of the international and domestic TOTAL rows. Keep the check next to the figure.
        if by["HDY"]["passengers_2025"] != 270_360 + 3_035_301:
            raise ValueError("Hat Yai 2025 is not the sum of the international and domestic totals")
        if by["BKK"]["passengers_2025"] != 62_902_183:
            raise ValueError("Suvarnabhumi 2025 total changed")
        return {
            "vintage": "รายงานประจำปี ทอท. 2025 ตารางผู้โดยสารรวม",
            "_files": [FILE],
            "year_be": 2568,
            "definition": "ขาเข้า + ขาออก + ผู้โดยสารผ่าน",
            "airports": rows,
        }
