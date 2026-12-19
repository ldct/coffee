"""Write web/<map>/index.html for each map from one template (shared /app.js + /style.css).
The old per-country coffee pages (/coffee-us/ etc.) become redirects into the combined /coffee/ map."""
import json
COUNTRIES = [   # combined coffee map; order matches build_combined.py (point ranges come from countries.geojson)
  {"cc": "us", "name": "United States", "short": "US", "center": [-96, 38.5], "zoom": 3.6, "regionNoun": "county"},
  {"cc": "ca", "name": "Canada", "short": "Canada", "center": [-96, 55], "zoom": 3.2, "aggMaxZoom": 5.5, "regionNoun": "census division"},
  {"cc": "mx", "name": "Mexico", "short": "Mexico", "center": [-102, 23.5], "zoom": 4.6, "aggMaxZoom": 6.5, "regionNoun": "municipio"},
  {"cc": "jp", "name": "Japan", "short": "Japan", "center": [137.0, 37.0], "zoom": 4.7, "aggMaxZoom": 7, "regionNoun": "municipality"},
  {"cc": "fr", "name": "France", "short": "France", "center": [2.5, 46.6], "zoom": 5.2, "aggMaxZoom": 6.5, "regionNoun": "département"},
]
for c, f in zip(COUNTRIES, json.load(open("web/coffee/countries.geojson"))["features"]):
    assert f["properties"]["cc"] == c["cc"]; c["start"], c["end"] = f["properties"]["start"], f["properties"]["end"]
MAPS = {
  "boba-singapore": {"site": "Boba Chain Map", "icon": "/boba.svg", "noun": "boba shop", "where": "Singapore",
                     "center": [103.82, 1.355], "zoom": 11, "placeholder": "Filter (e.g. Gong Cha)…", "theme": "#c99a6b"},
  "coffee": {"site": "Coffee Chain Map", "icon": "/coffee.svg", "noun": "coffee shop", "where": "US · Canada · Mexico · Japan · France",
             "center": COUNTRIES[0]["center"], "zoom": COUNTRIES[0]["zoom"], "placeholder": "Filter (e.g. Dutch Bros, ドトール)…", "theme": "#6f4e37",
             "tiles": "coffee.pmtiles", "layer": "coffee", "counties": "counties.geojson",
             "countriesGeo": "countries.geojson", "countries": COUNTRIES, "worldMaxZoom": 2.5,
             "world": "world.json"},
}
T = open("page_template.html").read()
for slug, m in MAPS.items():
    html = T
    for k, v in {"SITE": m["site"], "ICON": m["icon"], "WHERE": m["where"], "NOUN": m["noun"], "PLACEHOLDER": m["placeholder"],
                 "THEME": m["theme"], "CONFIG": json.dumps(m, ensure_ascii=False)}.items():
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
