"""UNESCO World Heritage sites, the largest OSM national parks, and universities.

Park area here is the OSM bounding box, not the official area and not a visitor count.
The ten university wonders are the QS World University Rankings 2026 Thailand order.
Every other institution on the thaiall list is on the map at a hex of its named province.
That point is not a campus coordinate.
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

REQUIRES = ["_world", "world.json", "unesco", "wikidata_names", "osm_th", "thai_universities"]
PRODUCES = ["wonders.json"]

PARK_MIN_KM2 = 80
PARK_KEEP = 12


def _cell(grid, proj, owner, lon, lat):
    x, y = proj(lon, lat)
    cell = grid.cell_at(x, y)
    if cell < 0:
        return None
    if owner[cell] < 0:
        cell = nearest_land(grid, owner, cell, x, y, 0, max_rings=4)
        if cell < 0:
            return None
    return x, y, cell


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    sites = load_interim("unesco")["sites"]
    names = load_interim("wikidata_names")["unesco"]
    parks = load_interim("osm_th")["parks"]
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**world["projection"])
    owner, county = world["owner"], world["county"]
    states = wjson["states"]
    wonders = []

    def place(lon, lat, wid, name, kind, rule, rank, metrics, curated=False):
        hit = _cell(grid, proj, owner, lon, lat)
        if not hit:
            print(f"    skip {name}: no land cell")
            return
        x, y, cell = hit
        st = states[owner[cell]]["abbr"]
        geoid = wjson["counties"][county[cell]]["geoid"] if county[cell] >= 0 else None
        wonders.append({
            "id": wid, "name": name, "short": name, "kind": kind, "rule": rule, "rank": rank,
            "metrics": metrics, "x": round(x, 1), "y": round(y, 1), "cell": cell, "cells": [cell],
            "county": geoid, "cbsa": None, "state": st, "curated": curated,
        })

    for i, s in enumerate(sorted(sites, key=lambda r: int(r["id"])), 1):
        label = (names.get(s["id"]) or {}).get("th") or s["name_en"]
        kind = "natural" if "natural" in (s.get("category") or "") else "landmark"
        place(s["lon"], s["lat"], f"unesco-{s['id']}", label, kind, "unesco", i,
              {"year": int(s["date"][:4]) if (s.get("date") or "")[:4].isdigit() else None,
               "category": s.get("category") or None, "name_en": s["name_en"]}, curated=False)
    ranked = sorted((p for p in parks if (p.get("bbox_km2") or 0) >= PARK_MIN_KM2), key=lambda p: -p["bbox_km2"])
    for i, p in enumerate(ranked[:PARK_KEEP], 1):
        place(p["lon"], p["lat"], f"park-{i:02d}", p["name"], "natural", "national_park", i,
              {"area_bbox_km2": p["bbox_km2"], "visits": None}, curated=False)

    unis = load_interim("thai_universities")
    by_name = {}
    for i, s in enumerate(states):
        by_name[s["name"].replace("ฎ", "ฏ").replace(" ", "")] = i
    groups = defaultdict(list)
    for cell, own in enumerate(owner):
        if own >= 0:
            groups[own].append(cell)

    def cell_xy(cell):
        return grid.center(*grid.col_row(cell))

    ordered = {}
    for prov, group in groups.items():
        pts = [cell_xy(c) for c in group]
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        group.sort(key=lambda c: (cell_xy(c)[0] - mx) ** 2 + (cell_xy(c)[1] - my) ** 2)
        ordered[prov] = group
    cursor = {}

    def take(prov):
        group = ordered[prov]
        k = cursor.get(prov, 0)
        cursor[prov] = k + 1
        cell = group[k % len(group)]
        x, y = cell_xy(cell)
        return x, y, cell

    def prov_index(name):
        return by_name.get((name or "").replace("ฎ", "ฏ").replace(" ", ""))

    def place_xy(x, y, cell, wid, name, kind, rule, rank, metrics):
        st = states[owner[cell]]["abbr"]
        geoid = wjson["counties"][county[cell]]["geoid"] if county[cell] >= 0 else None
        wonders.append({
            "id": wid, "name": name, "short": name, "kind": kind, "rule": rule, "rank": rank,
            "metrics": metrics, "x": round(x, 1), "y": round(y, 1), "cell": cell, "cells": [cell],
            "county": geoid, "cbsa": None, "state": st, "curated": False,
        })

    ranked_names = set()
    for row in unis["ranking"]:
        prov = prov_index(row["province"])
        if prov is None:
            raise SystemExit(f"QS university {row['name']} province {row['province']} is not on the map")
        x, y, cell = take(prov)
        ranked_names.add(row["list_name"])
        place_xy(x, y, cell, f"uni-{row['rank']:02d}", row["name"], "university", "research_university", row["rank"],
                 {"qs_world": row["world_rank"], "year": 2026, "province": row["province"],
                  "list_name": row["list_name"], "enrollment": None, "rd_usd": None})
    skipped = []
    listed = 0
    for n, inst in enumerate(unis["institutions"], 1):
        if inst["name"] in ranked_names:
            continue
        prov = prov_index(inst["province"])
        if prov is None:
            skipped.append(inst["name"])
            continue
        x, y, cell = take(prov)
        listed += 1
        place_xy(x, y, cell, f"campus-{n:03d}", inst["name"], "university", "university_list", None,
                 {"province": inst["province"], "qs_world": None, "enrollment": None})
    if skipped:
        print(f"    {len(skipped)} institutions skipped, province not on the map: {skipped[:8]}")
    print(f"    {len(unis['ranking'])} university wonders, {listed} other institutions")

    write_web("wonders.json", {
        "version": 1,
        "vintage": {
            "unesco": "UNESCO World Heritage List",
            "parks": "OpenStreetMap",
            "universities": "thaiall.com และ QS World University Rankings 2026",
        },
        "sources": ["unesco", "wikidata_names", "osm_th", "thai_universities"],
        "rules": [
            {"id": "unesco", "kind": "landmark", "kinds": ["landmark", "natural", "monument"],
             "text": "แหล่งมรดกโลกทุกแห่งที่ UNESCO ระบุว่าอยู่ในประเทศไทย ชื่อภาษาไทยจากวิกิสนเทศเมื่อมี"},
            {"id": "national_park", "kind": "natural", "kinds": ["natural"],
             "text": f"อุทยานแห่งชาติ {PARK_KEEP} แห่งที่กรอบขอบเขตใน OpenStreetMap กว้างที่สุด และกว้างอย่างน้อย {PARK_MIN_KM2} ตร.กม. "
                     "พื้นที่นี้เป็นกรอบ ไม่ใช่พื้นที่ทางการ และไม่มีสถิติผู้เยี่ยมชมในไฟล์นี้"},
            {"id": "research_university", "kind": "university", "kinds": ["university"],
             "text": "10 มหาวิทยาลัยแรกของไทยใน QS World University Rankings 2026 "
                     "ตามตารางหอสมุดคณะวิทยาศาสตร์ มหาวิทยาลัยมหิดล "
                     "เรียงอันดับโลกจากน้อยไปมาก ถ้าช่วงอันดับเท่ากันใช้ลำดับในตารางนั้น "
                     "จุดคือหกเหลี่ยมในจังหวัดที่รายชื่อ thaiall.com ระบุ ไม่ใช่พิกัดวิทยาเขต"},
            {"id": "university_list", "kind": "university", "kinds": ["university"],
             "text": "สถาบันที่เหลือในรายชื่อ 390 แห่งของ thaiall.com "
                     "จุดคือหกเหลี่ยมในจังหวัดของรายชื่อ ไม่มีจำนวนนักศึกษาในรายชื่อนั้น จึงไม่จัดอันดับ"},
        ],
        "national": {"park_visits": None, "note": "ไม่มีตารางผู้เยี่ยมชมอุทยานที่ดาวน์โหลดได้โดยไม่ใช้รหัส"},
        "wonders": wonders,
    })


def check(web_dir: Path):
    if not (web_dir / "wonders.json").exists():
        return [("NOTE", "wonders.json missing")]
    doc = json.loads((web_dir / "wonders.json").read_text())
    return [("PASS", f"{len(doc['wonders'])} wonders")]
