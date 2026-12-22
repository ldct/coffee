"""Region boundaries for Poland -> data/boundary/pl-powiaty.geojson, WGS84, one feature per powiat with a `label`.
Source: geoBoundaries gbOpen POL ADM2 and ADM1 (OpenStreetMap, 2017, ODbL; 31 and 7 MB): 314 powiats and the 66 cities with powiat status, in the 16
voivodeships, each with its official number of both. They follow the coastline (the Vistula and Szczecin lagoons and the Bay of Puck are left out), don't
overlap and leave no gaps. The powiats haven't changed since, apart from villages that moved between neighbours.
Names: twelve powiats and Kraków are in English in the file ("Colberg County", "Krakow"); they get their official names. A city and the powiat around it
are told apart by the official "powiat ...ski", and ten names occur twice, so every label has the voivodeship:
"Poznań, wielkopolskie", "powiat poznański, wielkopolskie", "powiat opolski, lubelskie".
Usage: prep_pl_boundary.py"""
import collections, json, os, subprocess
import shapely
from shapely.geometry import shape, mapping
SNAP = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/POL"
F = {lvl: f"data/boundary/geoBoundaries-POL-{lvl}.geojson" for lvl in ("ADM1", "ADM2")}
for lvl, path in F.items():      # curl: the server answers Python's urllib with 403
    if not os.path.exists(path): subprocess.run(["curl", "-fsS", "-o", path, f"{SNAP}/{lvl}/geoBoundaries-POL-{lvl}.geojson"], check=True)
FIX = {"Colberg County": "powiat kołobrzeski", "Grodzisk Mazowiecki County": "powiat grodziski", "Siedlce County": "powiat siedlecki", "Żyrardów County": "powiat żyrardowski",
       "Bielsko County": "powiat bielski", "Gliwice County": "powiat gliwicki", "Racibórz County": "powiat raciborski", "Tarnowskie Góry County": "powiat tarnogórski",
       "Wodzisław County": "powiat wodzisławski", "Lipno County": "powiat lipnowski", "Kutno County": "powiat kutnowski", "Krakow": "Kraków"}
# voivodeship -> official name, powiats, cities with powiat status
VOIV = {"Lower Silesian": ("dolnośląskie", 26, 4), "Kuyavian-Pomeranian": ("kujawsko-pomorskie", 19, 4), "Lublin": ("lubelskie", 20, 4), "Lubusz": ("lubuskie", 12, 2),
        "Łódź": ("łódzkie", 21, 3), "Lesser Poland": ("małopolskie", 19, 3), "Masovian": ("mazowieckie", 37, 5), "Opole": ("opolskie", 11, 1),
        "Subcarpathian": ("podkarpackie", 21, 4), "Podlaskie": ("podlaskie", 14, 3), "Pomeranian": ("pomorskie", 16, 4), "Silesian": ("śląskie", 17, 19),
        "Świętokrzyskie": ("świętokrzyskie", 13, 1), "Warmian-Masurian": ("warmińsko-mazurskie", 19, 2), "Greater Poland": ("wielkopolskie", 31, 4),
        "West Pomeranian": ("zachodniopomorskie", 18, 3)}
def polys(g):                    # polygons only, also after make_valid (which can nest a MultiPolygon in a collection)
    return shapely.union_all([p for p in shapely.get_parts(shapely.get_parts(shapely.make_valid(g))) if p.geom_type == "Polygon"])
load = lambda lvl: [(f["properties"]["shapeName"], shape(f["geometry"])) for f in json.load(open(F[lvl]))["features"]]
voiv = [(n.replace(" Voivodeship", ""), polys(g)) for n, g in load("ADM1")]
names, shapes = zip(*load("ADM2"))
simple = shapely.coverage_simplify(list(shapes), 0.0003)     # ~25 m, all at once, so that neighbours keep the same border
out, n = [], collections.Counter()
for name, g, s in zip(names, shapes, simple):
    name = FIX.get(name, name)
    share, v = max((g.intersection(p).area / g.area, v) for v, p in voiv); assert share > 0.99, name
    city = not name.startswith("powiat "); n[v, city] += 1
    s = polys(s); assert abs(s.area / g.area - 1) < 0.01, name     # ~25 m
    out.append({"type": "Feature", "properties": {"name": name, "voivodeship": VOIV[v][0], "label": f"{name}, {VOIV[v][0]}"}, "geometry": mapping(s)})
assert {v: (n[v, False], n[v, True]) for v in VOIV} == {v: x[1:] for v, x in VOIV.items()} and len({f["properties"]["label"] for f in out}) == 380
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/pl-powiaty.geojson", "w"), ensure_ascii=False)
print(len(out), "regions:", sum(k for (v, c), k in n.items() if not c), "powiats,", sum(k for (v, c), k in n.items() if c), "cities")
