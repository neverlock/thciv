"""ESA WorldCover 2021, read from the Cloud Optimized GeoTIFF overview (~600 m), not the 10 m raster.

Each 3° tile is about 40–90 MB at 10 m. The COG stores a 562×562 overview near the start of the
file, so the pipeline HTTP-ranges the first 128 KB and decompresses that overview with zlib.
"""

from __future__ import annotations

import struct
import zlib

from ..core import fetch
from ..core.source import Source, SourceInfo

# South-west corners of the 3° tiles that cover Thailand.
LATS = (3, 6, 9, 12, 15, 18)
LONS = (96, 99, 102, 105)
HEADER = 131072  # bytes; the smallest overview of these COGs sits inside this prefix
BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"

# WorldCover class → one character. Water and nodata are skipped when a hex's land share is computed.
CHAR = {0: ".", 10: "t", 20: "s", 30: "g", 40: "c", 50: "u", 60: "b", 70: "i", 80: "w", 90: "f", 95: "m", 100: "l"}


def _tile_name(lat, lon) -> str:
    return f"N{lat:02d}E{lon:03d}"


def _ifds(buf: bytes):
    if buf[:2] != b"II":
        raise ValueError("not a little-endian TIFF")
    off = struct.unpack_from("<I", buf, 4)[0]
    out = []
    while off and off + 2 < len(buf):
        n = struct.unpack_from("<H", buf, off)[0]
        tags = {}
        for i in range(n):
            tag, typ, cnt, val = struct.unpack_from("<HHII", buf, off + 2 + i * 12)
            tags[tag] = (typ, cnt, val)
        nxt = struct.unpack_from("<I", buf, off + 2 + n * 12)[0]
        out.append(tags)
        off = nxt if nxt < len(buf) else 0
    return out


def _u32s(buf, typ_cnt_val, n):
    typ, cnt, val = typ_cnt_val
    if cnt == 1:
        return [val]
    return list(struct.unpack_from("<" + "I" * n, buf, val))


def _doubles(buf, off, n):
    return struct.unpack_from("<" + "d" * n, buf, off)


def _overview(buf: bytes):
    ifds = _ifds(buf)
    full = ifds[0]
    fw, fh = full[256][2], full[257][2]
    scale = _doubles(buf, full[33550][2], 3)
    tie = _doubles(buf, full[33922][2], 6)
    # The last overview that is a single tile and at least ~400 px. These WorldCover COGs
    # put a 562 px overview (about 0.6 km) in the header.
    chosen = None
    for tags in ifds:
        w, h = tags[256][2], tags[257][2]
        ntiles = tags[324][1]
        if ntiles == 1 and w >= 400:
            chosen = tags
    if chosen is None:
        raise ValueError("no single-tile overview in the COG header")
    w, h = chosen[256][2], chosen[257][2]
    tw, th = chosen[322][2], chosen[323][2]
    off = _u32s(buf, chosen[324], 1)[0]
    cnt = _u32s(buf, chosen[325], 1)[0]
    dlon = scale[0] * (fw / w)
    dlat = scale[1] * (fh / h)
    return {"w": w, "h": h, "tw": tw, "th": th, "off": off, "cnt": cnt,
            "lon0": tie[3], "lat0": tie[4], "dlon": dlon, "dlat": dlat}


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 2021 (ภาพรวม ~600 ม.)",
        publisher="European Space Agency / VITO",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0",
        description="สิ่งปกคลุมดิน WorldCover 2021 ระดับ 10 ม. อ่านเฉพาะภาพรวมในไฟล์ COG ที่ความละเอียดประมาณ 600 ม. "
        "ซึ่งพอสำหรับหกเหลี่ยมขนาด 12 กม. ไม่ได้ดาวน์โหลดภาพ 10 ม. ทั้งแผ่น ป่าทั้งประเทศถูกจัดเป็นป่าผสม "
        "เพราะ WorldCover มีชั้นต้นไม้ชั้นเดียว ไม่แยกป่าผลัดใบกับป่าดิบ และไม่มีชั้นทุ่งหญ้าเลี้ยงสัตว์",
        used_for=["สิ่งปกคลุมดินของหกเหลี่ยม", "สัดส่วนป่า ไร่นา เมือง"],
    )

    def fetch(self, force=False):
        for lat in LATS:
            for lon in LONS:
                name = _tile_name(lat, lon)
                url = BASE.format(tile=name)
                rel = f"{name}.tif.hdr"
                try:
                    self.download(url, rel, force=force, headers={"Range": f"bytes=0-{HEADER - 1}"}, expect_binary=True)
                except fetch.UnexpectedContentError:
                    raise
                except Exception as exc:
                    # Ocean tiles are still published; a 404 is recorded and skipped.
                    if "404" in str(exc):
                        print(f"    no WorldCover tile {name}")
                        continue
                    raise

    def process(self):
        tiles = []
        used = []
        for lat in LATS:
            for lon in LONS:
                rel = f"{_tile_name(lat, lon)}.tif.hdr"
                path = self.raw_dir / rel
                if not path.exists():
                    continue
                buf = path.read_bytes()
                meta = _overview(buf)
                if meta["off"] + meta["cnt"] > len(buf):
                    raise ValueError(f"{rel}: overview is outside the ranged header; widen HEADER")
                raw = zlib.decompress(buf[meta["off"]:meta["off"] + meta["cnt"]])
                if len(raw) < meta["tw"] * meta["th"]:
                    raise ValueError(f"{rel}: decompressed {len(raw)} bytes, expected a {meta['tw']}×{meta['th']} tile")
                rows = []
                unknown = set()
                for r in range(meta["h"]):
                    chars = []
                    base = r * meta["tw"]
                    for c in range(meta["w"]):
                        code = raw[base + c]
                        ch = CHAR.get(code)
                        if ch is None:
                            unknown.add(code)
                            ch = "."
                        chars.append(ch)
                    rows.append("".join(chars))
                if unknown:
                    print(f"    {rel}: unknown WorldCover codes {sorted(unknown)} treated as nodata")
                tiles.append({
                    "lon0": meta["lon0"], "lat0": meta["lat0"],
                    "dlon": meta["dlon"], "dlat": meta["dlat"],
                    "w": meta["w"], "h": meta["h"], "rows": rows,
                })
                used.append(rel)
        if len(tiles) < 12:
            raise ValueError(f"only {len(tiles)} WorldCover tiles decoded; Thailand needs the land tiles")
        return {
            "vintage": "ESA WorldCover 2021 v200 ภาพรวม ~600 ม.",
            "_files": used,
            "legend": {ch: code for code, ch in CHAR.items()},
            "tiles": tiles,
        }
