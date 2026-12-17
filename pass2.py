"""Fetch coordinates + display fields for boba rows in a region's row groups only."""
import sys, json, pyarrow.parquet as pq, pyarrow as pa, duckdb
from httpfile import HTTPRangeFile
URL="https://data.openstreetmap.us/layercake/pois.parquet"; SIZE=4764650109
W,S,E,N = 103.6, 1.2, 104.1, 1.5   # Singapore
meta = duckdb.sql("""SELECT row_group_id rg FROM 'data/pois_meta.parquet' GROUP BY 1
  HAVING min(CASE WHEN path_in_schema='bbox, xmin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, xmax' THEN stats_max::DOUBLE END) >= ?
     AND min(CASE WHEN path_in_schema='bbox, ymin' THEN stats_min::DOUBLE END) <= ? AND max(CASE WHEN path_in_schema='bbox, ymax' THEN stats_max::DOUBLE END) >= ?""",
  params=[E, W, N, S]).fetchall()
rgs = [r[0] for r in meta]; print("row groups", rgs)
sel = pq.read_table("data/selected.parquet").to_pandas()
p1 = pq.read_table("data/pass1.parquet").to_pandas()
f = HTTPRangeFile(URL, SIZE); pf = pq.ParquetFile(f, pre_buffer=True)
cols = ["type", "id", "name", "bbox", "amenity", "shop", "opening_hours", "website"]
feats = []
for rg in rgs:
    t = pf.read_row_group(rg, columns=cols).to_pandas()
    want = sel[sel.rg == rg]
    info = p1[p1.rg == rg].set_index("idx")
    for idx, tagged in zip(want.idx, want.tagged):
        r = t.iloc[idx]; bb = r["bbox"]
        lon, lat = (bb["xmin"] + bb["xmax"]) / 2, (bb["ymin"] + bb["ymax"]) / 2
        if not (W <= lon <= E and S <= lat <= N): continue
        i = info.loc[idx]
        props = {"name": (list(r["name"]) or [None])[0] if r["name"] is not None else None,
                 "brand": i["brand"], "cuisine": ";".join(i["cuisine"]) if i["cuisine"] is not None else None,
                 "tagged": bool(tagged), "osm": f'{r["type"]}/{r["id"]}',
                 "amenity": r["amenity"], "shop": r["shop"], "opening_hours": r["opening_hours"], "website": r["website"]}
        props = {k: v for k, v in props.items() if v is not None and v == v}
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}, "properties": props})
json.dump({"type": "FeatureCollection", "features": feats}, open("web/boba-singapore/data.geojson", "w"), ensure_ascii=False)
print(f"{len(feats)} features; fetched {f.bytes_fetched/1e6:.1f} MB in {f.requests} requests")
