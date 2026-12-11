"""NESDC gross provincial product at current prices, all 77 provinces, BE 2560–2566.

The workbook is the NESDC table republished as open data on the Singburi provincial
GD Catalog (the same file the national catalog harvests). Values are million baht,
population is thousands of people, and per-capita GPP is baht. Sector detail is not
in this file.
"""

import csv

from ..build.thai_util import parse_num
from ..core.source import Source, SourceInfo

URL = (
    "https://singburi.gdcatalog.go.th/dataset/087df242-7e0a-4d10-a644-64881fcd5ce9/resource/"
    "d21c6b62-4a53-460f-a38b-65967f9a348c/download/table_10_1.csv"
)
FILE = "table_10_1.csv"
TOTAL = "ผลิตภัณฑ์ภาค และจังหวัด"
POP = "ประชากร (1,000 คน)"
PER = "ผลิตภัณฑ์จังหวัดต่อหัว (บาท)"


class NesdcGpp(Source):
    info = SourceInfo(
        id="nesdc_gpp",
        title="ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี",
        publisher="สำนักงานสภาพัฒนาการเศรษฐกิจและสังคมแห่งชาติ (สศช.) เผยแพร่ผ่าน GD Catalog จังหวัดสิงห์บุรี",
        homepage="https://www.nesdc.go.th/main.php?filename=gross_regional",
        license="Open Data Common (ตามหน้ารายการของ GD Catalog)",
        description="ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี ประชากรที่ใช้คำนวณ และผลิตภัณฑ์ต่อหัว "
        "ครบ 77 จังหวัด ปี พ.ศ. 2560–2566 ไฟล์นี้ไม่มีมูลค่าเพิ่มรายสาขา "
        "หน่วยผลิตภัณฑ์เป็นล้านบาท และประชากรเป็นพันคน ตามคอลัมน์ Unit",
        used_for=["ผลผลิตทอง (GPP)", "ประชากรจังหวัด", "การเติบโตของประชากร", "เลนส์ผลิตภัณฑ์ต่อหัว"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        # province -> year -> {gpp_million, pop_thousands, per_capita}
        by = {}
        source = None
        with open(self.raw_dir / FILE, newline="", encoding="utf-8-sig") as f:
            for rec in csv.DictReader(f):
                prov = (rec.get("Province") or "").strip()
                year = int(rec["year"])
                activity = (rec.get("Economic activities") or "").strip()
                value = parse_num(rec.get(" Value") or rec.get("Value"))
                slot = by.setdefault(prov, {}).setdefault(str(year), {})
                source = source or rec.get("Source")
                if activity == TOTAL:
                    slot["gpp_million"] = value
                elif activity == POP:
                    slot["pop_thousands"] = value
                elif activity == PER:
                    slot["per_capita"] = value
                else:
                    raise ValueError(f"unexpected GPP activity {activity!r}")
        if len(by) != 77:
            raise ValueError(f"expected 77 provinces in the GPP table, got {len(by)}: {sorted(by)[:8]}")
        return {
            "vintage": "สศช. ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี พ.ศ. 2560–2566",
            "_files": [FILE],
            "unit_gpp": "ล้านบาท",
            "unit_pop": "พันคน",
            "source_text": source,
            "provinces": by,
        }
