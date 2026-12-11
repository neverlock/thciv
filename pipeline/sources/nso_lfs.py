"""NSO Labour Force Survey, provincial tables, Q4 BE 2568 (Oct–Dec 2025).

The PDF is behind Cloudflare from this environment, so fetch falls back to the
checked-in text extract. See pipeline/vendor/EXTRACTION.md.
"""

from __future__ import annotations

from pathlib import Path

from ..parse.nso_lfs import parse_lfs
from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

URL = "https://www.nso.go.th/nsoweb/storage/survey_detail/2026/20260210103027_88755.pdf"
PAGE = "https://www.nso.go.th/nsoweb/nso/survey_detail/9u"
FILE = "nso_lfs_q4_2568.md"
VENDOR = Path(__file__).resolve().parents[1] / "vendor" / FILE
NOTE = (
    "ข้อความตารางที่คัดจาก PDF ไตรมาส 4/2568 เพราะ nso.go.th ตอบ 403 จากเครื่องที่สร้างข้อมูล "
    "ตัวแยกอ่านแถวรวมของจังหวัด และคง n.a. เป็นค่าว่าง ดู pipeline/vendor/EXTRACTION.md"
)


class NsoLfs(Source):
    info = SourceInfo(
        id="nso_lfs",
        title="การสำรวจภาวะการทำงานของประชากร ไตรมาส 4 พ.ศ. 2568",
        publisher="สำนักงานสถิติแห่งชาติ",
        homepage=PAGE,
        license="ข้อมูลสถิติราชการของสำนักงานสถิติแห่งชาติ",
        description="ตารางรายจังหวัดจากรายงานไตรมาส 4 (ตุลาคม–ธันวาคม) 2568: "
        "สถานภาพแรงงาน อัตราว่างงาน (ร้อยละ) ผู้มีงานทำตามกิจกรรมทางเศรษฐกิจ "
        "และระดับการศึกษาที่สำเร็จของประชากรอายุ 15 ปีขึ้นไป "
        "n.a. คือสำรวจไม่เผยแพร่ จึงเป็นค่าว่าง ไม่ใช่ 0 "
        "ผลผลิตอาหารคือเกษตรกรรม การผลิตคือเหมืองแร่+การผลิต+ก่อสร้าง "
        "วิทยาศาสตร์คือวิชาชีพ+ข้อมูลข่าวสาร วัฒนธรรมคือศิลปะความบันเทิง "
        "ถ้าวงใดช่องหนึ่งเป็น n.a. ผลผลิตวงนั้นว่าง",
        used_for=["อัตราว่างงาน", "ผู้มีงานทำ", "ผลผลิตอาหาร การผลิต วิทยาศาสตร์ วัฒนธรรม", "เลนส์อุดมศึกษา"],
    )

    def fetch(self, force=False):
        # The PDF URL answers 403 here. The checked-in file is the table text, which is what process() reads.
        cite_vendor(self.id, FILE, VENDOR, URL, NOTE)

    def process(self):
        doc = parse_lfs((self.raw_dir / FILE).read_text(encoding="utf-8"))
        if len(doc["provinces"]) != 77:
            raise ValueError(f"expected 77 provinces in the labour-force tables, got {len(doc['provinces'])}")
        if doc["kingdom"].get("employed") != 39_752_795:
            raise ValueError(f"kingdom employed count changed: {doc['kingdom'].get('employed')}")
        return {
            "vintage": "สำรวจภาวะการทำงานของประชากร ไตรมาส 4 พ.ศ. 2568",
            "_files": [FILE],
            "quarter": "2568-Q4",
            "unemployment_unit": "ร้อยละ ในไฟล์ แปลงเป็นสัดส่วนตอนสร้างแผนที่",
            "provinces": doc["provinces"],
            "kingdom": doc["kingdom"],
        }
