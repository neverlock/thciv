"""Natural Earth populated places, Thailand only. Population is Natural Earth's compiled pop_max."""

import json

from ..core.source import Source, SourceInfo

TAG = "v5.1.2"
URL = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson/ne_10m_populated_places.geojson"
FILE = f"{TAG}/ne_10m_populated_places.geojson"


class PopulatedPlaces(Source):
    info = SourceInfo(
        id="populated_places",
        title="เมืองจาก Natural Earth 1:10m",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="สาธารณสมบัติ",
        description=f"ที่ตั้งเมืองและ pop_max ของ Natural Earth {TAG} คัดเฉพาะประเทศไทย "
        "pop_max เป็นค่าประชากรที่ Natural Earth รวบรวม ไม่ใช่ทะเบียนราษฎร์ "
        "ตัวเลขเศรษฐกิจของจังหวัดไม่ได้ถูกย้ายมาใส่เมือง ยกเว้นกรุงเทพมหานครซึ่งเป็นทั้งจังหวัดและเมืองหลวง",
        used_for=["ตำแหน่งเมืองบนแผนที่", "ประชากรของเมืองที่ไม่ใช่ทั้งจังหวัด"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        data = json.loads((self.raw_dir / FILE).read_text())
        places = []
        for f in data["features"]:
            p = f["properties"]
            if p.get("ADM0_A3") != "THA" and p.get("ISO_A2") != "TH":
                continue
            lon, lat = f["geometry"]["coordinates"][:2]
            places.append({
                "name_en": p.get("NAME") or p.get("name"),
                "name_alt": p.get("NAMEALT") or p.get("NAMEASCII"),
                "name_th": p.get("NAME_TH") or p.get("name_th"),
                "adm1": p.get("ADM1NAME"),
                "feature": p.get("FEATURECLA"),
                "pop": p.get("POP_MAX"),
                "lon": lon,
                "lat": lat,
            })
        places.sort(key=lambda r: -(r["pop"] or 0))
        return {
            "vintage": f"Natural Earth {TAG} populated places",
            "_files": [FILE],
            "places": places,
        }
