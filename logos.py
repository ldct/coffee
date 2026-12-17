"""Resolve chain -> Wikidata -> P154 logo on Commons, download 128px PNG thumbnails into web/logos/."""
import json, urllib.request, urllib.parse, time
UA = {"User-Agent": "boba-map-prototype/0.1 (xuanji@gmail.com)"}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
chains = json.load(open("chains.json"))
for c in chains:
    if not c.get("wikidata") and c.get("search"):
        r = json.loads(get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbsearchentities", "search": c["search"], "language": "en", "limit": 3, "format": "json"})))
        print(c["id"], [(s["id"], s.get("description")) for s in r["search"]])
        time.sleep(0.5)
ids = [c["wikidata"] for c in chains if c.get("wikidata")]
r = json.loads(get("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
    {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims", "format": "json"})))
for c in chains:
    q = c.get("wikidata")
    if not q: continue
    claims = r["entities"][q].get("claims", {})
    logo = claims.get("P154", [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value")
    print(c["id"], q, logo)
    if logo:
        data = get("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(logo) + "?width=128")
        ext = "svg" if data[:5] in (b"<?xml", b"<svg ") else "png"
        open(f"web/logos/{c['id']}.png", "wb").write(data); c["logo"] = f"logos/{c['id']}.png"
        time.sleep(0.5)
json.dump(chains, open("chains.json", "w"), ensure_ascii=False, indent=1)
