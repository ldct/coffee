"""Region boundaries for Vietnam -> data/boundary/vn-districts.geojson, WGS84, one feature per district with a `label`.
Shapes: geoBoundaries gbOpen VNM ADM2 (OCHA ROAP, Government of Viet Nam, "2020", CC BY 3.0 IGO), which follow the coastline: 708 units,
i.e. the districts from before the 2025 reform (merged provinces, no districts), without the five split off in 2015 (Phú Riềng, Long Mỹ
town, Ia H'Drai, Duyên Hải town, Kỳ Anh town, still in the districts they came from). The two archipelago districts far out at sea
(Hoàng Sa, Trường Sa) are ~190 reef outlines spread over 900 km of sea without any shop and are left out: 706 regions.
Names: the shapes only have them without diacritics; OCHA's gazetteer of the same units (HDX cod-ps-vnm, vnm_admgz.xlsx, General
Statistics Office, CC BY-IGO) has the Vietnamese names and the province (the 63 of before 2025). Joined on the name, and on the area
for the 22 names used in more than one province; every province is checked against Natural Earth's shapes.
Labels: "Hoàn Kiếm, Hà Nội", "Quận 1, Hồ Chí Minh"; a town and the district of the same name are "Thị xã Cai Lậy, Tiền Giang" and
"Huyện Cai Lậy, Tiền Giang".  Usage: prep_vn_boundary.py"""
import collections, json, math, os, re, unicodedata, urllib.request, zipfile
import xml.etree.ElementTree as ET
import shapefile
from shapely.geometry import shape, mapping
SRC, GAZ = "data/boundary/geoBoundaries-VNM-ADM2.geojson", "data/boundary/hdx-vnm_admgz.xlsx"   # 44 MB, 68 kB
URLS = {SRC: "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/VNM/ADM2/geoBoundaries-VNM-ADM2.geojson",
        GAZ: "https://data.humdata.org/dataset/bf6858bf-a5a8-403b-8380-f78cd72c9fee/resource/aa7dcdd8-e34b-477a-b365-74640e3678e9/download/vnm_admgz.xlsx"}
for path, url in URLS.items():
    if not os.path.exists(path): urllib.request.urlretrieve(url, path)
OFFSHORE = {"Hoang Sa", "Truong Sa"}
FIX = {"Đăk Lắk": "Đắk Lắk", "Đăk Nông": "Đắk Nông", "TP. Thạnh Hóa": "TP. Thanh Hóa", "Thành phố Thạnh Hóa": "Thành phố Thanh Hóa"}   # gazetteer slips

def sheet(path, name):           # rows of an .xlsx sheet as dicts, header row as keys (no openpyxl here)
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; z = zipfile.ZipFile(path)
    strings = ["".join(t.text or "" for t in si.iter(n + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    i = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(n + "sheet")].index(name)
    rows = []
    for r in ET.fromstring(z.read(f"xl/worksheets/sheet{i + 1}.xml")).iter(n + "row"):
        cells = {re.sub(r"\d", "", c.get("r")): (strings[int(c.find(n + "v").text)] if c.get("t") == "s" else c.find(n + "v").text)
                 for c in r.iter(n + "c") if c.find(n + "v") is not None}
        rows.append(cells)
    return [{rows[0][k]: v for k, v in r.items()} for r in rows[1:]]
def plain(s): return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s.replace("Đ", "D").replace("đ", "d").replace("Ð", "D")).encode("ascii", "ignore").decode().lower())

gaz = collections.defaultdict(list)
for r in sheet(GAZ, "ADM2"): gaz[plain(r["ADM2_EN"])].append(r)
r = shapefile.Reader("data/boundary/ne_10m_admin_1_states_provinces.shp")
prov = [(shape(s.__geo_interface__).buffer(0), rec["name"]) for s, rec in zip(r.shapes(), r.records()) if rec["adm0_a3"] == "VNM"]
NE_NAMES = {"Đông Nam Bộ": "Đồng Nai", "Đông Bắc": "Bắc Kạn", "Đồng Bằng Sông Hồng": "Hưng Yên"}   # Natural Earth names three after their region

units = []
for f in json.load(open(SRC))["features"]:
    g = shape(f["geometry"]); n = f["properties"]["shapeName"]
    cand = gaz[plain(n)]; assert cand, n
    km2 = g.area * 12365 * math.cos(math.radians(g.centroid.y))
    c = min(cand, key=lambda c: abs(float(c["AREA_SQKM"]) - km2)); cand.remove(c)
    units.append((n, c, km2, g))
assert len(units) == 708 and not any(gaz.values())
off = []
feats = []
for n, c, km2, g in units:
    if abs(float(c["AREA_SQKM"]) / km2 - 1) > 0.02: off.append((n, c["ADM1_VI"], round(km2, 1), c["AREA_SQKM"]))
    p = re.sub(r"^(TP\.|Thành phố) *", "", unicodedata.normalize("NFC", c["ADM1_VI"]))
    p = FIX.get(p, p)
    if n in OFFSHORE: continue
    g = g.simplify(0.0003); g = g if g.is_valid else g.buffer(0)
    near = min(prov, key=lambda q: (-q[0].intersection(g).area, q[0].distance(g)))
    ne = NE_NAMES.get(near[1], near[1])
    if plain(ne).removesuffix("city") != plain(p): print("  Natural Earth disagrees:", n, "|", p, "| NE", ne)
    feats.append({"type": "Feature", "properties": {"name": re.sub(r"^TP\.? *", "Thành phố ", FIX.get(nm := unicodedata.normalize("NFC", c["ADM2_VI"]).strip(), nm)), "province": p}, "geometry": mapping(g)})
short = lambda s: s if re.match(r"Quận \d", s) else re.sub(r"^(Quận|Huyện|Thị xã|Thành phố|TP\.|TX\.) *", "", s, flags=re.I)
dup = collections.Counter((short(f["properties"]["name"]), f["properties"]["province"]) for f in feats)
for f in feats:
    q = f["properties"]; s = short(q["name"]); q["label"] = f"{s if dup[s, q['province']] == 1 else q['name']}, {q['province']}"
print("areas off:", off)
got = collections.Counter(f["properties"]["province"] for f in feats)
print(len(feats), "districts in", len(got), "provinces:", dict(sorted(got.items())))
assert len(feats) == 706 and len(got) == 63 and len({f["properties"]["label"] for f in feats}) == 706
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/vn-districts.geojson", "w"), ensure_ascii=False)
print("; ".join(sorted(f["properties"]["label"] for f in feats)))
