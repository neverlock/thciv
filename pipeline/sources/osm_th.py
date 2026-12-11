"""OpenStreetMap extracts for Thailand via the Overpass API: roads, rail, ports, parks, military.

Geometries and names are as mapped in OSM. There are no traffic counts, tonnage figures or troop numbers.
"""

import json
import urllib.parse

from ..core.source import Source, SourceInfo

ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
AREA = 'area["ISO3166-1"="TH"][admin_level=2]->.th;'
QUERIES = {
    "roads": f'[out:json][timeout:180];{AREA}(way["highway"~"^(motorway|trunk|primary)$"]["ref"](area.th););out tags geom;',
    "rail": f'[out:json][timeout:180];{AREA}(way["railway"="rail"]["service"!~"spur|yard|siding"](area.th););out tags geom;',
    "ports": f'[out:json][timeout:90];{AREA}(node["harbour"="yes"](area.th);way["landuse"="port"](area.th);way["industrial"="port"](area.th);node["seamark:type"="harbour"](area.th);way["seamark:type"="harbour"](area.th););out tags center;',
    "parks": f'[out:json][timeout:120];{AREA}(relation["boundary"="national_park"](area.th);relation["boundary"="protected_area"]["protect_class"="2"](area.th););out tags bb;',
    "military": f'[out:json][timeout:120];{AREA}(way["landuse"="military"]["name"](area.th);node["military"]["name"](area.th);relation["landuse"="military"]["name"](area.th););out tags center;',
}


def _line(el):
    geom = el.get("geometry") or []
    return [(round(p["lon"], 5), round(p["lat"], 5)) for p in geom if "lon" in p and "lat" in p]


def _point(el):
    if "lon" in el and "lat" in el:
        return el["lon"], el["lat"]
    c = el.get("center") or {}
    if "lon" in c:
        return c["lon"], c["lat"]
    b = el.get("bounds")
    if b:
        return (b["minlon"] + b["maxlon"]) / 2, (b["minlat"] + b["maxlat"]) / 2
    return None


def _name(tags):
    return tags.get("name:th") or tags.get("name") or tags.get("ref")


class OsmThailand(Source):
    info = SourceInfo(
        id="osm_th",
        title="ถนน ทางรถไฟ ท่าเรือ อุทยาน และพื้นที่ทหารจาก OpenStreetMap",
        publisher="OpenStreetMap contributors ผ่าน Overpass API",
        homepage="https://www.openstreetmap.org/copyright",
        license="ODbL 1.0",
        description="ทางหลวงที่เป็น motorway, trunk หรือ primary และมีเลขสาย ทางรถไฟสายหลัก "
        "ท่าเรือที่ถูกแท็ก อุทยานแห่งชาติ และพื้นที่ทหารที่มีชื่อ ข้อมูลเป็นสิ่งที่อาสาสมัครวาดไว้ "
        "ไม่มีปริมาณจราจร ปริมาณสินค้า หรือจำนวนกำลังพล จึงไม่ใส่ตัวเลขเหล่านั้น",
        used_for=["ถนนและทางรถไฟบนแผนที่", "ท่าเรือ", "อุทยานแห่งชาติ", "ค่ายทหาร"],
    )

    def fetch(self, force=False):
        for name, query in QUERIES.items():
            last = None
            for endpoint in ENDPOINTS:
                url = endpoint + "?" + urllib.parse.urlencode({"data": query})
                try:
                    self.download(url, f"{name}.json", force=force, headers={"Accept": "application/json"})
                    last = None
                    break
                except Exception as exc:
                    last = exc
                    print(f"    overpass {endpoint} failed for {name}: {exc}")
                    self.discard(f"{name}.json")
            if last is not None:
                raise last

    def _elements(self, name):
        return json.loads((self.raw_dir / f"{name}.json").read_text()).get("elements") or []

    def process(self):
        roads = []
        for el in self._elements("roads"):
            tags = el.get("tags") or {}
            line = _line(el)
            if len(line) < 2:
                continue
            roads.append({"highway": tags.get("highway"), "ref": tags.get("ref"), "name": _name(tags), "line": line})
        rail = []
        for el in self._elements("rail"):
            tags = el.get("tags") or {}
            line = _line(el)
            if len(line) < 2:
                continue
            usage = tags.get("usage") or ""
            rail.append({"name": _name(tags), "usage": usage, "line": line})
        ports = []
        for el in self._elements("ports"):
            tags = el.get("tags") or {}
            pt = _point(el)
            if not pt or not _name(tags):
                continue
            ports.append({"name": _name(tags), "lon": pt[0], "lat": pt[1]})
        parks = []
        for el in self._elements("parks"):
            tags = el.get("tags") or {}
            b = el.get("bounds")
            pt = _point(el)
            if not b or not pt or not _name(tags):
                continue
            # Bounding-box area, km² roughly, for ranking only. Not the official park area.
            dlat = (b["maxlat"] - b["minlat"]) * 111.0
            dlon = (b["maxlon"] - b["minlon"]) * 111.0 * 0.95  # ~13°N
            parks.append({
                "name": _name(tags), "lon": pt[0], "lat": pt[1],
                "bbox_km2": round(abs(dlat * dlon), 1),
                "protect": tags.get("protect_class"),
            })
        military = []
        for el in self._elements("military"):
            tags = el.get("tags") or {}
            pt = _point(el)
            if not pt or not _name(tags):
                continue
            military.append({
                "name": _name(tags),
                "name_en": tags.get("name:en") or tags.get("name"),
                "military": tags.get("military") or tags.get("landuse"),
                "lon": pt[0], "lat": pt[1],
            })
        return {
            "vintage": "OpenStreetMap ผ่าน Overpass (วันที่ดาวน์โหลดอยู่ในแฟ้มที่มา)",
            "_files": [f"{n}.json" for n in QUERIES],
            "roads": roads,
            "rail": rail,
            "ports": ports,
            "parks": parks,
            "military": military,
        }
