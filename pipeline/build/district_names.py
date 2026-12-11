"""Thai names for districts the Wikidata extract does not label.

geoBoundaries spells Bangkok's เขต in English, and a few amphoe names do not
match a Wikidata key. These are the ordinary administrative names for those
English labels, not estimated figures.
"""

from .thai_util import norm_name

# English name as geoBoundaries prints it → Thai.
DISTRICT_TH = {
    "Phra Nakhon": "พระนคร",
    "Dusit": "ดุสิต",
    "Nong Chok": "หนองจอก",
    "Bang Rak": "บางรัก",
    "Bang Khen": "บางเขน",
    "Bang Kapi": "บางกะปิ",
    "Pathum Wan": "ปทุมวัน",
    "Pom Prap Sattru Phai": "ป้อมปราบศัตรูพ่าย",
    "Phra Khanong": "พระโขนง",
    "Min Buri": "มีนบุรี",
    "Lat Krabang": "ลาดกระบัง",
    "Yan Nawa": "ยานนาวา",
    "Samphanthawong": "สัมพันธวงศ์",
    "Phaya Thai": "พญาไท",
    "Thon Buri": "ธนบุรี",
    "Bangkok Yai": "บางกอกใหญ่",
    "Huai Khwang": "ห้วยขวาง",
    "Khlong San": "คลองสาน",
    "Taling Chan": "ตลิ่งชัน",
    "Bangkok Noi": "บางกอกน้อย",
    "Bang Khun Thian": "บางขุนเทียน",
    "Phasi Charoen": "ภาษีเจริญ",
    "Nong Khaem": "หนองแขม",
    "Rat Burana": "ราษฎร์บูรณะ",
    "Bang Phlat": "บางพลัด",
    "Din Daeng": "ดินแดง",
    "Bueng Kum": "บึงกุ่ม",
    "Sathon": "สาทร",
    "Bang Sue": "บางซื่อ",
    "Chatuchak": "จตุจักร",
    "Bang Kho Laem": "บางคอแหลม",
    "Prawet": "ประเวศ",
    "Khlong Toei": "คลองเตย",
    "Suan Luang": "สวนหลวง",
    "Don Mueang": "ดอนเมือง",
    "Ratchathewi": "ราชเทวี",
    "Lat Phrao": "ลาดพร้าว",
    "Vadhana": "วัฒนา",
    "Bang Khae": "บางแค",
    "Lak Si": "หลักสี่",
    "Sai Mai": "สายไหม",
    "Khan Na Yao": "คันนายาว",
    "Saphan Sung": "สะพานสูง",
    "Wang Thonglang": "วังทองหลาง",
    "Khlong Sam Wa": "คลองสามวา",
    "Bang Na": "บางนา",
    "Thawi Watthana": "ทวีวัฒนา",
    "Thung Khru": "ทุ่งครุ",
    "Bang Bon": "บางบอน",
    "Khwao Sin Rin": "เขวาสินรินทร์",
    "Tap Khlo": "ทับคล้อ",
    "Mueang Phangnga": "เมืองพังงา",
}


def thai_district(wikidata: dict, *english_names: str) -> str | None:
    """First Thai label: Wikidata, then the fixed list, else None."""
    for name in english_names:
        if not name:
            continue
        hit = wikidata.get(norm_name(name))
        if hit:
            return hit
        if name in DISTRICT_TH:
            return DISTRICT_TH[name]
    return None
