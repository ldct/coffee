"""Region boundaries for Taiwan -> data/boundary/tw-townships.geojson, WGS84, one feature per township/district with a `label`.
Shapes: geoBoundaries gbOpen TWN ADM2 (OpenStreetMap, 2017, clipped to the coastline; 368 townships, county-level cities'
districts and special municipalities' districts, incl. Penghu, Kinmen, Matsu and Pratas). Its names are a mix of English
and Chinese, so the English name comes from the Ministry of the Interior's township boundaries (TOWNENG / COUNTYENG,
as republished in https://github.com/dkaoster/taiwan-atlas, towns-10t.json, 2021): the MOI township overlapping each
polygon most. Labels: "Da'an District, Taipei", "Puli Township, Nantou County".  Usage: prep_tw_boundary.py"""
import json, os, urllib.request, collections
from shapely.geometry import shape, mapping, Polygon, MultiPolygon
import shapely
GB = "data/boundary/geoBoundaries-TWN-ADM2.geojson"
MOI = "data/boundary/taiwan-atlas-towns-10t.json"
if not os.path.exists(GB):
    urllib.request.urlretrieve("https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/TWN/ADM2/geoBoundaries-TWN-ADM2.geojson", GB)
if not os.path.exists(MOI):
    urllib.request.urlretrieve("https://cdn.jsdelivr.net/npm/taiwan-atlas@2021.9.20/towns-10t.json", MOI)

topo = json.load(open(MOI))
(sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
arcs = []
for a in topo["arcs"]:                      # quantized, delta-encoded
    x = y = 0; pts = []
    for dx, dy in a: x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)
def ring(ix): 
    pts = []
    for i in ix:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts += a if not pts else a[1:]
    return pts
def geom(g):
    polys = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
    return MultiPolygon([Polygon(ring(p[0]), [ring(h) for h in p[1:]]) for p in polys]).buffer(0)
moi = [(geom(g), g["properties"]) for g in topo["objects"]["towns"]["geometries"]]
tree = shapely.STRtree([g for g, _ in moi])

def county(p):                              # "Taipei City" -> "Taipei", "New Taipei City" -> "New Taipei"; counties keep "County"
    c = p["COUNTYENG"]
    return c[:-5] if c.endswith(" City") else c
feats, used = [], collections.Counter()
for f in json.load(open(GB))["features"]:
    g = shape(f["geometry"]).buffer(0)
    ov = [(moi[i][0].intersection(g).area, i) for i in tree.query(g)]
    a, i = max(ov)
    p = moi[i][1]; used[i] += 1
    assert a > 0.5 * g.area or g.area < 1e-4, (f["properties"]["shapeName"], p["TOWNENG"], a / g.area)
    label = f"{p['TOWNENG']}, {county(p)}"
    feats.append({"type": "Feature", "properties": {"code": p["TOWNCODE"], "name_zh": p["COUNTYNAME"] + p["TOWNNAME"], "label": label},
                  "geometry": mapping(g.simplify(0.0002, preserve_topology=True))})
assert max(used.values()) == 1 and len(used) == len(moi), (len(used), len(moi), [moi[i][1]["TOWNENG"] for i, n in used.items() if n > 1])
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/tw-townships.geojson", "w"), ensure_ascii=False)
print(len(feats), "townships/districts")
for f in feats: print(f["properties"]["code"], f["properties"]["name_zh"], "->", f["properties"]["label"])
