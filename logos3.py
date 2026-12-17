"""Fallback 2: icon from the chain's own website (apple-touch-icon / largest <link rel=icon>)."""
import json, re, urllib.request, urllib.parse, sys
UA = {"User-Agent": "Mozilla/5.0 (boba-map-prototype; xuanji@gmail.com)"}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15)
sites = {"koi": "https://www.koithe.com/", "chicha": "https://chichasanchen.com.sg/", "rnb": "https://rbtea.com.sg/",
         "chagee": "https://chagee.com.sg/", "itea": "https://itea.sg/", "liho": "https://royaltgroup.com/",
         "sharetea": "https://www.sharetea.com.tw/", "kungfutea": "https://www.kungfutea.com/", "milksha": "https://www.milksha.com/",
         "mixue": "https://www.mixue.com/", "playmade": "https://playmade.com.sg/", "eachacup": "https://eachacup.com/"}
chains = {c["id"]: c for c in json.load(open("chains.json"))}
for cid, site in sites.items():
    if chains[cid].get("logo"): continue
    try:
        r = get(site); base = r.geturl(); html = r.read(400000).decode("utf-8", "ignore")
        cands = []
        for tag in re.findall(r"<link[^>]+>", html, re.I):
            rel = re.search(r'rel=["\']([^"\']+)', tag, re.I); href = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if not rel or not href or "icon" not in rel.group(1).lower(): continue
            sz = re.search(r'sizes=["\'](\d+)', tag); score = int(sz.group(1)) if sz else (180 if "apple" in rel.group(1).lower() else 16)
            if href.group(1).endswith(".svg"): score = 150
            cands.append((score, urllib.parse.urljoin(base, href.group(1))))
        cands.append((1, urllib.parse.urljoin(base, "/favicon.ico")))
        score, url = max(cands)
        data = get(url).read()
        ext = "svg" if b"<svg" in data[:500] else "ico" if data[:4] == b"\0\0\1\0" else "png"
        fn = f"logos/{cid}.{ext}"; open("web/" + fn, "wb").write(data); chains[cid]["logo"] = fn
        print(cid, score, url, len(data))
    except Exception as e:
        print(cid, "FAIL", e)
json.dump(list(chains.values()), open("chains.json", "w"), ensure_ascii=False, indent=1)
