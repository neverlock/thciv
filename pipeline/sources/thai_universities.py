"""Institutions on the thaiall.com list, and the QS 2026 top 10 used as wonders.

The list has a name and a province, not a student count and not a coordinate.
The ranking is the QS World University Rankings 2026 order republished by the
Mahidol Faculty of Science library. Ties in a world-rank band keep that page's order.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..parse.thaiall import match_institution, parse_thaiall
from ..vendor.install import cite_vendor
from ..core.source import Source, SourceInfo

LIST_URL = "https://www.thaiall.com/data/handsontable_java.htm"
QS_URL = "https://stang.sc.mahidol.ac.th/research/ranking_QS.php"
LIST_FILE = "thaiall_universities.html"
QS_FILE = "qs_thailand_2026.csv"
VENDOR = Path(__file__).resolve().parents[1] / "vendor"


class ThaiUniversities(Source):
    info = SourceInfo(
        id="thai_universities",
        title="รายชื่อมหาวิทยาลัยและอันดับ QS 2026",
        publisher="thaiall.com (รายชื่อ) และ QS ผ่านหอสมุดคณะวิทยาศาสตร์ มหาวิทยาลัยมหิดล (อันดับ)",
        homepage=LIST_URL,
        license="รายชื่อเป็นการรวบรวมสาธารณะบน thaiall.com อันดับเป็นของ QS",
        description="รายชื่อ 390 สถาบันจาก thaiall.com มีชื่อกับจังหวัด ไม่มีจำนวนนักศึกษาและไม่มีพิกัด "
        "10 อันดับแรกเรียงตาม QS World University Rankings 2026 "
        "จากตารางปี 2026 บน https://stang.sc.mahidol.ac.th/research/ranking_QS.php "
        "อันดับโลกน้อยกว่ามาก่อน ถ้าช่วงอันดับเท่ากันใช้ลำดับในตารางนั้น "
        "จุดบนแผนที่คือหกเหลี่ยมในจังหวัดที่รายชื่อระบุ ไม่ใช่ที่ตั้งวิทยาเขต",
        used_for=["มหาวิทยาลัยบนแผนที่", "สิ่งมหัศจรรย์ 10 อันดับ"],
    )

    def fetch(self, force=False):
        cite_vendor(
            self.id, QS_FILE, VENDOR / QS_FILE, QS_URL,
            "10 อันดับแรกของไทยใน QS World University Rankings 2026 ตามตารางหอสมุดคณะวิทยาศาสตร์ มหิดล",
        )
        dest = self.raw_dir / LIST_FILE
        if dest.exists() and not force and b"const data" in dest.read_bytes():
            return
        try:
            path = self.download(LIST_URL, LIST_FILE, force=force)
        except Exception as exc:
            print(f"    thaiall download failed ({exc.__class__.__name__}); using the checked-in page")
            cite_vendor(self.id, LIST_FILE, VENDOR / LIST_FILE, LIST_URL, "สำเนาหน้า thaiall.com ที่คัดไว้")
            return
        if b"const data" not in path.read_bytes():
            self.discard(LIST_FILE)
            cite_vendor(self.id, LIST_FILE, VENDOR / LIST_FILE, LIST_URL, "สำเนาหน้า thaiall.com ที่คัดไว้")

    def process(self):
        institutions = parse_thaiall((self.raw_dir / LIST_FILE).read_text(encoding="utf-8"))
        if len(institutions) != 390:
            raise ValueError(f"expected 390 institutions, got {len(institutions)}")
        ranking = []
        with open(self.raw_dir / QS_FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                hit = match_institution(institutions, rec["match"].strip())
                ranking.append({
                    "rank": int(rec["rank"]),
                    "name": rec["name_th"].strip(),
                    "list_name": hit["name"],
                    "province": hit["province"],
                    "world_rank": rec["world_rank"].strip(),
                })
        if [r["rank"] for r in ranking] != list(range(1, 11)):
            raise ValueError(f"ranking is not 1..10: {ranking}")
        return {
            "vintage": "thaiall.com รายชื่อ 390 สถาบัน และ QS World University Rankings 2026",
            "_files": [LIST_FILE, QS_FILE],
            "institutions": institutions,
            "ranking": ranking,
        }
