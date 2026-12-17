"""Fallback: logo = English Wikipedia page image (incl. non-free logos, pilicense=any) for chains without a Commons P154."""
import json, urllib.request, urllib.parse, time, os
UA = {"User-Agent": "boba-map-prototype/0.1 (xuanji@gmail.com)"}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
chains = json.load(open("chains.json"))
extra = {"koi": "Q56393853", "rnb": "Q124094218", "milksha": "Q67934215"}
for c in chains:
    if c["id"] in extra: c["wikidata"] = extra[c["id"]]
need = [c for c in chains if c.get("wikidata") and not c.get("logo")]
ents = json.loads(get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
    {"action": "wbgetentities", "ids": "|".join(c["wikidata"] for c in need), "props": "sitelinks", "sitefilter": "enwiki", "format": "json"})))["entities"]
title = {c["id"]: ents[c["wikidata"]].get("sitelinks", {}).get("enwiki", {}).get("title") for c in need}
print(title)
titles = [t for t in title.values() if t]
r = json.loads(get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
    {"action": "query", "prop": "pageimages", "titles": "|".join(titles), "piprop": "thumbnail|name", "pithumbsize": 128,
     "pilicense": "any", "format": "json", "redirects": 1})))["query"]
norm = {n["from"]: n["to"] for n in r.get("normalized", []) + r.get("redirects", [])}
pages = {p["title"]: p for p in r["pages"].values()}
for c in need:
    t = title[c["id"]]; p = pages.get(norm.get(t, t)) if t else None
    th = p and p.get("thumbnail")
    print(c["id"], t, p and p.get("pageimage"))
    if th:
        open(f"web/logos/{c['id']}.png", "wb").write(get(th["source"])); c["logo"] = f"logos/{c['id']}.png"; time.sleep(0.5)
json.dump(chains, open("chains.json", "w"), ensure_ascii=False, indent=1)
