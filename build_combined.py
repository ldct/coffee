"""Merge the per-country coffee maps (US, Canada, Mexico, Japan, France) into one map: web/coffee/.
Run after build_coffee.py + build_regions.py for every country; no OSM data is reprocessed.

Writes web/coffee/{chains.json, points.bin, names.json, counties.geojson, county.bin, countries.geojson}
and data/coffee-all.ndjson (for tippecanoe -> web/coffee/coffee.pmtiles).
Points are concatenated country by country; the order and point ranges go into countries.geojson
(one feature per country, id = index, properties {cc, name, start, end})."""
import json, struct, numpy as np, shapely
from shapely.geometry import shape, mapping

CCS = [("us", "United States"), ("ca", "Canada"), ("mx", "Mexico"), ("jp", "Japan"), ("fr", "France")]
OUT = "web/coffee"
import os; os.makedirs(OUT, exist_ok=True)

# chains: join on id, add up counts, order by total
merged = {}
per = {}
for cc, _ in CCS:
    cs = json.load(open(f"web/coffee-{cc}/chains.json")); per[cc] = cs
    for c in cs:
        if c["id"] in merged:
            m = merged[c["id"]]; m["count"] += c["count"]
            for k in ("logo", "aspect"):
                if k in c and k not in m: m[k] = c[k]
        else:
            merged[c["id"]] = dict(c)
chains = sorted(merged.values(), key=lambda c: -c["count"])
pos = {c["id"]: i + 1 for i, c in enumerate(chains)}          # 0 = independent

lons, lats, cis, names, cidx, regions, countries = [], [], [], [], [], [], []
start = 0
for k, (cc, label) in enumerate(CCS):
    D = f"web/coffee-{cc}"
    buf = open(f"{D}/points.bin", "rb").read(); n = struct.unpack("<I", buf[:4])[0]
    lons.append(np.frombuffer(buf, np.float32, n, 4)); lats.append(np.frombuffer(buf, np.float32, n, 4 + 4 * n))
    ci = np.frombuffer(buf, np.uint16, n, 4 + 8 * n)
    remap = np.array([0] + [pos[c["id"]] for c in per[cc]], np.uint16); cis.append(remap[ci])
    names += json.load(open(f"{D}/names.json"))
    gj = json.load(open(f"{D}/counties.geojson"))
    off = len(regions)
    ri = np.frombuffer(open(f"{D}/county.bin", "rb").read(), np.uint16).astype(np.uint32)
    cidx.append(np.where(ri == 65535, 65535, ri + off).astype(np.uint16))
    for f in gj["features"]:
        f["id"] += off; f["properties"]["cc"] = cc; regions.append(f)
    outline = shapely.union_all([shape(f["geometry"]).buffer(0) for f in gj["features"]]).simplify(0.05)
    parts = [shapely.Polygon(p.exterior) for p in getattr(outline, "geoms", [outline]) if p.area > 0.02]   # no slivers/small islands
    outline = shapely.MultiPolygon(parts)
    g = json.loads(json.dumps(mapping(outline)), parse_float=lambda x: round(float(x), 2))
    countries.append({"type": "Feature", "id": k, "properties": {"cc": cc, "name": label, "start": start, "end": start + n}, "geometry": g})
    start += n
    print(cc, n, "points,", len(gj["features"]), "regions")
assert len(regions) < 65535

N = start
with open(f"{OUT}/points.bin", "wb") as fh:
    fh.write(struct.pack("<I", N))
    for a in (lons, lats, cis): fh.write(np.concatenate(a).tobytes())
open(f"{OUT}/county.bin", "wb").write(np.concatenate(cidx).tobytes())
json.dump(chains, open(f"{OUT}/chains.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(names, open(f"{OUT}/names.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump({"type": "FeatureCollection", "features": regions}, open(f"{OUT}/counties.geojson", "w"), separators=(",", ":"))
json.dump({"type": "FeatureCollection", "features": countries}, open(f"{OUT}/countries.geojson", "w"), separators=(",", ":"))

# vector tiles input: tag every shop with its country so each country's dots can switch on at its own zoom
with open("data/coffee-all.ndjson", "w") as fh:
    for cc, _ in CCS:
        for line in open(f"data/coffee-{cc}.ndjson"):
            f = json.loads(line); f["properties"]["cc"] = cc
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
print(N, "points,", len(chains), "chains,", len(regions), "regions")
