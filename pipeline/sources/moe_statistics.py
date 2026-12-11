"""National formal-school totals from MOE Educational Statistics 2568.

The book does not publish students, schools or teachers by province. The only
geographic split in the tables is Bangkok versus the rest of the country.
"""

import csv
from pathlib import Path

from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

URL = "https://www.moe.go.th/wp-content/uploads/2026/10/Educational-statistics-2568.pdf"
FILE = "moe_formal_2568.csv"
VENDOR = Path(__file__).resolve().parents[1] / "vendor" / FILE
NOTE = (
    "ตารางที่ 1 ของสถิติการศึกษาประจำปี 2568 แถวรวมทั้งสิ้น "
    "สถานศึกษา ครู และผู้เรียนในระบบโรงเรียน แยกกรุงเทพมหานครกับส่วนภูมิภาครวม "
    "ไม่มีตารางรายจังหวัด ดู pipeline/vendor/EXTRACTION.md"
)


class MoeStatistics(Source):
    info = SourceInfo(
        id="moe_statistics",
        title="สถิติการศึกษาประจำปี 2568",
        publisher="สำนักงานปลัดกระทรวงศึกษาธิการ",
        homepage="https://www.moe.go.th/education-statistics/",
        license="รายงานสถิติของกระทรวงศึกษาธิการ",
        description="ยอดรวมสถานศึกษา ครู และผู้เรียนในระบบโรงเรียน ปีการศึกษา 2568 "
        "ทั้งประเทศ และแยกกรุงเทพมหานครกับจังหวัดอื่นรวมกัน "
        "เอกสารไม่มีตารางรายจังหวัด จึงไม่ใช้ทำเลนส์รายจังหวัด",
        used_for=["ยอดการศึกษาระดับประเทศในที่ปรึกษาความรู้"],
    )

    def fetch(self, force=False):
        cite_vendor(self.id, FILE, VENDOR, URL, NOTE)

    def process(self):
        rows = {}
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                rows[rec["scope"]] = {k: int(rec[k]) for k in ("institutions", "teachers", "students")}
        need = {"kingdom", "bangkok", "other_provinces"}
        if set(rows) != need:
            raise ValueError(f"education table scopes must be {sorted(need)}")
        for key in ("institutions", "teachers", "students"):
            if rows["bangkok"][key] + rows["other_provinces"][key] != rows["kingdom"][key]:
                raise ValueError(f"{key} does not add up from Bangkok and the other provinces")
        return {
            "vintage": "สถิติการศึกษาประจำปี 2568 ตารางที่ 1 แถวรวมทั้งสิ้น",
            "_files": [FILE],
            "year_be": 2568,
            "by_scope": rows,
            "provincial": False,
        }
