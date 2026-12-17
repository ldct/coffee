"""Counties for the aggregated view: web/coffee-us/counties.geojson (simplified, id = index) and
web/coffee-us/county.bin (u16 county index per point in points.bin order; 65535 = none)."""
import json, struct, numpy as np, shapefile, shapely
from shapely.geometry import shape, mapping
OUT = "web/coffee-us"
r = shapefile.Reader("data/boundary/cb_2023_us_county_20m.shp")
geoms, feats = [], []
for i, (shp, rec) in enumerate(zip(r.shapes(), r.records())):
    g = shape(shp.__geo_interface__); geoms.append(g)
    s = g.simplify(0.01, preserve_topology=True)
    gj = json.loads(json.dumps(mapping(s)), parse_float=lambda x: round(float(x), 3))
    feats.append({"type": "Feature", "id": i, "properties": {"name": f"{rec['NAMELSAD']}, {rec['STUSPS']}"}, "geometry": gj})
json.dump({"type": "FeatureCollection", "features": feats}, open(f"{OUT}/counties.geojson", "w"), separators=(",", ":"))
buf = open(f"{OUT}/points.bin", "rb").read(); n = struct.unpack("<I", buf[:4])[0]
lon = np.frombuffer(buf, np.float32, n, 4).astype(float); lat = np.frombuffer(buf, np.float32, n, 4 + 4 * n).astype(float)
tree = shapely.STRtree(geoms)
pi, gi = tree.query(shapely.points(lon, lat), predicate="within")
idx = np.full(n, 65535, np.uint16); idx[pi] = gi
miss = idx == 65535                                     # coastal points just outside the 1:20m outline: nearest county
if miss.any():
    near = tree.query_nearest(shapely.points(lon[miss], lat[miss]))
    idx[np.flatnonzero(miss)[near[0]]] = near[1]
open(f"{OUT}/county.bin", "wb").write(idx.tobytes())
print(len(feats), "counties;", int(miss.sum()), "points snapped to nearest county")
