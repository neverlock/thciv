"""Read the NESDC 2024p workbook (xlsx is a zip of XML) with the standard library.

Provincial sheets hold two blocks per province: current prices, then chain volumes.
Only current prices are used. Chain volumes are not additive, so they are ignored.
"""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

# Provincial sheets in the 2024p edition. GRP, clusters and the kingdom sheet are not provinces.
PROVINCE_SHEETS = ("NE", "NO", "SO", "EA", "WE", "CE", "BKK&VIC")

# English label in column A → industry key. Parent rows (Agriculture, Industrial, Services) are omitted
# because the leaf row repeats them and summing both would double-count.
LEAVES = (
    ("Agriculture, forestry and fishing", "agriculture"),
    ("Mining and quarrying", "mining"),
    ("Manufacturing", "manufacturing"),
    ("Electricity, gas, steam and air conditioning supply", "electricity"),
    ("Water supply", "water"),
    ("Construction", "construction"),
    ("Wholesale and retail trade", "trade"),
    ("Transportation and storage", "transport"),
    ("Accommodation and food service", "hospitality"),
    ("Information and communication", "information"),
    ("Financial and insurance", "finance"),
    ("Real estate activities", "real_estate"),
    ("Professional, scientific and technical", "professional"),
    ("Administrative and support service", "admin_support"),
    ("Public administration", "public"),
    ("Education", "education"),
    ("Human health", "health"),
    ("Arts, entertainment and recreation", "arts"),
    ("Other service activities", "other"),
)

# Workbook spelling → the Thai name on the map.
PROVINCE_TH = {
    "KHON KAEN": "ขอนแก่น",
    "UDON THANI": "อุดรธานี",
    "LOEI": "เลย",
    "NONG KHAI": "หนองคาย",
    "MUKDAHAN": "มุกดาหาร",
    "NAKHON PHANOM": "นครพนม",
    "SAKON NAKHON": "สกลนคร",
    "KALASIN": "กาฬสินธุ์",
    "NAKHON RATCHASIMA": "นครราชสีมา",
    "CHAIYAPHUM": "ชัยภูมิ",
    "YASOTHON": "ยโสธร",
    "UBON RATCHATHANI": "อุบลราชธานี",
    "ROI ET": "ร้อยเอ็ด",
    "BURI RAM": "บุรีรัมย์",
    "SURIN": "สุรินทร์",
    "MAHA SARAKHAM": "มหาสารคาม",
    "SI SA KET": "ศรีสะเกษ",
    "NONGBUA LAMPHU": "หนองบัวลำภู",
    "AMNAT CHAREON": "อำนาจเจริญ",
    "BUENG KAN": "บึงกาฬ",
    "CHIANG MAI": "เชียงใหม่",
    "LAMPANG": "ลำปาง",
    "UTTARADIT": "อุตรดิตถ์",
    "MAE HONG SON": "แม่ฮ่องสอน",
    "CHIANG RAI": "เชียงราย",
    "PHRAE": "แพร่",
    "LAMPHUN": "ลำพูน",
    "NAN": "น่าน",
    "PHAYAO": "พะเยา",
    "NAKHON SAWAN": "นครสวรรค์",
    "PHITSANULOK": "พิษณุโลก",
    "KAM PHAENG PHET": "กำแพงเพชร",
    "UTHAL THANI": "อุทัยธานี",
    "UTHAI THANI": "อุทัยธานี",
    "SUKHOTHAI": "สุโขทัย",
    "TAK": "ตาก",
    "PHICHIT": "พิจิตร",
    "PHETCHABUN": "เพชรบูรณ์",
    "PHUKET": "ภูเก็ต",
    "SURAT THANI": "สุราษฎร์ธานี",
    "RANONG": "ระนอง",
    "PHANGNGA": "พังงา",
    "KRABI": "กระบี่",
    "CHUMPHON": "ชุมพร",
    "NAKHON SI THAMMARAT": "นครศรีธรรมราช",
    "SONGKHLA": "สงขลา",
    "SATUN": "สตูล",
    "YALA": "ยะลา",
    "TRANG": "ตรัง",
    "NARATHIWAT": "นราธิวาส",
    "PHATTHALUNG": "พัทลุง",
    "PATTANI": "ปัตตานี",
    "CHON BURI": "ชลบุรี",
    "CHACHOENGSAO": "ฉะเชิงเทรา",
    "RAYONG": "ระยอง",
    "TRAT": "ตราด",
    "CHANTHABURI": "จันทบุรี",
    "NAKHON NAYOK": "นครนายก",
    "PRACHIN BURI": "ปราจีนบุรี",
    "SA KAEW": "สระแก้ว",
    "SA KAEO": "สระแก้ว",
    "RATCHABURI": "ราชบุรี",
    "KANCHANABURI": "กาญจนบุรี",
    "PHACHUAP KHIRI KHAN": "ประจวบคีรีขันธ์",
    "PRACHUAP KHIRI KHAN": "ประจวบคีรีขันธ์",
    "PHETCHABURI": "เพชรบุรี",
    "SUPHAN BURI": "สุพรรณบุรี",
    "SAMUT SONGKHRAM": "สมุทรสงคราม",
    "SARABURI": "สระบุรี",
    "SINGBURI": "สิงห์บุรี",
    "SING BURI": "สิงห์บุรี",
    "CHAI NAT": "ชัยนาท",
    "ANG THONG": "อ่างทอง",
    "LOP BURI": "ลพบุรี",
    "PHRA NAKHON SRI AYUTHAYA": "พระนครศรีอยุธยา",
    "PHRA NAKHON SI AYUTTHAYA": "พระนครศรีอยุธยา",
    "BANGKOK METROPOLIS": "กรุงเทพมหานคร",
    "BANGKOK": "กรุงเทพมหานคร",
    "SAMUT PRAKAN": "สมุทรปราการ",
    "PATHUM THANI": "ปทุมธานี",
    "SAMUT SAKHON": "สมุทรสาคร",
    "NAKHON PATHOM": "นครปฐม",
    "NONTHABURI": "นนทบุรี",
}

