"""Region boundaries for the Philippines -> data/boundary/ph-municipalities.geojson, WGS84, one feature per city/municipality
with a `label`. Shapes: geoBoundaries gbOpen PHL ADM3 (NAMRIA / PSA via OCHA Philippines on HDX, 2020, CC BY 3.0 IGO): the 146
cities and 1,488 municipalities, with the City of Manila in its 14 districts (Binondo, Ermita, Tondo…) and Pateros. Province
from geoBoundaries PHL ADM2 (the ADM2 polygon containing each municipality); Metro Manila's four districts become "Metro Manila".
Labels: "Makati, Metro Manila", "Cebu City, Cebu", "Ermita, Manila" ("City of X" is shortened to "X").  Usage: prep_ph_boundary.py"""
import json, os, re, urllib.request
from shapely.geometry import shape, mapping
import shapely
SNAP = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/PHL"
A2, A3 = "data/boundary/geoBoundaries-PHL-ADM2.geojson", "data/boundary/geoBoundaries-PHL-ADM3.geojson"   # ~500 MB each
for lvl, path in (("ADM2", A2), ("ADM3", A3)):
    if not os.path.exists(path): urllib.request.urlretrieve(f"{SNAP}/{lvl}/geoBoundaries-PHL-{lvl}.geojson", path)

PROV_RENAME = {"Compostela Valley": "Davao de Oro",          # renamed 2019
               "City of Isabela": "Basilan",                  # independent component cities: label with the province around them
               "Cotabato City": "Maguindanao"}
prov = []
for f in json.load(open(A2))["features"]:
    n = f["properties"]["shapeName"]
    n = "Manila" if "City of Manila" in n else "Metro Manila" if n.startswith("NCR") else PROV_RENAME.get(n, n)
    prov.append((shape(f["geometry"]).simplify(0.0005), n))
tree = shapely.STRtree([g for g, _ in prov])

def city(n):
    if n == "Tondo I / II": return "Tondo"
    if n.startswith("City of "): return n[8:]                  # "City of Makati" -> "Makati"; "Cebu City" stays
    return n
feats = []
for f in json.load(open(A3))["features"]:
    g = shape(f["geometry"]).buffer(0).simplify(0.0003, preserve_topology=True)
    hits = [prov[i][1] for i in tree.query(g.representative_point(), predicate="intersects")]
    p = hits[0] if hits else prov[int(tree.query_nearest(g.representative_point())[0])][1]
    n = city(f["properties"]["shapeName"])
    if p == "Manila": label = f"{n}, Manila"                      # Manila's districts
    elif f["properties"]["shapeName"] == "City of Isabela": label = "Isabela City, Basilan"
    else: label = f"{n}, {p}"
    feats.append({"type": "Feature", "properties": {"name": f["properties"]["shapeName"], "province": p, "label": label},
                  "geometry": mapping(g)})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/ph-municipalities.geojson", "w"), ensure_ascii=False)
print(len(feats), "cities/municipalities")
for f in feats: print(f["properties"]["name"], "->", f["properties"]["label"])
