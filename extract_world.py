"""Café-like POIs for the whole world, for the country-level colours of the world view.
Reads only the few columns needed (and just two of the four bbox fields) from every row group; row groups already on disk
from the country extracts (data/rg_*/) are read locally.  -> data/rg_world/<rg>.parquet (resumable)
Kept rows: amenity=cafe, shop=*coffee*, and fast_food/restaurant that are tagged coffee_shop or carry a brand."""
import os, glob, time, threading, concurrent.futures as cf
import pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc
from httpfile import HTTPRangeFile
URL = "https://data.openstreetmap.us/layercake/pois.parquet"; SIZE = 4764650109
OUT = "data/rg_world"; os.makedirs(OUT, exist_ok=True)
COLS = ["amenity", "shop", "cuisine", "brand", "brand:wikidata", "name"]
local = {}
for p in glob.glob("data/rg_*/*.parquet"):
    if "rg_world" not in p: local.setdefault(int(os.path.basename(p).split(".")[0]), p)

def keep(t):
    am, shop = pc.fill_null(t["amenity"], ""), pc.fill_null(t["shop"], "")
    cz = pc.fill_null(pc.binary_join(t["cuisine"], ";"), "")
    ff = pc.is_in(am, pa.array(["fast_food", "restaurant"]))
    branded = pc.or_(pc.is_valid(t["brand:wikidata"]), pc.is_valid(t["brand"]))
    return t.filter(pc.or_(pc.or_(pc.equal(am, "cafe"), pc.match_substring(shop, "coffee")),
                           pc.and_(ff, pc.or_(pc.match_substring(cz, "coffee_shop"), branded))))

tl = threading.local(); lock = threading.Lock(); t0 = time.time(); done = [0]; fetched = [0]
def work(rg):
    if rg in local:
        t = pq.read_table(local[rg], columns=COLS + ["lon", "lat"])
    else:
        if not hasattr(tl, "pf"): tl.f = HTTPRangeFile(URL, SIZE); tl.pf = pq.ParquetFile(tl.f, pre_buffer=True)
        b = tl.f.bytes_fetched
        for attempt in range(5):
            try: t = tl.pf.read_row_group(rg, columns=COLS + ["bbox.xmin", "bbox.ymin"]); break
            except Exception as e: print(f"rg {rg} attempt {attempt}: {e}", flush=True); time.sleep(5 * (attempt + 1))
        else: raise RuntimeError(f"rg {rg} failed")
        bb = t["bbox"].combine_chunks()
        t = t.drop(["bbox"]).append_column("lon", bb.field("xmin").cast(pa.float64())).append_column("lat", bb.field("ymin").cast(pa.float64()))
        with lock: fetched[0] += tl.f.bytes_fetched - b
    t = keep(t)
    pq.write_table(t, f"{OUT}/{rg}.parquet.tmp"); os.rename(f"{OUT}/{rg}.parquet.tmp", f"{OUT}/{rg}.parquet")
    with lock:
        done[0] += 1
        if done[0] % 20 == 0: print(f"[{time.time()-t0:5.0f}s] {done[0]}/{len(todo)} row groups, {fetched[0]/1e6:.0f} MB fetched", flush=True)

todo = [rg for rg in range(514) if not os.path.exists(f"{OUT}/{rg}.parquet")]
print(len(todo), "row groups to do,", sum(rg in local for rg in todo), "of them local", flush=True)
with cf.ThreadPoolExecutor(4) as ex: list(ex.map(work, todo))
print(f"done in {time.time()-t0:.0f}s, {fetched[0]/1e6:.0f} MB fetched", flush=True)
