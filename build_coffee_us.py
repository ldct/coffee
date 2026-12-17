"""US coffee map data: select coffee POIs, assign chains (wikidata / NSI / curated / local clusters),
write NDJSON for tippecanoe, web/coffee-us/chains.json and web/coffee-us/points.bin (for the live share bar)."""
import json, re, unicodedata, hashlib, collections, os, struct
import duckdb, numpy as np
OUT = "web/coffee-us"; os.makedirs(OUT, exist_ok=True)
ov = json.load(open("maps/coffee-us.overrides.json"))
curated = json.load(open("maps/coffee-pittsburgh.chains.json"))   # hand-made regex chains (Pittsburgh locals etc.)
GENERIC = set(ov["generic_tokens"])

def norm(s):
    if not isinstance(s, str) or not s: return ""
    s = re.sub(r"\s+[-–@|(].*$", "", s)                          # "Commonplace Coffee - Nova Place" -> "Commonplace Coffee"
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", "", s.replace("'", ""))
    return re.sub(r"\s+", " ", s).strip()

con = duckdb.connect("data/us.duckdb", read_only=True)
df = con.sql("""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM r
WHERE ((amenity = 'cafe' AND NOT (list_contains(cz,'bubble_tea') AND NOT list_contains(cz,'coffee_shop'))
                         AND NOT regexp_matches(txt, 'bubble|boba|matcha|tea house|tea room|cat rescue'))
    OR shop LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (list_contains(cz,'coffee_shop')
        OR regexp_matches(txt, 'coffee|espresso|dunkin|starbucks|tim hortons|caribou|dutch bros|biggby|scooter''s|peet''s|7 brew|ziggi|human bean|black rock'))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
""", params=[ov["exclude_re"]]).df()
for c in ["name","brand","qid","amenity","shop","cuisine","opening_hours","website"]: df[c] = df[c].astype(object).where(df[c].notna(), None)
print(len(df), "coffee places")

# --- NSI name -> wikidata
nsi = {}; nsi_name = {}
for fn in ["amenity_cafe", "shop_coffee", "amenity_fast_food"]:
    for it in json.load(open(f"data/nsi/{fn}.json"))["items"]:
        t = it["tags"]; q = t.get("brand:wikidata")
        if not q: continue
        if fn == "amenity_fast_food" and not re.search(r"coffee|donut", t.get("cuisine", "")): continue
        inc = [str(x).lower() for x in it.get("locationSet", {}).get("include", [])]
        if not any(x in ("001", "us", "021", "019") or x.startswith("us-") for x in inc): continue
        nsi_name.setdefault(q, t.get("brand") or it["displayName"])
        for s in [t.get("name"), t.get("brand"), re.sub(r"\s*\(.*\)", "", it["displayName"])] + it.get("matchNames", []):
            k = norm(s)
            if len(k) >= 3: nsi.setdefault(k, q)
brand_q = {}   # also learn brand-string -> qid from the data itself
for b, q in df[df.qid.notna()][["brand", "qid"]].itertuples(index=False):
    if isinstance(b, str): brand_q.setdefault(norm(b), q)
first = collections.defaultdict(set)   # one-word names like "Tatte" -> Tatte Bakery & Cafe, if unambiguous
for k, q in brand_q.items():
    t = k.split()[0]
    if len(t) >= 5 and t not in GENERIC: first[t].add(q)
lookup = {**{t: next(iter(qs)) for t, qs in first.items() if len(qs) == 1}, **nsi, **brand_q, **ov['aliases']}
ID2Q = {v[0]: q for q, v in ov['colors'].items()}

def match_q(brand, name):
    for s in (brand, name):
        k = norm(s)
        if k in lookup: return lookup[k]
    toks = norm(name).split()
    for n in range(len(toks) - 1, 0, -1):                       # "starbucks coffee" -> "starbucks"
        k = " ".join(toks[:n])
        if len(k) >= 5 and k in lookup and not set(k.split()) <= GENERIC: return lookup[k]
    return None
cur_re = [(c, re.compile(c["re"], re.I)) for c in curated]
keys = []
for r in df.itertuples(index=False):
    q = r.qid if isinstance(r.qid, str) else match_q(r.brand, r.name)
    if q: keys.append("q:" + q.split(";")[0]); continue
    c = next((c for c, rx in cur_re if any(rx.search(s or "") for s in (r.brand, r.name))), None)
    keys.append(None if not c else ("q:" + ID2Q[c["id"]]) if c["id"] in ID2Q else "c:" + c["id"])
df["key"] = keys

# --- local name clusters among the rest: >=3 places, geographically concentrated, not a generic name
def core(s):                  # "Gravity Coffee Co." / "Gravity Coffee" -> "gravity"
    t = norm(s).split()
    while len(t) > 1 and t[-1] in GENERIC: t.pop()
    return " ".join(t)
rest = df[df.key.isna() & df.name.notna()].copy(); rest["k"] = rest.name.map(core)
g = rest.groupby("k").agg(n=("k", "size"), sdlat=("lat", "std"), sdlon=("lon", "std"))
def clustered(sub):            # share of locations whose nearest same-name sibling is < 60 km away
    la, lo = np.radians(sub.lat.to_numpy(float)), np.radians(sub.lon.to_numpy(float))
    d = 6371 * np.arccos(np.clip(np.sin(la)[:, None] * np.sin(la) + np.cos(la)[:, None] * np.cos(la) * np.cos(lo[:, None] - lo), -1, 1))
    np.fill_diagonal(d, 1e9); return float((d.min(1) < 60).mean())
