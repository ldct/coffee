"""Region boundaries for Australia and New Zealand -> data/boundary/{abs-AU-LGA2024.geojson, statsnz-NZ-TA2026.geojson}, WGS84,
one feature per region with a `label` property.
- Australia: ABS ASGS Edition 3 Local Government Areas 2024 (mesh-block approximations of the gazetted councils, covering
  the whole country including unincorporated areas; already follow the coastline), from the ABS ArcGIS map service,
  generalised to ~100 m by the server. The non-spatial codes (no usual address, migratory) have no geometry and are
  dropped, as are the external territories (Christmas, Cocos, Jervis Bay, Norfolk Island) outside the extract.
  Label "<LGA>, <state abbreviation>"; the ABS disambiguators like "Campbelltown (NSW)" are dropped since the state follows,
  "Unincorporated NSW" becomes "Unincorporated, NSW", and the ACT (one unincorporated area, no councils) is "Canberra, ACT".
- New Zealand: Stats NZ Territorial Authority 2026 (67 territorial authorities, as at 1 January 2026), from Stats NZ's
  ArcGIS feature service. These extend out to sea, so they are clipped to the land: the union of Stats NZ's clipped
  TALB 2023 layer (from the 2023 Census dwelling density service). 'Area Outside Territorial Authority' is dropped.
  Label is the TA name ("Wellington City", "Selwyn District", "Auckland").
Usage: prep_au_nz_boundary.py"""
import json, re, urllib.request, urllib.parse
import shapely
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

def get_all(url, **q):
    feats, off = [], 0
    while True:
        d = json.load(urllib.request.urlopen(url + "/query?" + urllib.parse.urlencode(dict(q, resultOffset=off, resultRecordCount=200, f="geojson")), timeout=600))
        feats += d["features"]; off += len(d["features"])
        if not d["features"] or (not d.get("properties", {}).get("exceededTransferLimit") and not d.get("exceededTransferLimit") and len(d["features"]) < 200): break
    return feats
def clean(g, min_area):
    g = g.buffer(0)
    ps = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area >= min_area]
    return shapely.MultiPolygon(ps) if len(ps) > 1 else ps[0] if ps else None
def rounded(g): return json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 5))

# --- Australia
ABS = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2024/LGA/MapServer/0"
ST = {"New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD", "South Australia": "SA", "Western Australia": "WA",
      "Tasmania": "TAS", "Northern Territory": "NT", "Australian Capital Territory": "ACT", "Other Territories": "OT"}
feats = []
for f in get_all(ABS, where="1=1", outFields="lga_code_2024,lga_name_2024,state_name_2021", outSR=4326, maxAllowableOffset=0.0008,
                 geometryPrecision=5, orderByFields="lga_code_2024"):
    p = f["properties"]
    if not f["geometry"] or p["state_name_2021"] == "Other Territories": continue
    g = clean(shape(f["geometry"]), 2e-6)        # drop islets under ~2 ha
    if g is None: continue
    st = ST[p["state_name_2021"]]
    name = re.sub(r"\s*\((NSW|Vic\.|Qld|SA|WA|Tas\.|NT|ACT)\)$", "", p["lga_name_2024"])
    name = "Canberra" if st == "ACT" else re.sub(r"^Unincorporated .*", "Unincorporated", name)   # the ACT has no councils
    feats.append({"type": "Feature", "properties": {"code": p["lga_code_2024"], "label": f"{name}, {st}"}, "geometry": rounded(g)})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/abs-AU-LGA2024.geojson", "w"), separators=(",", ":"))
print(len(feats), "Australian LGAs")

# --- New Zealand
NZ = "https://services2.arcgis.com/vKb0s8tBIA3bdocZ/ArcGIS/rest/services"
land = unary_union([shape(f["geometry"]).buffer(0) for f in get_all(f"{NZ}/TALB_2023Census_DwellingDensity_FINAL_Clipped/FeatureServer/0",
                    where="1=1", outFields="TALB2023_V1_00", outSR=4326, maxAllowableOffset=0.0003, geometryPrecision=5)])
shapely.prepare(land)
feats = []
for f in get_all(f"{NZ}/Territorial_Authority_2026/FeatureServer/0", where="TA2026_V1_00 <> '999'", outFields="TA2026_V1_00,TA2026_V1_00_NAME_ASCII",
                 outSR=4326, maxAllowableOffset=0.0003, geometryPrecision=5, orderByFields="TA2026_V1_00"):
    p = f["properties"]
    g = clean(shape(f["geometry"]).buffer(0).intersection(land), 1e-6)
    if g is None: continue
    feats.append({"type": "Feature", "properties": {"code": p["TA2026_V1_00"], "label": p["TA2026_V1_00_NAME_ASCII"]}, "geometry": rounded(g)})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/statsnz-NZ-TA2026.geojson", "w"), separators=(",", ":"))
print(len(feats), "NZ territorial authorities:", ", ".join(f["properties"]["label"] for f in feats))
