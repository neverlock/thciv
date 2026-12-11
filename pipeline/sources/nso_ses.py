"""Average monthly household income by province, Household Socio-Economic Survey, 2023.

The publisher's workbook is an old .xls and the host returns 403 here. The 2023
column was read from that workbook and checked in. There is no expenditure or
debt column in the file.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

URL = "https://www.nso.go.th/nsoweb/downloadFile/stat_impt/jj/file_xls_en"
PAGE = "https://www.nso.go.th/nsoweb/nso/survey_detail/qC"
FILE = "ses_income_2023.csv"
VENDOR = Path(__file__).resolve().parents[1] / "vendor" / FILE
NOTE = (
    "คอลัมน์ปี 2023 จากไฟล์ Average Monthly Income per Household by Province "
    "หน่วยบาทต่อเดือนต่อครัวเรือน แถวภาคและทั้งประเทศไม่ได้นำมา ไฟล์ไม่มีรายจ่ายหรือหนี้ "
    "ดู pipeline/vendor/EXTRACTION.md"
)


class NsoSes(Source):
    info = SourceInfo(
        id="nso_ses",
        title="รายได้เฉลี่ยต่อเดือนต่อครัวเรือน จำแนกตามจังหวัด พ.ศ. 2566",
        publisher="สำนักงานสถิติแห่งชาติ โครงการสำรวจภาวะเศรษฐกิจและสังคมของครัวเรือน",
        homepage=PAGE,
        license="ข้อมูลสถิติราชการของสำนักงานสถิติแห่งชาติ",
        description="รายได้เฉลี่ยต่อเดือนต่อครัวเรือน ปี 2023 (พ.ศ. 2566) หน่วยบาท "
        "เป็นค่าเฉลี่ยของครัวเรือน ไม่ใช่รายได้ต่อหัวและไม่ใช่ผลิตภัณฑ์จังหวัด "
        "ตารางที่อ่านได้ไม่มีคอลัมน์รายจ่ายหรือหนี้ จึงไม่ใส่เลนส์นั้น",
        used_for=["เลนส์รายได้ครัวเรือน"],
    )

    def fetch(self, force=False):
        cite_vendor(self.id, FILE, VENDOR, URL, NOTE)

    def process(self):
        out = {}
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                name = rec["province"].strip()
                out[name] = int(rec["income_baht_2023"])
        if len(out) != 77:
            raise ValueError(f"expected 77 province income rows, got {len(out)}")
        if out["กรุงเทพมหานคร"] != 40051:
            raise ValueError("Bangkok household income is not the published 2023 figure")
        return {
            "vintage": "สำรวจภาวะเศรษฐกิจและสังคมของครัวเรือน พ.ศ. 2566",
            "_files": [FILE],
            "unit": "บาทต่อเดือนต่อครัวเรือน",
            "year": 2566,
            "provinces": out,
        }
