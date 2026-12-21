"""Country-level chain tallies for every country except the detailed ones in countries.py (for France only the metropolitan part).
Input: the POI master data/pois/ (build_pois.py), Natural Earth admin-0 countries, the NSI brand lists.
Output: web/coffee/world.json = {chains: [chains not already in web/coffee/chains.json],
                                 countries: FeatureCollection, properties {name, n, counts: [[chain id, k], ...]}}
Run after build_combined.py. Hand fixes (colours, names, ignored brands) in maps/coffee-world.overrides.json.

Simpler rules than the detailed countries: a coffee place is amenity=cafe (minus bubble tea / ice cream / tea houses),
shop=coffee, or a fast_food/restaurant tagged coffee_shop or belonging to a coffee chain. Chains come from brand:wikidata,
then from the brand/name matching a Name Suggestion Index coffee brand valid in that country. No local name clusters."""
import json, re, unicodedata, hashlib, collections, os
import duckdb, numpy as np, shapely
from shapely.geometry import shape, mapping

ov = json.load(open("maps/coffee-world.overrides.json"))
from countries import COUNTRIES
DETAILED = {C["a3"] for C in COUNTRIES.values()}

# --- NSI coffee brands (and bubble-tea / tea brands to leave out)
def norm(s):                     # script-agnostic: NFKC, lower case, no punctuation or spaces
    if not isinstance(s, str) or not s: return ""
    s = unicodedata.normalize("NFKC", s).lower().replace("&", "and")
    s = re.sub(r"\s+[-–@|(].*$", "", s)
    return re.sub(r"[\W_]+", "", s)
nsi, coffee_q, not_coffee_q, nsi_name, q_inc = {}, set(), set(), {}, {}
for fn in ["amenity_cafe", "shop_coffee", "amenity_fast_food"]:
    for it in json.load(open(f"data/nsi/{fn}.json"))["items"]:
        t = it["tags"]; q = t.get("brand:wikidata"); cz = t.get("cuisine", "")
        if not q: continue
        if fn == "amenity_fast_food" and "coffee" not in cz: continue
        if fn == "amenity_cafe" and re.search(r"bubble_tea|^tea$|ice_cream|frozen_yogurt|juice", cz) and "coffee" not in cz:
            not_coffee_q.add(q); continue
        coffee_q.add(q)
        nsi_name.setdefault(q, t.get("brand:en") or t.get("name:en") or t.get("brand") or it["displayName"])
        inc = {str(x).lower() for x in it.get("locationSet", {}).get("include", [])}
        inc = set(ov.get("locations", {}).get(q, inc))
        q_inc.setdefault(q, set()).update(inc)
        for s in [t.get("name"), t.get("brand"), t.get("brand:en"), t.get("name:en"), re.sub(r"\s*\(.*\)", "", it["displayName"])] + it.get("matchNames", []):
            k = norm(s)
            if len(k) >= 3: nsi.setdefault(k, []).append((q, inc))
not_coffee_q -= coffee_q
not_coffee_q |= set(ov.get("ignore_qids", []))
MERGE = {}
for cc in COUNTRIES: MERGE.update(json.load(open(f"maps/coffee-{cc}.overrides.json")).get("merge", {}))
MERGE.update(ov.get("merge", {}))

# --- coffee places
df = duckdb.sql(rf"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz
           FROM read_parquet('data/pois/*/*.parquet', hive_partitioning=true) WHERE lon IS NOT NULL
             AND cc NOT IN ({",".join(f"'{c}'" for c in COUNTRIES)}) AND cc NOT LIKE '%-x'   -- not in a detailed map, nor an outlying part of one
             AND (amenity = 'cafe' OR coalesce(shop,'') LIKE '%coffee%'      -- fast food / restaurants only if tagged coffee_shop or branded
                  OR (amenity IN ('fast_food','restaurant') AND (list_contains(coalesce(cuisine, []), 'coffee_shop') OR brand IS NOT NULL OR "brand:wikidata" IS NOT NULL))))
