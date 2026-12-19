# Coffee chain maps

Maps of coffee and boba shops from OpenStreetMap, with a bar showing what share of the shops in view belong to each chain. At low zoom the coffee map colours each region (US county, Canadian census division, Mexican municipio, Japanese municipality, French département) by its most common chain, and at world zoom each whole country. Every other country in the world is coloured too, but only at the country level (no regions or shops).

There are two maps: coffee in the US, Canada, Mexico, Japan and France on one map (`/coffee/`, starting on the US, with buttons to jump between countries), and boba in Singapore. The per-country URLs (`/coffee-us/`, `/coffee-ca/`, `/coffee-mx/`, `/coffee-jp/`, `/coffee-fr/`) redirect to `/coffee/` centred on that country.

## Data

The shops come from [Layercake](https://layercake.openstreetmap.us/)'s `pois.parquet`, a 4.4 GiB GeoParquet extract of OpenStreetMap points of interest. It's spatially sorted into 514 row groups, so a region only needs a few of them. The scripts read just those row groups (and only the columns they need) with HTTP range requests rather than downloading the whole file or querying Overpass. The US is 96 row groups (about 213 MB), Japan 29 (79 MB) and France 104 (255 MB). Canada's 44 row groups are all shared with the US, and Mexico needs only 4 more than the US (10 MB); `extract_rowgroups.py` hard-links row groups another country already has.

`data/pois_meta.parquet` holds the file's footer metadata (bounding box and byte size of each row group), which is enough to work out what a region will cost before fetching anything.

## Building the coffee maps

Needs Python 3 with `pyarrow duckdb pandas shapely pyshp pillow cairosvg`, and tippecanoe. `CC` below is `us`, `ca`, `mx`, `jp` or `fr`. Per-country settings (bounding boxes, boundary files, what counts as a coffee shop, jump button and zoom) are in `countries.py`, whose order is the order of the combined map; hand fixes go in `maps/coffee-CC.overrides.json`. Adding a country means a `countries.py` entry plus its `maps/coffee-CC.*` files; the combine, world and page scripts read the list from there.

```sh
# 1. fetch every row group touching the country -> data/rg_CC/
python extract_rowgroups.py us "-125,24.4,-66.9,49.4" "-170,51,-129.9,71.5" "-160.3,18.9,-154.8,22.3"
python extract_rowgroups.py jp "128.5,30.9,146,45.6" "122.9,24,131.4,30.9" "141,24,142.4,27.8"
python extract_rowgroups.py fr "-5.3,41.3,9.7,51.2"
python extract_rowgroups.py ca "-141.1,41.6,-52.5,83.2"
python extract_rowgroups.py mx "-118.5,14.5,-86.7,32.8"
python prep_ca_boundary.py    # Canada's census divisions -> WGS84 GeoJSON clipped to land (needs pyogrio, pyproj)

# 2. clip to the country -> data/CC.duckdb
python build_db.py CC

# 3. pick out coffee shops, work out chains -> web/coffee-CC/{chains.json,points.bin,names.json}, data/coffee-CC.ndjson,
#    then the regions for the low-zoom view -> web/coffee-CC/{counties.geojson,county.bin}
python build_coffee.py CC
python build_regions.py CC

# 4. once all five countries are built: merge them into web/coffee/ (chains joined by id, regions renumbered,
#    country outlines for the world view) and data/coffee-all.ndjson, then the vector tiles
python build_combined.py
# 4b. every other country, country level only -> data/rg_world/ (~350 MB fetched, under a minute), web/coffee/world.json
python extract_world.py
python build_world.py
tippecanoe -o web/coffee/coffee.pmtiles -f -l coffee -Z0 -z14 -r1 \
  --drop-densest-as-needed --extend-zooms-if-still-dropping -B 0 data/coffee-all.ndjson

# 5. pages, then serve web/ with anything that supports range requests
python make_pages.py
(cd serve && go build -o coffeeserve .) && serve/coffeeserve -addr :8000 -dir web   # keep-alive, Range, gzip
```

Files needed in `data/` (not in git):

- `data/boundary/ne_10m_admin_0_countries.geojson` and `ne_50m_admin_0_countries.geojson` (Natural Earth, from https://github.com/nvkelso/natural-earth-vector/tree/master/geojson) for the world view

- `data/nsi/`: the Name Suggestion Index brand lists `amenity_cafe.json`, `shop_coffee.json` and `amenity_fast_food.json` from https://github.com/osmlab/name-suggestion-index/tree/main/data/brands
- `data/boundary/` for the US: `cb_2023_us_nation_5m.shp` and `cb_2023_us_county_20m.shp` from https://www2.census.gov/geo/tiger/GENZ2023/shp/
- `data/boundary/` for Japan: `geoBoundaries-JPN-ADM0.geojson` and `geoBoundaries-JPN-ADM2.geojson` (municipalities) from [geoBoundaries](https://www.geoboundaries.org/) (gbOpen), plus Natural Earth's `ne_10m_admin_1_states_provinces.shp` for prefecture names
- `data/boundary/` for Canada: `census_division_2016_en.gdb` (unzipped) from Statistics Canada via https://ftp.maps.canada.ca/pub/statcan_statcan/Census_Recensement/census-division-2016_division-recensement-2016/ (the 2021 files on statcan.gc.ca block scripted downloads). `prep_ca_boundary.py` turns it into `statcan-CAN-CD2016.geojson`, clipped to Natural Earth's land outline because the digital boundaries extend out to sea.
- `data/boundary/` for Mexico: `geoBoundaries-MEX-ADM2.geojson` (municipios) from geoBoundaries, plus Natural Earth's admin-1 file for state names
- `data/boundary/` for France: `geoBoundaries-FRA-ADM2.geojson` (départements, from IGN) from geoBoundaries. The outline of metropolitan France is the union of the départements.

Chains are identified, in order, by the OSM `brand:wikidata` tag, by matching names against the Name Suggestion Index (brands listed for that country or its region), by hand-written regex rules (`maps/coffee-curated.chains.json` for the US, mostly Pittsburgh independents; `maps/coffee-{ca,mx,jp,fr}.curated.json` for regional chains with no Wikidata item, e.g. Caffenio, Cielito Querido and D'Volada in Mexico, Presse Café and Van Houtte in Canada), and finally by finding names that repeat at least three times close together (to catch regional chains nobody has tagged). The name clustering is approximate and gets some cases wrong.

How the countries differ:

- **Rest of the world** (`build_world.py`, country level only): `amenity=cafe` (minus bubble tea, ice cream, tea houses, internet/manga cafés), `shop=coffee`, and fast food/restaurants that are tagged `coffee_shop` or belong to a coffee chain. Chains come from `brand:wikidata` (ignored if the Name Suggestion Index says the brand isn't in that country) or from matching NSI coffee brands valid there; no local name clusters. A country's leader needs at least 3 shops there. Fixes (ignored brands such as petrol stations and Nespresso, colours, NSI location corrections) are in `maps/coffee-world.overrides.json`. Some countries tag ordinary restaurants (Russia) or bars (Italy) as cafés, which inflates their totals but not the chain counts.

- **US**: `amenity=cafe`, `shop=coffee`, and fast-food places that serve coffee (Dunkin', Tim Hortons…).
- **Canada** and **Mexico**: the same selection as the US, with their own coffee chains for fast-food places (Second Cup, Country Style, Coffee Time…; The Italian Coffee Company, Caffenio…). Mexico also drops ice-cream parlours (Santa Clara), bakeries, juice bars and churrerías.
- **Japan**: names are mostly Japanese, so they're normalised without folding to ASCII (NFKC, branch suffixes like "渋谷店" dropped). There are no spaces between words, so chains are matched by the longest known prefix ("スターバックスコーヒー渋谷" → Starbucks). Brand names that are also ordinary words (珈琲館, "coffee house") only match exactly (`exact_only`). Old-style kissaten names like ひまわり or フレンド repeat all over the country, so a name cluster only becomes a local chain if it looks like a coffee brand (`local_require_re`, e.g. "…珈琲") and has at least four places. Manga/internet cafés, maid cafés, animal cafés, bubble tea and tea houses are left out.
- **France**: most `amenity=cafe` are bars, bistros and bar-tabacs, so a place only counts if it's clearly a coffee shop: "coffee", "torréfacteur", "brûlerie" etc. in the name, `shop=coffee`, or `cuisine=coffee_shop` with no sign of being a bar or restaurant (bar words in the name, "Café de la Gare"-style names, beer or wine served, restaurant cuisines, open past 23:00). Untagged branches of chains that are mostly coffee shops (e.g. Columbus Café) are kept too. This turns about 17,000 cafés into about 2,600 coffee shops.

`fetch_logos.py maps/coffee-CC.chains.json data/coffee-CC.ndjson` downloads logos into `web/logos/` once, from Wikidata/Wikimedia Commons, Wikipedia, or the chain's own site; run `build_coffee.py` again afterwards so `chains.json` picks them up. `contact_sheet.py` puts them on one image so bad ones are easy to spot. Local name clusters outside the US get ids starting `lca`/`lmx`/`ljp`/`lfr`, so their logos can't clash with US ones.

The Singapore map is small enough to use plain GeoJSON: `pass1.py` and `select.sql` find boba shops worldwide using only a few columns, `pass2.py` fetches the Singapore ones, and `assign_chains.py` produces `web/boba-singapore/data.geojson` and `chains.json`.

`make_pages.py` writes each map's `index.html` from `page_template.html`, and the redirect pages for the old per-country URLs. On the combined map each country's shops switch from regions to dots at its own zoom (`aggMaxZoom` in `countries.py`: 5 for the US, 5.5 for Canada, 6.5 for Mexico, 7 for Japan, 6.5 for France); below zoom 2.5 whole countries are coloured. All maps share `web/app.js` (map, share bar, list) and `web/agg.js` (region view).

## Credits

- Inspired by [breadnear.me](https://breadnear.me/).
- Shop data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the ODbL, via [Layercake](https://layercake.openstreetmap.us/).
- Chain names and Wikidata IDs from the [Name Suggestion Index](https://github.com/osmlab/name-suggestion-index) (BSD-3-Clause) and [Wikidata](https://www.wikidata.org/).
- County and national boundaries from the US Census Bureau's cartographic boundary files.
- Canadian census divisions from Statistics Canada (Open Government Licence – Canada); Mexican municipios from geoBoundaries (CC BY 4.0, World Bank).
- Japanese municipalities and French départements from [geoBoundaries](https://www.geoboundaries.org/) (CC BY-SA 2.0, from OpenStreetMap, for Japan; Etalab Open Licence 2.0, from IGN, for France). Japanese prefecture names from [Natural Earth](https://www.naturalearthdata.com/) (public domain).
- Basemap from [OpenFreeMap](https://openfreemap.org/) / [OpenMapTiles](https://openmaptiles.org/).
- Built with [MapLibre GL JS](https://maplibre.org/), [PMTiles](https://github.com/protomaps/PMTiles), [tippecanoe](https://github.com/felt/tippecanoe) and [DuckDB](https://duckdb.org/).

## License

The code is released into the public domain under the Unlicense (see `LICENSE`). That does not cover:

- **Data derived from OpenStreetMap**: the files in `data/` and `web/*/` such as `points.bin`, `names.json`, `chains.json`, `data.geojson` and any `.pmtiles` you build. These are © OpenStreetMap contributors and licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/).
- **Logos** in `web/logos/`: trademarks of their respective owners, included for identification only.
