"""Copy a checked-in extract into data/raw and cite the publisher URL in the manifest.

Used when the publisher's host blocks this environment (HTTP 403) or the file is
an .xls/.pdf the standard library does not parse. The numbers in the extract are
the publisher's; the note says how they were read.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from ..core.fetch import read_manifest
from ..core.paths import RAW
from ..core.store import atomic_write_text


def cite_vendor(source_id: str, rel_path: str, vendor: Path, url: str, note: str) -> Path:
    data = vendor.read_bytes()
    dest = RAW / source_id / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.read_bytes() != data:
        dest.write_bytes(data)
    manifest = read_manifest(source_id)
    manifest[rel_path] = {
        "url": url,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "retrieved": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": note,
    }
    atomic_write_text(RAW / source_id / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False))
    print(f"    vendor {source_id}/{rel_path} ({len(data)} bytes) cited as {url}")
    return dest
