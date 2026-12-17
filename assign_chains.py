"""Tag features with a canonical chain id (regex on brand or name).
Usage: assign_chains.py maps/X.chains.json web/X/data.geojson  -> also writes web/X/chains.json"""
import json, re, sys, collections, os
from PIL import Image
chains_path, geo_path = sys.argv[1:3]
chains = json.load(open(chains_path))
d = json.load(open(geo_path)); n = collections.Counter()
for f in d["features"]:
    p = f["properties"]; fields = [p.get("brand") or "", p.get("name") or ""]
    p.pop("chain", None)
    for c in chains:
        if any(re.search(c["re"], s, re.I) for s in fields): p["chain"] = c["id"]; break
    n[p.get("chain", "(other)")] += 1
json.dump(d, open(geo_path, "w"), ensure_ascii=False)
for c in chains:
    if c.get("logo"):
        w, h = Image.open("web" + c["logo"]).size; c["aspect"] = round(w / h, 2)
json.dump([{k: c[k] for k in ("id", "name", "color", "logo", "aspect") if k in c} for c in chains],
          open(os.path.join(os.path.dirname(geo_path), "chains.json"), "w"), ensure_ascii=False, indent=1)
print(n.most_common())
