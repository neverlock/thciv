"""The thaiall.com university list is a Handsontable `const data` array."""

from __future__ import annotations

import json
import re


def parse_thaiall(html: str) -> list[dict]:
    match = re.search(r"const data = (\[.*?\]);", html)
    if not match:
        raise ValueError("thaiall page has no const data array")
    rows = json.loads(match.group(1))
    out = []
    for row in rows:
        name = (row.get("UNIV_NAME") or "").strip()
        prov = (row.get("PROVINCE_NAME_TH") or "").strip()
        if not name:
            raise ValueError(f"institution row missing a name: {row!r}")
        # A few rows name a campus abroad and leave the province blank. Those are not placed.
        out.append({"name": name, "province": prov})
    return out


def match_institution(institutions: list[dict], key: str) -> dict:
    exact = [row for row in institutions if row["name"] == key]
    if len(exact) == 1:
        return exact[0]
    loose = [
        row for row in institutions
        if key in row["name"] and "วิทยาเขต" not in row["name"] and "ศูนย์" not in row["name"]
    ]
    if len(loose) != 1:
        raise ValueError(f"ranking name {key!r} matched {len(loose)} list rows")
    return loose[0]
