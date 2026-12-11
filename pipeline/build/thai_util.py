"""Small helpers shared by the Thailand builders. Numbers come from downloaded files; nothing here invents a statistic."""

from __future__ import annotations

import math
import re

YIELD_KEYS = ["food", "production", "gold", "science", "culture"]

# Gold is NESDC gross provincial product in baht. The other four yields are worker
# counts from the NSO Labour Force Survey, the same industry groups as usaciv.
# A yield is null when any of its survey cells is "n.a." (unpublished, not zero).
YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "อาหาร", "color": "#7fbf3f", "unit": "workers",
     "description": "ผู้มีงานทำสาขาเกษตรกรรม การป่าไม้ และการประมง จากการสำรวจภาวะการทำงานของประชากร ไตรมาส 4 พ.ศ. 2568 ถ้ารายงานเขียน n.a. ช่องนี้ว่าง"},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "การผลิต", "color": "#c9843a", "unit": "workers",
     "description": "ผู้มีงานทำสาขาเหมืองแร่ การผลิต และการก่อสร้าง รวมกัน ถ้าสาขาใดในสามนี้เป็น n.a. ทั้งผลผลิตว่าง ไม่นำช่องที่เหลือมาบวกเอง"},
    {"key": "gold", "icon": "y-gold", "emoji": "🪙", "label": "ทอง", "color": "#e0b53a", "unit": "thb",
     "description": "ผลิตภัณฑ์จังหวัด (GPP) ณ ราคาประจำปี จาก สศช. หน่วยในไฟล์เป็นล้านบาท เก็บในข้อมูลเป็นบาท ครบ 77 จังหวัด"},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "วิทยาศาสตร์", "color": "#4a86d6", "unit": "workers",
     "description": "ผู้มีงานทำสาขากิจกรรมวิชาชีพ วิทยาศาสตร์ และวิชาการ รวมกับข้อมูลข่าวสารและการสื่อสาร ถ้าสาขาใดเป็น n.a. ผลผลิตว่าง"},
    {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "วัฒนธรรม", "color": "#c25b9a", "unit": "workers",
     "description": "ผู้มีงานทำสาขาศิลปะ ความบันเทิง และนันทนาการ ถ้าช่องเป็น n.a. ผลผลิตว่าง"},
]

INDUSTRIES = {
    "agriculture": "เกษตรกรรม การป่าไม้ และการประมง",
    "mining": "การทำเหมืองแร่และเหมืองหิน",
    "manufacturing": "การผลิตอุตสาหกรรม",
    "utilities": "ไฟฟ้า ก๊าซ ประปา และของเสีย",
    "construction": "การก่อสร้าง",
    "trade": "การขายส่ง การขายปลีก และการซ่อม",
    "transport": "การขนส่งและสถานที่เก็บสินค้า",
    "hospitality": "ที่พักแรมและบริการด้านอาหาร",
    "information": "ข้อมูลข่าวสารและการสื่อสาร",
    "finance": "การเงินและการประกันภัย",
    "real_estate": "กิจกรรมเกี่ยวกับอสังหาริมทรัพย์",
    "professional": "กิจกรรมวิชาชีพ วิทยาศาสตร์ และวิชาการ",
    "admin_support": "การบริหารและบริการสนับสนุน",
    "public": "การบริหารราชการและการป้องกันประเทศ",
    "education": "การศึกษา",
    "health": "สุขภาพและงานสังคมสงเคราะห์",
    "arts": "ศิลปะ ความบันเทิง และนันทนาการ",
    "other": "กิจกรรมการบริการอื่น ๆ",
}

_DROP = re.compile(
    r"\b(province|changwat|district|amphoe|amphur|king amphoe|khet|city|town)\b",
    re.I,
)


def norm_name(value: str | None) -> str:
    """Loose English key for joining geoBoundaries, COD-PS and Wikidata labels."""
    s = (value or "").lower().replace("’", "'")
    s = s.replace("mueang", "muang").replace("mueng", "muang")
    s = _DROP.sub(" ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def parse_num(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, float) and math.isnan(value):
            return None
        return float(value)
    text = str(value).strip().replace(",", "").replace("\u00a0", "")
    if text in {"", "-", "–", "...", "…"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def pad_geoid(pcode: str) -> str:
    """Official amphoe code (digits of TH1001 → 1001) padded to the 5-digit geoid the map contract requires."""
    digits = "".join(ch for ch in str(pcode) if ch.isdigit())
    if not digits:
        raise ValueError(f"no digits in {pcode!r}")
    return digits.zfill(5)[-5:]


def synthetic_geoid(fips: str, n: int) -> str:
    """9 + province code + sequence. Used only when a polygon did not match a COD-PS code. Not an official code."""
    return f"9{int(fips):02d}{n:02d}"


def null_jobs() -> dict:
    return {k: None for k in INDUSTRIES}


def null_yields() -> dict:
    return {k: None for k in YIELD_KEYS}


def econ(*, population, gdp=None, gdp_year=None, growth=None, growth_years=None, employed=None,
         unemployment=None, yields=None, jobs=None) -> dict:
    return {
        "population": population,
        "employed": employed,
        "yields": yields if yields is not None else null_yields(),
        "jobs": jobs if jobs is not None else null_jobs(),
        "median_income": None,
        "median_rent": None,
        "home_value": None,
        "unemployment": unemployment,
        "rent_burden": None,
        "gdp": gdp,
        "gdp_year": gdp_year,
        "growth": growth,
        "growth_years": growth_years,
    }


def rank_yields(rows: list[dict], keys: list[str]) -> None:
    """1 = largest. Null where the yield is null. Ties keep the existing row order (callers sort by population)."""
    for row in rows:
        row["ranks"] = {}
    for key in keys:
        have = [r for r in rows if r["yields"].get(key) is not None]
        have.sort(key=lambda r: -r["yields"][key])
        for i, r in enumerate(have, 1):
            r["ranks"][key] = i
        for r in rows:
            r["ranks"].setdefault(key, None)
