"""Parse the NSO Labour Force Survey provincial tables (markdown extracted from the PDF).

The publisher marks a cell "n.a." when the survey has no figure. That stays None.
Sex rows and region totals are skipped. A province total is the row that is not
ชาย, หญิง, รวมภาค, or a ภาค… heading.
"""

from __future__ import annotations

import re

SKIP = {"ชาย", "หญิง", "รวมภาค", "รวม", ""}

# The PDF text extract drops ำ and sometimes doubles a vowel. The map is only
# those observed labels onto the official province name. Numbers are not changed.
ALIASES = {
    "กาแพงเพชร": "กำแพงเพชร",
    "ลาปาง": "ลำปาง",
    "ลาพูน": "ลำพูน",
    "ลาพนู": "ลำพูน",
    "หนองบัวลาภู": "หนองบัวลำภู",
    "อานาจเจริญ": "อำนาจเจริญ",
    "ขอนแกน่": "ขอนแก่น",
    "พงังา": "พังงา",
    "พจิิตร": "พิจิตร",
    "พทัลุง": "พัทลุง",
    "พษิณุโลก": "พิษณุโลก",
    "ภูเกต็": "ภูเก็ต",
    "สระแกว้": "สระแก้ว",
}
NA = {"n.a.", "n.a", "na", "n/a", "-", "–", "—", "--", "...", "…"}

# Column layouts of the Q4 2568 provincial tables, after the name cell.
LABOUR = ("pop15", "lf_total", "lf_current", "employed", "unemployed", "seasonal")
# The unemployment rate is the last cell and is a percent (0.9 means 0.9%).
EDU = ("pop15", "none", "primary", "lower_sec", "upper_sec", "higher", "other_edu", "unknown_edu")
INDUSTRY_A = (
    "employed", "agriculture", "mining", "manufacturing", "electricity", "water",
    "construction", "trade", "transport", "hospitality", "information", "finance",
)
INDUSTRY_B = (
    "real_estate", "professional", "admin_support", "public", "education", "health",
    "arts", "other", "household", "international", "unknown_job",
)


def _cells(line: str) -> list[str]:
    parts = [p.strip() for p in line.strip().strip("|").split("|")]
    return parts


def _num(text: str):
    t = text.strip().replace(",", "").replace(" ", "")
    if t.lower() in NA or t == "":
        return None
    return float(t) if "." in t else int(t)


def _is_province(name: str) -> bool:
    if name in SKIP or name.startswith("ภาค") or name.startswith("ทั่ว"):
        return False
    # A province label is Thai letters, not a number and not a markdown rule.
    return bool(re.search(r"[\u0e00-\u0e7f]", name)) and not name.startswith("---")


def _mode_for(heading: str) -> str | None:
    if "ตารางที่1" in heading or "ตารางที่ 1" in heading:
        return "labour" if "สถานภาพ" in heading else None
    if "ตารางที่2" in heading or "ตารางที่ 2" in heading:
        return "education" if "การศึกษา" in heading else None
    if "ตารางที่4" in heading or "ตารางที่ 4" in heading:
        if "กิจกรรม" not in heading and "กจิ" not in heading:
            return None
        return "industry_b" if "ต่อ" in heading else "industry_a"
    return None


def parse_lfs(text: str) -> dict:
    """Return {provinces: {name: fields}, kingdom: fields}.

    fields include the labour, education and industry columns. Missing cells are None.
    """
    provinces: dict[str, dict] = {}
    kingdom: dict = {}
    mode = None
    for raw in text.splitlines():
        line = raw.strip()
        if "ตารางที่" in line:
            found = _mode_for(line)
            if found:
                mode = found
            continue
        if not mode or not line.startswith("|"):
            continue
        if re.match(r"^\|\s*-+", line):
            continue
        cells = _cells(line)
        if len(cells) < 2:
            continue
        name = re.sub(r"\s+", "", cells[0])
        # Headings that leaked into the table.
        if name.startswith("จังหวัด") or name.startswith("ภาคและ"):
            continue
        values = [_num(c) for c in cells[1:]]
        if mode == "labour" and len(values) >= 7:
            slot = {
                "pop15": values[0], "lf_total": values[1], "lf_current": values[2],
                "employed": values[3], "unemployed": values[4], "seasonal": values[5],
                "unemployment_percent": values[-1],
            }
        elif mode == "education" and len(values) == len(EDU):
            slot = dict(zip(EDU, values))
        elif mode == "industry_a" and len(values) == len(INDUSTRY_A):
            slot = dict(zip(INDUSTRY_A, values))
        elif mode == "industry_b" and len(values) == len(INDUSTRY_B):
            slot = dict(zip(INDUSTRY_B, values))
        else:
            continue
        if name.startswith("ทั่วราชอาณาจักร"):
            _merge(kingdom, slot, name)
            continue
        if not _is_province(name):
            continue
        official = ALIASES.get(name, name)
        _merge(provinces.setdefault(official, {}), slot, official)
    return {"provinces": provinces, "kingdom": kingdom}


def _merge(dest: dict, slot: dict, name: str) -> None:
    for key, value in slot.items():
        if value is None:
            dest.setdefault(key, None)
            continue
        prev = dest.get(key)
        if prev is None:
            dest[key] = value
        elif prev != value:
            raise ValueError(f"{name} {key}: {prev} vs {value}")


# Same groups as the US yields, on the LFS activity columns.
YIELD_PARTS = {
    "food": ("agriculture",),
    "production": ("mining", "manufacturing", "construction"),
    "science": ("professional", "information"),
    "culture": ("arts",),
}


def yield_workers(row: dict) -> dict:
    """Worker counts. None when any part of the group is n.a., so a sum is never a partial."""
    out = {}
    for key, parts in YIELD_PARTS.items():
        vals = [row.get(p) for p in parts]
        out[key] = None if any(v is None for v in vals) else int(sum(vals))
    return out
