import csv

from ..core.source import Source, SourceInfo

# ETOPO1 (1 arc-minute) via NOAA ERDDAP, sampled every 2nd point (~3.7 km).
# The window covers Thailand, the Gulf, the Andaman coast and a margin into neighbouring countries.
STRIDE = 2
LAT, LON = (3, 22), (96, 108)
URL = (
    "https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv"
    f"?altitude%5B({LAT[0]}):{STRIDE}:({LAT[1]})%5D%5B({LON[0]}):{STRIDE}:({LON[1]})%5D"
)
FILE = f"etopo_lat{LAT[0]}_{LAT[1]}_lon{LON[0]}_{LON[1]}_stride{STRIDE}.csv"


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="แบบจำลองความสูง ETOPO1",
        publisher="NOAA National Centers for Environmental Information (ผ่าน ERDDAP)",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="สาธารณสมบัติ (ผลงานรัฐบาลสหรัฐ)",
        description="ความสูงพื้นดินและความลึกทะเล ตัวอย่างทุก ~3.7 กม. ครอบคลุมประเทศไทย อ่าวไทย ทะเลอันดามัน "
        "และชายแดนประเทศเพื่อนบ้าน ความขรุขระของแต่ละหกเหลี่ยมมาจากค่าเฉลี่ยและส่วนเบี่ยงเบนมาตรฐานของจุดในหกเหลี่ยม",
        used_for=["ความสูงและความขรุขระ", "เงาเขา", "ความลึกทะเล"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        lat, lon, alt = [], [], []
        with open(self.raw_dir / FILE, newline="") as f:
            rows = csv.reader(f)
            next(rows), next(rows)
            for la, lo, al in rows:
                if al == "NaN":
                    continue
                lat.append(round(float(la), 4))
                lon.append(round(float(lo), 4))
                alt.append(int(float(al)))
        return {
            "vintage": "ETOPO1 ความละเอียด 1 ลิปดา ตัวอย่างทุก ~3.7 กม.",
            "_files": [FILE],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
