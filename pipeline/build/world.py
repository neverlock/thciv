"""Hex map of Thailand: provinces, districts, relief, land cover, rivers.

Also saves interim "_world" so the other builders share one grid.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web
from .district_names import thai_district
from .thai_util import norm_name, pad_geoid, synthetic_geoid

REQUIRES = ["geoboundaries", "wikidata_names", "cod_ps", "natural_earth", "etopo", "worldcover"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = 12.0
MARGIN_KM = 100.0

# Cell owner codes (besides state index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanac read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
COAST_DEPTH_M = -200
WATER_TABLE = [
    {"id": LAND, "name": "แผ่นดิน", "rule": "อย่างน้อย 4 ใน 7 จุดตัวอย่างตกในรูปจังหวัดหรือประเทศเพื่อนบ้าน เว้นแต่จุดกลางเป็นทะเลและค่าเฉลี่ย ETOPO1 อยู่ที่หรือต่ำกว่าระดับน้ำทะเล"},
    {"id": OCEAN, "name": "ทะเล", "color": "#1b4266", "rule": "ทะเลลึกกว่า 200 ม. และไม่ติดแผ่นดิน"},
    {"id": COAST, "name": "ชายฝั่ง", "color": "#2d6d97", "rule": "ทะเลที่ติดแผ่นดิน หรือตื้นกว่า 200 ม."},
    {"id": LAKE, "name": "ทะเลสาบ", "color": "#3a80b0", "rule": "หกเหลี่ยมน้ำที่จุดตัวอย่างส่วนใหญ่ตกในทะเลสาบ Natural Earth หรืออยู่เหนือระดับน้ำทะเล"},
]
WATER_NOTE = (
    "เส้นจังหวัดจาก geoBoundaries กับเส้นประเทศและทะเลสาบจาก Natural Earth 1:50m ไม่ชนกันพอดี "
    "หกเหลี่ยมทะเลที่ค่าเฉลี่ย ETOPO1 สูงกว่าระดับน้ำทะเลจะถูกปรับเป็นแผ่นดินเมื่อมีเพื่อนบ้านเป็นแผ่นดินอย่างน้อย 4 ช่อง "
    "หรือเมื่อชนทั้งแผ่นดินไทยและประเทศเพื่อนบ้าน อ่าวน้ำขึ้นน้ำลงยังเป็นน้ำถ้าจุดกลางเป็นทะเล "
    "ความสูงของหกเหลี่ยมทะเลคือความลึกเฉลี่ยของจุด ETOPO1 ที่ต่ำกว่าระดับน้ำทะเล"
)

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -100  # ETOPO samples below this inside a land hex are treated as sea floor
RELIEF_TABLE = [
    {"id": FLAT, "name": "ราบ", "rule": "ส่วนเบี่ยงเบนมาตรฐานของความสูงในหกเหลี่ยมต่ำกว่า 40 ม."},
    {"id": HILLS, "name": "เนิน", "rule": "ส่วนเบี่ยงเบนมาตรฐาน ≥ 40 ม."},
    {"id": MOUNTAINS, "name": "ภูเขา", "rule": "ส่วนเบี่ยงเบนมาตรฐาน ≥ 160 ม. หรือความสูงเฉลี่ย ≥ 600 ม."},
    {"id": PEAKS, "name": "ยอดเขา", "rule": "ความสูงเฉลี่ย ≥ 1,200 ม. เกณฑ์นี้ตั้งใหม่ให้เข้ากับภูมิประเทศไทย ดอยอินทนนท์สูง 2,565 ม. เกณฑ์เดิมของสหรัฐ (ยอดเขาที่ค่าเฉลี่ย 2,700 ม.) จะทำให้ทั้งประเทศเป็นที่ราบ"},
]
RELIEF_NOTE = (
    "จากจุด ETOPO1 ห่างกัน ~3.7 กม. ใช้จุดที่สูงอย่างน้อย −100 ม. เพื่อไม่ให้อ่าวและพื้นทะเลไปดึงค่า "
    "หกเหลี่ยมน้ำเป็นที่ราบเสมอ เกณฑ์เป็นทางแผนที่ ไม่ใช่นิยามทางธรณีวิทยา"
)

URBAN_MIN_PCT = 30
# id, key, name, colour, WorldCover characters, rule. Ids are fixed by the data contract.
# WorldCover has one tree class, so forest is drawn as mixed. It has no pasture class, so pasture stays 0.
COVER = [
    (1, "forest_deciduous", "ป่าผลัดใบ", "#4f7a35", "", "WorldCover ไม่แยกป่าผลัดใบ จึงไม่ใช้ชั้นนี้"),
    (2, "forest_evergreen", "ป่าดิบ", "#2f5a3a", "", "WorldCover ไม่แยกป่าดิบ จึงไม่ใช้ชั้นนี้"),
    (3, "forest_mixed", "ป่า", "#43703f", "t", "ต้นไม้ (WorldCover 10) เป็นกลุ่มใหญ่สุด แสดงเป็นป่า เพราะแหล่งข้อมูลมีชั้นต้นไม้ชั้นเดียว"),
    (4, "scrub", "ไม้พุ่ม", "#c9b07a", "s", "ไม้พุ่ม (20) เป็นกลุ่มใหญ่สุด"),
    (5, "grassland", "ทุ่งหญ้า", "#a9b35a", "gl", "ทุ่งหญ้า (30) หรือมอส (100) เป็นกลุ่มใหญ่สุด"),
    (6, "pasture", "ทุ่งเลี้ยงสัตว์", "#8fb04e", "", "WorldCover ไม่มีชั้นทุ่งเลี้ยงสัตว์ สัดส่วนนี้จึงเป็น 0 ไม่ใช่ค่าที่ขาด"),
    (7, "cropland", "ไร่นา", "#c2b84e", "c", "พื้นที่เพาะปลูก (40) เป็นกลุ่มใหญ่สุด"),
    (8, "wetland", "พื้นที่ชุ่มน้ำ", "#4f8a6e", "fm", "พื้นที่ชุ่มน้ำ (90) รวมป่าชายเลน (95) เป็นกลุ่มใหญ่สุด"),
    (9, "urban", "เมือง", "#8a8378", "u", f"สิ่งปลูกสร้าง (50) ≥ {URBAN_MIN_PCT}% ของจุดบนบก"),
    (10, "barren", "ดินโล่ง", "#bfae95", "b", "ดินโล่ง (60) เป็นกลุ่มใหญ่สุด"),
    (11, "ice", "หิมะ", "#e8eef2", "i", "หิมะถาวร (70) เป็นกลุ่มใหญ่สุด แทบไม่เกิดในประเทศไทย"),
]
COVER_NOTE = (
    "จาก ESA WorldCover 2021 ภาพรวมประมาณ 600 ม. สุ่มทุก 2 กม. ในหกเหลี่ยมที่เป็นแผ่นดินไทย "
    "น้ำและจุดไม่มีข้อมูลไม่ถูกนับ สัดส่วนปัดเป็นจำนวนเต็ม เมืองใช้เกณฑ์สัดส่วนสิ่งปลูกสร้างหลังปัด "
    "ประเทศเพื่อนบ้านไม่มีภาพนี้ จึงเป็นสิ่งปกคลุม 0 WorldCover ไม่มีชั้นทุ่งเลี้ยงสัตว์และไม่แยกชนิดป่า"
)
WC_GROUPS = {"forest": "t", "scrub": "s", "grassland": "gl", "cropland": "c", "wetland": "fm", "barren": "b", "ice": "i"}
WC_GROUP_ID = {"forest": 3, "scrub": 4, "grassland": 5, "cropland": 7, "wetland": 8, "barren": 10, "ice": 11}
URBAN_ID = 9
WC_PCT = {"forest": "t", "crop": "c", "pasture": "", "grass": "gl", "shrub": "s", "wetland": "fm", "developed": "u"}
COVER_STEP_KM = 2.0


def classify_relief(mean: float, std: float) -> int:
    """Cartographic relief for Thailand. The US cutoffs would leave the north looking flat."""
    if mean >= 1200:
        return PEAKS
    if std >= 160 or mean >= 600:
        return MOUNTAINS
    if std >= 40:
        return HILLS
    return FLAT


def is_valley_floor(samples: list) -> bool:
    """True when the lower 60% of a hex's land samples is flat lowland (within 60 m, under 400 m): the hex is mostly
    valley floor even if a range at its edge makes the whole hex's spread look hilly or mountainous."""
    if len(samples) < 6:
        return False
    v = sorted(samples)
    lo = v[: max(3, int(len(v) * 0.6))]
    return lo[-1] < 400 and lo[-1] - lo[0] < 60


