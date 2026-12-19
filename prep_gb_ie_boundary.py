"""Region boundaries for the UK and Ireland -> data/boundary/{ons-UK-LAD2024.geojson, tailte-IE-LA2024.geojson}, WGS84,
one feature per region with a `label` property.
- UK: ONS Local Authority Districts (December 2024) Boundaries UK BUC (ultra generalised, clipped to the coastline), 361
  districts, from the ONS Open Geography portal's ArcGIS feature service. Label "<district>, <nation>" (nation from the
  first letter of the LAD code).
- Ireland: Tailte Éireann (formerly OSi) Local Authorities - National Statutory Boundaries - Ungeneralised 2024, 31 local
  authorities (the 26 counties, with Dublin in four and Cork and Galway each split into city and county). Fetched
  generalised to ~30 m by the server, islands dissolved per authority, islets under ~1 ha dropped.
Usage: prep_gb_ie_boundary.py"""
import json, re, urllib.request, urllib.parse
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

def get(url, **q):
    return json.load(urllib.request.urlopen(url + "/query?" + urllib.parse.urlencode(q), timeout=300))

ONS = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Local_Authority_Districts_December_2024_Boundaries_UK_BUC/FeatureServer/0"
NATION = {"E": "England", "W": "Wales", "S": "Scotland", "N": "Northern Ireland"}
d = get(ONS, where="1=1", outFields="LAD24CD,LAD24NM", outSR=4326, f="geojson")
feats = [{"type": "Feature", "properties": {"code": f["properties"]["LAD24CD"],
          "label": f"{f['properties']['LAD24NM']}, {NATION[f['properties']['LAD24CD'][0]]}"}, "geometry": f["geometry"]} for f in d["features"]]
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/ons-UK-LAD2024.geojson", "w"))
print(len(feats), "UK local authority districts")

TE = "https://services-eu1.arcgis.com/FH5XCsx8rYXqnjF5/arcgis/rest/services/LocalAuthorities_NationalStatutoryBoundaries_Ungeneralised_2024/FeatureServer/0"
parts, off = {}, 0
while True:
    d = get(TE, where="1=1", outFields="ENG_NAME_VALUE", outSR=4326, maxAllowableOffset=0.0003, geometryPrecision=5,
            resultOffset=off, resultRecordCount=2000, orderByFields="OBJECTID", f="geojson")
    for f in d["features"]:
        g = shape(f["geometry"]).buffer(0)
        if g.area > 1.5e-6: parts.setdefault(f["properties"]["ENG_NAME_VALUE"], []).append(g)    # ~1 ha at 53°N
    off += len(d["features"])
    if not d.get("properties", {}).get("exceededTransferLimit") and len(d["features"]) < 2000: break
def ie_label(n):              # "MEATH COUNTY COUNCIL" -> "County Meath"; "GALWAY CITY COUNCIL" -> "Galway City"
    n = re.sub(r" COUNCIL$", "", n).title().replace("Dun Laoghaire", "Dún Laoghaire")
    if n.endswith(" City And County"): return n[:-16]
    m = re.match(r"(.+) County$", n)
    if m and m[1] not in ("Fingal", "South Dublin", "Dún Laoghaire-Rathdown"): return "County " + m[1]
    return m[1] if m else n
feats = [{"type": "Feature", "properties": {"label": ie_label(n)}, "geometry": mapping(unary_union(gs))} for n, gs in sorted(parts.items())]
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/tailte-IE-LA2024.geojson", "w"))
print(len(feats), "Irish local authorities:", ", ".join(f["properties"]["label"] for f in feats))
