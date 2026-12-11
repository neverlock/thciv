"""One row per district (อำเภอ), in world.json order."""

from __future__ import annotations

import json
from pathlib import Path

from .thai_util import pad_geoid
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "world.json", "cod_ps", "cities.json"]
PRODUCES = ["counties.json"]

AGE_CHILD = ("00_04", "05_09", "10_14")
AGE_ELDER = ("60_64", "65_69", "70_74", "75_79", "80Plus")
AGE_MID = {
    "00_04": 2.5, "05_09": 7.5, "10_14": 12.5, "15_19": 17.5, "20_24": 22.5, "25_29": 27.5,
    "30_34": 32.5, "35_39": 37.5, "40_44": 42.5, "45_49": 47.5, "50_54": 52.5, "55_59": 57.5,
    "60_64": 62.5, "65_69": 67.5, "70_74": 72.5, "75_79": 77.5, "80Plus": 85,
}


def _median(age: dict, total: int) -> float | None:
    if not total:
        return None
    half = total / 2
    acc = 0
    for band, mid in AGE_MID.items():
        acc += age.get(band) or 0
        if acc >= half:
            return mid
    return None


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    cod = load_interim("cod_ps")
    cities = json.loads((WEB_DATA / "cities.json").read_text())
    by_geoid = {}
    for d in cod["districts"]:
        if d.get("pcode"):
            by_geoid[pad_geoid(d["pcode"])] = d
    # Area from the same polygons the map used. Matched geoids share the polygon's official code.
    area_of = {}
    # geoboundaries counties were matched in world.py; recompute area by geoid is not stored.
    # Fall back: area of hexes assigned to the district, which is what the map actually shows.
    grid = HexGrid(**world["grid"])
    hex_area = 1.5 * (3 ** 0.5) * grid.radius ** 2
    hex_area_of = {}
    for cell, k in enumerate(world["county"]):
        if k >= 0 and world["owner"][cell] >= 0:
            hex_area_of[k] = hex_area_of.get(k, 0) + hex_area
    # Also try polygon area, keyed later only when we can. Hex area is the mapped land.
    city_of_cell = {}
    for c in cities:
        for cell in c.get("footprint") or []:
            city_of_cell.setdefault(cell, c["id"])
    fields = [
        {"key": "geoid", "label": "รหัส", "format": "text", "unit": "", "higher_is": "neutral", "source": "geoboundaries",
         "description": "รหัสอำเภอ 4 หลักของ COD-PS เติมศูนย์ให้ครบ 5 หลัก รหัสที่ขึ้นต้นด้วย 9 คือรูปที่จับคู่รหัสไม่สำเร็จ"},
        {"key": "name", "label": "อำเภอ", "format": "text", "unit": "", "higher_is": "neutral", "source": "wikidata_names",
         "description": "ชื่อภาษาไทยจากวิกิสนเทศ ถ้าไม่มีใช้ชื่ออังกฤษจาก geoBoundaries"},
        {"key": "state", "label": "จังหวัด", "format": "text", "unit": "", "higher_is": "neutral", "source": "geoboundaries",
         "description": "รหัสจังหวัด 2 หลัก"},
        {"key": "population", "label": "ประชากร", "format": "int", "unit": "คน", "higher_is": "neutral", "source": "cod_ps",
         "description": "ประชากรอำเภอปี 2023 จาก OCHA COD-PS"},
        {"key": "land_km2", "label": "พื้นที่บนแผนที่", "format": "km2", "unit": "ตร.กม.", "higher_is": "neutral", "source": "geoboundaries",
         "description": "พื้นที่หกเหลี่ยมที่เป็นแผ่นดินไทยและมีจุดกึ่งกลางอยู่ในอำเภอนี้ ไม่ใช่พื้นที่ทางการ"},
        {"key": "density", "label": "ความหนาแน่น", "format": "float", "unit": "คน/ตร.กม.", "higher_is": "neutral", "source": "cod_ps",
         "description": "ประชากร COD-PS หารด้วยพื้นที่หกเหลี่ยมบนแผนที่"},
        {"key": "child_share", "label": "สัดส่วนเด็ก", "format": "pct", "unit": "", "higher_is": "neutral", "source": "cod_ps",
         "description": "ประชากรอายุ 0–14 ปี หารด้วยประชากรทั้งหมด"},
        {"key": "elder_share", "label": "สัดส่วนผู้สูงอายุ", "format": "pct", "unit": "", "higher_is": "neutral", "source": "cod_ps",
         "description": "ประชากรอายุ 60 ปีขึ้นไป หารด้วยประชากรทั้งหมด"},
        {"key": "forest", "label": "ป่า", "format": "pct", "unit": "", "higher_is": "neutral", "source": "worldcover",
         "description": "สัดส่วนจุด WorldCover ที่เป็นต้นไม้ เฉลี่ยจากหกเหลี่ยมของอำเภอ"},
        {"key": "crop", "label": "ไร่นา", "format": "pct", "unit": "", "higher_is": "neutral", "source": "worldcover",
         "description": "สัดส่วนจุด WorldCover ที่เป็นพื้นที่เพาะปลูก"},
        {"key": "developed", "label": "เมือง", "format": "pct", "unit": "", "higher_is": "neutral", "source": "worldcover",
         "description": "สัดส่วนจุด WorldCover ที่เป็นสิ่งปลูกสร้าง"},
        {"key": "cbsa", "label": "เมือง", "format": "text", "unit": "", "higher_is": "neutral", "source": "populated_places",
         "description": "รหัสเมืองบนแผนที่ที่มีหกเหลี่ยมนี้ในขอบเขต ถ้ามี"},
        {"key": "cell", "label": "ช่อง", "format": "int", "unit": "", "higher_is": "neutral", "source": "geoboundaries",
         "description": "หกเหลี่ยมตัวแทนของอำเภอ"},
    ]
    cols = [f["key"] for f in fields]
    pct, county, owner = world["pct"], world["county"], world["owner"]
    cover_acc = {}
    for cell, k in enumerate(county):
        if k < 0 or owner[cell] < 0 or not world["cover"][cell]:
            continue
        acc = cover_acc.setdefault(k, {"n": 0, "forest": 0, "crop": 0, "developed": 0})
        acc["n"] += 1
        acc["forest"] += pct["forest"][cell]
        acc["crop"] += pct["crop"][cell]
        acc["developed"] += pct["developed"][cell]
    rep_cell = {}
    for cell, k in enumerate(county):
        if k >= 0 and owner[cell] >= 0 and k not in rep_cell:
            rep_cell[k] = cell
    rows = []
    fips_of = {s["fips"]: s["abbr"] for s in wjson["states"]}
    state_fips = world["states"]
    for i, c in enumerate(wjson["counties"]):
        d = by_geoid.get(c["geoid"])
        pop = d["total"] if d else None
        area = round(hex_area_of.get(i, 0), 1) or None
        density = round(pop / area, 1) if pop and area else None
        child = elder = None
        if d and d["total"]:
            child = round(sum(d["age"].get(b) or 0 for b in AGE_CHILD) / d["total"], 4)
            elder = round(sum(d["age"].get(b) or 0 for b in AGE_ELDER) / d["total"], 4)
        acc = cover_acc.get(i)
        def share(key):
            return round(acc[key] / acc["n"] / 100, 4) if acc and acc["n"] else None
        cell = rep_cell.get(i)
        cbsa = city_of_cell.get(cell) if cell is not None else None
        # Province code of the district: the state fips stored alongside counties in _world is parallel to states,
        # not to counties. Use the owner of the representative cell.
        abbr = fips_of[state_fips[owner[cell]]] if cell is not None else None
        rows.append([c["geoid"], c["name"], abbr, pop, area, density, child, elder, share("forest"), share("crop"), share("developed"), cbsa, cell])
    write_web("counties.json", {
        "vintage": "COD-PS 2023 และ WorldCover 2021",
        "fields": fields,
        "columns": cols,
        "rows": rows,
    })
    _ = _median


def check(web_dir: Path):
    if not (web_dir / "counties.json").exists():
        return [("NOTE", "counties.json missing")]
    doc = json.loads((web_dir / "counties.json").read_text())
    return [("PASS", f"{len(doc['rows'])} districts")]
