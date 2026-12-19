"""Fetch display columns for ALL rows in the row groups overlapping any of several bboxes (no clipping).
Usage: extract_rowgroups.py NAME "W,S,E,N" ["W,S,E,N" ...]  -> data/rg_NAME/<rg>.parquet (one file per row group; resumable)
Row groups another country already fetched (data/rg_*/, same columns) are hard-linked instead of fetched again."""
import sys, os, glob, time, threading, concurrent.futures as cf
import pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc, duckdb
from httpfile import HTTPRangeFile
URL = "https://data.openstreetmap.us/layercake/pois.parquet"; SIZE = 4764650109
name, boxes = sys.argv[1], [tuple(map(float, b.split(","))) for b in sys.argv[2:]]
rgs = set()
for W, S, E, N in boxes:
    rgs |= {r[0] for r in duckdb.sql("""SELECT row_group_id FROM 'data/pois_meta.parquet' GROUP BY 1
      HAVING min(CASE WHEN path_in_schema='bbox, xmin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, xmax' THEN stats_max::DOUBLE END) >= ?
         AND min(CASE WHEN path_in_schema='bbox, ymin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, ymax' THEN stats_max::DOUBLE END) >= ?""",
      params=[E, W, N, S]).fetchall()}
rgs = sorted(rgs); out = f"data/rg_{name}"; os.makedirs(out, exist_ok=True)
for rg in rgs:
    have = [p for p in glob.glob(f"data/rg_*/{rg}.parquet") if "rg_world" not in p]
    if have and not os.path.exists(f"{out}/{rg}.parquet"): os.link(have[0], f"{out}/{rg}.parquet")
todo = [rg for rg in rgs if not os.path.exists(f"{out}/{rg}.parquet")]
print(f"{len(rgs)} row groups, {len(todo)} to fetch", flush=True)
cols = ["type", "id", "amenity", "shop", "cuisine", "brand", "brand:wikidata", "name", "bbox", "opening_hours", "website", "drinks"]
local = threading.local(); total = [0]; lock = threading.Lock(); t0 = time.time(); done = [0]
def work(rg):
    if not hasattr(local, "pf"):
        local.f = HTTPRangeFile(URL, SIZE); local.pf = pq.ParquetFile(local.f, pre_buffer=True)
    before = local.f.bytes_fetched
    for attempt in range(5):
        try: t = local.pf.read_row_group(rg, columns=cols); break
        except Exception as e:
            print(f"rg {rg} attempt {attempt} failed: {e}", flush=True); time.sleep(5 * (attempt + 1))
    else: raise RuntimeError(f"rg {rg} failed")
    bb = t["bbox"].combine_chunks()
    t = t.drop(["bbox"]).append_column("lon", pc.divide(pc.add(bb.field("xmin"), bb.field("xmax")), 2)) \
                        .append_column("lat", pc.divide(pc.add(bb.field("ymin"), bb.field("ymax")), 2))
    pq.write_table(t, f"{out}/{rg}.parquet.tmp"); os.rename(f"{out}/{rg}.parquet.tmp", f"{out}/{rg}.parquet")
    with lock:
        total[0] += local.f.bytes_fetched - before; done[0] += 1
        if done[0] % 10 == 0 or done[0] == len(todo):
            print(f"[{time.time()-t0:5.0f}s] {done[0]}/{len(todo)} row groups, {total[0]/1e6:.0f} MB fetched", flush=True)
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(work, todo))
print(f"done: {total[0]/1e6:.1f} MB fetched this run", flush=True)
