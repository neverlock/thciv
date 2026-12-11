"""WRI Global Power Plant Database, Thailand rows. Capacity is nameplate MW."""

import csv

from ..build.thai_util import parse_num
from ..core.source import Source, SourceInfo

URL = "https://raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv"
FILE = "global_power_plant_database.csv"


class PowerPlants(Source):
    info = SourceInfo(
        id="power_plants",
        title="ฐานข้อมูลโรงไฟฟ้าโลก",
        publisher="World Resources Institute, Global Power Plant Database",
        homepage="https://datasets.wri.org/dataset/globalpowerplantdatabase",
        license="CC BY 4.0",
        description="โรงไฟฟ้าในประเทศไทยจาก Global Power Plant Database รุ่น 1.3 (ข้อมูลถึงประมาณปี 2021) "
        "capacity_mw เป็นกำลังการผลิตติดตั้งตามที่ฐานข้อมูลรวบรวม ไม่ใช่กำลังผลิตจริงรายปี "
        "ชื่อโรงเป็นภาษาที่ผู้จัดทำเผยแพร่",
        used_for=["ทรัพยากรพลังงานบนแผนที่", "กำลังการผลิตตามจังหวัดของโรงที่ผ่านเกณฑ์"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        plants = []
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                if rec.get("country") != "THA":
                    continue
                mw = parse_num(rec.get("capacity_mw"))
                lat, lon = parse_num(rec.get("latitude")), parse_num(rec.get("longitude"))
                if mw is None or lat is None or lon is None:
                    continue
                plants.append({
                    "name": rec.get("name"),
                    "fuel": rec.get("primary_fuel"),
                    "mw": mw,
                    "lat": lat,
                    "lon": lon,
                    "owner": rec.get("owner") or None,
                    "gppd_idnr": rec.get("gppd_idnr"),
                    "source": rec.get("source"),
                    "year": rec.get("commissioning_year") or None,
                })
        return {
            "vintage": "WRI Global Power Plant Database v1.3",
            "_files": [FILE],
            "plants": plants,
        }
