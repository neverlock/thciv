"""UNESCO World Heritage List, Thailand rows, with coordinates from the list XML."""

import xml.etree.ElementTree as ET

from ..build.thai_util import parse_num
from ..core.source import Source, SourceInfo

URL = "https://whc.unesco.org/en/list/xml/"
FILE = "list.xml"


class Unesco(Source):
    info = SourceInfo(
        id="unesco",
        title="แหล่งมรดกโลก",
        publisher="UNESCO World Heritage Centre",
        homepage="https://whc.unesco.org/en/statesparties/th",
        license="เนื้อหารายชื่อเป็นของ UNESCO World Heritage Centre; ใช้เพื่อระบุแหล่งและพิกัดที่เผยแพร่ในรายชื่อ",
        description="แหล่งมรดกโลกที่รายชื่อ UNESCO ระบุประเทศเป็นประเทศไทย พิกัดคือจุดที่รายชื่อให้มา "
        "ชื่อภาษาไทยมาจากวิกิสนเทศเมื่อมี ไม่อันดับความสำคัญเอง",
        used_for=["สิ่งมหัศจรรย์ประเภทมรดกโลก"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, headers={"User-Agent": "Mozilla/5.0 (compatible; thciv/0.1)"})

    def process(self):
        root = ET.parse(self.raw_dir / FILE).getroot()
        sites = []
        for row in root.findall("row"):
            iso = (row.findtext("iso_code") or "").lower()
            states = row.findtext("states") or ""
            if iso != "th" and "thailand" not in states.lower():
                continue
            pois = []
            for poi in row.findall(".//poi"):
                lat, lon = parse_num(poi.findtext("latitude")), parse_num(poi.findtext("longitude"))
                if lat is not None and lon is not None:
                    pois.append({"lat": lat, "lon": lon})
            if not pois:
                continue
            sites.append({
                "id": row.findtext("id_number"),
                "name_en": row.findtext("site"),
                "category": (row.findtext("category") or "").strip().lower(),
                "date": row.findtext("date_inscribed"),
                "lat": pois[0]["lat"],
                "lon": pois[0]["lon"],
                "n_points": len(pois),
            })
        if len(sites) < 5:
            raise ValueError(f"expected several UNESCO sites in Thailand, parsed {len(sites)}")
        return {"vintage": "UNESCO World Heritage List XML", "_files": [FILE], "sites": sites}
