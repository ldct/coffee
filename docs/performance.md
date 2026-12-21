# Performance

Short version: the first visit to `/coffee/` downloads about 10 MB before the map is fully coloured,
and panning at low zoom stutters because every frame re-scans all 239k shops. Both got worse as countries were
added, and both are fixable without changing what the map shows.

## What the page downloads at start

Everything below is fetched as soon as the page opens, whatever part of the world you're looking at.
Sizes are as served by `serve/coffeeserve`, which gzips on the fly at `gzip.BestSpeed`.

| File | On disk | Sent | Used for |
|---|---|---|---|
| `counties.geojson` | 14.2 MB | 4.2 MB | region shapes for all 15 countries (12,567 regions) |
| `names.json` | 7.9 MB | 3.4 MB | shop name + OSM id, for the list and the text filter |
| `points.bin` | 2.4 MB | 1.9 MB | lon/lat/chain of every shop, for the share bar and region colours |
| `world.json` | 0.46 MB | 0.17 MB | country-level colours for the rest of the world |
| `countries.geojson` | 0.24 MB | 0.08 MB | outlines of the detailed countries |
| `county.bin` | 0.48 MB | 0.06 MB | which region each shop is in |
| `chains.json` | 0.18 MB | 0.04 MB | chain names, colours, logos (1,800 chains) |
| **Total** | | **9.9 MB** | |

Not counted: the basemap from OpenFreeMap, chain logos (loaded in the background), and `coffee.pmtiles`
(122 MB on disk, but the browser only fetches the tiles it needs with Range requests, so it isn't a problem).

On localhost the whole lot arrives in about a second. Over the network it's bandwidth-bound: roughly 8 s on a
10 Mbit/s connection, 2 s on 50 Mbit/s.

Repeat visits are cheap. Data files are sent with `Cache-Control: public, max-age=300` and a `Last-Modified`
header, so after five minutes the browser revalidates and gets a `304`. It's the first visit that hurts.

### Where the bytes come from, by country

Compressed sizes (gzip -6) of each country's share of the two big files:

| Country | Regions | Shapes | Names | Shops |
|---|---|---|---|---|
| US | 3,222 | 278 KB | 678 KB | 60,041 |
| UK | 361 | 102 KB | 471 KB | 38,764 |
| Japan | 1,742 | 355 KB | 398 KB | 29,328 |
| Germany | 401 | 270 KB | 363 KB | 26,881 |
| Australia | 544 | 351 KB | 195 KB | 14,904 |
| South Korea | 250 | 127 KB | 164 KB | 13,874 |
| Thailand | 928 | 372 KB | 149 KB | 12,771 |
| Canada | 293 | 223 KB | 131 KB | 11,816 |
| Philippines | 1,647 | 414 KB | 79 KB | 6,482 |
| Mexico | 2,457 | 453 KB | 68 KB | 5,669 |
| Taiwan | 368 | 110 KB | 68 KB | 5,183 |
| Malaysia | 160 | 70 KB | 49 KB | 4,038 |
| New Zealand | 67 | 94 KB | 46 KB | 3,666 |
| Ireland | 31 | 48 KB | 40 KB | 3,202 |
| France | 96 | 126 KB | 33 KB | 2,634 |

Mexico and the Philippines are the odd ones out: lots of small municipalities and not many shops, so they cost
more in shapes than in data. Canada and Australia are expensive because of coastline (Arctic islands, the
Kimberley), not because of the number of regions. Raising `simplify` for those in `countries.py` is the
cheapest single fix, but check the result at the zoom where regions give way to dots.

## Panning

`update()` in `web/app.js` runs on every animation frame while the map moves. It walks the full list of shops
several times: once to filter to the view, once to count shops per country, once to tag "other chains". With
all 239k shops in view, one call takes 40 to 100 ms on this VM (two cores). That's 10 to 25 frames per second
at best, and a phone will be slower. Zoomed into a city it's much cheaper because the bounding-box test fails
quickly, but it still touches every shop.

The JS heap is about 116 MB after load, most of it the 239k feature objects built from `points.bin` and
`names.json`.

## What to fix, in order of payoff

1. **Load countries lazily.** Only fetch a country's region shapes and names when it comes into view (or when
   you click its button). `countries.geojson` already has each country's point range, so the files can be split
   per country without changing the build much. Names could wait even longer: they're only needed for the list,
   which only appears once you zoom in or type a filter. Most visitors look at one or two countries, so this
   should cut the first load from ~10 MB to 1 to 3 MB.
2. ~~**Compress better.**~~ Done: `compress.py` writes `.br` (brotli -q 11) and `.gz` (gzip -9) next to each file, and
   `coffeeserve` sends them when the client accepts them and they're at least as new as the file (otherwise it gzips on
   the fly as before). Rerun `compress.py` after rebuilding anything. Measured on the files at the time:

   | File | BestSpeed (now) | gzip -9 | brotli -q 11 |
   |---|---|---|---|
   | `counties.geojson` | 4.2 MB | 3.4 MB | 2.2 MB |
   | `names.json` | 3.4 MB | 2.9 MB | 2.3 MB |
   | `points.bin` | 1.9 MB | 1.4 MB | 1.1 MB |

   Brotli takes the total from ~9.6 MB to ~5.6 MB. Browsers only ask for brotli over HTTPS, so on plain
   `http://localhost` you get the `.gz` files.
3. **Stop re-scanning everything on every frame.** Bucket shops into a coarse grid (or per country, using the
   point ranges) so the view test only looks at cells that overlap the view. Or, cheaper still, update the bar
   on every frame only when fewer than N shops are in view, and otherwise wait for `moveend`.
4. **Smaller shapes.** TopoJSON stores each shared border once instead of twice, which matters with 12k
   adjacent regions. MapLibre can't read TopoJSON directly, so it would need converting in the page (the
   `topojson-client` library is small). Not measured yet.

## Limits to keep in mind

- Region ids are stored as `u16` in `county.bin`, so the combined map can have at most 65,535 regions. We use
  12,567. That rules out municipality level in countries like Germany (~11,000 Gemeinden) or France
  (~35,000 communes).
- `coffee.pmtiles` is built with `--drop-densest-as-needed`, so at low zoom not every shop is drawn. That's
  fine because the regions are shown there instead, but don't be surprised by gaps if you lower `aggMaxZoom`.
- The share bar and region colours come from `points.bin`, not from the tiles, so they always count every
  shop regardless of what tippecanoe dropped.

## Build-side costs

Not user-facing, but useful when planning a rebuild:

- `build_world.py` takes about a minute. `fetch_logos.py` takes 1 to 2 minutes per country. tippecanoe takes
  20 to 60 seconds.
- `data/` is 4.6 GB (mostly the row groups and the DuckDB files), `.rangecache/` another 0.6 GB. The VM has a
  25 GB disk. Raw boundary downloads can be large (the Philippines files were 500 MB each); the prep scripts
  re-download them if missing, so they can be deleted once the prepared GeoJSON exists.
