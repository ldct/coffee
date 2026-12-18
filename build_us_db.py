"""Load data/rg_us/*.parquet into data/us.duckdb (table pois), keeping only points inside the US
(Census 1:5m national outline, buffered ~500 m so coastal points aren't lost)."""
import duckdb, shapefile, pyarrow as pa
from shapely.geometry import shape
from shapely import contains_xy, prepare
con = duckdb.connect("data/us.duckdb")
con.execute("CREATE OR REPLACE TABLE raw AS SELECT * FROM 'data/rg_us/*.parquet'")
lon, lat = con.execute("SELECT lon, lat FROM raw").fetchnumpy().values()
us = shape(shapefile.Reader("data/boundary/cb_2023_us_nation_5m.shp").shape(0).__geo_interface__).buffer(0.005)
prepare(us)
con.register("mask", pa.table({"in_us": contains_xy(us, lon, lat)}))
con.execute("CREATE OR REPLACE TABLE pois AS SELECT raw.* FROM raw POSITIONAL JOIN mask WHERE in_us")
con.execute("DROP TABLE raw")
print(con.execute("SELECT count(*) FROM pois").fetchone()[0], "POIs inside the US")
