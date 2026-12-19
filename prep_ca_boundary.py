"""Statistics Canada census divisions (2016, FileGDB in Canada Atlas Lambert) -> WGS84 GeoJSON for countries.py.
These are the digital boundaries, which extend over the sea and the Arctic Ocean, so they are clipped to Natural Earth's
10m outline of Canada.
Source: https://ftp.maps.canada.ca/pub/statcan_statcan/Census_Recensement/census-division-2016_division-recensement-2016/census_division_2016_en.gdb.zip
(the 2021 files on www12.statcan.gc.ca refuse non-browser downloads).  Needs pyogrio and pyproj.
Usage: prep_ca_boundary.py  (reads data/boundary/census_division_2016_en.gdb, writes data/boundary/statcan-CAN-CD2016.geojson)"""
import json, numpy as np, pyogrio, pyproj, shapely
from shapely.geometry import mapping
SRC = "data/boundary/census_division_2016_en.gdb"
PR = {"10": "NL", "11": "PE", "12": "NS", "13": "NB", "24": "QC", "35": "ON", "46": "MB", "47": "SK", "48": "AB", "59": "BC",
      "60": "YT", "61": "NT", "62": "NU"}
meta, fids, geoms, fields = pyogrio.raw.read(SRC)
tr = pyproj.Transformer.from_crs(meta["crs"], "EPSG:4326", always_xy=True)
cols = list(meta["fields"])
ne = next(f for f in json.load(open("data/boundary/ne_10m_admin_0_countries.geojson"))["features"] if f["properties"]["ADM0_A3"] == "CAN")
land = shapely.geometry.shape(ne["geometry"]).buffer(0); shapely.prepare(land)
feats = []
for i, wkb in enumerate(geoms):
    g = shapely.transform(shapely.from_wkb(wkb), lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))
    g = g.simplify(0.0005).buffer(0).intersection(land)   # ~50 m, then clip to land
    if g.geom_type == "GeometryCollection": g = shapely.MultiPolygon([p for x in g.geoms if x.geom_type in ("Polygon", "MultiPolygon") for p in getattr(x, "geoms", [x])])
    p = {c: fields[cols.index(c)][i] for c in ("CDUID", "CDNAME", "CDTYPE", "PRUID")}
    p["PR"] = PR[p["PRUID"]]
    feats.append({"type": "Feature", "properties": p, "geometry": json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 5))})
feats.sort(key=lambda f: f["properties"]["CDUID"])
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/statcan-CAN-CD2016.geojson", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(feats), "census divisions")
