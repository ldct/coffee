import pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc
from httpfile import HTTPRangeFile
URL="https://data.openstreetmap.us/layercake/pois.parquet"; SIZE=4764650109
f = HTTPRangeFile(URL, SIZE)
pf = pq.ParquetFile(f, pre_buffer=True)
print("footer fetched:", f.bytes_fetched/1e6, "MB")
cols = ["cuisine", "drinks", "brand"]
tbls = []
for rg in range(pf.num_row_groups):
    t = pf.read_row_group(rg, columns=cols)
    t = t.append_column("rg", pa.array([rg]*t.num_rows, pa.int16()))
    t = t.append_column("idx", pa.array(range(t.num_rows), pa.int32()))
    # keep only rows that have any of these tags (keeps the local file small)
    keep = pc.or_(pc.or_(pc.is_valid(t["brand"]), pc.greater(pc.list_value_length(t["cuisine"]), 0)),
                  pc.greater(pc.list_value_length(t["drinks"].cast(pa.list_(pa.struct([("key",pa.string()),("value",pa.string())])))), 0))
    tbls.append(t.filter(pc.fill_null(keep, False)))
    if rg % 100 == 0: print(rg, f"{f.bytes_fetched/1e6:.1f} MB", flush=True)
pq.write_table(pa.concat_tables(tbls), "data/pass1.parquet")
print(f"done: {f.bytes_fetched/1e6:.1f} MB in {f.requests} requests")
