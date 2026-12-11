"""NESDC gross provincial product by industry, 2024p edition.

The workbook is the file the user supplied because nesdc.go.th and data.go.th
block this environment. Current prices only. Chain volumes are ignored.
"""

from pathlib import Path

from ..parse.nesdc_xlsx import parse_gpp_xlsx
from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

URL = "https://www.nesdc.go.th/main.php?filename=gross_regional"
FILE = "gpp_2024p.xlsx"
VENDOR = Path(__file__).resolve().parents[1] / "vendor" / FILE
NOTE = (
    "สมุดงานผลิตภัณฑ์ภาคและจังหวัด รุ่น 2024p ที่ผู้ใช้ส่งมา เพราะเว็บ สศช. ถูกกันจากเครื่องที่สร้างข้อมูล "
    "ใช้เฉพาะราคาประจำปี ไม่ใช้ลูกโซ่ปริมาณ เพราะลูกโซ่บวกข้ามสาขาไม่ได้"
)


class NesdcGppSectors(Source):
    info = SourceInfo(
        id="nesdc_gpp_sectors",
        title="ผลิตภัณฑ์จังหวัดจำแนกตามสาขาการผลิต รุ่น 2024p",
        publisher="สำนักงานสภาพัฒนาการเศรษฐกิจและสังคมแห่งชาติ (สศช.)",
        homepage=URL,
        license="สถิติราชการของ สศช.",
        description="ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี จำแนกตามสาขา ครบ 77 จังหวัด "
        "ปีล่าสุดในสมุดงานคือ 2024p (พ.ศ. 2567) หน่วยล้านบาท "
        "ประชากรเป็นพันคน และผลิตภัณฑ์ต่อหัวเป็นบาท ตามที่ สศช. คำนวณ "
        "ผลผลิตบนแผนที่เป็นมูลค่าเพิ่มของสาขา ไม่ใช่จำนวนผู้มีงานทำ",
        used_for=["ผลผลิตเป็นบาท", "ผลิตภัณฑ์จังหวัด", "ประชากรจังหวัด", "การเติบโตของประชากร", "เลนส์ผลิตภัณฑ์ต่อหัว"],
    )

    def fetch(self, force=False):
        cite_vendor(self.id, FILE, VENDOR, URL, NOTE)

    def process(self):
        parsed = parse_gpp_xlsx(self.raw_dir / FILE)
        if len(parsed) != 77:
            raise ValueError(f"expected 77 provinces in the 2024p workbook, got {len(parsed)}")
        provinces = {}
        for name, row in parsed.items():
            latest = row["years"].get("2024p") or {}
            base = row["years"].get("2022r") or {}
            sectors = latest.get("sectors") or {}
            if latest.get("gpp_million") is None or len(sectors) != 19 or base.get("pop_thousands") is None:
                raise ValueError(f"{name} is missing 2024p sectors or the 2022r population")
            provinces[name] = {
                "code": row["code"],
                "name_en": row["name_en"],
                "gpp_million": latest["gpp_million"],
                "per_capita": latest["per_capita"],
                "pop_thousands": latest["pop_thousands"],
                "pop_thousands_base": base["pop_thousands"],
                "sectors_million": sectors,
            }
        return {
            "vintage": "สศช. ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี รุ่น 2024p (พ.ศ. 2567) เทียบประชากรกับ 2022r",
            "_files": [FILE],
            "year_be": 2567,
            "base_year_be": 2565,
            "unit_gpp": "ล้านบาท",
            "provinces": provinces,
        }
