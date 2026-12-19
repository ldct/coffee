# Coffee chain maps

Maps of coffee and boba shops from OpenStreetMap, with a bar showing what share of the shops in view belong to each chain. At low zoom the coffee map colours each region (US county, Canadian census division, Mexican municipio, Japanese municipality, Korean si/gun/gu, Taiwanese township or district, Australian local government area, New Zealand territorial authority, Thai district (amphoe), French département, UK local authority district, Irish local authority) by its most common chain, and at world zoom each whole country. Every other country in the world is coloured too, but only at the country level (no regions or shops).

There are two maps: coffee in the US, Canada, Mexico, Japan, South Korea, Taiwan, Australia, New Zealand, Thailand, France, the UK and Ireland on one map (`/coffee/`, starting on the US, with buttons to jump between countries), and boba in Singapore. The per-country URLs (`/coffee-us/`, `/coffee-ca/`, `/coffee-mx/`, `/coffee-jp/`, `/coffee-kr/`, `/coffee-tw/`, `/coffee-au/`, `/coffee-nz/`, `/coffee-th/`, `/coffee-fr/`, `/coffee-gb/`, `/coffee-ie/`) redirect to `/coffee/` centred on that country.

## Data

The shops come from [Layercake](https://layercake.openstreetmap.us/)'s `pois.parquet`, a 4.4 GiB GeoParquet extract of OpenStreetMap points of interest. It's spatially sorted into 514 row groups, so a region only needs a few of them. The scripts read just those row groups (and only the columns they need) with HTTP range requests rather than downloading the whole file or querying Overpass. The US is 96 row groups (about 213 MB), Japan 29 (79 MB), South Korea 11 (10 shared with Japan), Taiwan 8 (only one not shared with Japan, Korea or Thailand), France 104 (255 MB) and the UK 34 (13 shared with France, 49 MB for the rest); Ireland's 9 are all shared with the UK. Australia is 14 (30 MB) and New Zealand 6, 4 of them shared with Australia (the Chatham Islands, across the antimeridian, add two). Thailand is 10 (two shared, 16 MB). Canada's 44 row groups are all shared with the US, and Mexico needs only 4 more than the US (10 MB); `extract_rowgroups.py` hard-links row groups another country already has.

`data/pois_meta.parquet` holds the file's footer metadata (bounding box and byte size of each row group), which is enough to work out what a region will cost before fetching anything.

## Building the coffee maps

Needs Python 3 with `pyarrow duckdb pandas shapely pyshp pillow cairosvg`, and tippecanoe. `CC` below is `us`, `ca`, `mx`, `jp`, `kr`, `tw`, `au`, `nz`, `th`, `fr`, `gb` or `ie`. Per-country settings (bounding boxes, boundary files, what counts as a coffee shop, jump button and zoom) are in `countries.py`, whose order is the order of the combined map; hand fixes go in `maps/coffee-CC.overrides.json`. Adding a country means a `countries.py` entry plus its `maps/coffee-CC.*` files; the combine, world and page scripts read the list from there.

```sh
# 1. fetch every row group touching the country -> data/rg_CC/
python extract_rowgroups.py us "-125,24.4,-66.9,49.4" "-170,51,-129.9,71.5" "-160.3,18.9,-154.8,22.3"
python extract_rowgroups.py jp "128.5,30.9,146,45.6" "122.9,24,131.4,30.9" "141,24,142.4,27.8"
python extract_rowgroups.py kr "124.5,33,131.0,38.7"
python extract_rowgroups.py tw "119.2,21.8,122.1,25.4" "118.1,24.3,118.6,24.6" "119.8,25.9,120.6,26.4" "116.6,20.6,116.8,20.8"   # + Kinmen, Matsu, Pratas
python extract_rowgroups.py au "112.9,-43.8,153.7,-10.0"
python extract_rowgroups.py nz "166.3,-47.4,178.7,-34.3" "-176.9,-44.4,-176.1,-43.6"
python extract_rowgroups.py th "97.3,5.6,105.7,20.5"
python extract_rowgroups.py fr "-5.3,41.3,9.7,51.2"
python extract_rowgroups.py gb "-8.7,49.8,1.8,61"
python extract_rowgroups.py ie "-10.7,51.3,-5.9,55.5"
python extract_rowgroups.py ca "-141.1,41.6,-52.5,83.2"
python extract_rowgroups.py mx "-118.5,14.5,-86.7,32.8"
python prep_ca_boundary.py    # Canada's census divisions -> WGS84 GeoJSON clipped to land (needs pyogrio, pyproj)
python prep_kr_boundary.py    # Korean si/gun/gu (KOSTAT 2018) with English labels -> data/boundary/kostat-KR-SGG2018.geojson
python prep_tw_boundary.py    # Taiwanese townships/districts (geoBoundaries shapes, MOI English names) -> data/boundary/tw-townships.geojson
python prep_au_nz_boundary.py # Australian LGAs (ABS) and NZ territorial authorities (Stats NZ, clipped to land) -> data/boundary/
python prep_gb_ie_boundary.py # UK districts and Irish local authorities from the ONS / Tailte Éireann ArcGIS services -> data/boundary/

# 2. clip to the country -> data/CC.duckdb
python build_db.py CC

# 3. pick out coffee shops, work out chains -> web/coffee-CC/{chains.json,points.bin,names.json}, data/coffee-CC.ndjson,
#    then the regions for the low-zoom view -> web/coffee-CC/{counties.geojson,county.bin}
python build_coffee.py CC
python build_regions.py CC

# 4. once all the countries are built: merge them into web/coffee/ (chains joined by id, regions renumbered,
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
- `data/boundary/` for South Korea: `skorea-municipalities-2018-geo.json` (Statistics Korea SGIS si/gun/gu boundaries, December 2018, KOGL Type 1, as republished at https://github.com/southkorea/southkorea-maps, `kostat/2018/json/`; downloaded by the prep script) and `geoBoundaries-KOR-ADM2.geojson` from geoBoundaries (gbOpen, used only for English names). `prep_kr_boundary.py` writes `kostat-KR-SGG2018.geojson`: 250 regions, i.e. the 226 si/gun/gu plus Sejong, with the big cities' non-autonomous gu (Suwon's four, Seongnam's three…) kept separate, labelled "Gangnam-gu, Seoul" or "Bundang-gu, Seongnam-si, Gyeonggi". Province names follow the code prefix (Gunwi-gun is put in Daegu, which it joined in 2023).
- `data/boundary/` for Taiwan: `geoBoundaries-TWN-ADM2.geojson` from geoBoundaries (gbOpen TWN ADM2: OpenStreetMap via Wambacher, 2017, listed as CC BY-SA 2.0; clipped to the coastline) for the shapes, and `taiwan-atlas-towns-10t.json` (the Ministry of the Interior's township boundaries, 2021, as TopoJSON from https://github.com/dkaoster/taiwan-atlas; the MOI's own download site isn't reachable from here) for the English names; both are downloaded by `prep_tw_boundary.py`, which writes `tw-townships.geojson`: the 368 townships, county-level cities and districts (鄉鎮市區), including Penghu, Kinmen, Matsu (Lienchiang County) and Pratas, labelled "Da'an District, Taipei" or "Puli Township, Nantou County".
- `data/boundary/` for Australia: `abs-AU-LGA2024.geojson`, written by `prep_au_nz_boundary.py` from the ABS [ASGS Edition 3 Local Government Areas 2024](https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs-edition-3/jul2021-jun2026/non-abs-structures/local-government-areas) map service (https://geo.abs.gov.au/arcgis/rest/services/ASGS2024/LGA/MapServer/0), generalised to ~100 m by the server: 544 LGAs including the unincorporated areas (the external territories are left out). Labels are "LGA, state" ("Brisbane, QLD"); the ACT, which has no councils, is "Canberra, ACT".
- `data/boundary/` for New Zealand: `statsnz-NZ-TA2026.geojson`, written by `prep_au_nz_boundary.py` from Stats NZ's [Territorial Authority 2026](https://services2.arcgis.com/vKb0s8tBIA3bdocZ/ArcGIS/rest/services/Territorial_Authority_2026/FeatureServer/0) feature service (67 territorial authorities, Auckland as one, plus the Chatham Islands across the antimeridian). These extend out to sea, so they are clipped to the land, i.e. the union of Stats NZ's clipped TALB 2023 layer (https://services2.arcgis.com/vKb0s8tBIA3bdocZ/ArcGIS/rest/services/TALB_2023Census_DwellingDensity_FINAL_Clipped/FeatureServer/0). Labels are the TA names ("Wellington City", "Selwyn District").
- `data/boundary/` for Thailand: `geoBoundaries-THA-ADM2.geojson` (266 MB) from geoBoundaries (gbOpen THA ADM2: Royal Thai Survey Department via OCHA ROAP / HDX, 2019, CC BY 3.0 IGO): the 928 amphoe, with Bangkok's 50 khet as separate districts, simplified to ~50 m on loading. Province names come from Natural Earth's admin-1 file; labels are "Mueang Chiang Mai, Chiang Mai", "Bang Rak, Bangkok".
- `data/boundary/` for Canada: `census_division_2016_en.gdb` (unzipped) from Statistics Canada via https://ftp.maps.canada.ca/pub/statcan_statcan/Census_Recensement/census-division-2016_division-recensement-2016/ (the 2021 files on statcan.gc.ca block scripted downloads). `prep_ca_boundary.py` turns it into `statcan-CAN-CD2016.geojson`, clipped to Natural Earth's land outline because the digital boundaries extend out to sea.
- `data/boundary/` for Mexico: `geoBoundaries-MEX-ADM2.geojson` (municipios) from geoBoundaries, plus Natural Earth's admin-1 file for state names
- `data/boundary/` for France: `geoBoundaries-FRA-ADM2.geojson` (départements, from IGN) from geoBoundaries. The outline of metropolitan France is the union of the départements.
- `data/boundary/` for the UK: `ons-UK-LAD2024.geojson`, written by `prep_gb_ie_boundary.py` from the ONS [Local Authority Districts (December 2024) Boundaries UK BUC](https://geoportal.statistics.gov.uk/) feature service (361 districts, ultra generalised and clipped to the coastline; https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Local_Authority_Districts_December_2024_Boundaries_UK_BUC/FeatureServer/0). Labels are "district, nation".
- `data/boundary/` for Ireland: `tailte-IE-LA2024.geojson`, written by `prep_gb_ie_boundary.py` from Tailte Éireann's [Local Authorities – National Statutory Boundaries – Ungeneralised 2024](https://data-osi.opendata.arcgis.com/) feature service (https://services-eu1.arcgis.com/FH5XCsx8rYXqnjF5/arcgis/rest/services/LocalAuthorities_NationalStatutoryBoundaries_Ungeneralised_2024/FeatureServer/0), generalised to ~30 m by the server: the 31 local authorities (26 counties, with Dublin in four and Cork and Galway each split into city and county). Northern Ireland is part of the UK map.

Chains are identified, in order, by the OSM `brand:wikidata` tag, by matching names against the Name Suggestion Index (brands listed for that country or its region), by hand-written regex rules (`maps/coffee-curated.chains.json` for the US, mostly Pittsburgh independents; `maps/coffee-{ca,mx,jp,kr,tw,au,nz,th,fr,gb,ie}.curated.json` for regional chains with no Wikidata item, e.g. Caffenio, Cielito Querido and D'Volada in Mexico, Presse Café and Van Houtte in Canada, Café Sol and Butlers in Ireland, Cafe 63 and Three Beans in Australia, Columbus Coffee and Mojo in New Zealand, Doi Chaang and True Coffee in Thailand, cama café, Dante and Ikari in Taiwan), and finally by finding names that repeat at least three times close together (to catch regional chains nobody has tagged). The name clustering is approximate and gets some cases wrong.

How the countries differ:

- **Rest of the world** (`build_world.py`, country level only): `amenity=cafe` (minus bubble tea, ice cream, tea houses, internet/manga cafés), `shop=coffee`, and fast food/restaurants that are tagged `coffee_shop` or belong to a coffee chain. Chains come from `brand:wikidata` (ignored if the Name Suggestion Index says the brand isn't in that country) or from matching NSI coffee brands valid there; no local name clusters. A country's leader needs at least 3 shops there. Fixes (ignored brands such as petrol stations and Nespresso, colours, NSI location corrections) are in `maps/coffee-world.overrides.json`. Some countries tag ordinary restaurants (Russia) or bars (Italy) as cafés, which inflates their totals but not the chain counts.

- **US**: `amenity=cafe`, `shop=coffee`, and fast-food places that serve coffee (Dunkin', Tim Hortons…).
- **Canada** and **Mexico**: the same selection as the US, with their own coffee chains for fast-food places (Second Cup, Country Style, Coffee Time…; The Italian Coffee Company, Caffenio…). Mexico also drops ice-cream parlours (Santa Clara), bakeries, juice bars and churrerías.
- **Japan**: names are mostly Japanese, so they're normalised without folding to ASCII (NFKC, branch suffixes like "渋谷店" dropped). There are no spaces between words, so chains are matched by the longest known prefix ("スターバックスコーヒー渋谷" → Starbucks). Brand names that are also ordinary words (珈琲館, "coffee house") only match exactly (`exact_only`). Old-style kissaten names like ひまわり or フレンド repeat all over the country, so a name cluster only becomes a local chain if it looks like a coffee brand (`local_require_re`, e.g. "…珈琲") and has at least four places. Manga/internet cafés, maid cafés, animal cafés, bubble tea and tea houses are left out.
- **South Korea**: handled like Japan (Hangul kept, longest-prefix matching, branch suffix "점" dropped: "메가MGC커피 강남점" → Mega MGC Coffee). `amenity=cafe` plus fast food and restaurants that say coffee or are a coffee chain (Dunkin' counts, as in the US). Left out: bubble tea (Gong Cha…), bingsu and dessert cafés (Sulbing, Dessert39), juice bars, ice cream (Baskin-Robbins), bakery chains (Paris Baguette, Tous les Jours), tea houses (O'sulloc, Ogada), and study, kids', board-game, comic, animal and room cafés. Most small chains have no Wikidata item and Korean independents share names ("카페", "하루"), so a name cluster only becomes a local chain if it has at least four places and looks like a coffee brand ("…커피", "…에스프레소"); franchises named otherwise (Cafe Bombom, Cheongja Dabang, The Liter…) are in the curated file.
- **Taiwan**: names are mostly Chinese, handled like Japan's (characters kept, longest-prefix matching, branch suffixes "店", "門市", "分店" dropped: "路易莎咖啡 台北民生店" → Louisa Coffee). `amenity=cafe` is mostly coffee shops but also the hand-shaken tea and bubble tea shops on every corner, so a café whose name says tea (茶, "tea"), juice, shaved ice (冰), breakfast (早餐), douhua or waffles is left out unless it also says coffee, as are tea brands without such a word (50 Lan, CoCo, Milksha, Kebuke, Ching Shin…), drink stands (`shop=beverages`) and `cuisine=bubble_tea`. Fast food, restaurants and bakeries count if they say coffee or are a coffee chain. 85°C (a bakery-café chain, one of the three big coffee sellers) and Donutes count; convenience-store coffee (7-Eleven's CITY CAFE and Café!N, FamilyMart's Let's Café) doesn't, like petrol-station coffee elsewhere. Also left out: breakfast-shop chains (Mei & Mei, Laya Burger, MWD…), Mister Donut, ice cream, cat, maid, board-game and internet cafés. Name clusters only become local chains if they have at least four places and look like a coffee brand ("…咖啡"); chains with no Wikidata item (cama café, Dante, Ikari, HWC, Peter Better, Ezkon…) are in the curated file.
- **Australia** and **New Zealand**: the US selection (`amenity=cafe` is mostly coffee shops and brunch cafés), with the local coffee chains for fast-food places. Soul Origin (food and coffee, like Pret in the UK), Michel's Patisserie, Muffin Break and Dunkin' (New Zealand) count; McCafé counts where it's mapped as its own café, as elsewhere, but McDonald's restaurants don't. Left out: petrol-station coffee (7-Eleven, Ampol Foodary, BP's Wild Bean Cafe, Z), cafés in supermarkets, department stores, IKEA and Bunnings, bakeries (Bakers Delight, Brumby's, Banjo's, Hollywood Bakery, Mrs Jones the Baker…), Pie Face, doughnuts (Donut King), juice and acai bars (Boost, Cali Press), chocolate and dessert cafés (Max Brenner, Oliver Brown, Lindt, San Churro), bubble tea, Driver Reviver stops, and restaurants tagged as cafés (Café Anatolia, Lone Star). As in the UK, generic names repeat ("The Shed", "Village Cafe"), so a name cluster only becomes a local chain if its places share a brand tag or website (`local_require_shared`); regional chains that don't (Cafe 63, Three Beans, Caffe Cherry Beans, Caffissimo, Columbus Coffee, Mojo, Sierra…) are in the curated files.
- **Thailand**: the US selection (`amenity=cafe` is mostly coffee shops), with Thai coffee words (กาแฟ, คอฟฟี่) and chains for fast-food places. Names are often in Thai script, which has no spaces between words, so they're handled like Japan's (Thai kept, longest-prefix matching: "คาเฟ่ อเมซอน ปตท.ควนปริง" → Café Amazon); Thai branch names start with "สาขา" ("branch"), which is dropped with everything after it (`branch_prefix`). Café Amazon (at PTT petrol stations) and Inthanin (at Bangchak stations) count: they are the country's biggest coffee chains, not petrol-station counters like 7-Eleven's All Café, which is left out. Also left out: bubble and milk tea (ChaTraMue, Cha Payom, Mixue…), ice cream and frozen yoghurt (Swensen's, Iberry), S&P (a restaurant and bakery chain), doughnuts other than Dunkin' (Mister Donut, Krispy Kreme), juice, Tao Bin vending machines, cat and other animal cafés, cannabis cafés, and noodle and som tam shops tagged as cafés. Regional chains with no Wikidata item (Doi Chaang, True Coffee, Wawee, Hop Chafe, Roastniyom…) are in the curated file.
- **France**: most `amenity=cafe` are bars, bistros and bar-tabacs, so a place only counts if it's clearly a coffee shop: "coffee", "torréfacteur", "brûlerie" etc. in the name, `shop=coffee`, or `cuisine=coffee_shop` with no sign of being a bar or restaurant (bar words in the name, "Café de la Gare"-style names, beer or wine served, restaurant cuisines, open past 23:00). Untagged branches of chains that are mostly coffee shops (e.g. Columbus Café) are kept too. This turns about 17,000 cafés into about 2,600 coffee shops.
- **UK** and **Ireland**: the US selection (`amenity=cafe` is mostly coffee shops, tea rooms and greasy spoons), plus Pret A Manger and O'Briens, which are tagged as fast food but are among the main high-street coffee sellers. Left out: cafés inside supermarkets, department stores, bookshops, garden centres, IKEA and petrol stations (Asda, Tesco, M&S, Waterstones' Café W, Dunelm's Pausa, Wild Bean, Applegreen's Bakewell, Frank and Honest…), bakeries (Greggs), Costa Express machines, bubble tea, chai, dessert, juice and board-game cafés. Names like "Sam's Cafe" or "The Coffee Pot" repeat all over Britain, so a name cluster only becomes a local chain if at least two of its places (and a fifth of them) share a brand tag or website domain (`local_require_shared`); real regional chains that don't (Soho Coffee Co., Poppins, Toast…) are in the curated files.

`fetch_logos.py maps/coffee-CC.chains.json data/coffee-CC.ndjson` downloads logos into `web/logos/` once, from Wikidata/Wikimedia Commons, Wikipedia, or the chain's own site; run `build_coffee.py` again afterwards so `chains.json` picks them up. `contact_sheet.py` puts them on one image so bad ones are easy to spot. Local name clusters outside the US get ids starting `lca`/`lmx`/`ljp`/`lkr`/`ltw`/`lau`/`lnz`/`lth`/`lfr`/`lgb`/`lie`, so their logos can't clash with US ones.

The Singapore map is small enough to use plain GeoJSON: `pass1.py` and `select.sql` find boba shops worldwide using only a few columns, `pass2.py` fetches the Singapore ones, and `assign_chains.py` produces `web/boba-singapore/data.geojson` and `chains.json`.

`make_pages.py` writes each map's `index.html` from `page_template.html`, and the redirect pages for the old per-country URLs. On the combined map each country's shops switch from regions to dots at its own zoom (`aggMaxZoom` in `countries.py`: 5 for the US, 5.5 for Canada, 6.5 for Mexico, 7 for Japan, South Korea and Taiwan, 6 for Australia, 6.5 for New Zealand, 7 for Thailand, 6.5 for France and the UK, 7 for Ireland); below zoom 2.5 whole countries are coloured. All maps share `web/app.js` (map, share bar, list) and `web/agg.js` (region view).

## Credits

- Inspired by [breadnear.me](https://breadnear.me/).
- Shop data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the ODbL, via [Layercake](https://layercake.openstreetmap.us/).
- Chain names and Wikidata IDs from the [Name Suggestion Index](https://github.com/osmlab/name-suggestion-index) (BSD-3-Clause) and [Wikidata](https://www.wikidata.org/).
- County and national boundaries from the US Census Bureau's cartographic boundary files.
- Canadian census divisions from Statistics Canada (Open Government Licence – Canada); Mexican municipios from geoBoundaries (CC BY 4.0, World Bank).
- Japanese municipalities and French départements from [geoBoundaries](https://www.geoboundaries.org/) (CC BY-SA 2.0, from OpenStreetMap, for Japan; Etalab Open Licence 2.0, from IGN, for France). Japanese prefecture names from [Natural Earth](https://www.naturalearthdata.com/) (public domain).
- South Korean si/gun/gu from Statistics Korea (SGIS, Korea Open Government License Type 1) via [southkorea-maps](https://github.com/southkorea/southkorea-maps); English names from geoBoundaries (CC BY 3.0, citypopulation.de).
- UK local authority districts from the Office for National Statistics (source: Office for National Statistics licensed under the Open Government Licence v3.0; contains OS data © Crown copyright and database right 2024). Irish local authorities from Tailte Éireann (CC BY 4.0).
- Australian local government areas from the Australian Bureau of Statistics (ASGS Edition 3, CC BY 4.0). New Zealand territorial authorities from Stats NZ (CC BY 4.0).
- Taiwanese township shapes from OpenStreetMap contributors via [geoBoundaries](https://www.geoboundaries.org/) (listed as CC BY-SA 2.0); English names from Taiwan's Ministry of the Interior (Open Government Data License) via [taiwan-atlas](https://github.com/dkaoster/taiwan-atlas).
- Thai districts from the Royal Thai Survey Department via OCHA ROAP and [geoBoundaries](https://www.geoboundaries.org/) (CC BY 3.0 IGO); province names from Natural Earth.
- Basemap from [OpenFreeMap](https://openfreemap.org/) / [OpenMapTiles](https://openmaptiles.org/).
- Built with [MapLibre GL JS](https://maplibre.org/), [PMTiles](https://github.com/protomaps/PMTiles), [tippecanoe](https://github.com/felt/tippecanoe) and [DuckDB](https://duckdb.org/).

## License

The code is released into the public domain under the Unlicense (see `LICENSE`). That does not cover:

- **Data derived from OpenStreetMap**: the files in `data/` and `web/*/` such as `points.bin`, `names.json`, `chains.json`, `data.geojson` and any `.pmtiles` you build. These are © OpenStreetMap contributors and licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/).
- **Logos** in `web/logos/`: trademarks of their respective owners, included for identification only.
