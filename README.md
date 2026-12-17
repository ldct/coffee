# BobaNear.me prototype

Boba map from OpenStreetMap via [Layercake](https://layercake.openstreetmap.us/) `pois.parquet`,
read with HTTP range requests (no Overpass). Fetched byte ranges are cached in `.rangecache/`, so reruns cost no traffic.

1. `pass1.py` – reads only `cuisine`, `drinks`, `brand` for all 514 row groups (~15 MB) → `data/pass1.parquet`
2. `duckdb < select.sql` – picks boba rows locally → `data/selected.parquet` (~17.1k worldwide)
3. `pass2.py` – fetches coords/name/etc. only for row groups overlapping the region (Singapore: 3 row groups, ~8 MB) → `web/boba.geojson`
4. `web/` – static MapLibre page (OpenFreeMap basemap), served by `boba.service` (busybox httpd) on :8000

`data/pois_meta.parquet` = DuckDB `parquet_metadata()` of the file footer (per-row-group bbox stats + chunk sizes), used to estimate traffic.
`tools_screenshot.py` – headless screenshot with SwiftShader WebGL (the default VM browser has no WebGL).

## Chains, live share bar, logos
- `chains.json` – canonical chains: name regex, colour, Wikidata id, logo path. `assign_chains.py` tags features (`chain` prop) and writes `web/chains.json`.
- Logos (`web/logos/*.png`, 128px): `logos.py` (Wikidata P154 on Commons) → `logos2.py` (enwiki page image, only kept if it's actually a logo)
  → `logos3.py` (icon from the chain's own website). Chains without a logo get an initials badge drawn on canvas.
- `web/app.js` – on every map move, tallies chains among in-view features → 100% stacked bar (top 8 chains + "other chains" + independents).
  Click a segment/chip to filter map + list.
