"""Merge the per-country coffee maps (every country in countries.py, in that order) into one map: web/coffee/.
Run after build_coffee.py + build_regions.py for every country; no OSM data is reprocessed.

Writes, with chains numbered by their position in web/coffee/chains.json (0 = independent, i = chains[i-1]):
  web/coffee/chains.json      id, name, colour, logo, count, and alt: other names the chain's shops commonly go by
  web/coffee/CC/points.bin    [u32 n][f32 lon*n][f32 lat*n][u16 chain*n], loaded by the page when CC's dots come into view;
                              shops in Z-order (Morton code of lon/lat), so neighbours in the file are neighbours on the map
  web/coffee/CC/names.json    [[name, osm ref], ...] in the same order, for the list and the text filter
  web/coffee/CC/details/K.json  website, opening hours and cuisine of shops K*DCHUNK .. (K+1)*DCHUNK-1 in that order, for the
                              popup (they are not in the tiles): per shop 0 (none) or [website, opening_hours, cuisine], "" = missing
  web/coffee/CC/regions.json  {"start": id of CC's first region, "regions": [[label lon, label lat, shops, [chain, count, ...]], ...]}:
                              precomputed chain counts per region, for the region colours and the share bar at low zoom
  web/coffee/countries.geojson  one feature per country (id = index), outline for the world view, properties
                              {cc, name, n, counts: [chain, count, ...], rstart, rcount, cells: [1° cells with shops, lat+90)*360 + lon+180],
                              dchunk: shops per details file}
  web/coffee/regions.pmtiles  region shapes (layer "regions", feature id = region id, properties name, cc), via tippecanoe
and data/coffee-all.ndjson (for tippecanoe -> web/coffee/coffee.pmtiles; name, osm, chain and cc only, the details are fetched
from CC/details/ when a popup opens)."""
import json, os, shutil, struct, subprocess, numpy as np, shapely
from collections import Counter, defaultdict
from shapely.geometry import shape, mapping

from countries import COUNTRIES
CCS = [(cc, C["name"]) for cc, C in COUNTRIES.items()]
OUT = "web/coffee"
DCHUNK = 256          # shops per details file: 2 to 5 KB with brotli
DETAILS = ("website", "opening_hours", "cuisine")   # only shown in the popup: kept out of the tiles

def zorder(lon, lat):   # Morton code of 16-bit lon/lat, so sorting by it keeps nearby shops together
    def spread(v):
        v = v.astype(np.uint64)
        for sh, m in ((8, 0x00FF00FF), (4, 0x0F0F0F0F), (2, 0x33333333), (1, 0x55555555)): v = (v | (v << np.uint64(sh))) & np.uint64(m)
        return v
    x = np.clip((lon.astype(float) + 180) / 360 * 65535, 0, 65535); y = np.clip((lat.astype(float) + 90) / 180 * 65535, 0, 65535)
    return spread(x) | (spread(y) << np.uint64(1))
os.makedirs(OUT, exist_ok=True)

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

def pairs(ci):   # chain counts, biggest first, as a flat [chain, count, ...] list
    u, k = np.unique(ci, return_counts=True); o = np.argsort(-k, kind="stable")
    return [int(x) for p in zip(u[o], k[o]) for x in p]

