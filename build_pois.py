"""Step 2 of the POI master: tag every POI in data/rg/ (extract_pois.py) with its country and write
data/pois/cc=XX/*.parquet (hive-partitioned by country, zstd).  Everything downstream reads one country with
    read_parquet('data/pois/cc=fr/*.parquet')

Country of a point, first match wins:
 1. a detailed country (countries.py) whose own `outline` contains it, or whose outline buffered by ~500 m does and the
    point isn't inside another Natural Earth country (piers, coast; not Basel cafes just across the German border).
    These outlines are much better at borders than Natural Earth, whose 1:10m lines are off by a few km along rivers
    (St. Lawrence, Mekong, Rhine).
 2. the Natural Earth 10m admin-0 polygon containing it, else the nearest one within ~5 km, else 'zz' (open sea).
    cc = lower-case ISO 3166 alpha-2 (ISO_A2_EH); the few units without one use their ADM0_A3 (e.g. 'cyn').
    If that is a detailed country the point is outside of (e.g. a Brockville, Ontario cafe that Natural Earth puts in
    the US), the nearest other country within ~5 km is used, else '<cc>-x' (outlying parts the detailed map leaves out,
    e.g. Cocos Islands 'au-x').  France's overseas départements get their own ISO codes (gf, gp, mq, re, yt).

Input: data/rg/ if complete, else the existing master (so data/rg/ can be deleted after the first build).
Rerun after adding a detailed country or changing an outline.  ~9 min on 2 cores (1.5 of them loading the outlines): whole 0.25° grid cells inside one
polygon are assigned at once, only points in cells crossed by a border are tested one by one."""
import os, sys, glob, json, time, shutil, multiprocessing as mp
import numpy as np, shapely, shapefile, pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq, pyarrow.dataset as ds, duckdb
from shapely.geometry import shape
from shapely.ops import unary_union

NE = "data/boundary/ne_10m_admin_0_countries.geojson"     # https://www.naturalearthdata.com/ (admin 0 countries, 10m)
TMP, OUT = "data/pois-tmp", "data/pois"
CELL, BUF, NEAR = 0.25, 0.005, 0.05
OVERSEAS = {"gf": (-55, 2, -51, 6.5), "gp": (-62, 15.8, -60.8, 16.6), "mq": (-61.3, 14.3, -60.7, 15),
            "re": (55, -21.5, 56, -20.7), "yt": (44.9, -13.1, 45.4, -12.5)}

def ne_code(p): return (p["ISO_A2_EH"] if p["ISO_A2_EH"] != "-99" else p["ADM0_A3"]).lower()

def load_outlines():
    """[(cc, outline, outline buffered by BUF)] for the detailed countries; cached in data/outlines.pkl (unioning
    thousands of regions takes ~1.5 min) and rebuilt when an outline setting or input file changes."""
    import pickle, hashlib
    from countries import COUNTRIES
    def mt(f): return os.path.getmtime(f) if f and os.path.exists(f) else 0
    key = hashlib.sha1(repr([(cc, C.get("outline"), C.get("outline_drop"), mt(C.get("outline")), C["regions"]["file"], mt(C["regions"]["file"]),
                              C["regions"].get("presimplify"), (C["regions"].get("parent") or [None])[0]) for cc, C in COUNTRIES.items()]
                            + [mt(NE), BUF, NEAR, open(__file__).read().split("def load_outlines")[1].split("def init")[0]]).encode()).hexdigest()
    try:
        k, out = pickle.load(open("data/outlines.pkl", "rb"))
        if k == key: return out
    except Exception: pass
    out = build_outlines(); pickle.dump((key, out), open("data/outlines.pkl", "wb"))
    return out

def build_outlines():
    from countries import COUNTRIES, load_regions
    ne = json.load(open(NE))["features"]
    out = []
    for cc, C in COUNTRIES.items():
        o = C.get("outline")
        if not o: continue
        if o == "regions": g = unary_union([g.buffer(0) for g, _ in load_regions(cc)])
        elif o.endswith(".shp"): g = shape(shapefile.Reader(o).shape(0).__geo_interface__)
        else: g = unary_union([shape(f["geometry"]) for f in json.load(open(o))["features"]])
        if C.get("outline_drop"):     # e.g. the US Census outline includes Puerto Rico; Natural Earth (and the world view) keep it separate
            g = g.difference(unary_union([shape(f["geometry"]).buffer(NEAR) for f in ne if ne_code(f["properties"]) in C["outline_drop"]]))
        out.append((cc, g, g.buffer(BUF)))
    return out

