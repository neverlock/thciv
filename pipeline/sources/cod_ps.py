"""OCHA COD-PS 2023 population by province and district, sex and age."""

import csv

from ..build.thai_util import parse_num
from ..core.source import Source, SourceInfo

BASE = "https://data.humdata.org/dataset/a5d0b682-1644-4a2d-a9d7-90f1a0fdc959/resource"
FILES = {
    "adm1": f"{BASE}/6d582086-baab-4500-85a2-354983a24bd5/download/tha_admpop_adm1_2023.csv",
    "adm2": f"{BASE}/8c882b9b-c17c-426e-a333-193a6f97f98c/download/tha_admpop_adm2_2023.csv",
    "adm0": f"{BASE}/91cfa72d-3495-4e21-b485-2683d40d08cc/download/tha_admpop_adm0_2023.csv",
}
AGE = ["00_04", "05_09", "10_14", "15_19", "20_24", "25_29", "30_34", "35_39", "40_44", "45_49",
       "50_54", "55_59", "60_64", "65_69", "70_74", "75_79", "80Plus"]


def _int(value) -> int | None:
    n = parse_num(value)
    return None if n is None else int(round(n))


def _row(rec, prefix_name):
    total = _int(rec.get("T_TL"))
    ages = {band: _int(rec.get(f"T_{band}")) for band in AGE}
    return {
        "name_en": rec.get(prefix_name) or "",
        "pcode": rec.get(f"{'ADM1' if prefix_name == 'ADM1_EN' else 'ADM2'}_PCODE") or rec.get("ADM1_PCODE"),
        "adm1_pcode": rec.get("ADM1_PCODE"),
        "adm1_en": rec.get("ADM1_EN"),
        "total": total,
        "female": _int(rec.get("F_TL")),
        "male": _int(rec.get("M_TL")),
        "age": ages,
    }


class CodPs(Source):
    info = SourceInfo(
        id="cod_ps",
        title="ประชากรจำแนกเพศและอายุ ระดับจังหวัดและอำเภอ ปี 2023",
        publisher="OCHA Humanitarian Data Exchange, COD-PS (อ้างอิงสำนักงานสถิติแห่งชาติ / การคาดการณ์ประชากร)",
        homepage="https://data.humdata.org/dataset/cod-ps-tha",
        license="Creative Commons Attribution for Intergovernmental Organisations",
        description="ตารางประชากร COD-PS ปีอ้างอิง 2023 ระดับ ADM0–ADM2 จำแนกเพศและช่วงอายุ 5 ปี "
        "เป็นประชากรที่เผยแพร่เพื่อเชื่อมกับขอบเขตปกครอง ไม่ใช่ทะเบียนราษฎร์รายเดือนของกรมการปกครอง "
        "ตัวเลขที่มีจุลภาคในไฟล์ถูกอ่านเป็นจำนวนคน",
        used_for=["ประชากรอำเภอ", "ความหนาแน่น", "โครงสร้างอายุในมุมมองเมือง", "เลนส์เด็กและผู้สูงอายุ"],
    )

    def fetch(self, force=False):
        for key, url in FILES.items():
            self.download(url, f"{key}.csv", force=force)

    def _read(self, name):
        with open(self.raw_dir / name, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def process(self):
        adm0 = self._read("adm0.csv")
        nation = _int(adm0[0]["T_TL"]) if adm0 else None
        provinces = []
        for rec in self._read("adm1.csv"):
            row = _row(rec, "ADM1_EN")
            row["pcode"] = rec.get("ADM1_PCODE")
            provinces.append(row)
        districts = []
        for rec in self._read("adm2.csv"):
            row = _row(rec, "ADM2_EN")
            row["pcode"] = rec.get("ADM2_PCODE")
            districts.append(row)
        return {
            "vintage": "OCHA COD-PS ประเทศไทย 2023",
            "_files": ["adm0.csv", "adm1.csv", "adm2.csv"],
            "year": 2023,
            "nation": nation,
            "provinces": provinces,
            "districts": districts,
            "age_bands": AGE,
        }