countries, nreg, N, shopnames = [], 0, 0, defaultdict(Counter)
with open("data/regions-all.ndjson", "w") as rfh:
    for k, (cc, label) in enumerate(CCS):
        D = f"web/coffee-{cc}"; O = f"{OUT}/{cc}"; os.makedirs(O, exist_ok=True)
        buf = open(f"{D}/points.bin", "rb").read(); n = struct.unpack("<I", buf[:4])[0]
        lon = np.frombuffer(buf, np.float32, n, 4); lat = np.frombuffer(buf, np.float32, n, 4 + 4 * n)
        remap = np.array([0] + [pos[c["id"]] for c in per[cc]], np.uint16)
        ci = remap[np.frombuffer(buf, np.uint16, n, 4 + 8 * n)]
        names = json.load(open(f"{D}/names.json"))
        T = {"node": "n", "way": "w", "relation": "r"}
        props = [json.loads(line)["properties"] for line in open(f"data/coffee-{cc}.ndjson")]
        assert len(props) == n and all(T[p["osm"].split("/")[0]] + p["osm"].split("/")[1] == ref for p, (_, ref) in zip(props, names)), cc
        perm = np.argsort(zorder(lon, lat), kind="stable")      # files in Z-order; everything below uses the original order
        with open(f"{O}/points.bin", "wb") as fh:
            fh.write(struct.pack("<I", n)); fh.write(lon[perm].tobytes()); fh.write(lat[perm].tobytes()); fh.write(ci[perm].tobytes())
        json.dump([names[i] for i in perm], open(f"{O}/names.json", "w"), ensure_ascii=False, separators=(",", ":"))
        shutil.rmtree(f"{O}/details", ignore_errors=True); os.makedirs(f"{O}/details")
        det = []
        for i in perm:
            d = [props[i].get(k) or "" for k in DETAILS]
            while d and not d[-1]: d.pop()
            det.append(d or 0)
        for j in range(0, n, DCHUNK):           # not k: that is the country index, used for the feature id below
            json.dump(det[j:j + DCHUNK], open(f"{O}/details/{j // DCHUNK}.json", "w"), ensure_ascii=False, separators=(",", ":"))
        for c, (nm, _) in zip(ci.tolist(), names):
            if c and nm: shopnames[c][nm.strip().lower()] += 1
        gj = json.load(open(f"{D}/counties.geojson"))
        ri = np.frombuffer(open(f"{D}/county.bin", "rb").read(), np.uint16)
        order = np.argsort(ri, kind="stable"); bounds = np.searchsorted(ri[order], np.arange(len(gj["features"]) + 1))
        regs = []
        for f in gj["features"]:
            i = f["id"]; g = shape(f["geometry"]); p = g.representative_point()
            sel = ci[order[bounds[i]:bounds[i + 1]]]
            regs.append([round(p.x, 3), round(p.y, 3), int(len(sel)), pairs(sel)])
            rfh.write(json.dumps({"type": "Feature", "id": nreg + i, "properties": {"name": f["properties"]["name"], "cc": cc},
                                  "geometry": f["geometry"]}, ensure_ascii=False) + "\n")
        json.dump({"start": nreg, "regions": regs}, open(f"{O}/regions.json", "w"), ensure_ascii=False, separators=(",", ":"))
        outline = shapely.union_all([shape(f["geometry"]).buffer(0) for f in gj["features"]]).simplify(0.05)
        parts = [shapely.Polygon(p.exterior, [r for r in p.interiors if shapely.Polygon(r).area > 1])   # no gaps or lakes, but Lesotho stays a hole in South Africa
                 for p in getattr(outline, "geoms", [outline]) if p.area > 0.02]   # no slivers/small islands
        outline = shapely.MultiPolygon(parts)
        g = json.loads(json.dumps(mapping(outline)), parse_float=lambda x: round(float(x), 2))
        cells = np.unique(np.minimum(np.floor(lat.astype(float) + 90), 179).astype(int) * 360 + np.minimum(np.floor(lon.astype(float) + 180), 359).astype(int))
        countries.append({"type": "Feature", "id": k, "properties": {"cc": cc, "name": label, "n": n, "counts": pairs(ci), "rstart": nreg,
                          "rcount": len(regs), "cells": cells.tolist(), "dchunk": DCHUNK}, "geometry": g})
        nreg += len(regs); N += n
        print(cc, n, "points,", len(regs), "regions")
assert nreg < 2 ** 32

# what a chain's shops are commonly called besides the chain's name ("ドトールコーヒーショップ" for Doutor), so that below the zoom
# where shops are loaded, the text filter (which can only match chains there) still finds a chain by its local name
for i, c in enumerate(chains, 1):
    tot = sum(shopnames[i].values()); base = c["name"].lower()
    alt = [nm for nm, k in shopnames[i].most_common(6) if nm != base and k >= 3 and k >= 0.05 * tot][:3]
    if alt: c["alt"] = alt
    else: c.pop("alt", None)
json.dump(chains, open(f"{OUT}/chains.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump({"type": "FeatureCollection", "features": countries}, open(f"{OUT}/countries.geojson", "w"), separators=(",", ":"))
for old in ("points.bin", "names.json", "counties.geojson", "county.bin"):   # the old all-at-once files
    for suf in ("", ".br", ".gz"):
        if os.path.exists(f"{OUT}/{old}{suf}"): os.remove(f"{OUT}/{old}{suf}")
# region shapes as vector tiles: regions are only drawn from zoom 2.5 (worldMaxZoom) to 7 (Singapore: 10.5, overzoomed from 7); every
# region must survive (it gets its colour by id), so no dropping; shared borders are simplified alike so neighbours don't gap
subprocess.run(["tippecanoe", "-q", "-o", f"{OUT}/regions.pmtiles", "-f", "-l", "regions", "-Z2", "-z7", "--detect-shared-borders",
                "--no-feature-limit", "--no-tile-size-limit", "data/regions-all.ndjson"], check=True)

# vector tiles input: tag every shop with its country so each country's dots can switch on at its own zoom
with open("data/coffee-all.ndjson", "w") as fh:
    for cc, _ in CCS:
        for line in open(f"data/coffee-{cc}.ndjson"):
            f = json.loads(line); f["properties"]["cc"] = cc
            for k in DETAILS: f["properties"].pop(k, None)
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
print(N, "points,", len(chains), "chains,", nreg, "regions")
