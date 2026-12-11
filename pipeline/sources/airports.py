"""OurAirports public airport table, Thailand. No passenger counts are in this file."""

import csv

from ..build.thai_util import parse_num
from ..core.source import Source, SourceInfo

URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
FILE = "airports.csv"
KEEP = {"large_airport", "medium_airport"}


class Airports(Source):
    info = SourceInfo(
        id="airports",
        title="ท่าอากาศยาน",
        publisher="OurAirports (รวบรวมจากข้อมูลสาธารณะ)",
        homepage="https://ourairports.com/data/",
        license="สาธารณสมบัติ (OurAirports data license)",
        description="ท่าอากาศยานขนาดใหญ่และขนาดกลางในประเทศไทยจากตาราง OurAirports "
        "ไฟล์นี้ไม่มีจำนวนผู้โดยสาร จึงไม่ใส่ตัวเลขผู้โดยสาร (เป็นค่าว่าง ไม่ใช่ 0) "
        "ชื่อเป็นชื่อที่ OurAirports เผยแพร่",
        used_for=["ท่าอากาศยานบนแผนที่"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        rows = []
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                if rec.get("iso_country") != "TH" or rec.get("type") not in KEEP:
                    continue
                lat, lon = parse_num(rec.get("latitude_deg")), parse_num(rec.get("longitude_deg"))
                if lat is None or lon is None:
                    continue
                rows.append({
                    "id": rec.get("ident") or rec.get("gps_code") or rec.get("iata_code"),
                    "iata": rec.get("iata_code") or None,
                    "name": rec.get("name"),
                    "municipality": rec.get("municipality") or None,
                    "type": rec.get("type"),
                    "scheduled": rec.get("scheduled_service") == "yes",
                    "lat": lat,
                    "lon": lon,
                })
        return {"vintage": "OurAirports airports.csv", "_files": [FILE], "airports": rows}
