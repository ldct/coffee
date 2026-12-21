"""Region boundaries for Singapore -> data/boundary/sg-planning-areas.geojson, WGS84, one feature per planning area with a `label`.
Shapes: geoBoundaries gbOpen SGP ADM2 (Urban Redevelopment Authority via data.gov.sg, 2016, Singapore Open Data Licence): the 55 URA
planning areas of the Master Plan 2014 ("no sea" version, so they follow the coastline, incl. the offshore islands). The only sea they
cover is land the plan reclaims (Pulau Tekong, Tuas; not all of it is there yet). Names come in capitals; labels are "Ang Mo Kio".
Usage: prep_sg_boundary.py"""
import json, os, urllib.request
SRC = "data/boundary/geoBoundaries-SGP-ADM2.geojson"   # 2 MB
URL = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/SGP/ADM2/geoBoundaries-SGP-ADM2.geojson"
if not os.path.exists(SRC): urllib.request.urlretrieve(URL, SRC)
feats = [{"type": "Feature", "properties": {"label": f["properties"]["shapeName"].title()}, "geometry": f["geometry"]}   # "NORTH-EASTERN ISLANDS"
         for f in json.load(open(SRC))["features"]]
assert len(feats) == 55
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/sg-planning-areas.geojson", "w"), ensure_ascii=False)
print(len(feats), "planning areas:", ", ".join(sorted(f["properties"]["label"] for f in feats)))
