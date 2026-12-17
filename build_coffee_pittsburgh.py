"""Select coffee places from data/region_pgh.parquet (local, no network) -> web/coffee-pittsburgh/data.geojson"""
import json, os, duckdb
os.makedirs("web/coffee-pittsburgh", exist_ok=True)
chains = json.load(open("maps/coffee-pittsburgh.chains.json"))
chain_re = "|".join(c["re"].replace("^", "").replace("$", "") for c in chains)
rows = duckdb.sql(f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt,
                  coalesce(cuisine, []) cz FROM 'data/region_pgh.parquet')
SELECT type, id, nm, brand, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM r
WHERE (
   (amenity = 'cafe' AND NOT (list_contains(cz,'bubble_tea') AND NOT list_contains(cz,'coffee_shop'))
                     AND NOT regexp_matches(txt, 'bubble|boba|matcha|tea house|tea room|acai|cat rescue') )
   OR shop LIKE '%coffee%'
   OR (amenity IN ('fast_food','restaurant') AND regexp_matches(txt, $chain_re))
) AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
""", params={"chain_re": "coffee|espresso|" + chain_re}).fetchall()
cols = ["type", "id", "name", "brand", "amenity", "shop", "cuisine", "opening_hours", "website", "lon", "lat"]
feats = []
for r in rows:
    p = dict(zip(cols, r)); lon, lat = p.pop("lon"), p.pop("lat")
    p["osm"] = f'{p.pop("type")}/{p.pop("id")}'
    feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                  "properties": {k: v for k, v in p.items() if v not in (None, "")}})
json.dump({"type": "FeatureCollection", "features": feats}, open("web/coffee-pittsburgh/data.geojson", "w"), ensure_ascii=False)
print(len(feats), "coffee places")