def dominant_cover(counts: Counter, land: int) -> int:
    """Cover id from WorldCover character counts. `land` excludes water and nodata."""
    if not land:
        return 0
    if round(100 * counts["u"] / land) >= URBAN_MIN_PCT:
        return URBAN_ID
    best, best_n = None, 0
    for g, chars in WC_GROUPS.items():
        n = sum(counts[c] for c in chars)
        if n > best_n:
            best, best_n = g, n
    if best is None:
        return 0
    return WC_GROUP_ID[best]


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 2.0) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.5) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        for a in range(len(lines)):
            for b in range(len(lines)):
                if a == b or not lines[a] or not lines[b]:
                    continue
                la, lb = lines[a], lines[b]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def hex_lattice(radius: float, step: float) -> list[tuple[float, float]]:
    """Offsets of a square lattice (spacing `step`) that fall inside a pointy-top hex."""
    half_w = SQRT3 / 2 * radius
    n = int(radius // step) + 1
    out = []
    for iy in range(-n, n + 1):
        for ix in range(-n, n + 1):
            x, y = (ix + 0.5) * step, (iy + 0.5) * step
            if abs(x) <= half_w and abs(y) <= radius - abs(x) / SQRT3:
                out.append((x, y))
    return out


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]


def _centroid(rings):
    ring = max(rings, key=len)
    n = len(ring)
    return sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n


