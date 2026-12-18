# Coffee chain maps

Maps of coffee and boba shops from OpenStreetMap, with a bar showing what share of the shops in view belong to each chain. At low zoom the US map colours counties by their most common chain.

There are two maps: coffee in the US, and boba in Singapore.

## Data

The shops come from [Layercake](https://layercake.openstreetmap.us/)'s `pois.parquet`, a 4.4 GiB GeoParquet extract of OpenStreetMap points of interest. It's spatially sorted into 514 row groups, so a region only needs a few of them. The scripts read just those row groups (and only the columns they need) with HTTP range requests rather than downloading the whole file or querying Overpass. The US is 96 row groups, about 213 MB.

`data/pois_meta.parquet` holds the file's footer metadata (bounding box and byte size of each row group), which is enough to work out what a region will cost before fetching anything.

## Building the US map

Needs Python 3 with `pyarrow duckdb pandas shapely pyshp pillow cairosvg`, and tippecanoe.

```sh
# 1. fetch every row group touching the contiguous US, Alaska and Hawaii -> data/rg_us/
python extract_rowgroups.py us "-125,24.4,-66.9,49.4" "-170,51,-129.9,71.5" "-160.3,18.9,-154.8,22.3"

# 2. clip to the US border -> data/us.duckdb
#    needs data/boundary/cb_2023_us_nation_5m.shp and cb_2023_us_county_20m.shp from
#    https://www2.census.gov/geo/tiger/GENZ2023/shp/
#    and the Name Suggestion Index brand lists in data/nsi/ (amenity_cafe.json, shop_coffee.json,
#    amenity_fast_food.json from https://github.com/osmlab/name-suggestion-index/tree/main/data/brands)
python build_us_db.py

# 3. pick out coffee shops, work out chains -> web/coffee-us/{chains.json,points.bin,names.json}, data/coffee-us.ndjson
python build_coffee_us.py
python build_counties.py

# 4. vector tiles
tippecanoe -o web/coffee-us/coffee.pmtiles -f -l coffee -Z0 -z14 -r1 \
  --drop-densest-as-needed --extend-zooms-if-still-dropping -B 0 data/coffee-us.ndjson

# 5. serve web/ with anything that supports range requests
busybox httpd -f -p 8000 -h web
```

Chains are identified, in order, by the OSM `brand:wikidata` tag, by matching names against the Name Suggestion Index, by the hand-written rules in `maps/coffee-curated.chains.json` (mostly Pittsburgh independents), and finally by finding names that repeat at least three times close together (to catch regional chains nobody has tagged). Manual fixes go in `maps/coffee-us.overrides.json`. The name clustering is approximate and gets some cases wrong.

`fetch_logos.py` downloads logos into `web/logos/` once, from Wikidata/Wikimedia Commons, Wikipedia, or the chain's own site. `contact_sheet.py` puts them on one image so bad ones are easy to spot.

The Singapore map is small enough to use plain GeoJSON: `pass1.py` and `select.sql` find boba shops worldwide using only a few columns, `pass2.py` fetches the Singapore ones, and `assign_chains.py` produces `web/boba-singapore/data.geojson` and `chains.json`.

`make_pages.py` writes each map's `index.html` from `page_template.html`. All maps share `web/app.js` (map, share bar, list) and `web/agg.js` (county view).

## Credits

- Inspired by [breadnear.me](https://breadnear.me/).
- Shop data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the ODbL, via [Layercake](https://layercake.openstreetmap.us/).
- Chain names and Wikidata IDs from the [Name Suggestion Index](https://github.com/osmlab/name-suggestion-index) (BSD-3-Clause) and [Wikidata](https://www.wikidata.org/).
- County and national boundaries from the US Census Bureau's cartographic boundary files.
- Basemap from [OpenFreeMap](https://openfreemap.org/) / [OpenMapTiles](https://openmaptiles.org/).
- Built with [MapLibre GL JS](https://maplibre.org/), [PMTiles](https://github.com/protomaps/PMTiles), [tippecanoe](https://github.com/felt/tippecanoe) and [DuckDB](https://duckdb.org/).

## License

The code is released into the public domain under the Unlicense (see `LICENSE`). That does not cover:

- **Data derived from OpenStreetMap**: the files in `data/` and `web/*/` such as `points.bin`, `names.json`, `chains.json`, `data.geojson` and any `.pmtiles` you build. These are © OpenStreetMap contributors and licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/).
- **Logos** in `web/logos/`: trademarks of their respective owners, included for identification only.
