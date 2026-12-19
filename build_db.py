"""Load data/rg_CC/*.parquet into data/CC.duckdb (table pois), keeping only points inside the country outline
(buffered ~500 m so coastal points aren't lost).  Usage: build_db.py CC"""
import sys, json, duckdb, shapefile, pyarrow as pa
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import contains_xy, prepare
from countries import COUNTRIES, load_regions
cc = sys.argv[1]; C = COUNTRIES[cc]
if C["outline"] == "regions": outline = unary_union([g.buffer(0) for g, _ in load_regions(cc)])
elif C["outline"].endswith(".shp"): outline = shape(shapefile.Reader(C["outline"]).shape(0).__geo_interface__)
else: outline = unary_union([shape(f["geometry"]) for f in json.load(open(C["outline"]))["features"]])
outline = outline.buffer(0.005)
prepare(outline)
con = duckdb.connect(f"data/{cc}.duckdb")
con.execute(f"CREATE OR REPLACE TABLE raw AS SELECT * FROM read_parquet('data/rg_{cc}/*.parquet', union_by_name=true)")   # France's row groups have two extra columns
lon, lat = con.execute("SELECT lon, lat FROM raw").fetchnumpy().values()
con.register("mask", pa.table({"inside": contains_xy(outline, lon, lat)}))
con.execute("CREATE OR REPLACE TABLE pois AS SELECT raw.* FROM raw POSITIONAL JOIN mask WHERE inside")
con.execute("DROP TABLE raw")
print(con.execute("SELECT count(*) FROM pois").fetchone()[0], "POIs inside", C["name"])
