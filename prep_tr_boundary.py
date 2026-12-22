"""Region boundaries for Turkey -> data/boundary/tr-districts.geojson, WGS84, one feature per district (ilçe) with a `label`.
Source: geoBoundaries gbOpen TUR ADM2 and ADM1 (OpenStreetMap, 2021, ODbL; 16 and 10 MB). The API says ADM2 has 999 units, but the file has the
official 973 districts, and each of the 81 provinces has its official number. They follow the coastline, don't overlap and leave no gaps; the
islands (Gökçeada, Bozcaada, Adalar, Marmara...) are in, except a few that only ADM1 has (Uzunada, İmralı...), which are added to the nearest
district of their province. Lakes (Van, Tuz, Beyşehir) belong to the districts around them.
Names: the central districts are "X merkez", "X (merkez)", "X Merkez"... in the file; they become "Merkez, X". Others in English or misspelt are fixed.
23 names occur in two or three provinces, so every label has the province: "Kadıköy, İstanbul", "Merkez, Sivas", "Edremit, Van".
Usage: prep_tr_boundary.py"""
import collections, json, math, os, re, subprocess
import shapely
from shapely.geometry import shape, mapping
SNAP = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/TUR"
F = {lvl: f"data/boundary/geoBoundaries-TUR-{lvl}.geojson" for lvl in ("ADM1", "ADM2")}
for lvl, path in F.items():      # curl: the server answers Python's urllib with 403
    if not os.path.exists(path): subprocess.run(["curl", "-fsS", "-o", path, f"{SNAP}/{lvl}/geoBoundaries-TUR-{lvl}.geojson"], check=True)
FIX = {"Prince Islands": "Adalar", "Imbros": "Gökçeada", "Giresun District": "Merkez", "Ardahan": "Merkez", "Gediz Merkez": "Gediz", "Ayvacik": "Ayvacık",
       "Ulukisla": "Ulukışla", "İbradi": "İbradı", "Şarkîkaraağaç": "Şarkikaraağaç", "Rize merkezi": "Merkez"}
COUNT = dict(zip("Adana Adıyaman Afyonkarahisar Ağrı Aksaray Amasya Ankara Antalya Ardahan Artvin Aydın Balıkesir Bartın Batman Bayburt Bilecik Bingöl Bitlis Bolu "
                 "Burdur Bursa Çanakkale Çankırı Çorum Denizli Diyarbakır Düzce Edirne Elazığ Erzincan Erzurum Eskişehir Gaziantep Giresun Gümüşhane Hakkari Hatay Iğdır "
                 "Isparta İstanbul İzmir Kahramanmaraş Karabük Karaman Kars Kastamonu Kayseri Kırıkkale Kırklareli Kırşehir Kilis Kocaeli Konya Kütahya Malatya Manisa "
                 "Mardin Mersin Muğla Muş Nevşehir Niğde Ordu Osmaniye Rize Sakarya Samsun Siirt Sinop Sivas Şanlıurfa Şırnak Tekirdağ Tokat Trabzon Tunceli Uşak Van "
                 "Yalova Yozgat Zonguldak".split(),
    [15, 9, 18, 8, 8, 7, 25, 19, 6, 9, 17, 20, 4, 6, 3, 8, 8, 7, 9, 11, 17, 12, 12, 14, 19, 17, 8, 9, 11, 9, 20, 14, 9, 16, 6, 5, 15, 4, 13, 39, 30, 11, 6, 6, 8, 20, 16, 9, 8, 7, 4, 12,
     31, 13, 13, 17, 10, 13, 13, 6, 8, 6, 19, 7, 12, 16, 17, 7, 9, 17, 13, 7, 11, 12, 18, 8, 6, 13, 6, 14, 8]))   # districts per province since 2018

prov = [(shape(f["geometry"]), f["properties"]["shapeName"].replace("â", "a")) for f in json.load(open(F["ADM1"]))["features"]]
tree = shapely.STRtree([g for g, _ in prov])
feats = json.load(open(F["ADM2"]))["features"]
raw = [shape(f["geometry"]) for f in feats]
def km2(g): return g.area * 12365 * math.cos(math.radians(39))
def polys(g): return shapely.union_all([p for p in shapely.get_parts(shapely.get_parts(shapely.make_valid(g))) if p.geom_type == "Polygon"])   # collections can hold MultiPolygons
# ~50 m, neighbours keep a common border
geoms = [polys(g) for g in shapely.coverage_simplify(raw, 0.0005)]
whole = shapely.union_all(raw)
isles = [(p, name) for g, name in prov for p in shapely.get_parts(g) if km2(p) > 0.3 and not p.intersects(whole)]
out = []
for f, g in zip(feats, geoms):
    n = f["properties"]["shapeName"].strip(); r = shape(f["geometry"])
    share, p = max((prov[i][0].intersection(r).area / r.area, prov[i][1]) for i in tree.query(r)); assert share > 0.99, (n, p, share)
    assert abs(g.area / r.area - 1) < 0.02, (n, p, km2(r), km2(g))
    n = FIX.get(n) or ("Merkez" if re.search(r"\bmerkez\b", n.lower()) else n)
    out.append({"type": "Feature", "properties": {"name": n, "province": p, "label": f"{n}, {p}"}, "geometry": g})
for i, p in isles:
    d = min((f for f in out if f["properties"]["province"] == p), key=lambda f: f["geometry"].distance(i))
    d["geometry"] = d["geometry"].union(i.simplify(0.0005)); print(f"  island at {i.centroid.x:.2f}, {i.centroid.y:.2f} ({km2(i):.1f} km2) to", d["properties"]["label"])
for f in out: f["geometry"] = mapping(f["geometry"])
per = collections.Counter(f["properties"]["province"] for f in out)
print(len(out), "districts in", len(per), "provinces,", sum(f["properties"]["name"] == "Merkez" for f in out), "of them Merkez")
assert len(out) == 973 and per == COUNT and len({f["properties"]["label"] for f in out}) == 973
out = json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 5))
for f in out:
    g = shape(f["geometry"])
    if not g.is_valid: f["geometry"] = mapping(polys(g)); assert polys(g).area > 0.99 * g.area, f["properties"]
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/tr-districts.geojson", "w"), ensure_ascii=False)
print("; ".join(sorted(f["properties"]["label"] for f in out)))