def _match_district(name_en, pool, used):
    key = norm_name(name_en)
    exact = [d for d in pool if d["pcode"] not in used and norm_name(d["name_en"]) == key]
    if len(exact) == 1:
        return exact[0]
    loose = [d for d in pool if d["pcode"] not in used and key and (key in norm_name(d["name_en"]) or norm_name(d["name_en"]) in key)]
    if len(loose) == 1:
        return loose[0]
    return exact[0] if len(exact) > 1 else None


def build() -> None:
    bounds = load_interim("geoboundaries")
    names = load_interim("wikidata_names")
    cod = load_interim("cod_ps")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    wc = load_interim("worldcover")

    prov_th = names["provinces"]
    states = []
    for s in bounds["states"]:
        label = (prov_th.get(s["iso"]) or {}).get("th") or s["name_en"]
        states.append({**s, "abbr": s["fips"], "name": label})
    states.sort(key=lambda s: int(s["fips"]))

    probe = MapProjection(0, 0, 0)
    xs, ys = [], []
    for s in states:
        for ring in s["rings"]:
            for lon, lat in ring:
                x, y = probe._albers(lon, lat)
                xs.append(x)
                ys.append(y)
    proj = MapProjection(min(xs), max(ys), MARGIN_KM)
    width = max(xs) - min(xs) + 2 * MARGIN_KM
    height = max(ys) - min(ys) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    grid {grid.cols}×{grid.rows} = {grid.size} hexes of {HEX_RADIUS_KM:g} km")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states])
    by_prov = {}
    for d in cod["districts"]:
        fips = "".join(ch for ch in (d.get("adm1_pcode") or "") if ch.isdigit())
        by_prov.setdefault(fips, []).append(d)
    used_codes = set()
    synth_n = {}
    unmatched = []
    counties = []
    for raw in bounds["counties"]:
        lon, lat = _centroid(raw["rings"])
        x, y = proj(lon, lat)
        si = state_idx.locate(x, y)
        if si < 0:
            # A coastal district's vertex average can fall in the sea; try ring vertices.
            for lon2, lat2 in raw["rings"][0][:: max(1, len(raw["rings"][0]) // 12)]:
                si = state_idx.locate(*proj(lon2, lat2))
                if si >= 0:
                    break
        if si < 0:
            unmatched.append(raw["name_en"])
            continue
        fips = states[si]["fips"]
        hit = _match_district(raw["name_en"], by_prov.get(fips, []), used_codes)
        if hit is None:
            synth_n[fips] = synth_n.get(fips, 0) + 1
            geoid = synthetic_geoid(fips, synth_n[fips])
            thai = thai_district(names["districts"], raw["name_en"]) or raw["name_en"]
            unmatched.append(raw["name_en"])
        else:
            used_codes.add(hit["pcode"])
            geoid = pad_geoid(hit["pcode"])
            thai = thai_district(names["districts"], hit["name_en"], raw["name_en"]) or raw["name_en"]
        counties.append({"geoid": geoid, "name": thai, "state_fips": fips, "rings": raw["rings"], "matched": hit is not None})
    counties.sort(key=lambda c: c["geoid"])
    print(f"    {len(counties)} districts, {sum(1 for c in counties if not c['matched'])} without a COD-PS code")
    if unmatched[:8]:
        print(f"    unmatched sample: {unmatched[:8]}")

    foreign_idx = ShapeIndex([shape(c["rings"]) for c in ne["countries"]], cell_km=200)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]])
    county_idx = ShapeIndex([shape(c["rings"]) for c in counties], cell_km=40)

    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    samples_land = [[] for _ in range(grid.size)]
    below_sea = [0] * grid.size
    below_sum = [0.0] * grid.size
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M:
            samples_land[i].append(alt)

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    offsets = [(0.0, 0.0)] + [
        (0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)), 0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            us = [k for k in land if k >= 0]
            n_foreign = len(land) - len(us)
            if len(us) > n_foreign or (len(us) == n_foreign and kinds[0] != FOREIGN):
                owner[i] = majority(us, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            above_sea = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above_sea or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN

    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} sliver water hexes turned into land")

    county = [-1] * grid.size
    county_samples: list[list[int]] = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            cx, cy = grid.center(*grid.col_row(i))
            county_samples[i] = [county_idx.locate(cx + dx, cy + dy) for dx, dy in offsets]
    borrowed = 0
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
                borrowed += 1
    county_state = [c["state_fips"] for c in counties]
    for i, smp in enumerate(county_samples):
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if county_state[k] == states[owner[i]]["fips"]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]
    print(f"    {borrowed} hexes borrowed a neighbour's district")

    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size
    valley_floor = 0
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = mean_std(stats_land[i])
            if m is None:
                m, sd = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i]):
                relief[i] -= 1
                valley_floor += 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > COAST_DEPTH_M else OCEAN
    print(f"    {no_elev} hexes without elevation samples; {valley_floor} valley-floor hexes eased")

    tiles = []
    for t in wc["tiles"]:
        tiles.append({**t, "lon1": t["lon0"] + t["w"] * t["dlon"], "lat1": t["lat0"] - t["h"] * t["dlat"]})

    def wc_char(lon, lat):
        for t in tiles:
            if t["lon0"] <= lon < t["lon1"] and t["lat1"] < lat <= t["lat0"]:
                c = int((lon - t["lon0"]) / t["dlon"])
                r = int((t["lat0"] - lat) / t["dlat"])
                if 0 <= c < t["w"] and 0 <= r < t["h"]:
                    return t["rows"][r][c]
                return "."
        return "."

    lattice = hex_lattice(HEX_RADIUS_KM, COVER_STEP_KM)
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in WC_PCT}
    no_cover = 0
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        counts: Counter = Counter()
        for ox, oy in lattice:
            counts[wc_char(*proj.inverse(cx + ox, cy + oy))] += 1
        land = sum(n for ch, n in counts.items() if ch not in ".w")
        cover[i] = dominant_cover(counts, land)
        if not land:
            no_cover += 1
            continue
        for k, chars in WC_PCT.items():
            pct[k][i] = round(100 * sum(counts[c] for c in chars) / land) if chars else 0
    print(f"    {len(lattice)} land-cover points per hex; {no_cover} Thai hexes without samples")

    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    river_th = names.get("rivers") or {}
    by_river: dict[tuple, list] = {}
    for r in ne["rivers"]:
        if r["rank"] is None or r["rank"] > 9:
            continue
        line = [proj(lon, lat) for lon, lat in r["line"]]
        if (r.get("featurecla") or "").startswith("Lake Centerline"):
            parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        else:
            parts = clip_polyline(line, width, height)
        key = norm_name(r["name"] or "")
        label = river_th.get(key) or river_th.get(f"{key} river") or river_th.get(f"river {key}")
        if not label and key:
            hits = [v for k, v in river_th.items() if k == key or k.startswith(key + " ") or key.startswith(k + " ")]
            if len(hits) == 1:
                label = hits[0]
        label = label or r["name"] or "ไม่มีชื่อ"
        by_river.setdefault((label, int(r["rank"])), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue
            pts = simplify(piece, 3.0)
            if len(pts) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 1) for p in pts for v in p]})

    cover_table = [{"id": 0, "key": "none", "name": "ไม่มีข้อมูล", "rule": "น้ำ ประเทศเพื่อนบ้าน หรือไม่มีจุด WorldCover บนบก"}] + [
        {"id": cid, "key": key, "name": name, "color": color, "rule": rule}
        for cid, key, name, color, _chars, rule in COVER
    ]
    tables = {"water": WATER_TABLE, "relief": RELIEF_TABLE, "cover": cover_table,
              "notes": {"water": WATER_NOTE, "relief": RELIEF_NOTE, "cover": COVER_NOTE}}
    states_out = [{"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]} for s in states]
    projection = proj.to_dict()
    write_web("world.json", {
        "version": 2,
        "grid": grid.to_dict(),
        "width": round(width, 1),
        "height": round(height, 1),
        "margin": MARGIN_KM,
        "projection": projection,
        "owner": owner,
        "county": county,
        "elev": elev,
        "elev_max": elev_max,
        "water": water,
        "relief": relief,
        "cover": cover,
        "pct": pct,
        "tables": tables,
        "states": states_out,
        "counties": [{"geoid": c["geoid"], "name": c["name"]} for c in counties],
        "rivers": rivers,
    })
    save_interim("_world", {
        "grid": grid.to_dict(),
        "projection": projection,
        "owner": owner,
        "county": county,
        "county_samples": county_samples,
        "states": [s["fips"] for s in states],
        "counties": [c["geoid"] for c in counties],
        "water": water,
        "cover": cover,
        "pct": pct,
    })
