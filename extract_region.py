"""Fetch every POI (display columns only) in the row groups overlapping a bbox; keep rows inside the bbox.
Usage: extract_region.py NAME W S E N   -> data/region_NAME.parquet"""
import sys, pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc, duckdb
from httpfile import HTTPRangeFile
URL = "https://data.openstreetmap.us/layercake/pois.parquet"; SIZE = 4764650109
name, (W, S, E, N) = sys.argv[1], map(float, sys.argv[2:6])
rgs = [r[0] for r in duckdb.sql("""SELECT row_group_id FROM 'data/pois_meta.parquet' GROUP BY 1
  HAVING min(CASE WHEN path_in_schema='bbox, xmin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, xmax' THEN stats_max::DOUBLE END) >= ?
     AND min(CASE WHEN path_in_schema='bbox, ymin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, ymax' THEN stats_max::DOUBLE END) >= ?""",
  params=[E, W, N, S]).fetchall()]
print("row groups", rgs)
f = HTTPRangeFile(URL, SIZE); pf = pq.ParquetFile(f, pre_buffer=True)
cols = ["type", "id", "amenity", "shop", "cuisine", "brand", "brand:wikidata", "name", "bbox", "opening_hours", "website", "drinks"]
out = []
for rg in rgs:
    t = pf.read_row_group(rg, columns=cols)
    lon = pc.divide(pc.add(t["bbox"].combine_chunks().field("xmin"), t["bbox"].combine_chunks().field("xmax")), 2)
    lat = pc.divide(pc.add(t["bbox"].combine_chunks().field("ymin"), t["bbox"].combine_chunks().field("ymax")), 2)
    t = t.drop(["bbox"]).append_column("lon", lon).append_column("lat", lat)
    m = pc.and_(pc.and_(pc.greater_equal(lon, W), pc.less_equal(lon, E)), pc.and_(pc.greater_equal(lat, S), pc.less_equal(lat, N)))
    out.append(t.filter(m))
t = pa.concat_tables(out); pq.write_table(t, f"data/region_{name}.parquet")
print(f"{t.num_rows} POIs in bbox; fetched {f.bytes_fetched/1e6:.1f} MB in {f.requests} requests")
