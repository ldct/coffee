"""Coffee map data for one country: select coffee POIs, assign chains (wikidata / NSI / curated / local clusters),
write NDJSON for tippecanoe, web/coffee-CC/chains.json and web/coffee-CC/points.bin (for the live share bar).
Usage: build_coffee.py CC   (settings in countries.py, hand fixes in maps/coffee-CC.overrides.json)"""
import json, re, sys, unicodedata, hashlib, collections, os, struct
import duckdb, numpy as np
from countries import COUNTRIES
cc = sys.argv[1]; C = COUNTRIES[cc]
OUT = f"web/coffee-{cc}"; os.makedirs(OUT, exist_ok=True)
ov = json.load(open(f"maps/coffee-{cc}.overrides.json"))
curated = json.load(open(C["curated"])) if os.path.exists(C["curated"]) else []   # hand-made regex chains
GENERIC = set(ov["generic_tokens"])
UNI = C.get("unicode_names", False)
BRANCH = C.get("branch_suffix", "店|号店|支店")   # (unicode_names) branch suffixes: "渋谷店", "강남점"
BRANCH_PRE = C.get("branch_prefix")             # (unicode_names) words that start a branch name, dropped with the rest: "สาขา…" (Thai "branch …")
LETTERS = str.maketrans(C.get("letters", {}))      # letters NFKD doesn't take apart, for the ASCII names: "đ" -> "d" (Vietnam)
NAME_PRE = C.get("name_prefix")                 # generic words in front of the name, dropped when normalising: "Restoran …", "Kedai Kopi …" (Malaysia)
MERGE = ov.get("merge", {})            # duplicate wikidata ids for one brand -> canonical id
NOT_CHAINS = set(ov.get("not_chains", []))
EXACT_ONLY = set(ov.get("exact_only", []))   # (Japan) brand names that are also generic words: no prefix matching
IGNORE = set(ov.get("ignore_qids", []))      # wikidata ids that are wrong here (e.g. a foreign chain matched by a generic name)   # common independent names that must not become "local chains"

def norm(s):
    if not isinstance(s, str) or not s: return ""
    s = re.sub(r"\s+[-–@|(].*$", "", s)                          # "Commonplace Coffee - Nova Place" -> "Commonplace Coffee"
    s = unicodedata.normalize("NFKD", s.translate(LETTERS)).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", "", s.replace("'", ""))
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(rf"^({NAME_PRE}) (?=\S)", "", s) if NAME_PRE else s
ascii_norm = norm
if UNI:
    def norm(s):              # keep kana/kanji: NFKC (full-width -> ASCII), drop branch suffixes, punctuation and CJK spacing
        if not isinstance(s, str) or not s: return ""
        s = unicodedata.normalize("NFKC", s)
        s = re.sub(r"^\s*(\(주\)|주식회사)\s*", "", s)                  # "(주)커피빈코리아 ..." (Korean "Ltd.")
        s = re.sub(r"\s*[-–@|(\[【「].*$", "", s)                   # "スターバックス (渋谷店)" -> "スターバックス"
        s = re.sub(rf"\s+\S+({BRANCH})$", "", s)                         # "ドトール 渋谷店" -> "ドトール", "메가MGC커피 강남점" -> "메가MGC커피"
        if BRANCH_PRE: s = re.sub(rf"\s*({BRANCH_PRE}).*$", "", s, flags=re.I)   # "คาเฟ่ อเมซอน สาขาบางนา" -> "คาเฟ่ อเมซอน"
        s = s.lower().replace("&", " and ").replace("'", "").replace("’", "")
        s = re.sub(r"[^\w\u0e00-\u0e7f ]+", "", s)                     # also drops ・ (katakana middle dot); keeps Thai vowel/tone marks
        s = re.sub(r"(?<=[^\x00-\x7f]) +(?=[^\x00-\x7f])", "", s)       # "エクセルシオール カフェ" -> "エクセルシオールカフェ"
        s = re.sub(r"\s+", " ", s).strip()
        return re.sub(rf"^({NAME_PRE}) (?=\S)", "", s) if NAME_PRE else s

con = duckdb.connect()            # the country's POIs from the master (build_pois.py), loaded into memory once
con.execute(f"CREATE TABLE pois AS SELECT * FROM read_parquet('data/pois/cc={cc}/*.parquet', hive_partitioning=false)")
df = con.sql(C["select"], params=[ov["exclude_re"]]).df()
df = df.sort_values(["type", "id"], kind="stable").reset_index(drop=True)   # deterministic: ties (most common name) don't depend on storage order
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
        if not any(x in C["nsi_include"] or x.startswith(cc + "-") for x in inc): continue
        q = MERGE.get(q, q)
        nsi_name.setdefault(q, (C.get("prefer_en") and (t.get("brand:en") or t.get("name:en"))) or t.get("brand") or it["displayName"])
        for s in [t.get("name"), t.get("brand"), re.sub(r"\s*\(.*\)", "", it["displayName"])] + it.get("matchNames", []) + [t.get(k) for k in C.get("nsi_extra_names", ())]:
            k = norm(s)
            if len(k) >= 3: nsi.setdefault(k, q)
