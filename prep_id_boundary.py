"""Region boundaries for Indonesia -> data/boundary/id-regencies.geojson, WGS84, one feature per kabupaten/kota with a `label`.
Shapes: geoBoundaries gbOpen IDN ADM2 (Badan Pusat Statistik via OCHA ROAP / WFP, 2020, CC BY 3.0 IGO), which follow the coastline:
519 units, of which 4 are water ("Danau" = Ranau, Singkarak, Tondano and Mooat; Danau Toba; the Cirata and Kedungombo reservoirs;
left out) and one is a forest ("Hutan", 19 km2 on Mount Ungaran; added to Semarang regency): 514 regions, i.e. the 416 kabupaten and
98 kota. Simplified to ~50 m. PIK's reclaimed islands (newer than the shapes) are added to Jakarta Utara as rough outlines.
Province by largest overlap with Natural Earth admin-1, which has the 33 provinces of before 2012; Kalimantan Utara (2012) and the
four Papuan provinces of 2022 are listed below. The count per province is checked against BPS's.
Labels: "Badung, Bali", "Kota Bandung, Jawa Barat"; a kabupaten that shares its name with a kota is "Kabupaten Bandung, Jawa Barat";
Jakarta's are just "Jakarta Selatan".  Usage: prep_id_boundary.py"""
import collections, json, os, urllib.request
import shapefile, shapely
from shapely.geometry import shape, mapping, box
SRC = "data/boundary/geoBoundaries-IDN-ADM2.geojson"   # 159 MB
URL = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IDN/ADM2/geoBoundaries-IDN-ADM2.geojson"
if not os.path.exists(SRC): urllib.request.urlretrieve(URL, SRC)

WATER = {"Danau", "Danau Toba", "Waduk Cirata", "Wadung Kedungombo"}
RENAME = {"Kota Baru": "Kotabaru",                               # a kabupaten, not a kota
          "Maluku Tenggara Barat": "Kepulauan Tanimbar", "Mamuju Utara": "Pasangkayu", "Toba Samosir": "Toba",   # renamed 2018-20
          "Mahakam Hulu": "Mahakam Ulu", "Karang Asem": "Karangasem", "Gunung Kidul": "Gunungkidul", "Tulangbawang": "Tulang Bawang",
          "Pangkajene Dan Kepulauan": "Pangkajene dan Kepulauan", "Banyu Asin": "Banyuasin"}
PROVINCE = {n: p for p, names in {
    "Jakarta": "Kepulauan Seribu",                             # not in Natural Earth
    "Kalimantan Utara": "Bulungan|Malinau|Nunukan|Tana Tidung|Kota Tarakan",
    "Papua Selatan": "Merauke|Boven Digoel|Mappi|Asmat",
    "Papua Tengah": "Nabire|Paniai|Mimika|Puncak Jaya|Puncak|Dogiyai|Intan Jaya|Deiyai",
    "Papua Pegunungan": "Jayawijaya|Lanny Jaya|Mamberamo Tengah|Nduga|Pegunungan Bintang|Tolikara|Yalimo|Yahukimo",
    "Papua Barat Daya": "Sorong|Kota Sorong|Sorong Selatan|Raja Ampat|Tambrauw|Maybrat"}.items() for n in names.split("|")}
NE_NAMES = {"Jakarta Raya": "Jakarta", "Bangka-Belitung": "Kepulauan Bangka Belitung"}
COUNTS = {"Aceh": 23, "Sumatera Utara": 33, "Sumatera Barat": 19, "Riau": 12, "Jambi": 11, "Sumatera Selatan": 17, "Bengkulu": 10,
          "Lampung": 15, "Kepulauan Bangka Belitung": 7, "Kepulauan Riau": 7, "Jakarta": 6, "Jawa Barat": 27, "Jawa Tengah": 35,
          "Yogyakarta": 5, "Jawa Timur": 38, "Banten": 8, "Bali": 9, "Nusa Tenggara Barat": 10, "Nusa Tenggara Timur": 22,
          "Kalimantan Barat": 14, "Kalimantan Tengah": 14, "Kalimantan Selatan": 13, "Kalimantan Timur": 10, "Kalimantan Utara": 5,
          "Sulawesi Utara": 15, "Sulawesi Tengah": 13, "Sulawesi Selatan": 24, "Sulawesi Tenggara": 17, "Gorontalo": 6,
          "Sulawesi Barat": 6, "Maluku": 11, "Maluku Utara": 10, "Papua Barat": 7, "Papua Barat Daya": 6, "Papua": 9,
          "Papua Selatan": 4, "Papua Tengah": 8, "Papua Pegunungan": 8}

r = shapefile.Reader("data/boundary/ne_10m_admin_1_states_provinces.shp")
prov = [(shape(s.__geo_interface__).buffer(0), rec["name"]) for s, rec in zip(r.shapes(), r.records()) if rec["adm0_a3"] == "IDN"]
units = {}
for f in json.load(open(SRC))["features"]:
    g = shape(f["geometry"]).simplify(0.0005); n = f["properties"]["shapeName"]
    units[RENAME.get(n, n)] = g if g.is_valid else g.buffer(0)
assert len(units) == 519
for n in WATER: del units[n]
units["Semarang"] = shapely.union(units["Semarang"], units.pop("Hutan").buffer(0.0002))
for b in ((106.713, -6.088, 106.7275, -6.069), (106.729, -6.097, 106.753, -6.078)):   # Pantai Kita, Pantai Maju
    units["Kota Jakarta Utara"] = shapely.union(units["Kota Jakarta Utara"], box(*b))
kota = {n[5:] for n in units if n.startswith("Kota ")}
feats = []
for n, g in units.items():
    p = PROVINCE.get(n)
    if not p:
        a, p = max((g.intersection(q).area, name) for q, name in prov); assert a > 0, n
        p = NE_NAMES.get(p, p)
    name = n[5:] if n.startswith("Kota Jakarta") else f"Kabupaten {n}" if n in kota else n
    label = name if p == "Jakarta" and name.startswith("Jakarta") else f"{name}, {p}"
    feats.append({"type": "Feature", "properties": {"name": n, "province": p, "label": label}, "geometry": mapping(g)})
got = collections.Counter(f["properties"]["province"] for f in feats)
print("provinces off:", {p: (got[p], COUNTS.get(p)) for p in set(got) | set(COUNTS) if got[p] != COUNTS.get(p)})
assert got == COUNTS and len(feats) == 514 and len({f["properties"]["label"] for f in feats}) == 514
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/id-regencies.geojson", "w"), ensure_ascii=False)
print(len(feats), "regencies and cities in", len(got), "provinces")
print("; ".join(sorted(f["properties"]["label"] for f in feats)))
