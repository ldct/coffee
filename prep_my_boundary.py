"""Region boundaries for Malaysia -> data/boundary/my-districts.geojson, WGS84, one feature per district with a `label`.
Shapes: geoBoundaries gbOpen MYS ADM2 (geoBoundaries / citypopulation.de, 2020, CC BY 3.0): the 159 districts (daerah;
Sarawak's and Sabah's districts, Kelantan's jajahan incl. Kecil Lojing), which already follow the coastline. Putrajaya isn't
separate there (it is inside Sepang), so it is cut out of Sepang with the geoBoundaries MYS ADM1 shape of Putrajaya: 160 regions.
State from geoBoundaries MYS ADM1 (largest overlap). Labels: "Petaling, Selangor", "Timur Laut, Penang"; the federal territories
are just "Kuala Lumpur", "Putrajaya", "Labuan", and Perlis (one district) "Perlis".  Usage: prep_my_boundary.py"""
import json, os, urllib.request
from shapely.geometry import shape, mapping
SNAP = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/MYS"
A1, A2 = "data/boundary/geoBoundaries-MYS-ADM1.geojson", "data/boundary/geoBoundaries-MYS-ADM2.geojson"   # 1-2 MB each
for lvl, path in (("ADM1", A1), ("ADM2", A2)):
    if not os.path.exists(path): urllib.request.urlretrieve(f"{SNAP}/{lvl}/geoBoundaries-MYS-{lvl}.geojson", path)

FT = {"Kuala Lumpur", "Putrajaya", "Labuan"}                  # federal territories
states = [(shape(f["geometry"]).buffer(0), f["properties"]["shapeName"]) for f in json.load(open(A1))["features"]]
putrajaya = next(g for g, n in states if n == "Putrajaya")
feats = []
def add(g, name, state):
    label = name if state in FT or name == state else f"{name}, {state}"   # Perlis has no districts
    feats.append({"type": "Feature", "properties": {"name": name, "state": state, "label": label}, "geometry": mapping(g)})
for f in json.load(open(A2))["features"]:
    g, n = shape(f["geometry"]).buffer(0), f["properties"]["shapeName"]
    if n == "Sepang": g = g.difference(putrajaya)
    st = max(states, key=lambda s: g.intersection(s[0]).area if s[1] != "Putrajaya" else 0)[1]
    add(g, {"Nabawan / Persiangan": "Nabawan", "Kulaijaya": "Kulai"}.get(n, n), st)          # Kulaijaya: renamed Kulai in 2015
add(putrajaya, "Putrajaya", "Putrajaya")
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/my-districts.geojson", "w"), ensure_ascii=False)
print(len(feats), "districts")
for f in feats: print(f["properties"]["label"])
