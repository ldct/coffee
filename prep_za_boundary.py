"""Region boundaries for South Africa -> data/boundary/za-municipalities.geojson, WGS84, one feature per municipality with a `label`.
Source: geoBoundaries gbOpen ZAF ADM3 and ADM1 (Municipal Demarcation Board via OCHA ROSEA, 2020, CC BY 3.0 IGO; 51 and 20 MB): the 205 local and
8 metropolitan municipalities in 9 provinces, as they have been since 2016. They follow the coastline (Robben Island is in, the Prince Edward Islands
aren't), don't overlap and leave no gap but one hole: Lesotho.
Names: a few are misspelt or old in the file and get the official one (Mahikeng, JB Marks, Fetakgomo Tubatse...). Emalahleni occurs twice, so every
label has the province: "City of Cape Town, Western Cape", "Emalahleni, Mpumalanga".
Usage: prep_za_boundary.py"""
import collections, json, math, os, subprocess
import shapely
from shapely.geometry import shape, mapping
SNAP = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/ZAF"
F = {lvl: f"data/boundary/geoBoundaries-ZAF-{lvl}.geojson" for lvl in ("ADM1", "ADM3")}
for lvl, path in F.items():      # curl: the server answers Python's urllib with 403
    if not os.path.exists(path): subprocess.run(["curl", "-fsS", "-o", path, f"{SNAP}/{lvl}/geoBoundaries-ZAF-{lvl}.geojson"], check=True)
FIX = {"Local Municipality of Madibeng": "Madibeng", "Mafikeng": "Mahikeng", "Ventersdorp/Tlokwe": "JB Marks", "Greater Tubatse/Fetakgomo": "Fetakgomo Tubatse",
       "Modimolle/Mookgophong": "Modimolle-Mookgophong", "Kagisano/Molopo": "Kagisano-Molopo", "Mbombela": "City of Mbombela", "Thembisile": "Thembisile Hani",
       "The Msunduzi": "Msunduzi", "Kheis": "!Kheis", "Kai Garib": "Kai !Garib", "Sol Plaatjie": "Sol Plaatje", "Mfolozi": "uMfolozi",
       "Dr Beyers Naude": "Dr Beyers Naudé", "Mbizana": "Winnie Madikizela-Mandela"}
COUNT = {"Eastern Cape": 33, "Free State": 19, "Gauteng": 9, "KwaZulu-Natal": 44, "Limpopo": 22, "Mpumalanga": 17, "North West": 18, "Northern Cape": 26, "Western Cape": 25}

prov = [(shape(f["geometry"]), f["properties"]["shapeName"].replace("Nothern", "Northern")) for f in json.load(open(F["ADM1"]))["features"]]
feats = json.load(open(F["ADM3"]))["features"]
raw = [shape(f["geometry"]) for f in feats]
def km2(g): return g.area * 12365 * math.cos(math.radians(29))
def polys(g): return shapely.union_all([p for p in shapely.get_parts(shapely.get_parts(shapely.make_valid(g))) if p.geom_type == "Polygon"])   # collections can hold MultiPolygons
geoms = [polys(g) for g in shapely.coverage_simplify(raw, 0.0005)]      # ~50 m, neighbours keep a common border
out = []
for f, r, g in zip(feats, raw, geoms):
    n = f["properties"]["shapeName"].strip()
    share, p = max((q.intersection(r).area / r.area, name) for q, name in prov); assert share > 0.99, (n, p, share)
    assert abs(g.area / r.area - 1) < 0.02, (n, p, km2(r), km2(g))
    n = FIX.get(n, n)
    out.append({"type": "Feature", "properties": {"name": n, "province": p, "label": f"{n}, {p}"}, "geometry": mapping(g)})
per = collections.Counter(f["properties"]["province"] for f in out)
print(len(out), "municipalities:", dict(per))
assert len(out) == 213 and per == COUNT and len({f["properties"]["label"] for f in out}) == 213
out = json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 5))
for f in out:
    g = shape(f["geometry"])
    if not g.is_valid: f["geometry"] = mapping(polys(g)); assert polys(g).area > 0.99 * g.area, f["properties"]
u = shapely.union_all([shape(f["geometry"]) for f in out])
holes = [shapely.Polygon(r) for p in shapely.get_parts(u) for r in p.interiors]
print("area", round(km2(u)), "km2; islands:", [(round(p.centroid.x, 2), round(p.centroid.y, 2), round(km2(p), 1)) for p in shapely.get_parts(u) if km2(p) < 1e5],
      "holes over 1 km2:", [(round(h.centroid.x, 2), round(h.centroid.y, 2), round(km2(h))) for h in holes if km2(h) > 1])
assert sum(km2(h) > 1 for h in holes) == 1        # Lesotho
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/za-municipalities.geojson", "w"), ensure_ascii=False)
print("; ".join(sorted(f["properties"]["label"] for f in out)))