SELECT nm AS name, brand, split_part("brand:wikidata", ';', 1) AS qid, amenity, shop, lon, lat,
       (amenity IN ('fast_food','restaurant') AND NOT list_contains(cz,'coffee_shop')) AS needs_chain FROM r
WHERE ((amenity = 'cafe' AND NOT (list_has_any(cz, ['bubble_tea','ice_cream','frozen_yogurt','tea','juice']) AND NOT list_contains(cz,'coffee_shop')))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR amenity IN ('fast_food','restaurant'))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','tobacco')
  AND NOT regexp_matches(txt, 'bubble|boba|tapioca|milk ?tea|tea house|teahouse|internet|manga|cyber|hookah|shisha|ネットカフェ|漫画|奶茶|珍珠')
""").df()
print(len(df), "candidate places")

# --- country of each place (Natural Earth 10m for assignment, 50m for display)
ne10 = json.load(open("data/boundary/ne_10m_admin_0_countries.geojson"))["features"]
geoms = [shape(f["geometry"]) for f in ne10]
props = [f["properties"] for f in ne10]
tree = shapely.STRtree(geoms)
pts = shapely.points(df.lon.to_numpy(float), df.lat.to_numpy(float))
pi, gi = tree.query(pts, predicate="within")
ci = np.full(len(df), -1); ci[pi] = gi
miss = np.flatnonzero(ci < 0)
if len(miss):                                              # on the coast just outside the outline: nearest country within ~5 km
    near, dist = tree.query_nearest(pts[miss], return_distance=True, max_distance=0.05)
    ci[miss[near[0]]] = near[1]
df["a3"] = [props[i]["ADM0_A3"] if i >= 0 else None for i in ci]
df["a2"] = [(props[i]["ISO_A2_EH"] or "").lower() if i >= 0 else "" for i in ci]
df["pi"] = ci
# France: metropolitan France is in the detailed map; the overseas départements are counted here as their own unit
METRO = shapely.box(-5.5, 41, 10, 51.5)
fra = df.a3 == "FRA"
df.loc[fra & ~shapely.within(pts, METRO), "a3"] = "FRA_OVERSEAS"
df = df[df.a3.notna() & ~df.a3.isin(DETAILED)].reset_index(drop=True)
print(len(df), "outside the detailed countries,", int(len(miss)), "were off the coastline")

# --- chains
M49 = {"150": lambda p: p["CONTINENT"] == "Europe", "145": lambda p: p["SUBREGION"] == "Western Asia"}   # the only region codes used
def valid_in(inc, a2, p):     # NSI locationSet: worldwide, the country, one of its subdivisions, or its region
    return "001" in inc or a2 in inc or any(x.startswith(a2 + "-") or (x in M49 and M49[x](p)) for x in inc)
def match(brand, name, a2, p):
    for s in (brand, name):
        for q, inc in nsi.get(norm(s), []):
            if valid_in(inc, a2, p): return q
    return None
keys = []
for r in df.itertuples(index=False):
    q = r.qid if isinstance(r.qid, str) and r.qid else None
    if q and q in q_inc and not valid_in(q_inc[q], r.a2, props[r.pi]): q = None   # tagged with a brand NSI says isn't in this country
    q = q or match(r.brand, r.name, r.a2, props[r.pi])
    q = MERGE.get(q, q) if q else None
    keys.append(q if q and q not in not_coffee_q else ("x" if q in not_coffee_q else None))
df["q"] = keys
# fast food / restaurants only count when they belong to a coffee chain; known non-coffee brands are dropped
df = df[(df.q != "x") & (~df.needs_chain | df.q.isin(coffee_q))].reset_index(drop=True)
gcount = df.q.value_counts()
df.loc[df.q.isin(gcount[gcount < 3].index), "q"] = None   # "chains" with fewer than 3 places worldwide count as independents
print(len(df), "coffee places,", df.q.notna().sum(), "in chains,", df.q.nunique(), "chains")

# chain ids/colours: reuse the detailed maps' chains (by wikidata id), else make new ones
known = {}
for cc in COUNTRIES:
    for c in json.load(open(f"maps/coffee-{cc}.chains.json")):
        if c.get("wikidata"): known.setdefault(c["wikidata"], c["id"])
combined = {c["id"]: c for c in json.load(open("web/coffee/chains.json"))}
PALETTE = ["#e6194b","#3cb44b","#4363d8","#f58231","#911eb4","#42d4f4","#f032e6","#9a6324","#800000","#808000","#000075",
           "#469990","#c56a3a","#2f4f4f","#6b8e23","#b8336a","#1b998b","#d7263d","#3f88c5","#7d5ba6"]
def slug(s): return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())[:24]
new, qid2id = {}, {}
for q, n in df.q.value_counts().items():
    if q in known and known[q] in combined: qid2id[q] = known[q]; continue
    names = collections.Counter(b for b in df.brand[df.q == q] if isinstance(b, str))
    nm = ov.get("names", {}).get(q) or nsi_name.get(q) or (names.most_common(1)[0][0] if names else q)
    cid, color = ov.get("colors", {}).get(q, [None, None])
    cid = cid or slug(nm) or q.lower()
    while cid in combined or cid in new: cid += "w"
    c = {"id": cid, "name": nm, "wikidata": q, "color": color or PALETTE[int(hashlib.md5(cid.encode()).hexdigest(), 16) % len(PALETTE)], "count": int(n)}
    if os.path.exists(f"web/logos/{cid}.png"):
        from PIL import Image
        w, h = Image.open(f"web/logos/{cid}.png").size; c["logo"] = f"/logos/{cid}.png"; c["aspect"] = round(w / h, 2)
    new[cid] = c; qid2id[q] = cid
df["cid"] = df.q.map(lambda q: qid2id.get(q, "indie") if isinstance(q, str) else "indie")

# --- country shapes (50m) + tallies
ne50 = json.load(open("data/boundary/ne_50m_admin_0_countries.geojson"))["features"]
units = []
for f in ne50:
    p = f["properties"]; a3 = p["ADM0_A3"]; g = shape(f["geometry"])
    if a3 in DETAILED - {"FRA"} or a3 == "ATA": continue
    if a3 == "FRA":
        parts = [x for x in getattr(g, "geoms", [g]) if not x.intersects(METRO)]
        units.append(("FRA_OVERSEAS", "France (overseas)", shapely.MultiPolygon(parts))); continue
    units.append((a3, p["NAME"], g))
tally = df.groupby("a3").cid.value_counts()
feats = []
for a3, name, g in units:
    if a3 not in tally.index.get_level_values(0): continue
    t = tally[a3]
    g = g.simplify(0.03, preserve_topology=True)
    gj = json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 2))
    feats.append({"type": "Feature", "id": len(feats), "properties": {"name": name, "a3": a3, "n": int(t.sum()),
                  "counts": [[cid, int(k)] for cid, k in t.items()]}, "geometry": gj})
used = {cid for f in feats for cid, _ in f["properties"]["counts"]}
out = {"chains": [{k: v for k, v in c.items() if k != "wikidata"} for c in sorted(new.values(), key=lambda c: -c["count"]) if c["id"] in used],
       "countries": {"type": "FeatureCollection", "features": feats}}
json.dump(out, open("web/coffee/world.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(sorted(new.values(), key=lambda c: -c["count"]), open("maps/coffee-world.chains.json", "w"), ensure_ascii=False, indent=0)
print(len(feats), "countries,", len(out["chains"]), "new chains,", os.path.getsize("web/coffee/world.json") // 1000, "kB")
# leaders, for checking
allc = {**combined, **new}
lead = []
for f in feats:
    cs = [(cid, k) for cid, k in f["properties"]["counts"] if cid != "indie"]
    if cs: cid, k = max(cs, key=lambda x: x[1]); lead.append((f["properties"]["n"], f["properties"]["name"], allc[cid]["name"], cid, k))
for n, name, cn, cid, k in sorted(lead, reverse=True)[:60]: print(f"  {name:28s} {n:6d} shops  leader {cn} ({cid}) {k}")
print("leaders:", collections.Counter(x[3] for x in lead).most_common(40))
