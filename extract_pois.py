"""Step 1 of the POI master: the display columns of every row group of Layercake's pois.parquet (514 row groups, ~63M POIs).
-> data/rg/<rg>.parquet, one file per row group (resumable; a file is only written once complete).
Row groups still on disk from the old per-country extracts (data/rg_CC/) are reused instead of fetched.
Then run build_pois.py, which tags each POI with its country and writes the master, data/pois/."""
import os, glob, time, threading, concurrent.futures as cf
import pyarrow.parquet as pq, pyarrow.compute as pc
from httpfile import HTTPRangeFile
URL = "https://data.openstreetmap.us/layercake/pois.parquet"; SIZE = 4764650109
OUT = "data/rg"; os.makedirs(OUT, exist_ok=True)
COLS = ["type", "id", "amenity", "shop", "cuisine", "brand", "brand:wikidata", "name", "bbox", "opening_hours", "website", "drinks"]
KEEP = [c for c in COLS if c != "bbox"] + ["lon", "lat"]
N_RG = 514                                          # row groups in pois.parquet (data/pois_meta.parquet)

old = {}
for p in glob.glob("data/rg_*/*.parquet"):
    if "rg_world" not in p: old.setdefault(int(os.path.basename(p).split(".")[0]), p)

tl = threading.local(); lock = threading.Lock(); t0 = time.time(); done = [0]; fetched = [0]
def work(rg):
    if rg in old:
        t = pq.read_table(old[rg]).select(KEEP)          # some old extracts have two extra columns
    else:
        if not hasattr(tl, "pf"):
            tl.f = HTTPRangeFile(URL, SIZE, cache_dir=".rangecache-pois"); tl.pf = pq.ParquetFile(tl.f, pre_buffer=True)
        b = tl.f.bytes_fetched
        for attempt in range(5):
            try: t = tl.pf.read_row_group(rg, columns=COLS); break
            except Exception as e: print(f"rg {rg} attempt {attempt} failed: {e}", flush=True); time.sleep(5 * (attempt + 1))
        else: raise RuntimeError(f"rg {rg} failed")
        bb = t["bbox"].combine_chunks()
        t = t.drop(["bbox"]).append_column("lon", pc.divide(pc.add(bb.field("xmin"), bb.field("xmax")), 2)) \
                            .append_column("lat", pc.divide(pc.add(bb.field("ymin"), bb.field("ymax")), 2))
        with lock: fetched[0] += tl.f.bytes_fetched - b
    pq.write_table(t, f"{OUT}/{rg}.parquet.tmp"); os.rename(f"{OUT}/{rg}.parquet.tmp", f"{OUT}/{rg}.parquet")
    with lock:
        done[0] += 1
        if done[0] % 20 == 0 or done[0] == len(todo):
            print(f"[{time.time()-t0:5.0f}s] {done[0]}/{len(todo)} row groups, {fetched[0]/1e6:.0f} MB fetched", flush=True)

todo = [rg for rg in range(N_RG) if not os.path.exists(f"{OUT}/{rg}.parquet")]
print(len(todo), "row groups to do,", sum(rg in old for rg in todo), "of them already on disk", flush=True)
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(work, todo))
print(f"done in {time.time()-t0:.0f}s, {fetched[0]/1e6:.0f} MB fetched", flush=True)