def init(outlines):
    global geoms, tree, codes, OUTL, ne_cache
    feats = json.load(open(NE))["features"]
    geoms = np.array([shape(f["geometry"]) for f in feats]); shapely.prepare(geoms)
    tree = shapely.STRtree(geoms)
    codes = np.array([ne_code(f["properties"]) for f in feats] + ["zz"], dtype=object)
    OUTL = []
    for cc, g, gb in outlines:
        assert cc in codes, cc
        shapely.prepare(g); shapely.prepare(gb)
        OUTL.append((cc, g, gb, gb.bounds, {}, {}))
    ne_cache = {}

def cells(lon, lat):
    cx, cy = np.floor(lon / CELL).astype(np.int64), np.floor(lat / CELL).astype(np.int64)
    uk, first, inv = np.unique(cx * 10000 + cy, return_index=True, return_inverse=True)
    x0, y0 = cx[first] * CELL, cy[first] * CELL
    return uk, shapely.box(x0, y0, x0 + CELL, y0 + CELL), inv

def inside(P, cache, lon, lat):
    """contains_xy(P, lon, lat), deciding whole grid cells at once where P covers them or misses them."""
    uk, boxes, inv = cells(lon, lat)
    st = np.array([cache.get(k, -1) for k in uk], np.int8)
    new = st < 0
    if new.any():
        b = boxes[new]
        s = np.where(shapely.contains(P, b), 1, np.where(shapely.disjoint(P, b), 0, 2)).astype(np.int8)
        st[new] = s; cache.update(zip(uk[new].tolist(), s.tolist()))
    s = st[inv]; res = s == 1; m = np.flatnonzero(s == 2)
    if len(m): res[m] = shapely.contains_xy(P, lon[m], lat[m])
    return res

def natural_earth(lon, lat, pts):
    """Index into geoms (len(geoms) = none) of the Natural Earth polygon containing each point, else nearest within NEAR;
    and whether the point is actually inside it."""
    NONE = len(geoms)
    uk, boxes, inv = cells(lon, lat)
    st = np.array([ne_cache.get(k, -1) for k in uk], np.int64)      # >= 0 polygon covering the cell, -1 unknown, -2 mixed/none
    new = np.flatnonzero(st == -1)
    if len(new):
        bi, gi = tree.query(boxes[new], predicate="intersects")
        cnt = np.bincount(bi, minlength=len(new))
        s = np.full(len(new), -2)
        one = np.flatnonzero(cnt == 1)
        if len(one):
            g1 = gi[np.searchsorted(bi, one)]
            ok = shapely.contains(geoms[g1], boxes[new][one]); s[one[ok]] = g1[ok]
        st[new] = s; ne_cache.update(zip(uk[new].tolist(), s.tolist()))
    ci = st[inv]
    m = np.flatnonzero(ci < 0); ci[m] = NONE
    if len(m):
        pi, gi = tree.query(pts[m], predicate="within"); ci[m[pi]] = gi
    strict = ci != NONE
    miss = np.flatnonzero(~strict)
    if len(miss):
        near = tree.query_nearest(pts[miss], max_distance=NEAR); ci[miss[near[0]]] = near[1]
    return ci, strict

def inbox(lon, lat, b): return (lon >= b[0]) & (lat >= b[1]) & (lon <= b[2]) & (lat <= b[3])

