"""Write web/<map>/index.html for each map from one template (shared /app.js + /style.css)."""
import json
MAPS = {
  "boba-singapore": {"site": "Boba Chain Map", "icon": "/boba.svg", "noun": "boba shop", "where": "Singapore",
                     "center": [103.82, 1.355], "zoom": 11, "placeholder": "Filter (e.g. Gong Cha)…", "theme": "#c99a6b"},
  "coffee-us": {"site": "Coffee Chain Map", "icon": "/coffee.svg", "noun": "coffee shop", "where": "United States",
                "center": [-96, 38.5], "zoom": 3.6, "placeholder": "Filter (e.g. Dutch Bros)…", "theme": "#6f4e37",
                "tiles": "coffee.pmtiles", "layer": "coffee", "counties": "counties.geojson"},
  "coffee-jp": {"site": "Coffee Chain Map", "icon": "/coffee.svg", "noun": "café", "where": "Japan",
                "center": [137.0, 37.0], "zoom": 4.7, "placeholder": "Filter (e.g. Komeda, ドトール)…", "theme": "#6f4e37",
                "tiles": "coffee.pmtiles", "layer": "coffee", "counties": "counties.geojson",
                "aggMaxZoom": 7, "regionNoun": "municipality"},
  "coffee-fr": {"site": "Coffee Chain Map", "icon": "/coffee.svg", "noun": "coffee shop", "where": "France",
                "center": [2.5, 46.6], "zoom": 5.2, "placeholder": "Filter (e.g. Columbus Café)…", "theme": "#6f4e37",
                "tiles": "coffee.pmtiles", "layer": "coffee", "counties": "counties.geojson",
                "aggMaxZoom": 6.5, "regionNoun": "département"},
}
T = open("page_template.html").read()
for slug, m in MAPS.items():
    html = T
    for k, v in {"SITE": m["site"], "ICON": m["icon"], "WHERE": m["where"], "NOUN": m["noun"], "PLACEHOLDER": m["placeholder"],
                 "THEME": m["theme"], "CONFIG": json.dumps(m, ensure_ascii=False)}.items():
        html = html.replace("{{" + k + "}}", v)
    open(f"web/{slug}/index.html", "w").write(html)
    print("wrote", slug)
