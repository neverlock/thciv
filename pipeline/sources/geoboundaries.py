"""Province (ADM1) and district (ADM2) outlines from geoBoundaries."""

import json
import math

from ..core.geo import geojson_rings
from ..core.source import Source, SourceInfo

API = "https://www.geoboundaries.org/api/current/gbOpen/THA/{level}/"


def _thin(ring, min_deg=0.015):
    """Drop vertices closer than ~1.5 km. Hexes are 12 km, so this does not move an ownership test."""
    if len(ring) < 8:
        return ring
    out = [ring[0]]
    for p in ring[1:-1]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= min_deg:
            out.append(p)
    out.append(ring[-1])
    return out if len(out) >= 4 else ring


class GeoBoundaries(Source):
    info = SourceInfo(
        id="geoboundaries",
        title="ขอบเขตจังหวัดและอำเภอ",
        publisher="geoBoundaries (William & Mary geoLab) จากข้อมูลเปิดของไทย",
        homepage="https://www.geoboundaries.org/",
        license="Open Data Commons Open Database License 1.0",
        description="รูปหลายเหลี่ยม ADM1 (77 จังหวัด) และ ADM2 (อำเภอ) ของประเทศไทยจาก geoBoundaries gbOpen "
        "ใช้ตัดสินว่าหกเหลี่ยมอยู่จังหวัดและอำเภอใด ชื่อภาษาไทยมาจากวิกิสนเทศ ไม่ได้มาจากไฟล์นี้",
        used_for=["แผ่นดินกับน้ำ", "ขอบจังหวัด", "อำเภอของแต่ละหกเหลี่ยม"],
    )

    def fetch(self, force=False):
        for level in ("ADM1", "ADM2"):
            meta_name = f"{level.lower()}_api.json"
            meta_path = self.download(API.format(level=level), meta_name, force=force)
            meta = json.loads(meta_path.read_text())
            url = meta["gjDownloadURL"]
            self.download(url, f"{level.lower()}.geojson", force=force)

    def _features(self, level):
        return json.loads((self.raw_dir / f"{level}.geojson").read_text())["features"]

    def process(self):
        states = []
        for f in self._features("adm1"):
            p = f["properties"]
            iso = p.get("shapeISO") or ""
            if not iso.startswith("TH-") or not iso[3:].isdigit():
                continue  # Pattaya (TH-S) is not a province
            rings = [_thin(r) for r in geojson_rings(f["geometry"])]
            rings = [r for r in rings if len(r) >= 4]
            if rings:
                states.append({"fips": iso[3:], "iso": iso, "name_en": p.get("shapeName") or iso, "rings": rings})
        counties = []
        for f in self._features("adm2"):
            p = f["properties"]
            rings = [_thin(r) for r in geojson_rings(f["geometry"])]
            rings = [r for r in rings if len(r) >= 4]
            if rings:
                counties.append({"name_en": p.get("shapeName") or "", "iso": p.get("shapeISO") or "", "rings": rings})
        if len(states) != 77:
            raise ValueError(f"expected 77 provinces, got {len(states)}")
        return {
            "vintage": "geoBoundaries gbOpen ประเทศไทย ADM1/ADM2",
            "_files": ["adm1_api.json", "adm1.geojson", "adm2_api.json", "adm2.geojson"],
            "states": states,
            "counties": counties,
        }
