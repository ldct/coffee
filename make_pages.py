"""Write web/<map>/index.html for each map from one template (shared /app.js + /style.css).
The old per-country coffee pages (/coffee-us/ etc.) become redirects into the combined /coffee/ map."""
import json
from countries import COUNTRIES as C
COUNTRIES = [   # combined coffee map, in countries.py order (the page gets the data side from countries.geojson)
  {"cc": cc, "name": c["name"], **{k: c[k] for k in ("short", "center", "zoom", "aggMaxZoom", "regionNoun")}} for cc, c in C.items()]
MAPS = {
  "boba-singapore": {"site": "Boba Chain Map", "icon": "/boba.svg", "noun": "boba shop",
                     "center": [103.82, 1.355], "zoom": 11, "placeholder": "Filter (e.g. Gong Cha)…", "theme": "#c99a6b"},
  "coffee": {"site": "Coffee Chain Map", "icon": "/coffee.svg", "noun": "coffee shop",
             "center": COUNTRIES[0]["center"], "zoom": COUNTRIES[0]["zoom"], "placeholder": "Filter (e.g. Dutch Bros, ドトール)…", "theme": "#6f4e37",
             "jump": ["us", "jp", "sg"],   # jump buttons in the toolbar (default: every country)
             "tiles": "coffee.pmtiles", "layer": "coffee", "regions": "regions.pmtiles",
             "countriesGeo": "countries.geojson", "countries": COUNTRIES, "worldMaxZoom": 2.5,
             "world": "world.json"},
}
T = open("page_template.html").read()
# cache-buster for the shared scripts and stylesheet (served with max-age=300), so a new page never runs old code
import hashlib
V = hashlib.sha1(b"".join(open(f"web/{f}", "rb").read() for f in ("app.js", "agg.js", "style.css"))).hexdigest()[:10]
import os
def versioned(slug, f):   # tile archives: ?v= from size and mtime, so a rebuilt archive gets a new URL. Otherwise a browser holding
    p = f"web/{slug}/{f}"  # ranges of the old file sends If-Range, gets the whole new file back (200), and PMTiles fails
    if not os.path.exists(p): return f
    st = os.stat(p); return f"{f}?v={hashlib.sha1(f'{st.st_size}-{st.st_mtime_ns}'.encode()).hexdigest()[:10]}"
def data_version(slug):   # ?v= for the combined map's JSON/bin files, from every file's size and mtime
    out = []
    for d, _, fs in sorted(os.walk(f"web/{slug}")):
        for f in sorted(fs):
            if f.endswith((".json", ".geojson", ".bin")):
                st = os.stat(f"{d}/{f}"); out.append(f"{d}/{f}-{st.st_size}-{st.st_mtime_ns}")
    return hashlib.sha1("\n".join(out).encode()).hexdigest()[:10]
for slug, m in MAPS.items():
    if "countries" in m: m = {**m, "dataV": data_version(slug)}
    preload = "".join(f'<link rel="preload" as="fetch" crossorigin href="{f}?v={m["dataV"]}">' for f in ("chains.json", m["countriesGeo"])) if "dataV" in m else ""
    m = {**m, **{k: versioned(slug, m[k]) for k in ("tiles", "regions") if k in m}}
    html = T
    for k, v in {"SITE": m["site"], "ICON": m["icon"], "NOUN": m["noun"], "PLACEHOLDER": m["placeholder"],
                 "THEME": m["theme"], "V": V, "PRELOAD": preload, "CONFIG": json.dumps(m, ensure_ascii=False)}.items():
        html = html.replace("{{" + k + "}}", v)
    open(f"web/{slug}/index.html", "w").write(html)
    print("wrote", slug)
R = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Coffee Chain Map — {name}</title>
<script>location.replace('/coffee/' + (location.hash || '{hash}'));</script>
<meta http-equiv="refresh" content="0; url=/coffee/{hash}"></head>
<body><a href="/coffee/{hash}">Coffee Chain Map — {name}</a></body></html>
"""
for c in COUNTRIES:   # hash = MapLibre's #zoom/lat/lon
    open(f"web/coffee-{c['cc']}/index.html", "w").write(R.format(name=c["name"], hash=f"#{c['zoom']}/{c['center'][1]}/{c['center'][0]}"))
    print("wrote redirect", c["cc"])
