"""Find a logo for each chain without one, download once into web/logos/<id>.png (128px max,
shrunk with optimise_logos.py).
Order: Wikidata P154 (Commons) -> English Wikipedia page image if its filename says 'logo' -> icon from the chain's website
('site' in chains.json, else the most common OSM website among its shops).  Usage: fetch_logos.py maps/X.chains.json web/X/data.geojson"""
import json, re, sys, io, os, time, collections, urllib.request, urllib.parse
from PIL import Image
import cairosvg
from optimise_logos import optimise
UA = {"User-Agent": "Mozilla/5.0 (boba-map-prototype; xuanji@gmail.com)"}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()
def api(base, **q): return json.loads(get(base + "?" + urllib.parse.urlencode({**q, "format": "json"})))
chains_path, geo_path = sys.argv[1:3]
chains = json.load(open(chains_path))
for c in chains:                       # resume: reuse logos already downloaded
    if not c.get("logo") and os.path.exists(f"web/logos/{c['id']}.png"): c["logo"] = f"/logos/{c['id']}.png"
todo = [c for c in chains if not c.get("logo") and not c.get("nologo")]
def save(c, data, src):
    im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=data, output_width=256))) if b"<svg" in data[:1000] else Image.open(io.BytesIO(data))
    im = im.convert("RGBA"); im.thumbnail((128, 128), Image.LANCZOS)
    if im.width < 32: print("  too small", c["id"], im.size); return False
    im.save(f"web/logos/{c['id']}.png"); optimise(f"web/logos/{c['id']}.png"); c["logo"] = f"/logos/{c['id']}.png"; c["logo_src"] = src
    print("  ok", c["id"], src); return True
# 0: explicit file override, e.g. "logo_file": "enwiki:Foo.svg" or "commons:Foo.svg"
for c in todo:
    if c.get("logo_file"):
        wiki, fn = c["logo_file"].split(":", 1)
        host = "en.wikipedia.org" if wiki == "enwiki" else "commons.wikimedia.org"
        ii = next(iter(api(f"https://{host}/w/api.php", action="query", prop="imageinfo", titles="File:" + fn, iiprop="url", iiurlwidth=256)["query"]["pages"].values()))
        save(c, get(ii["imageinfo"][0]["thumburl"]), c["logo_file"])
todo = [c for c in todo if not c.get("logo")]
# 1+2: Wikidata / Wikipedia
qs = [c["wikidata"] for c in todo if c.get("wikidata")]
ents = {}
for i in range(0, len(qs), 50):   # API limit: 50 ids per call
    ents.update(api("https://www.wikidata.org/w/api.php", action="wbgetentities", ids="|".join(qs[i:i+50]), props="claims|sitelinks", sitefilter="enwiki")["entities"])
for c in todo:
    e = ents.get(c.get("wikidata"), {})
    logo = e.get("claims", {}).get("P154", [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value")
    if logo and save(c, get("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(logo) + "?width=256"), "commons:" + logo): continue
    title = e.get("sitelinks", {}).get("enwiki", {}).get("title")
    if title:
        pages = api("https://en.wikipedia.org/w/api.php", action="query", prop="pageimages", titles=title, piprop="thumbnail|name",
                    pithumbsize=256, pilicense="any", redirects=1)["query"]["pages"]
        p = next(iter(pages.values()))
        if "logo" in p.get("pageimage", "").lower() and save(c, get(p["thumbnail"]["source"]), "enwiki:" + p["pageimage"]): continue
    time.sleep(0.3)
# 3: chain website icon
sites = collections.defaultdict(collections.Counter)
for f in (json.load(open(geo_path))["features"] if geo_path.endswith(".geojson") else map(json.loads, open(geo_path))):
    p = f["properties"]
    if p.get("chain") and re.match(r"https?://[^/]+", p.get("website") or ""): sites[p["chain"]][re.match(r"(https?://[^/]+)", p["website"]).group(1) + "/"] += 1
for c in todo:
    if c.get("logo"): continue
    site = c.get("site") or (sites[c["id"]].most_common(1)[0][0] if sites[c["id"]] else None)
    if not site: print("  no site", c["id"]); continue
    try:
        r = urllib.request.urlopen(urllib.request.Request(site, headers=UA), timeout=20); base = r.geturl(); html = r.read(500000).decode("utf-8", "ignore")
        cands = [(1, urllib.parse.urljoin(base, "/favicon.ico"))]
        for tag in re.findall(r"<link[^>]+>", html, re.I):
            rel = re.search(r'rel=["\']([^"\']+)', tag, re.I); href = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if not rel or not href or "icon" not in rel.group(1).lower(): continue
            sz = re.search(r'sizes=["\'](\d+)', tag)
            score = int(sz.group(1)) if sz else 180 if "apple" in rel.group(1).lower() else 150 if href.group(1).endswith(".svg") else 16
            cands.append((score, urllib.parse.urljoin(base, href.group(1))))
        cands = [(s, u) for s, u in cands if "default-favicon" not in u]
        # Shopify CDN serves any size: ask for a big one
        cands = [(s, re.sub(r"([?&])(width|height)=\d+", r"\g<1>\g<2>=256", u)) if "/cdn/shop/" in u else (s, u) for s, u in cands]
        cands = [(s, re.sub(r"_\d+x\d+\.", "_256x256.", u)) if "/cdn/shop/" in u else (s, u) for s, u in cands]
        for score, url in sorted(cands, reverse=True)[:2]:
            try:
                if save(c, get(url), "site:" + url): break
            except Exception as e: print("  fail", c["id"], url, e)
    except Exception as e: print("  site fail", c["id"], site, e)
json.dump(chains, open(chains_path, "w"), ensure_ascii=False, indent=1)
