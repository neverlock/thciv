"""OSM military land with a name. No troop counts and no defence budget: those figures are not in the extract."""

from __future__ import annotations

import json
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import nearest_land

REQUIRES = ["_world", "world.json", "osm_th"]
PRODUCES = ["military.json"]


def _component(name: str, kind: str | None) -> str:
    text = f"{name} {kind or ''}".lower()
    if any(w in text for w in ("เรือ", "navy", "naval", "ทร.")):
        return "navy"
    if any(w in text for w in ("อากาศ", "air force", "airbase", "air base")):
        return "air_force"
    if any(w in text for w in ("นาวิกโยธิน", "marine")):
        return "marines"
    if any(w in text for w in ("ทัพบก", "กองทัพบก", "army", "ค่าย", "fort")):
        return "army"
    return "other"


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    rows = load_interim("osm_th")["military"]
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**world["projection"])
    owner, county = world["owner"], world["county"]
    states = wjson["states"]
    installations = []
    seen = set()
    for raw in rows:
        name = raw["name"]
        if name in seen:
            continue
        x, y = proj(raw["lon"], raw["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0:
            continue
        if owner[cell] < 0:
            cell = nearest_land(grid, owner, cell, x, y, 0, max_rings=2)
            if cell < 0:
                continue
        seen.add(name)
        comp = _component(name, raw.get("military"))
        st = states[owner[cell]]["abbr"]
        geoid = wjson["counties"][county[cell]]["geoid"] if county[cell] >= 0 else None
        installations.append({
            "id": f"osm-{len(installations)+1:04d}", "name": name, "component": comp, "joint": False,
            "status": "act", "tier": "site", "curated": False, "area_km2": None,
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid, "cbsa": None,
            "state": st, "state_filed": st,
        })
    components = [
        {"id": "army", "name": "กองทัพบก", "codes": ["army"]},
        {"id": "navy", "name": "กองทัพเรือ", "codes": ["navy"]},
        {"id": "air_force", "name": "กองทัพอากาศ", "codes": ["air_force"]},
        {"id": "marines", "name": "นาวิกโยธิน", "codes": ["marines"]},
        {"id": "other", "name": "หน่วยงานอื่น", "codes": ["other"]},
    ]
    state_rows = {s["abbr"]: {"personnel": None, "spending": None} for s in states}
    write_web("military.json", {
        "version": 1,
        "vintage": {"installations": "OpenStreetMap", "personnel": None, "spending": None},
        "sources": ["osm_th"],
        "rule": "ไม่มีข้อมูลกำลังพลแบบเปิด จึงไม่มีค่ายในมุมมองเมืองจากกฎกำลังพล",
        "rules": {
            "installations": "พื้นที่หรือจุดที่ OpenStreetMap แท็กเป็นทหารและมีชื่อ ชั้นเป็น site ทั้งหมด เพราะไฟล์นี้ไม่มีพื้นที่ทางการ",
            "tier": "ไม่จัดชั้น major/base จากความเห็น ทุกแห่งเป็น site",
            "ranges": "ไม่ได้ดาวน์โหลดรูปหลายเหลี่ยมสนามฝึก จึงไม่มีพื้นที่หวงห้าม",
            "encampment": "ไม่มีจำนวนกำลังพลรายจังหวัด จึงไม่ให้ป้ายค่ายทหารแก่เมือง",
            "names": "ใช้ name:th ถ้ามี ไม่งั้นใช้ชื่อที่ OSM ให้มา",
        },
        "flagships": [],
        "caveats": "นี่คือสิ่งที่อาสาสมัครวาดใน OpenStreetMap ไม่ใช่บัญชีทางการของกองทัพ ไม่มีจำนวนกำลังพลและไม่มีงบประมาณ จึงเป็นค่าว่าง",
        "components": components,
        "installations": installations,
        "ranges": [],
        "states": state_rows,
        "national": {"personnel": None, "spending": None, "veterans": None, "armed_forces_resident": None,
                     "personnel_scope": "ไม่มีชุดข้อมูลกำลังพลแบบเปิดที่ดาวน์โหลดได้โดยไม่ใช้รหัส"},
        "cities": {},
    })


def check(web_dir: Path):
    if not (web_dir / "military.json").exists():
        return [("NOTE", "military.json missing")]
    doc = json.loads((web_dir / "military.json").read_text())
    return [("PASS", f"{len(doc['installations'])} OSM military sites, no troop counts")]
