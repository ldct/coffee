"""Regions for the aggregated low-zoom view (US counties, Japanese municipalities, French départements):
web/coffee-CC/counties.geojson (simplified, id = index) and web/coffee-CC/county.bin
(u16 region index per point in points.bin order; 65535 = none).  Usage: build_regions.py CC"""
import sys, json, struct, numpy as np, shapely
from shapely.geometry import mapping
from countries import COUNTRIES, load_regions
cc = sys.argv[1]; OUT = f"web/coffee-{cc}"
regions = load_regions(cc); tol = COUNTRIES[cc]["regions"]["simplify"]
geoms, feats = [], []
for i, (g, label) in enumerate(regions):
    geoms.append(g)
    s = g.simplify(tol, preserve_topology=True)
    gj = json.loads(json.dumps(mapping(s)), parse_float=lambda x: round(float(x), 3))
    feats.append({"type": "Feature", "id": i, "properties": {"name": label}, "geometry": gj})
json.dump({"type": "FeatureCollection", "features": feats}, open(f"{OUT}/counties.geojson", "w"), separators=(",", ":"))
buf = open(f"{OUT}/points.bin", "rb").read(); n = struct.unpack("<I", buf[:4])[0]
lon = np.frombuffer(buf, np.float32, n, 4).astype(float); lat = np.frombuffer(buf, np.float32, n, 4 + 4 * n).astype(float)
tree = shapely.STRtree(geoms)
pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
idx = np.full(n, 65535, np.uint16); idx[pi] = gi
miss = idx == 65535                                     # coastal points just outside the simplified outline: nearest region
if miss.any():
    near = tree.query_nearest(shapely.points(lon[miss], lat[miss]))
    idx[np.flatnonzero(miss)[near[0]]] = near[1]
open(f"{OUT}/county.bin", "wb").write(idx.tobytes())
print(len(feats), "regions;", int(miss.sum()), "points snapped to nearest region")
