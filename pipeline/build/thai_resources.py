"""Power plants from the WRI database, placed on the Thai hex grid.

Only plants of at least MIN_MW nameplate capacity are drawn. Smaller plants are left out
and are not counted as zero. There is no open mine-production table in this pipeline,
so mineral resources are not invented.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import nearest_land

REQUIRES = ["_world", "power_plants"]
PRODUCES = ["resources.json"]

MIN_MW = 50
FUEL = {
    "Coal": "coal_plant", "Petcoke": "coal_plant", "Gas": "gas_plant", "Oil": "oil",
    "Hydro": "hydro", "Nuclear": "nuclear", "Solar": "solar", "Wind": "wind",
    "Biomass": "biomass", "Waste": "biomass", "Geothermal": "geothermal", "Storage": "battery",
}
TYPES = [
    ("nuclear", "โรงไฟฟ้านิวเคลียร์", "energy", "☢️", "r-nuclear", "#e8d44d"),
    ("hydro", "โรงไฟฟ้าพลังน้ำ", "energy", "💧", "r-hydro", "#3a80b0"),
    ("coal_plant", "โรงไฟฟ้าถ่านหิน", "energy", "🏭", "r-coal_plant", "#5c5348"),
    ("gas_plant", "โรงไฟฟ้าก๊าซ", "energy", "🔥", "r-gas_plant", "#c9843a"),
    ("oil", "โรงไฟฟ้าน้ำมัน", "energy", "🛢️", "r-oil", "#8a5a2b"),
    ("geothermal", "โรงไฟฟ้าความร้อนใต้พิภพ", "energy", "♨️", "r-geothermal", "#c45a4a"),
    ("wind", "โรงไฟฟ้าลม", "energy", "🌬️", "r-wind", "#8fb8d8"),
    ("solar", "โรงไฟฟ้าแสงอาทิตย์", "energy", "☀️", "r-solar", "#e0b53a"),
    ("biomass", "โรงไฟฟ้าชีวมวล", "energy", "🌿", "r-biomass", "#6e9a3c"),
    ("battery", "ระบบกักเก็บพลังงาน", "energy", "🔋", "r-battery", "#7d8ea3"),
]


def _types_for(used: set[str]) -> list[dict]:
    out = []
    for id_, name, cat, emoji, icon, color in TYPES:
        if id_ not in used:
            continue
        out.append({
            "id": id_, "name": name, "category": cat, "emoji": emoji, "icon": icon, "color": color,
            "unit": "MW", "source": "power_plants",
            "description": f"กำลังการผลิตติดตั้งอย่างน้อย {MIN_MW} เมกะวัตต์ จาก Global Power Plant Database "
                           "นับเฉพาะโรงที่ผ่านเกณฑ์นี้ ไม่ใช่กำลังผลิตทั้งประเทศ ชีวมวลรวมขยะที่ฐานข้อมูลจัดเป็น Waste",
        })
    return out


def build() -> None:
    world = load_interim("_world")
    plants = load_interim("power_plants")["plants"]
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**world["projection"])
    owner = world["owner"]
    # abbr on the map is the province code, same order as world.json states.
    import json as _json
    states = _json.loads((WEB_DATA / "world.json").read_text())["states"]
    items = []
    skipped = Counter()
    for p in plants:
        if p["mw"] < MIN_MW:
            continue
        kind = FUEL.get(p["fuel"])
        if kind is None:
            skipped[p["fuel"]] += 1
            continue
        x, y = proj(p["lon"], p["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0 or owner[cell] < 0:
            if cell < 0:
                skipped["off-map"] += 1
                continue
            snapped = nearest_land(grid, owner, cell, x, y, owner[cell] if owner[cell] >= 0 else 0, max_rings=3)
            if snapped < 0:
                skipped["water"] += 1
                continue
            cell = snapped
        state = states[owner[cell]]["abbr"]
        detail = p["fuel"]
        if p.get("owner"):
            detail += f", {p['owner']}"
        items.append({
            "type": kind, "name": p["name"], "x": round(x, 1), "y": round(y, 1), "cell": cell,
            "value": round(p["mw"]), "detail": detail, "state": state, "cbsa": None,
        })
    if skipped:
        print(f"    skipped fuels/places {dict(skipped)}")
    used = {it["type"] for it in items}
    types = _types_for(used)
    national = {}
    by_state = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for it in items:
        by_state[it["state"]][it["type"]][0] += 1
        by_state[it["state"]][it["type"]][1] += it["value"]
    for t in types:
        count = sum(1 for it in items if it["type"] == t["id"])
        total = sum(it["value"] for it in items if it["type"] == t["id"])
        national[t["id"]] = {"count": count, "value": round(total), "unit": "MW"}
    states_out = {}
    for abbr, kinds in by_state.items():
        states_out[abbr] = {
            k: {"count": v[0], "value": round(v[1]), "unit": "MW"} for k, v in kinds.items()
        }
    write_web("resources.json", {
        "types": types,
        "items": items,
        "summary": {
            "note": f"รวมเฉพาะโรงไฟฟ้าที่มีกำลังติดตั้งตั้งแต่ {MIN_MW} เมกะวัตต์ขึ้นไปในฐานข้อมูล WRI ไม่ใช่กำลังผลิตทั้งประเทศ",
            "national": national,
            "states": states_out,
        },
    })


def check(web_dir: Path):
    if not (web_dir / "resources.json").exists():
        return [("NOTE", "resources.json missing")]
    doc = json.loads((web_dir / "resources.json").read_text())
    return [("PASS", f"{len(doc.get('items') or [])} mapped power plants")]