brand_q = {}   # also learn brand-string -> qid from the data itself
for b, q in df[df.qid.notna()][["brand", "qid"]].itertuples(index=False):
    if isinstance(b, str) and norm(b): brand_q.setdefault(norm(b), MERGE.get(q.split(";")[0], q))
first = collections.defaultdict(set)   # one-word names like "Tatte" -> Tatte Bakery & Cafe, if unambiguous
for k, q in brand_q.items():
    t = k.split()[0]
    if len(t) >= 5 and t not in GENERIC: first[t].add(q)
lookup = {**{t: next(iter(qs)) for t, qs in first.items() if len(qs) == 1}, **nsi, **brand_q, **{norm(k) if UNI else k: v for k, v in ov['aliases'].items()}}
if UNI: lookup = {k: v for k, v in lookup.items() if k}
ID2Q = {v[0]: q for q, v in ov['colors'].items()}

def match_q(brand, name):
    for s in (brand, name):
        k = norm(s)
        if k in lookup: return lookup[k]
    if UNI:                                                     # no word breaks: longest known prefix ("スターバックス渋谷" -> "スターバックス")
        k = norm(name)
        for n in range(len(k) - 1, 2, -1):
            p = k[:n].strip()
            if p in EXACT_ONLY and not re.search(f"({BRANCH})$", k): continue      # "珈琲館 X" is a generic kissaten name; "珈琲館 X店" a branch
            if p in lookup and p not in GENERIC and (len(p) >= 5 or not p.isascii()): return lookup[p]
        return None
    toks = norm(name).split()
    for n in range(len(toks) - 1, 0, -1):                       # "starbucks coffee" -> "starbucks"
        k = " ".join(toks[:n])
        if len(k) >= 5 and k in lookup and not set(k.split()) <= GENERIC: return lookup[k]
    return None
cur_re = [(c, re.compile(c["re"], re.I)) for c in curated]
keys = []
for r in df.itertuples(index=False):
    q = r.qid if isinstance(r.qid, str) else match_q(r.brand, r.name)
    if q: q = MERGE.get(q.split(";")[0], q.split(";")[0])
    if q and q not in IGNORE: keys.append("q:" + q); continue
    c = next((c for c, rx in cur_re if any(rx.search(s or "") for s in (r.brand, r.name))), None)
    keys.append(None if not c else ("q:" + ID2Q[c["id"]]) if c["id"] in ID2Q else "c:" + c["id"])
df["key"] = keys
if "strict" in df:            # keep strict places + places of chains that are mostly strict (see countries.py)
    df["strict"] = df.strict.fillna(False).astype(bool)
    share = df[df.key.notna()].groupby("key").strict.mean()
    coffee_chains = set(share[share >= 0.5].index) | {"q:" + q for q in ov.get("coffee_chains", [])}
    keep = df.strict | df.key.isin(coffee_chains)
    print(f"strict filter: {int(df.strict.sum())} strict, {int((keep & ~df.strict).sum())} more from coffee chains, "
          f"dropped {int((~keep).sum())}; dropped chains:", share[share < 0.5].index.tolist()[:30])
    df = df[keep].reset_index(drop=True)

# --- local name clusters among the rest: >=3 places, geographically concentrated, not a generic name
def core(s):                  # "Gravity Coffee Co." / "Gravity Coffee" -> "gravity"
    if UNI and not norm(s).isascii():     # no word breaks: strip generic prefixes/suffixes ("喫茶フレンド" -> "フレンド", "さかい珈琲" -> "さかい")
        k, gen = norm(s).replace(" ", ""), sorted((g for g in GENERIC if not g.isascii()), key=len, reverse=True)
        for _ in range(3):
            for g in gen:
                if k.endswith(g) and len(k) - len(g) >= 2: k = k[:-len(g)]
                if k.startswith(g) and len(k) - len(g) >= 2: k = k[len(g):]
        return k
    t = norm(s).split()
    while len(t) > 1 and t[-1] in GENERIC: t.pop()
    return " ".join(t)
rest = df[df.key.isna() & df.name.notna()].copy(); rest["k"] = rest.name.map(core)
g = rest.groupby("k").agg(n=("k", "size"), sdlat=("lat", "std"), sdlon=("lon", "std"))
def clustered(sub):            # share of locations whose nearest same-name sibling is < 60 km away
    la, lo = np.radians(sub.lat.to_numpy(float)), np.radians(sub.lon.to_numpy(float))
    d = 6371 * np.arccos(np.clip(np.sin(la)[:, None] * np.sin(la) + np.cos(la)[:, None] * np.cos(la) * np.cos(lo[:, None] - lo), -1, 1))
    np.fill_diagonal(d, 1e9); return float((d.min(1) < 60).mean())