_PROV = re.compile(r"^(\d{4}) - (.+)$")
YIELD_PARTS = {
    "food": ("agriculture",),
    "production": ("mining", "manufacturing", "construction"),
    "science": ("professional", "information"),
    "culture": ("arts",),
}


def _col_row(ref: str) -> tuple[int, int]:
    col = ""
    row = ""
    for ch in ref:
        if ch.isalpha():
            col += ch
        else:
            row += ch
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n, int(row)


def _shared_strings(z: zipfile.ZipFile) -> list[str]:
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    out = []
    for si in root.findall(f"{NS}si"):
        out.append("".join(t.text or "" for t in si.iter(f"{NS}t")))
    return out


def _sheet_names(z: zipfile.ZipFile) -> dict[str, str]:
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    targets = {}
    for rel in rels:
        rid = rel.attrib.get("Id")
        target = rel.attrib.get("Target")
        if rid and target:
            targets[rid] = "xl/" + target.lstrip("/") if not target.startswith("xl/") else target
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    names = {}
    for sheet in wb.iter(f"{NS}sheet"):
        rid = sheet.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        names[sheet.attrib["name"]] = targets[rid]
    return names


def _cells(z: zipfile.ZipFile, path: str, strings: list[str]) -> dict[tuple[int, int], str]:
    root = ET.fromstring(z.read(path))
    cells = {}
    for c in root.iter(f"{NS}c"):
        ref = c.attrib.get("r")
        if not ref:
            continue
        kind = c.attrib.get("t")
        v = c.find(f"{NS}v")
        if kind == "s" and v is not None and v.text:
            val = strings[int(v.text)]
        elif v is not None and v.text:
            val = v.text
        else:
            continue
        cells[_col_row(ref)] = val
    return cells


def _leaf(label: str) -> str | None:
    text = " ".join(label.replace("\n", " ").split())
    if text in {"Agriculture", "Non-Agriculture", "Industrial", "Services"}:
        return None
    for prefix, key in LEAVES:
        if text.startswith(prefix):
            return key
    return None


def _num(text: str):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def parse_gpp_xlsx(path: Path) -> dict:
    """Current-price GPP by province.

    Returns {thai_name: {code, name_en, years: {label: {sectors, gpp_million, per_capita, pop_thousands}}}}.
    """
    with zipfile.ZipFile(path) as z:
        strings = _shared_strings(z)
        sheets = _sheet_names(z)
        missing = [name for name in PROVINCE_SHEETS if name not in sheets]
        if missing:
            raise ValueError(f"workbook is missing provincial sheets: {missing}")
        provinces: dict[str, dict] = {}
        for sheet in PROVINCE_SHEETS:
            cells = _cells(z, sheets[sheet], strings)
            rows = sorted({r for _, r in cells})
            mode = None
            prov = None
            years = None
            for r in rows:
                label = " ".join(cells.get((1, r), "").replace("\n", " ").split())
                if "CHAIN VOLUME" in label or "CLUSTER" in label:
                    mode, prov, years = "other", None, None
                    continue
                if "CURRENT MARKET PRICES" in label and "PROVINCIAL PRODUCT" in label and "CLUSTER" not in label:
                    mode, prov, years = "current", None, None
                    continue
                if mode != "current":
                    continue
                match = _PROV.match(label)
                if match:
                    code, name_en = match.group(1), match.group(2).strip()
                    thai = PROVINCE_TH.get(name_en)
                    if thai is None:
                        raise ValueError(f"no Thai name for workbook province {name_en!r}")
                    prov = provinces.setdefault(thai, {"code": code, "name_en": name_en, "years": {}})
                    years = None
                    continue
                if prov is None:
                    continue
                if not label:
                    labels = {c: cells[(c, r)] for c in range(2, 40) if (c, r) in cells}
                    if any(str(v)[:4].isdigit() for v in labels.values()):
                        years = {c: str(v) for c, v in labels.items()}
                    continue
                if not years:
                    continue
                slot_key = None
                if label == "Gross provincial product (GPP)":
                    slot_key = "gpp_million"
                elif label.startswith("GPP Per capita"):
                    slot_key = "per_capita"
                elif label.startswith("Population"):
                    slot_key = "pop_thousands"
                leaf = _leaf(label)
                for col, year in years.items():
                    value = _num(cells.get((col, r)))
                    if value is None:
                        continue
                    bucket = prov["years"].setdefault(year, {})
                    if slot_key:
                        bucket[slot_key] = value
                    elif leaf:
                        bucket.setdefault("sectors", {})[leaf] = value
    return provinces