def tag(job):
    i, path = job
    out = f"{TMP}/{i}.parquet"
    if os.path.exists(out): return 0
    t = pq.read_table(path)
    if "cc" in t.column_names: t = t.drop(["cc"])            # re-tagging the existing master
    t = t.filter(pc.is_valid(t["lon"]))
    lon, lat = t["lon"].to_numpy().astype(float), t["lat"].to_numpy().astype(float)
    pts = shapely.points(lon, lat)
    cc = np.full(len(t), "", dtype=object)
    done = np.zeros(len(t), bool)
    for D, g, gb, bb, c0, c1 in OUTL:                          # 1. inside a detailed country's own outline
        m = np.flatnonzero(~done & inbox(lon, lat, bb))
        if len(m): hit = m[inside(g, c0, lon[m], lat[m])]; cc[hit] = D; done[hit] = True
    rest = np.flatnonzero(~done)                               # 2. Natural Earth for everything else
    strict = np.zeros(len(t), bool)
    if len(rest):
        ci, st = natural_earth(lon[rest], lat[rest], pts[rest]); cc[rest] = codes[ci]; strict[rest] = st
    for D, g, gb, bb, c0, c1 in OUTL:                          # 3. within ~500 m of a detailed country's outline (piers, coast),
        m = np.flatnonzero(~done & inbox(lon, lat, bb) & (~strict | (cc == D)))   # unless inside another country
        if len(m): hit = m[inside(gb, c1, lon[m], lat[m])]; cc[hit] = D; done[hit] = True
    detailed = {o[0] for o in OUTL}
    bad = np.flatnonzero(~done & np.isin(cc, list(detailed)))  # 4. Natural Earth says detailed country D, D's outline disagrees
    if len(bad):
        pi, gi = tree.query(pts[bad], predicate="dwithin", distance=NEAR)
        keep = codes[gi] != cc[bad[pi]]
        pi, gi = pi[keep], gi[keep]
        alt = np.full(len(bad), -1); best = np.full(len(bad), np.inf)
        for p, g, d in zip(pi, gi, shapely.distance(pts[bad[pi]], geoms[gi])):
            if d < best[p]: best[p], alt[p] = d, g
        cc[bad[alt >= 0]] = codes[alt[alt >= 0]]
        rest = bad[alt < 0]; cc[rest] = cc[rest] + "-x"
    for k, b in OVERSEAS.items(): cc[(cc == "fr-x") & inbox(lon, lat, b)] = k
    pq.write_table(t.append_column("cc", pa.array(cc, pa.string())), out + ".tmp"); os.rename(out + ".tmp", out)
    return len(t)

if __name__ == "__main__":
    t0 = time.time()
    files = sorted(glob.glob("data/rg/*.parquet"), key=lambda p: int(os.path.basename(p).split(".")[0]))
    if len(files) != 514:                                      # no raw row groups (deleted to save 1.6 GB): re-tag the master itself
        files = sorted(glob.glob(f"{OUT}/*/*.parquet"))
        assert files, "no input: run extract_pois.py first"
        print(f"data/rg/ incomplete, re-tagging the {len(files)} files of {OUT}/", flush=True)
    outlines = load_outlines()
    print(f"[{time.time()-t0:5.0f}s] {len(outlines)} detailed-country outlines loaded", flush=True)
    os.makedirs(TMP, exist_ok=True)
    with mp.Pool(os.cpu_count(), init, (outlines,)) as pool:
        for i, _ in enumerate(pool.imap_unordered(tag, list(enumerate(files))), 1):
            if i % 50 == 0: print(f"[{time.time()-t0:5.0f}s] {i}/{len(files)} files tagged", flush=True)
    # streamed with pyarrow (DuckDB's partitioned COPY spilled >8 GB of temp files); small countries are buffered to the end
    print(f"[{time.time()-t0:5.0f}s] writing {OUT}/", flush=True)
    shutil.rmtree(OUT + "-new", ignore_errors=True)
    ds.write_dataset(ds.dataset(TMP, format="parquet"), OUT + "-new", format="parquet",
                     partitioning=ds.partitioning(pa.schema([("cc", pa.string())]), flavor="hive"),
                     file_options=ds.ParquetFileFormat().make_write_options(compression="zstd"),
                     min_rows_per_group=50_000, max_rows_per_group=500_000, max_rows_per_file=1_000_000, max_open_files=1000, basename_template="part-{i}.parquet")
    shutil.rmtree(TMP)
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.rename(OUT + "-new", OUT)
    top = duckdb.sql(f"SELECT cc, count(*) n FROM read_parquet('{OUT}/*/*.parquet') GROUP BY 1 ORDER BY 2 DESC").fetchall()
    print(f"done in {time.time()-t0:.0f}s: {sum(x[1] for x in top):,} POIs in {len(top)} countries; top:", ", ".join(f"{c} {k:,}" for c, k in top[:12]))