g = g[g.n >= ov.get("local_min", 3)]
g["clu"] = [clustered(rest[rest.k == k]) for k in g.index]
local = g[(g.clu >= 0.6) | ((g.sdlat < 1.5) & (g.sdlon < 1.5))]
local = local[[not set(k.split()) <= GENERIC and (len(k) >= 4 or (UNI and len(k) >= 2 and not k.isascii())) and k not in NOT_CHAINS for k in local.index]]
if ov.get("local_require_re"):  # e.g. Japan: only names that look like a coffee brand ("…珈琲"), not kissaten names like "フレンド"
    def top_names(x):          # every name tied for most common (all of them must match, so ties don't depend on row order)
        c = collections.Counter(x); m = max(c.values()); return [n for n, k in c.items() if k == m]
    top = rest.groupby("k").name.agg(top_names)
    local = local[[all(re.search(ov["local_require_re"], n, re.I) for n in top[k]) for k in local.index]]
if ov.get("local_require_shared"):  # e.g. UK: "Sam's Cafe" repeats everywhere; a chain needs >= 2 places (and 20%) with the same brand tag or website domain
    def dom(w): return re.sub(r"^(https?://)?(www\.)?", "", w.lower()).split("/")[0] if isinstance(w, str) and w else None
    def shared(sub):
        c = collections.Counter([b.lower() for b in sub.brand if isinstance(b, str)] + [d for d in map(dom, sub.website) if d])
        return bool(c) and c.most_common(1)[0][1] >= max(2, 0.2 * len(sub))
    local = local[[k not in NOT_CHAINS and shared(rest[rest.k == k]) for k in local.index]]
df.loc[rest.index, "key"] = rest.k.map(lambda k: "l:" + k if k in local.index else None)

# --- chain table
PALETTE = ["#e6194b","#3cb44b","#4363d8","#f58231","#911eb4","#42d4f4","#f032e6","#9a6324","#800000","#808000","#000075",
           "#469990","#e6beff","#aaffc3","#ffd8b1","#a9a9a9","#bfef45","#fabed4","#dcbeff","#c56a3a","#2f4f4f","#6b8e23"]
def slug(s, fallback="x"): return re.sub(r"[^a-z0-9]+", "", ascii_norm(s))[:24] or fallback
cur_by_id = {c["id"]: c for c in curated}
chains = {}
for key, sub in df[df.key.notna()].groupby("key"):
    kind, v = key.split(":", 1)
    if kind == "q":
        names = collections.Counter(b for b in sub.brand if isinstance(b, str)) or collections.Counter(n for n in sub.name if isinstance(n, str))
        nm = nsi_name.get(v) or (names.most_common(1)[0][0] if names else v)
        nm = ov.get("names", {}).get(v, nm)
        cid, color = ov["colors"].get(v, (slug(nm, v.lower()), None))
        chains[key] = {"id": cid, "name": nm, "wikidata": v, "color": color}
    elif kind == "c":
        c = cur_by_id[v]; chains[key] = {"id": c["id"], "name": c["name"], "color": c["color"], **({"logo": c["logo"]} if c.get("logo") else {})}
    else:
        nm = collections.Counter(sub.name).most_common(1)[0][0]
        nm = re.sub(r"\s+[-–@|(].*$", "", nm)
        if UNI: nm = re.sub(rf"\s+\S+({BRANCH})$", "", nm)          # "모리커피 포항초곡점" -> "모리커피"
        if UNI and BRANCH_PRE: nm = re.sub(rf"\s*({BRANCH_PRE}).*$", "", nm, flags=re.I).strip() or nm
        pre = "l" if cc == "us" else "l" + cc     # local ids are per country (logo files are shared in web/logos/)
        chains[key] = {"id": pre + slug(nm, hashlib.md5(nm.encode()).hexdigest()[:8]), "name": nm, "color": None, "local": True}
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
json.dump([chains[k] for k in order], open(f"maps/coffee-{cc}.chains.json", "w"), ensure_ascii=False, indent=0)
from PIL import Image
for c in chains.values():
    if c.get("logo"): w, h = Image.open("web" + c["logo"]).size; c["aspect"] = round(w / h, 2)
json.dump([{f: chains[k][f] for f in ("id", "name", "color", "logo", "aspect", "count", "local") if f in chains[k]} for k in order],
          open(f"{OUT}/chains.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- outputs
with open(f"data/coffee-{cc}.ndjson", "w") as f:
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
