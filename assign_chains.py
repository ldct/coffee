"""Tag each feature with a canonical chain id (brand or name regex match) and write web/chains.json."""
import json, re, collections
chains = json.load(open("chains.json"))
for c in chains:
    if c["id"] == "itea": c.pop("logo", None)
json.dump(chains, open("chains.json", "w"), ensure_ascii=False, indent=1)
d = json.load(open("web/boba.geojson")); n = collections.Counter()
for f in d["features"]:
    p = f["properties"]; fields = [p.get("brand") or "", p.get("name") or ""]
    p.pop("chain", None)
    for c in chains:
        if any(re.search(c["re"], s, re.I) for s in fields): p["chain"] = c["id"]; break
    n[p.get("chain", "(other)")] += 1
json.dump(d, open("web/boba.geojson", "w"), ensure_ascii=False)
json.dump([{k: c[k] for k in ("id", "name", "color", "logo") if k in c} for c in chains], open("web/chains.json", "w"), ensure_ascii=False, indent=1)
print(n.most_common())
