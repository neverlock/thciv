"""Hex lenses. District values are uniform across a district's hexes; province values across a province."""

from __future__ import annotations

import json
from pathlib import Path

from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "world.json", "counties.json", "states.json", "nso_lfs", "nso_ses"]
PRODUCES = ["lenses.json"]

RAMPS = {
    "people": ["#1c1408", "#6b3a1f", "#c9843a", "#f3d7a1"],
    "money": ["#1b1408", "#6e5420", "#e0b53a", "#f8efc8"],
    "land": ["#14210e", "#3d6b2e", "#8fb04e", "#e4f0c8"],
    "neutral": ["#101820", "#2c4a6e", "#7aa2c4", "#e7f2fa"],
}


def _domain(values, log=False):
    xs = [v for v in values if isinstance(v, (int, float)) and (v > 0 if log else True)]
    if not xs:
        return [1, 2] if log else [0, 1]
    xs.sort()
    def at(p):
        return xs[min(len(xs) - 1, max(0, int(round((len(xs) - 1) * p))))]
    lo, hi = at(0.02), at(0.98)
    if lo >= hi:
        hi = lo + (1 if lo == 0 else abs(lo) * 0.01 + 1)
    if log and lo <= 0:
        lo = min(v for v in xs if v > 0)
    return [lo, hi]


