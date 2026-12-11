from ..core.geo import bbox_intersects, geojson_lines, geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

# Pinned so the file (and its sha256) cannot change under the same URL.
TAG = "v5.1.2"
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
# Thailand plus the Gulf, the Andaman Sea and a margin into Myanmar, Laos, Cambodia and Malaysia.
BBOX = (95.0, 3.0, 108.0, 23.0)


class NaturalEarth(Source):
    info = SourceInfo(
        id="natural_earth",
        title="Natural Earth 1:50m (ประเทศ ทะเลสาบ แม่น้ำ)",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="สาธารณสมบัติ",
        description="ประเทศเพื่อนบ้าน (พม่า ลาว กัมพูชา มาเลเซีย และประเทศที่ขอบแผนที่) ทะเลสาบใหญ่ และแม่น้ำสายหลัก "
        f"ปักไฟล์ที่ natural-earth-vector {TAG}",
        used_for=["แผ่นดินประเทศเพื่อนบ้าน", "ทะเลสาบ", "แม่น้ำ"],
    )

    FILES = ["ne_50m_admin_0_countries", "ne_50m_lakes", "ne_10m_rivers_lake_centerlines"]

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def _features(self, name):
        return load_geojson(self.raw_dir / self._path(name))

    def process(self):
        countries = []
        for f in self._features("ne_50m_admin_0_countries"):
            if f["properties"].get("ADM0_A3") == "THA":
                continue
            rings = [r for r in geojson_rings(f["geometry"]) if bbox_intersects(r, BBOX)]
            if rings:
                countries.append({"name": f["properties"]["ADMIN"], "rings": rings})
        lakes = []
        for f in self._features("ne_50m_lakes"):
            rings = geojson_rings(f["geometry"])
            if rings and bbox_intersects(rings[0], BBOX):
                lakes.append({"name": f["properties"].get("name"), "rings": rings})
        rivers = []
        for f in self._features("ne_10m_rivers_lake_centerlines"):
            p = f["properties"]
            for line in geojson_lines(f["geometry"]):
                if bbox_intersects(line, BBOX):
                    rivers.append(
                        {"name": p.get("name"), "rank": p.get("scalerank", 10), "featurecla": p.get("featurecla"), "line": line}
                    )
        return {
            "vintage": f"Natural Earth {TAG} (1:50m)",
            "_files": [self._path(n) for n in self.FILES],
            "countries": countries,
            "lakes": lakes,
            "rivers": rivers,
        }