g = g[g.n >= 3]
g["clu"] = [clustered(rest[rest.k == k]) for k in g.index]
local = g[(g.clu >= 0.6) | ((g.sdlat < 1.5) & (g.sdlon < 1.5))]
local = local[[not set(k.split()) <= GENERIC and len(k) >= 4 for k in local.index]]
df.loc[rest.index, "key"] = rest.k.map(lambda k: "l:" + k if k in local.index else None)

# --- chain table
PALETTE = ["#e6194b","#3cb44b","#4363d8","#f58231","#911eb4","#42d4f4","#f032e6","#9a6324","#800000","#808000","#000075",
           "#469990","#e6beff","#aaffc3","#ffd8b1","#a9a9a9","#bfef45","#fabed4","#dcbeff","#c56a3a","#2f4f4f","#6b8e23"]
def slug(s): return re.sub(r"[^a-z0-9]+", "", norm(s))[:24] or "x"
cur_by_id = {c["id"]: c for c in curated}
chains = {}
for key, sub in df[df.key.notna()].groupby("key"):
    kind, v = key.split(":", 1)
    if kind == "q":
        names = collections.Counter(b for b in sub.brand if isinstance(b, str)) or collections.Counter(n for n in sub.name if isinstance(n, str))
        nm = nsi_name.get(v) or (names.most_common(1)[0][0] if names else v)
        cid, color = ov["colors"].get(v, (slug(nm), None))
        chains[key] = {"id": cid, "name": nm, "wikidata": v, "color": color}
    elif kind == "c":
        c = cur_by_id[v]; chains[key] = {"id": c["id"], "name": c["name"], "color": c["color"], **({"logo": c["logo"]} if c.get("logo") else {})}
    else:
        nm = collections.Counter(sub.name).most_common(1)[0][0]
        nm = re.sub(r"\s+[-–@|(].*$", "", nm)
        chains[key] = {"id": "l" + slug(nm), "name": nm, "color": None, "local": True}
    chains[key]["count"] = len(sub)
# drop "chains" with < 3 places; reuse logos already on disk; ensure unique ids; colours
small = [k for k, c in chains.items() if c["count"] < 3]
df.loc[df.key.isin(small), "key"] = None
for k in small: del chains[k]
seen = collections.Counter()
for c in sorted(chains.values(), key=lambda c: -c["count"]):
    seen[c["id"]] += 1
    if seen[c["id"]] > 1: c["id"] += str(seen[c["id"]])
    if not c.get("logo") and os.path.exists(f"web/logos/{c['id']}.png"): c["logo"] = f"/logos/{c['id']}.png"
    if not c["color"]: c["color"] = PALETTE[int(hashlib.md5(c["id"].encode()).hexdigest(), 16) % len(PALETTE)]
order = sorted(chains, key=lambda k: -chains[k]["count"])
idx = {k: i + 1 for i, k in enumerate(order)}                    # 0 = independent
df["ci"] = df.key.map(lambda k: idx.get(k, 0) if isinstance(k, str) else 0)
json.dump([chains[k] for k in order], open("maps/coffee-us.chains.json", "w"), ensure_ascii=False, indent=0)
from PIL import Image
for c in chains.values():
    if c.get("logo"): w, h = Image.open("web" + c["logo"]).size; c["aspect"] = round(w / h, 2)
json.dump([{f: chains[k][f] for f in ("id", "name", "color", "logo", "aspect", "count", "local") if f in chains[k]} for k in order],
          open(f"{OUT}/chains.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- outputs
with open("data/coffee-us.ndjson", "w") as f:
    for r in df.itertuples(index=False):
        p = {"name": r.name, "osm": f"{r.type}/{r.id}", "cuisine": r.cuisine or None, "opening_hours": r.opening_hours, "website": r.website}
        if r.ci: p["chain"] = chains[order[r.ci - 1]]["id"]
        f.write(json.dumps({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(float(r.lon), 6), round(float(r.lat), 6)]},
                            "properties": {k: v for k, v in p.items() if isinstance(v, str) and v}}, ensure_ascii=False) + "\n")
n = len(df)
with open(f"{OUT}/points.bin", "wb") as f:                     # [u32 n][f32 lon*n][f32 lat*n][u16 chainIdx*n]
    f.write(struct.pack("<I", n)); f.write(df.lon.to_numpy(np.float32).tobytes()); f.write(df.lat.to_numpy(np.float32).tobytes())
    f.write(df.ci.to_numpy(np.uint16).tobytes())
json.dump([[r.name or "", f"{r.type[0]}{r.id}"] for r in df.itertuples(index=False)], open(f"{OUT}/names.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{n} places, {len(chains)} chains ({sum(1 for c in chains.values() if c.get('local'))} local name clusters); "
      f"independent {int((df.ci == 0).sum())}")
for k in order[:40]: print(f"  {chains[k]['count']:6d} {chains[k]['id']:16s} {chains[k]['name']}")
if os.environ.get("DEBUG"):
    for pat in os.environ["DEBUG"].split(","):
        m = df[df.name.fillna("").str.lower().str.contains(pat)]
        print(pat, m.groupby(m.key.fillna("-")).size().sort_values().tail(5).to_dict())
    m = df[df.key.isna() & df.name.fillna("").str.lower().str.contains("scooter|ziggi|7 brew|seven brew")]
    print(m[["name","brand","qid","amenity"]].value_counts(dropna=False).head(15))