def _lens(id_, group, name, icon, emoji, unit, fmt, scale, higher, source, description, values, note, ramp):
    return {
        "id": id_, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit,
        "format": fmt, "scale": scale, "domain": _domain(values, log=scale == "log"), "ramp": ramp,
        "higher_is": higher, "source": source, "description": description, "values": values, "note": note,
    }


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    counties = json.loads((WEB_DATA / "counties.json").read_text())
    states = json.loads((WEB_DATA / "states.json").read_text())
    n = world["grid"]["cols"] * world["grid"]["rows"]
    owner, county = world["owner"], world["county"]
    col = {k: i for i, k in enumerate(counties["columns"])}
    rows = counties["rows"]

    def col_at(cell, key):
        k = county[cell]
        if k < 0:
            return None
        return rows[k][col[key]]

    def spread_district(key):
        out = [None] * n
        for i in range(n):
            if owner[i] < 0:
                continue
            out[i] = col_at(i, key)
        return out

    gpp = [None] * n
    growth = [None] * n
    unemployment = [None] * n
    for i in range(n):
        if owner[i] < 0:
            continue
        st = states[owner[i]]
        gpp[i] = st.get("gpp_per_capita")
        growth[i] = st.get("growth")
        unemployment[i] = st.get("unemployment")
    lfs = load_interim("nso_lfs")["provinces"]
    income_table = load_interim("nso_ses")["provinces"]

    def folded(table, name):
        if name in table:
            return table[name]
        key = name.replace("ฎ", "ฏ").replace(" ", "")
        for label, value in table.items():
            if label.replace("ฎ", "ฏ").replace(" ", "") == key:
                return value
        return None

    income = [None] * n
    higher = [None] * n
    for i in range(n):
        if owner[i] < 0:
            continue
        name = states[owner[i]]["name"]
        pay = folded(income_table, name)
        if pay is None:
            raise SystemExit(f"household income has no row for {name}")
        income[i] = pay
        row = folded(lfs, name)
        if not row or not row.get("pop15") or row.get("higher") is None:
            higher[i] = None
        else:
            higher[i] = row["higher"] / row["pop15"]
    elev = [wjson["elev"][i] if owner[i] >= 0 else None for i in range(n)]
    forest = [None if owner[i] < 0 or not wjson["cover"][i] else wjson["pct"]["forest"][i] / 100 for i in range(n)]
    crop = [None if owner[i] < 0 or not wjson["cover"][i] else wjson["pct"]["crop"][i] / 100 for i in range(n)]
    developed = [None if owner[i] < 0 or not wjson["cover"][i] else wjson["pct"]["developed"][i] / 100 for i in range(n)]
    note_dist = "ค่าเดียวกันทุกหกเหลี่ยมในอำเภอ เพราะตารางเป็นรายอำเภอ ไม่ใช่สำมะโนรายช่อง"
    note_prov = "ค่าเดียวกันทุกหกเหลี่ยมในจังหวัด เพราะตาราง สศช. เป็นรายจังหวัด"
    lenses = [
        _lens("density", "people", "ความหนาแน่น", "l-people", "👥", "คน/ตร.กม.", "float", "log", "neutral", "cod_ps",
              "ประชากรอำเภอปี 2023 หารด้วยพื้นที่หกเหลี่ยมของอำเภอบนแผนที่", spread_district("density"), note_dist, RAMPS["people"]),
        _lens("children", "people", "เด็ก 0–14 ปี", "l-people", "🧒", "สัดส่วน", "pct", "linear", "neutral", "cod_ps",
              "สัดส่วนประชากรอายุ 0–14 ปี จาก COD-PS", spread_district("child_share"), note_dist, RAMPS["people"]),
        _lens("elderly", "people", "อายุ 60 ปีขึ้นไป", "l-people", "🧓", "สัดส่วน", "pct", "linear", "neutral", "cod_ps",
              "สัดส่วนประชากรอายุ 60 ปีขึ้นไป จาก COD-PS", spread_district("elder_share"), note_dist, RAMPS["neutral"]),
        _lens("gpp_pc", "prosperity", "ผลิตภัณฑ์ต่อหัว", "l-income", "🪙", "บาท/คน/ปี", "thb", "log", "neutral", "nesdc_gpp_sectors",
              "ผลิตภัณฑ์จังหวัดต่อหัว ปี 2024p (พ.ศ. 2567) ที่ สศช. เผยแพร่ ไม่ใช่รายได้ครัวเรือน", gpp, note_prov, RAMPS["money"]),
        _lens("income", "prosperity", "รายได้ครัวเรือน", "l-income", "🏠", "บาท/เดือน", "thb", "log", "good", "nso_ses",
              "รายได้เฉลี่ยต่อเดือนต่อครัวเรือน พ.ศ. 2566 จากการสำรวจภาวะเศรษฐกิจและสังคมของครัวเรือน", income,
              "เป็นค่าเฉลี่ยของครัวเรือน ไม่ใช่รายได้ต่อหัวและไม่ใช่ผลิตภัณฑ์จังหวัด ตารางนี้ไม่มีรายจ่ายหรือหนี้", RAMPS["money"]),
        _lens("unemployment", "people", "ว่างงาน", "l-people", "📉", "สัดส่วน", "pct", "linear", "bad", "nso_lfs",
              "อัตราว่างงานไตรมาส 4 พ.ศ. 2568 จากสำรวจภาวะการทำงานของประชากร รายงานเป็นร้อยละ เก็บเป็นสัดส่วน", unemployment,
              "จังหวัดที่รายงานเขียน n.a. เป็นค่าว่าง ไม่ใส่ 0", RAMPS["neutral"]),
        _lens("higher_ed", "people", "อุดมศึกษา", "l-people", "🎓", "สัดส่วน", "pct", "linear", "good", "nso_lfs",
              "ผู้จบอุดมศึกษาต่อประชากรอายุ 15 ปีขึ้นไป ไตรมาส 4 พ.ศ. 2568 ไม่ใช่จำนวนนักเรียนของกระทรวงศึกษาธิการ", higher,
              "สถิติการศึกษา 2568 ไม่มีตารางรายจังหวัด มีแต่ยอดประเทศและกรุงเทพมหานครกับส่วนภูมิภาครวม จึงใช้ตารางการศึกษานี้เป็นเลนส์", RAMPS["people"]),
        _lens("growth", "people", "การเพิ่มของประชากร", "l-growth", "📈", "สัดส่วน", "float", "linear", "neutral", "nesdc_gpp_sectors",
              "ประชากรจังหวัดปี 2024p เทียบกับ 2022r จากสมุดงานผลิตภัณฑ์จังหวัดชุดเดียวกัน", growth,
              "เป็นประชากรในตาราง สศช. ไม่ใช่ทะเบียนราษฎร์รายเดือน", RAMPS["neutral"]),
        _lens("forest", "land", "ป่า", "l-forest", "🌲", "สัดส่วน", "pct", "linear", "good", "worldcover",
              "สัดส่วนจุด WorldCover ที่เป็นต้นไม้ในหกเหลี่ยม", forest, "WorldCover มีชั้นต้นไม้ชั้นเดียว", RAMPS["land"]),
        _lens("crop", "land", "ไร่นา", "l-crop", "🌾", "สัดส่วน", "pct", "linear", "neutral", "worldcover",
              "สัดส่วนจุด WorldCover ที่เป็นพื้นที่เพาะปลูก", crop, None, RAMPS["land"]),
        _lens("developed", "land", "เมือง", "l-city", "🏙️", "สัดส่วน", "pct", "linear", "neutral", "worldcover",
              "สัดส่วนจุด WorldCover ที่เป็นสิ่งปลูกสร้าง", developed, None, RAMPS["neutral"]),
        _lens("elevation", "land", "ความสูง", "l-land", "⛰️", "เมตร", "int", "linear", "neutral", "etopo",
              "ความสูงเฉลี่ยของจุด ETOPO1 บนบกในหกเหลี่ยม", elev, None, RAMPS["neutral"]),
    ]
    write_web("lenses.json", {
        "vintage": "COD-PS 2023, สศช. 2024p, สำรวจแรงงาน 2568, สำรวจครัวเรือน 2566, WorldCover 2021, ETOPO1",
        "groups": [
            {"id": "people", "name": "คน"},
            {"id": "prosperity", "name": "เศรษฐกิจ"},
            {"id": "land", "name": "แผ่นดิน"},
        ],
        "lenses": lenses,
    })


def check(web_dir: Path):
    if not (web_dir / "lenses.json").exists():
        return [("NOTE", "lenses.json missing")]
    doc = json.loads((web_dir / "lenses.json").read_text())
    return [("PASS", f"{len(doc['lenses'])} lenses")]
