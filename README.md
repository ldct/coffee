# …Near.me prototypes — chain-share maps from OpenStreetMap

Data: [Layercake](https://layercake.openstreetmap.us/) `pois.parquet` (4.4 GiB GeoParquet), read with HTTP range requests
— no Overpass, no full download. Every fetched byte range is cached in `.rangecache/`, so reruns cost no traffic.

Maps (served as static files from `web/` by `boba.service`, busybox httpd on :8000):
- `/boba-singapore/`   — 222 boba shops
- `/coffee-pittsburgh/` — 311 coffee places (Allegheny County bbox)

## Pipeline
- `data/pois_meta.parquet` — DuckDB `parquet_metadata()` of the file footer (per-row-group bbox stats + chunk sizes). The file is
  spatially sorted into 514 row groups, so a region = a few row groups. Use it to estimate traffic before fetching.
- Boba (worldwide candidate search): `pass1.py` (cuisine/drinks/brand only, ~15 MB) → `duckdb < select.sql` → `pass2.py` (Singapore coords, ~8 MB)
- Any region, all POIs: `extract_region.py NAME W S E N` → `data/region_NAME.parquet` (Pittsburgh: 2 row groups, 4.8 MB)
- `build_coffee_pittsburgh.py` — coffee selection rules (local only) → `web/coffee-pittsburgh/data.geojson`
- `maps/<map>.chains.json` — chains: name regex, colour, Wikidata id, optional `site` / `logo_file` / `nologo`
- `assign_chains.py maps/X.chains.json web/X/data.geojson` — tags features with `chain`, writes `web/X/chains.json` (+ logo aspect)
- `fetch_logos.py maps/X.chains.json web/X/data.geojson` — one-time logo download into `web/logos/`:
  explicit `logo_file` → Wikidata P154 (Commons) → enwiki page image (only if filename says "logo") → icon from the chain's website.
  `contact_sheet.py` renders them for eyeballing. Logos are trademarks of their owners (prototype use).
- `make_pages.py` + `page_template.html` — per-map `index.html`; shared `web/app.js` + `web/style.css`.
- `tools_screenshot.py` — headless screenshot with SwiftShader WebGL (the VM's default browser has no WebGL).

## Frontend (`web/app.js`)
On every map move it tallies chains among in-view features → 100% stacked bar (top 8 chains, "N other chains", independents);
click a segment/chip to filter map + list. Chains render as logo badges (circle, or pill for wide wordmarks) from z12.5, colour dots below.
