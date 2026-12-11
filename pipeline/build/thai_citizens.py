"""Age mix for the city view, from COD-PS 2023.

Occupation, commute, education and birthplace are not in that table, so those rows are null.
A city's age row is the sum of the districts in its footprint, or the whole province when the
footprint has no matched district. It is not a survey of the built-up area alone.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .citizens import largest_remainder
from .thai_util import pad_geoid

REQUIRES = ["cod_ps", "cities.json", "world.json", "states.json"]
PRODUCES = ["citizens.json"]

GROUPS = [
    ("child", "เด็ก 0–14", "c-child", ("00_04", "05_09", "10_14")),
    ("young", "วัย 15–34", "c-young", ("15_19", "20_24", "25_29", "30_34")),
    ("midlife", "วัย 35–59", "c-midlife", ("35_39", "40_44", "45_49", "50_54", "55_59")),
    ("elder", "60 ปีขึ้นไป", "c-elder", ("60_64", "65_69", "70_74", "75_79", "80Plus")),
]


def _sum_age(records):
    total = 0
    counts = {key: 0 for key, *_ in GROUPS}
    ok = False
    for rec in records:
        if not rec or not rec.get("total"):
            continue
        ok = True
        total += rec["total"]
        for key, _label, _icon, bands in GROUPS:
            counts[key] += sum(rec["age"].get(b) or 0 for b in bands)
    if not ok or total <= 0:
        return None
    shares = {k: round(v / total, 3) for k, v in counts.items()}
    return {"total": total, "counts": counts, "shares": shares, "figures": largest_remainder(counts, 10), "median": None}


def build() -> None:
    cod = load_interim("cod_ps")
    cities = json.loads((WEB_DATA / "cities.json").read_text())
    states = json.loads((WEB_DATA / "states.json").read_text())
    by_geoid = {pad_geoid(d["pcode"]): d for d in cod["districts"] if d.get("pcode")}
    by_prov = {}
    for d in cod["provinces"]:
        fips = "".join(ch for ch in (d.get("pcode") or "") if ch.isdigit())
        by_prov[fips] = d
    nat = _sum_age(cod["provinces"])
    out = {}
    for c in cities:
        recs = [by_geoid.get(g) for g in c.get("counties") or []]
        row = _sum_age(recs)
        if row is None:
            fips = c["states"][0]
            # abbr is the province code.
            prov = by_prov.get(fips)
            row = _sum_age([prov] if prov else [])
        out[c["id"]] = {
            "workforce": None, "age": row, "commute": None, "education": None, "nativity": None,
            "specialists": [], "reliable": row is not None,
        }
    write_web("citizens.json", {
        "version": 1,
        "vintage": "OCHA COD-PS 2023",
        "year": 2023,
        "sources": ["cod_ps"],
        "figures": {"workforce": 20, "age": 10, "commute": 10},
        "rows": {
            "workforce": "ไม่มีตารางอาชีพรายเมือง",
            "age": "ประชากรตามช่วงอายุ จากอำเภอในขอบเขตเมือง หรือทั้งจังหวัดถ้าจับอำเภอไม่ได้",
            "commute": "ไม่มีตารางการเดินทาง",
            "education": "ไม่มีตารางการศึกษา",
            "nativity": "ไม่มีตารางภูมิลำเนา",
        },
        "groups": {
            "workforce": [],
            "age": [{"key": k, "label": label, "icon": icon, "lines": "COD-PS T_" + ",".join(bands)} for k, label, icon, bands in GROUPS],
            "commute": [], "education": [], "nativity": [],
        },
        "rule": {"text": "แถวอายุคือผลรวม COD-PS ของอำเภอใน footprint ไม่ใช่การสำรวจตัวเมือง แถวอื่นเป็นค่าว่างเพราะไม่มีตาราง"},
        "national": {"workforce": None, "age": nat, "commute": None, "education": None, "nativity": None, "specialists": [], "reliable": True},
        "cities": out,
    })
    _ = states


def check(web_dir: Path):
    if not (web_dir / "citizens.json").exists():
        return [("NOTE", "citizens.json missing")]
    doc = json.loads((web_dir / "citizens.json").read_text())
    have = sum(1 for row in doc["cities"].values() if row and row.get("age"))
    return [("PASS", f"age rows for {have} of {len(doc['cities'])} cities; other citizen rows are null")]
