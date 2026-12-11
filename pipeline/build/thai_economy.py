"""Provinces, cities and the national totals.

Population, GPP, per capita and growth come from the NESDC 2024p workbook.
Food, production, science and culture are that workbook's value-added, in baht.
Job counts stay the Labour Force Survey. GPP is copied onto a city only for Bangkok.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import add_ranks, free_cell, nearest_land, ring_search
from .growth import rate
from .states import land_shares
from .thai_util import INDUSTRIES, YIELD_KEYS, YIELDS, econ, norm_name, null_yields, rank_yields

REQUIRES = ["_world", "world.json", "nesdc_gpp_sectors", "nso_lfs", "moe_statistics", "populated_places", "wikidata_names", "resources.json"]
PRODUCES = ["cities.json", "nation.json", "states.json"]

YEAR = 2567
BASE = 2565
CITY_MIN_POP = 50000
ENERGY_NOTE = (
    "รวมเฉพาะโรงไฟฟ้าบนแผนที่ที่มีกำลังติดตั้งตั้งแต่เกณฑ์ของทรัพยากรขึ้นไป "
    "ไม่ใช่กำลังผลิตติดตั้งทั้งจังหวัด"
)


def _people(raw):
    if raw is None:
        return None
    # NESDC publishes this column in thousands of people.
    return int(round(raw * 1000 if raw < 100_000 else raw))


def _baht(million):
    return None if million is None else million * 1_000_000


def _fold(name: str) -> str:
    # NESDC writes สุราษฏร์ธานี; Wikidata writes สุราษฎร์ธานี. Same province (ฎ/ฏ).
    return (name or "").replace("ฎ", "ฏ").replace(" ", "")


def _jobs(row: dict) -> dict:
    def n(key):
        value = row.get(key)
        return None if value is None else int(value)

    electricity, water = n("electricity"), n("water")
    return {
        "agriculture": n("agriculture"),
        "mining": n("mining"),
        "manufacturing": n("manufacturing"),
        "utilities": None if electricity is None or water is None else electricity + water,
        "construction": n("construction"),
        "trade": n("trade"),
        "transport": n("transport"),
        "hospitality": n("hospitality"),
        "information": n("information"),
        "finance": n("finance"),
        "real_estate": n("real_estate"),
        "professional": n("professional"),
        "admin_support": n("admin_support"),
        "public": n("public"),
        "education": n("education"),
        "health": n("health"),
        "arts": n("arts"),
        "other": n("other"),
    }


def _unemployment(row: dict):
    # The survey prints the rate in percent (0.8 means 0.8%). The map stores a 0..1 fraction.
    percent = row.get("unemployment_percent")
    return None if percent is None else round(percent / 100, 5)


def _labour(table, name):
    if name in table:
        return table[name]
    folded = _fold(name)
    for key, value in table.items():
        if _fold(key) == folded:
            return value
    return None


def _sector_baht(sectors: dict) -> dict:
    """Leaf value-added in baht. Electricity and water are published separately and summed as utilities."""
    def baht(key):
        value = sectors.get(key)
        return None if value is None else value * 1_000_000

    electricity, water = baht("electricity"), baht("water")
    out = {key: baht(key) for key in INDUSTRIES if key != "utilities"}
    out["utilities"] = None if electricity is None or water is None else electricity + water
    return out


def _yields_from_sectors(sectors: dict, gpp_baht):
    sec = _sector_baht(sectors)

    def group(keys):
        vals = [sec[k] for k in keys]
        return None if any(v is None for v in vals) else sum(vals)

    yields = null_yields()
    yields["gold"] = gpp_baht
    yields["food"] = group(("agriculture",))
    yields["production"] = group(("mining", "manufacturing", "construction"))
    yields["science"] = group(("professional", "information"))
    yields["culture"] = group(("arts",))
    return yields, sec


def _series(table, name):
    if name in table:
        return table[name]
    folded = _fold(name)
    for key, value in table.items():
        if _fold(key) == folded:
            return value
    return {}


def build() -> None:
    world = load_interim("_world")
    wjson = json.loads((WEB_DATA / "world.json").read_text())
    gpp = load_interim("nesdc_gpp_sectors")["provinces"]
    labour_table = load_interim("nso_lfs")
    education = load_interim("moe_statistics")
    place_src = load_interim("populated_places")["places"]
    labels = load_interim("wikidata_names")
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**world["projection"])
    owner, cover = world["owner"], world["cover"]
    states_geo = wjson["states"]
    missing = [s["name"] for s in states_geo if not _labour(gpp, s["name"])]
    if missing:
        raise SystemExit(f"NESDC 2024p workbook has no row for: {missing}")

    rows = []
    for s in states_geo:
        now = _labour(gpp, s["name"])
        pop, pop0 = _people(now.get("pop_thousands")), _people(now.get("pop_thousands_base"))
        gdp = _baht(now.get("gpp_million"))
        g = rate(pop, pop0)
        labour = _labour(labour_table["provinces"], s["name"])
        if not labour:
            raise SystemExit(f"labour-force table has no row for {s['name']}")
        yields, sectors = _yields_from_sectors(now.get("sectors_million") or {}, gdp)
        employed = labour.get("employed")
        rows.append({
            "meta": s, "pop": pop, "pop0": pop0, "gdp": gdp, "growth": g, "yields": yields,
            "per_capita": now.get("per_capita"), "jobs": _jobs(labour), "gpp_sectors": sectors,
            "employed": None if employed is None else int(employed),
            "unemployment": _unemployment(labour),
        })
    if any(r["pop"] is None or r["gdp"] is None for r in rows):
        bad = [r["meta"]["name"] for r in rows if r["pop"] is None or r["gdp"] is None]
        raise SystemExit(f"NESDC {YEAR} is missing population or GPP for {bad}")
    if any(r["growth"] is None for r in rows):
        bad = [(r["meta"]["name"], r["pop"], r["pop0"]) for r in rows if r["growth"] is None]
        raise SystemExit(f"population change {BASE}→{YEAR} is missing or over 25% for {bad}")
    window = [BASE, YEAR]

    # --- states ---
    res = json.loads((WEB_DATA / "resources.json").read_text())
    mw_types = [t["id"] for t in res["types"] if t.get("unit") == "MW"]
    mw = {s["abbr"]: {k: 0 for k in mw_types} for s in states_geo}
    sites = {s["abbr"]: {k: 0 for k in mw_types} for s in states_geo}
    for it in res["items"]:
        if it["type"] in mw_types and it.get("state") in mw:
            mw[it["state"]][it["type"]] += it["value"] or 0
            sites[it["state"]][it["type"]] += 1
    state_out = []
    for i, r in enumerate(rows):
        s = r["meta"]
        by_type = {k: round(v) for k, v in mw[s["abbr"]].items()}
        rec = {
            "fips": s["fips"], "abbr": s["abbr"], "name": s["name"],
            **econ(population=r["pop"], gdp=r["gdp"], gdp_year=YEAR, growth=r["growth"], growth_years=window,
                   employed=r["employed"], unemployment=r["unemployment"], yields=r["yields"], jobs=r["jobs"]),
            "land": land_shares(wjson, i),
            "energy": {
                "unit": "MW", "total": sum(by_type.values()), "by_type": by_type,
                "sites": sites[s["abbr"]], "note": ENERGY_NOTE,
            },
            "label": None,
            "gpp_per_capita": r["per_capita"],
            "gpp_sectors": r["gpp_sectors"],
        }
        state_out.append(rec)
    rank_yields(state_out, YIELD_KEYS)

    # --- nation ---
    nat_pop = sum(r["pop"] for r in rows)
    nat_pop0 = sum(r["pop0"] for r in rows)
    nat_gdp = sum(r["gdp"] for r in rows)
    kingdom = labour_table["kingdom"]
    nat_yields = null_yields()
    nat_sectors = {key: 0 for key in INDUSTRIES}
    for r in rows:
        for key in YIELD_KEYS:
            nat_yields[key] = (nat_yields[key] or 0) + r["yields"][key]
        for key, value in r["gpp_sectors"].items():
            nat_sectors[key] += value
    nation_econ = econ(
        population=nat_pop, gdp=nat_gdp, gdp_year=YEAR, growth=rate(nat_pop, nat_pop0),
        growth_years=window, employed=int(kingdom["employed"]), unemployment=_unemployment(kingdom),
        yields=nat_yields, jobs=_jobs(kingdom),
    )
    scopes = education["by_scope"]
    write_web("nation.json", {
        "vintage": f"สศช. ผลิตภัณฑ์จังหวัด รุ่น 2024p (พ.ศ. {YEAR}) และสำรวจภาวะการทำงาน ไตรมาส 4 พ.ศ. 2568",
        "education_national": {
            "year": education["year_be"],
            "institutions": scopes["kingdom"]["institutions"],
            "teachers": scopes["kingdom"]["teachers"],
            "students": scopes["kingdom"]["students"],
            "bangkok_students": scopes["bangkok"]["students"],
            "other_students": scopes["other_provinces"]["students"],
            "note": "สถิติการศึกษา 2568 ตารางที่ 1 เป็นยอดประเทศ และกรุงเทพมหานครกับส่วนภูมิภาครวม ไม่มีรายจังหวัด",
        },
        "year": YEAR,
        "gdp_vintage": f"สศช. ผลิตภัณฑ์จังหวัด ณ ราคาประจำปี พ.ศ. {YEAR}",
        "nation": nation_econ,
        "yields": YIELDS,
        "industries": INDUSTRIES,
        "gpp_sectors": nat_sectors,
    })

    # --- cities ---
    taken = set()
    draft = []
    for p in place_src:
        feature = p.get("feature") or ""
        pop = p.get("pop") or 0
        admin = "Admin-0 capital" in feature or "Admin-1 capital" in feature
        if pop < CITY_MIN_POP and not admin:
            continue
        x, y = proj(p["lon"], p["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0:
            continue
        prov = owner[cell] if owner[cell] >= 0 else -1
        cell = nearest_land(grid, owner, cell if cell >= 0 else 0, x, y, prov if prov >= 0 else 0)
        if cell < 0:
            continue
        prov = owner[cell]
        thai = p.get("name_th") or labels["places"].get(norm_name(p["name_en"])) or p["name_en"]
        for prefix in ("เทศบาลนคร", "เทศบาลเมือง", "เทศบาลตำบล"):
            if thai.startswith(prefix) and len(thai) > len(prefix) + 1:
                thai = thai[len(prefix):]
                break
        draft.append({"p": p, "x": x, "y": y, "cell": cell, "prov": prov, "name": thai, "pop": int(pop), "admin": admin,
                      "capital": "Admin-0 capital" in feature or (p.get("name_en") or "") in {"Bangkok", "Krung Thep"}})
    best = {}
    for d in draft:
        key = (d["prov"], d["name"])
        if key not in best or d["pop"] > best[key]["pop"]:
            best[key] = d
    draft = sorted(best.values(), key=lambda d: -d["pop"])
    # One national capital: Bangkok, the Admin-0 capital with the largest Natural Earth population.
    caps = [d for d in draft if d["capital"]]
    for d in draft:
        d["capital"] = False
    if caps:
        caps[0]["capital"] = True
    elif draft:
        # Fall back to the place named Bangkok.
        for d in draft:
            if d["name"] in {"กรุงเทพมหานคร", "กรุงเทพ"} or (d["p"].get("name_en") or "") == "Bangkok":
                d["capital"] = True
                break
    cities = []
    seq = {}
    for d in draft:
        cell = free_cell(grid, owner, taken, d["cell"], d["x"], d["y"], d["prov"]) or d["cell"]
        if cell in taken or owner[cell] < 0:
            continue
        taken.add(cell)
        prov = owner[cell]
        fips = states_geo[prov]["fips"]
        seq[fips] = seq.get(fips, 0) + 1
        cid = f"{int(fips):02d}{seq[fips]:03d}"
        prov_name = states_geo[prov]["name"]
        is_bkk = d["capital"]
        prov_row = next(r for r in rows if r["meta"]["fips"] == fips)
        if is_bkk:
            pop, gdp, growth, yields = prov_row["pop"], prov_row["gdp"], prov_row["growth"], dict(prov_row["yields"])
            employed, unemployment, jobs = prov_row["employed"], prov_row["unemployment"], prov_row["jobs"]
            gpp_sectors = prov_row["gpp_sectors"]
            series = {str(y): _people((_series(gpp, prov_name).get(str(y)) or {}).get("pop_thousands"))
                      for y in range(2560, YEAR + 1)}
            pop_series = series if all(v and v > 0 for v in series.values()) else None
            growth_years = window
        else:
            pop, gdp, growth, yields = d["pop"], None, None, null_yields()
            employed, unemployment, jobs = None, None, None
            gpp_sectors = None
            pop_series, growth_years = None, None
        fp = {cell}
        for _ring, n in ring_search(grid, cell, 4):
            if owner[n] == prov and cover[n] == 9:
                fp.add(n)
        county = world["county"]
        geos = wjson["counties"]
        members = sorted({geos[county[n]]["geoid"] for n in fp if county[n] >= 0})
        cities.append({
            "id": cid, "name": d["name"],
            "full": f"{d['name']} {prov_name}" if d["name"] != prov_name else prov_name,
            "states": [states_geo[prov]["abbr"]], "metro": bool(is_bkk or pop >= 100_000), "capital": is_bkk,
            "x": round(d["x"], 1), "y": round(d["y"], 1), "cell": cell,
            **econ(population=pop, gdp=gdp, gdp_year=YEAR if gdp is not None else None, growth=growth,
                   growth_years=growth_years, employed=employed, unemployment=unemployment,
                   yields=yields, jobs=jobs),
            "counties": members, "footprint": sorted(fp), "pop_series": pop_series,
            "gpp_sectors": gpp_sectors,
        })
    cities.sort(key=lambda c: -c["population"])
    add_ranks(cities)
    if sum(1 for c in cities if c["capital"]) != 1:
        raise SystemExit("expected exactly one capital city")
    write_web("states.json", state_out)
    write_web("cities.json", cities)
    print(f"    {len(cities)} cities, nation pop {nat_pop:,} gpp {nat_gdp/1e12:.2f} trillion baht")


def check(web_dir: Path):
    if not (web_dir / "cities.json").exists():
        return [("NOTE", "cities.json missing")]
    cities = json.loads((web_dir / "cities.json").read_text())
    states = json.loads((web_dir / "states.json").read_text())
    return [("PASS", f"{len(states)} provinces, {len(cities)} cities")]
