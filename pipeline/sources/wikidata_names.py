"""Thai labels from Wikidata for provinces, districts, rivers, places and UNESCO sites.

Wikidata is used only for names, never for statistics.
"""

import json
import urllib.parse

from ..build.thai_util import norm_name
from ..core.source import Source, SourceInfo

ENDPOINT = "https://query.wikidata.org/sparql"

QUERIES = {
    "provinces": """
        SELECT ?iso ?en ?th WHERE {
          ?item wdt:P300 ?iso .
          FILTER(STRSTARTS(?iso, "TH-"))
          ?item rdfs:label ?en FILTER(LANG(?en) = "en")
          ?item rdfs:label ?th FILTER(LANG(?th) = "th")
        }
    """,
    "districts": """
        SELECT ?en ?th WHERE {
          VALUES ?cls { wd:Q475061 wd:Q1615161 }
          ?item wdt:P31 ?cls .
          ?item rdfs:label ?en FILTER(LANG(?en) = "en")
          ?item rdfs:label ?th FILTER(LANG(?th) = "th")
        }
    """,
    "rivers": """
        SELECT ?en ?th WHERE {
          ?item wdt:P31/wdt:P279* wd:Q4022 .
          ?item wdt:P17 wd:Q869 .
          ?item rdfs:label ?en FILTER(LANG(?en) = "en")
          ?item rdfs:label ?th FILTER(LANG(?th) = "th")
        }
    """,
    "places": """
        SELECT ?en ?th WHERE {
          ?item wdt:P31/wdt:P279* wd:Q515 .
          ?item wdt:P17 wd:Q869 .
          ?item rdfs:label ?en FILTER(LANG(?en) = "en")
          ?item rdfs:label ?th FILTER(LANG(?th) = "th")
        }
        LIMIT 4000
    """,
    "unesco": """
        SELECT ?id ?en ?th WHERE {
          ?item wdt:P757 ?id .
          ?item wdt:P17 wd:Q869 .
          ?item rdfs:label ?en FILTER(LANG(?en) = "en")
          ?item rdfs:label ?th FILTER(LANG(?th) = "th")
        }
    """,
}


def _strip_province(label: str) -> str:
    return label.removeprefix("จังหวัด").strip()


class WikidataNames(Source):
    info = SourceInfo(
        id="wikidata_names",
        title="ชื่อภาษาไทยจากวิกิสนเทศ",
        publisher="Wikidata",
        homepage="https://www.wikidata.org/",
        license="CC0",
        description="ป้ายชื่อภาษาไทยของจังหวัด อำเภอ แม่น้ำ เมือง และแหล่งมรดกโลก "
        "ใช้เฉพาะชื่อ ไม่ใช้ตัวเลขประชากรหรือเศรษฐกิจจากวิกิสนเทศ",
        used_for=["ชื่อจังหวัดและอำเภอบนแผนที่", "ชื่อแม่น้ำ", "ชื่อเมือง", "ชื่อแหล่งมรดกโลก"],
    )

    def fetch(self, force=False):
        for name, query in QUERIES.items():
            url = ENDPOINT + "?" + urllib.parse.urlencode({"format": "json", "query": " ".join(query.split())})
            self.download(url, f"{name}.json", force=force, headers={"Accept": "application/sparql-results+json"})

    def _rows(self, name):
        data = json.loads((self.raw_dir / f"{name}.json").read_text())
        return data["results"]["bindings"]

    def process(self):
        provinces = {}
        for b in self._rows("provinces"):
            iso = b["iso"]["value"]
            if not iso.startswith("TH-") or not iso[3:].isdigit():
                continue
            provinces[iso] = {"en": b["en"]["value"], "th": _strip_province(b["th"]["value"])}
        districts = {}
        for b in self._rows("districts"):
            districts[norm_name(b["en"]["value"])] = b["th"]["value"].removeprefix("อำเภอ").removeprefix("เขต").strip()
        rivers = {}
        for b in self._rows("rivers"):
            rivers[norm_name(b["en"]["value"])] = b["th"]["value"]
        places = {}
        for b in self._rows("places"):
            places.setdefault(norm_name(b["en"]["value"]), b["th"]["value"])
        unesco = {}
        for b in self._rows("unesco"):
            unesco[b["id"]["value"]] = {"en": b["en"]["value"], "th": b["th"]["value"]}
        if len(provinces) < 77:
            raise ValueError(f"Wikidata returned {len(provinces)} Thai provinces, expected 77")
        return {
            "vintage": "วิกิสนเทศ (ชื่อภาษาไทย)",
            "_files": [f"{n}.json" for n in QUERIES],
            "provinces": provinces,
            "districts": districts,
            "rivers": rivers,
            "places": places,
            "unesco": unesco,
        }
