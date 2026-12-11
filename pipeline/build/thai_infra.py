"""Roads, rail, ports and airports.

Passenger movements are filled only for AOT's six airports. Every other airport
keeps a null count. Icon size follows that count: L at 25 million or more, M at
8 million or more, S below that, and N when the count was not published.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import nearest_land
from .infrastructure import links_of, sample_cells

REQUIRES = ["_world", "world.json", "osm_th", "airports", "aot_passengers"]
PRODUCES = ["infrastructure.json"]


def _keep_road(road) -> bool:
    kind = road.get("highway")
    if kind in {"motorway", "trunk"}:
        return True
    ref = (road.get("ref") or "").split(";")[0].strip()
    return ref.isdigit() and len(ref) <= 3


def _ref(road) -> str | None:
    ref = (road.get("ref") or "").split(";")[0].strip()
    return ref or None


def _links(grid, proj, owner, lines, cls_of_line):
    best = {}
    names = defaultdict(set)
    for line, cls, name in lines:
        pts = [proj(lon, lat) for lon, lat in line]
        for run in sample_cells(grid, pts):
            for a, b in links_of(grid, run):
                if owner[a] == -2 or owner[b] == -2:
                    continue
                if owner[a] < 0 and owner[b] < 0:
                    continue
                if (a, b) not in best or cls < best[(a, b)]:
                    best[(a, b)] = cls
                    names[(a, b)] = set()
                if cls == best[(a, b)] and name:
                    names[(a, b)].add(name)
    out = []
    for pair, cls in sorted(best.items()):
        label = sorted(names[pair], key=lambda s: (len(s), s))[0] if names[pair] else None
        out.append([pair[0], pair[1], cls, label] if label is not None else [pair[0], pair[1], cls])
    return out


def _place(grid, proj, owner, lon, lat):
    x, y = proj(lon, lat)
    cell = grid.cell_at(x, y)
    if cell < 0:
        return None
    if owner[cell] < 0:
        cell = nearest_land(grid, owner, cell, x, y, 0, max_rings=3)
        if cell < 0:
            return None
    return x, y, cell


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    osm = load_interim("osm_th")
    airports = load_interim("airports")["airports"]
    aot = {r["iata"]: r for r in load_interim("aot_passengers")["airports"]}
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**world["projection"])
    owner = world["owner"]
    states = wjson["states"]
    county = world["county"]

    road_lines = []
    for road in osm["roads"]:
        if not _keep_road(road):
            continue
        cls = 0 if road.get("highway") == "motorway" else 1
        road_lines.append((road["line"], cls, _ref(road)))
    rail_lines = []
    for rail in osm["rail"]:
        tier = 0 if (rail.get("usage") or "") in {"", "main"} else 1
        rail_lines.append((rail["line"], tier, rail.get("name")))
    roads = _links(grid, proj, owner, road_lines, None)
    rail = [[a, b, cls] for a, b, cls, *_ in _links(grid, proj, owner, rail_lines, None)]

    def meta(cell):
        st = states[owner[cell]]["abbr"] if owner[cell] >= 0 else None
        geoid = wjson["counties"][county[cell]]["geoid"] if county[cell] >= 0 else None
        return st, geoid

    ports = []
    seen = set()
    for p in osm["ports"]:
        key = p["name"]
        if key in seen:
            continue
        placed = _place(grid, proj, owner, p["lon"], p["lat"])
        if not placed:
            continue
        seen.add(key)
        x, y, cell = placed
        st, geoid = meta(cell)
        ports.append({
            "id": f"p{len(ports)+1:04d}", "name": p["name"], "type": "coastal", "rank": len(ports) + 1,
            "tons": None, "domestic": None, "foreign": None, "imports": None, "exports": None, "year": None,
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid, "cbsa": None, "state": st,
        })
    airs = []
    order = {"large_airport": 0, "medium_airport": 1}
    for a in sorted(airports, key=lambda r: (order.get(r["type"], 9), r["name"] or "")):
        placed = _place(grid, proj, owner, a["lon"], a["lat"])
        if not placed:
            continue
        x, y, cell = placed
        st, geoid = meta(cell)
        code = a.get("iata") or ""
        pax = aot.get(code)
        if pax:
            count = pax["passengers_2025"]
            hub = "L" if count >= 25_000_000 else "M" if count >= 8_000_000 else "S"
            year, prev = 2568, pax["passengers_2024"]
        else:
            count, hub, year, prev = None, "N", None, None
        airs.append({
            "id": code or a["id"], "name": a["name"], "city": a.get("municipality"),
            "hub": hub,
            "enplanements": count, "enplanements_prev": prev, "cargo_lbs": None, "year": year,
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid, "cbsa": None, "state": st,
        })
    write_web("infrastructure.json", {
        "version": 1,
        "vintage": {"roads": "OpenStreetMap", "rail": "OpenStreetMap", "ports": "OpenStreetMap",
                    "airports": "OurAirports และรายงานประจำปี ทอท. 2025"},
        "sources": ["osm_th", "airports", "aot_passengers"],
        "rules": {
            "roads": "ทางหลวง OSM ที่เป็น motorway หรือ trunk หรือ primary ที่มีเลขสายไม่เกิน 3 หลัก "
                     "สุ่มทุก 4 กม. แล้วต่อเป็นเส้นระหว่างจุดกึ่งกลางหกเหลี่ยม ชั้น 0 คือ motorway ชั้น 1 คือสายอื่น ไม่มีปริมาณจราจร",
            "rail": "ทางรถไฟ OSM ที่ไม่ใช่ทางแยกหรือหลา ชั้น 0 คืองานที่ใช้แท็ก usage=main หรือไม่ได้ระบุ ชั้น 1 คือสายอื่น",
            "ports": "จุดและพื้นที่ที่ OSM แท็กเป็นท่าเรือและมีชื่อ ไม่มีตัวเลขปริมาณสินค้า จึงเป็นค่าว่าง",
            "airports": "ตำแหน่งจาก OurAirports เฉพาะขนาดใหญ่และขนาดกลาง "
                        "จำนวนผู้โดยสารใส่เฉพาะ 6 ท่าของ ทอท. จากรายงานประจำปี 2025 "
                        "นิยามคือขาเข้า+ขาออก+ผู้โดยสารผ่าน ปี พ.ศ. 2568 "
                        "ไอคอน L เมื่อผู้โดยสารตั้งแต่ 25 ล้าน M ตั้งแต่ 8 ล้าน S ต่ำกว่านั้น "
                        "ท่าที่ไม่มีในรายงานเป็นชั้น N และจำนวนว่าง",
        },
        "road_classes": [{"id": "motorway", "name": "ทางหลวงพิเศษ"}, {"id": "national", "name": "ทางหลวงแผ่นดิน"}],
        "rail_tiers": [{"id": "main", "name": "สายหลัก"}, {"id": "secondary", "name": "สายรอง"}],
        "hubs": {"L": "ท่าอากาศยานขนาดใหญ่", "M": "ท่าอากาศยานขนาดกลาง", "S": "ท่าอากาศยานขนาดเล็ก", "N": "ท่าอากาศยานอื่น"},
        "roads": roads, "rail": rail, "ports": ports, "airports": airs,
    })


def check(web_dir: Path):
    if not (web_dir / "infrastructure.json").exists():
        return [("NOTE", "infrastructure.json missing")]
    doc = json.loads((web_dir / "infrastructure.json").read_text())
    return [("PASS", f"{len(doc['roads'])} road links, {len(doc['rail'])} rail links, {len(doc['ports'])} ports, {len(doc['airports'])} airports")]
