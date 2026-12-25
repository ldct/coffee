# Performance

Short version: the page fetches only what the view needs. Opening `/coffee/` on the US downloads about 0.6 MB of map
data (it was 9.9 MB when every country's shapes, shops and names were fetched up front), and panning costs 1 to 2 ms
a frame (it was 17 to 40 ms). The design should keep both roughly flat as countries are added.

## What the page downloads

At the start, whatever the view: `chains.json` (2,168 chains, 38 KB sent), `countries.geojson` (outlines, chain totals,
the 1° cells that have shops; 73 KB) and `world.json` (country-level counts for the rest of the world; 78 KB).
Then, per country, only once it is in view (a country is in view if one of its cells is):

| What | When | Size (brotli) |
|---|---|---|
| region shapes, `regions.pmtiles` | tiles in view, from zoom 2 | up to ~430 KB a tile (eastern Asia at zoom 3); ~350 KB for the US view |
| region counts, `CC/regions.json` | from zoom 2 (`worldMaxZoom` − 0.5) | 1 to 34 KB (US) |
| shops and names, `CC/points.bin` + `CC/names.json` | from `aggMaxZoom` − 0.75 | US 1.3 MB, most countries 100 to 500 KB |
| shop dots, `coffee.pmtiles` | tiles in view, from `aggMaxZoom` | ~0.55 MB for a dense view |
| a shop's website, hours and cuisine, `CC/details/K.json` | when its popup opens | 0.2 to 4.7 KB (256 shops) |

Measured with Chrome on the VM (bytes on the wire, without the basemap and logos): US at zoom 3.6 0.62 MB, the
world at zoom 1.2 0.24 MB, western Europe at zoom 5.5 0.54 MB, the US east coast at zoom 6 (dots) 1.83 MB, of which
`coffee.pmtiles` is 0.53 MB and the US and Canadian shops and names 1 MB.

The shop tiles carry only what the map draws or filters on: `name` (labels from zoom 15, and the text filter), `chain`,
`cc` (which country's dot layer) and `osm` (to find the shop's details). Website, opening hours and cuisine were 48% of
the property bytes but only appear in the popup, so they are in `CC/details/K.json` instead: shops K×256 to K×256+255
in `points.bin` order, which `build_combined.py` sorts in Z-order (Morton code of lon/lat) so a chunk covers a small area
and clicking around a town usually needs one or two of them. The popup finds the shop's index from its OSM ref in
`names.json` (already loaded with the dots), shows the name and chain at once with "loading…", and fills in the rest
when the chunk arrives (normally well under a second). Dropping them cut the zoom-6 east coast view's `coffee.pmtiles`
from 0.91 MB to 0.54 MB, and the file from 127 MB to 93 MB (115 MB now, with 25 countries). The Singapore map is plain GeoJSON with every property and
doesn't use this.

Logos (`web/logos/`, 554 PNGs of up to 128 px, 2.3 MB in all, about 4 KB each) load only when something shows them:
the share bar and the list use plain `<img>` tags, and the map's badges are made when the icon layer (zoom 12.5+)
first asks for a chain's image (`styleimagemissing`): an initials badge at once, replaced by the logo badge once the
logo has loaded (or kept, if it fails). On the US view that is 2 logos, 13 KB. Until December 2026 every badge was
built at the start: 539 logo requests, 5.5 MB, nine times everything else on that view. The files are shrunk with
`optimise_logos.py` (pngquant, then optipng; `fetch_logos.py` runs it on every new logo): 5.6 MB to 2.3 MB, with no
visible difference on a contact sheet. WebP would be about a quarter smaller again, but it's lossy too and would
change every logo path.

Region colours and the share bar at low zoom come from the precomputed counts in `CC/regions.json`, not from the
shops, so the shops are only needed once dots show. The catch: at low zoom the text filter can only match chains
(by name, or by the names their shops commonly go by, `alt` in `chains.json`, so ドトール still finds Doutor), not
individual shops. The share bar counts a region if its label point is in view, so totals at region zoom are a
little off at the edges of the view; below `worldMaxZoom` a country counts in full if any of its cells is in view.

Each country's dot layer is hidden while the country is out of view. Otherwise the US dots (from zoom 5) would make
MapLibre fetch dot tiles for Europe at zoom 5.5, where Europe still shows regions.

Data files are precompressed (`compress.py`). Every data file, tile archive and script is linked with `?v=` (from
`make_pages.py`, so run it after any data rebuild) and sent with `Cache-Control: immutable` for a year; URLs without `?v=`
get `max-age=300`. Each PMTiles byte range has its own URL (`&r=`, `RangeSource` in `app.js`): Chrome's HTTP cache runs
requests for one URL one at a time, so plain Range requests loaded the tiles one after another, a round trip each.
Region colours don't wait for `world.json`.

### Adding countries

Nothing at the start grows much with more countries: `countries.geojson` gains an outline and its cells (the US has
879 cells), `chains.json` gains the new chains. Region shapes are vector tiles, so their cost depends on the view,
not on the number of countries. Region ids are plain feature ids in the tiles (no `u16` limit any more; per country,
`web/coffee-CC/county.bin` is still `u16`, so up to 65,535 regions in one country).

## Panning

`update()` in `web/app.js` runs on every animation frame while the map moves. Per country in view it counts
whichever level is showing: the shops (typed arrays of lon, lat and chain index, bucketed into 1° grid cells when
they load, so only cells overlapping the view are looked at, and points in cells wholly inside it aren't tested),
the regions' precomputed counts, or the country's totals. Chains are counted into an `Int32Array` by index. The
bar, list, header, dot-layer visibility and map filters are only touched when what they show has changed.

Measured with SwiftShader on this VM, `update()` while panning: 0.5 ms at world zoom, 1 to 2 ms on the US or
Europe, about 6 ms zoomed into a city, where most of it is rebuilding the list. Before: 17 to 40 ms. The JS heap on the US view
is about 45 MB after load (`performance.memory`), most of it MapLibre; it was 72 MB while all 539 logo badges were
built at the start.

To measure in a real browser on the VM (the browser tool has no WebGL), `~/gltest/` has Chrome headless shell with
SwiftShader: `node shot.js URL out.png WAIT_MS 'JS expression'` (screenshot, console, result) and
`node netshot.js URL WAIT_MS` (bytes on the wire per file).

## What's left

- **Smaller shapes.** TopoJSON stores each shared border once instead of twice. Less important now that shapes are
  tiled; tippecanoe already simplifies per zoom (`--detect-shared-borders` keeps neighbours' edges identical).
- **Names before they're needed.** `names.json` (US 0.54 MB) loads with the shops, but is only needed for the list,
  the text filter and finding a shop's popup details. It could wait until one of them is used (the popup would then
  need another way to find the shop's index, e.g. the index as a tile property instead of `osm`).
- **Slimmer tiles still.** `coffee.pmtiles` is now mostly names and OSM refs. Names are only drawn from zoom 15; below
  that they're only there for the text filter, which could filter by `chain` and the shop indices from `names.json`
  instead.

## Limits to keep in mind

- `regions.pmtiles` is built with `--no-feature-limit --no-tile-size-limit`, because every region has to survive to
  get its colour. The biggest tile is 432 KB (zoom 3, 3/6/3: China and South-East Asia), then 383 KB (2/3/1, eastern Asia);
  North America's is 171 KB. With 15 countries the biggest was ~180 KB. Adding many small regions in one place
  (communes, Gemeinden) would grow these; check the sizes, e.g. with the `pmtiles` Python package.
- `coffee.pmtiles` is built with `--drop-densest-as-needed`, so at low zoom not every shop is drawn. That's
  fine because the regions are shown there instead, but don't be surprised by gaps if you lower `aggMaxZoom`.
- The share bar and region colours come from `points.bin` and `regions.json`, not from the tiles, so they always
  count every shop regardless of what tippecanoe dropped.

## Build-side costs

Not user-facing, but useful when planning a rebuild:

- `build_world.py` takes about a minute. `fetch_logos.py` takes 1 to 2 minutes per country. tippecanoe takes
  20 to 60 seconds.
- `data/` is 2.6 GB with the raw row groups deleted: the POI master `data/pois/` 1.3 GB (all 63M POIs, any
  country), boundaries 1.1 GB, the rest build outputs. It used to be 7.4 GB for 15 countries, when each country had
  its own row groups and DuckDB copy (France alone 0.8 GB). Adding a country now costs no disk beyond its boundary
  files. The VM has a 25 GB disk. Raw boundary downloads can be large (the Philippines files were 500 MB each); the
  prep scripts re-download them if missing, so they can be deleted once the prepared GeoJSON exists.
- `build_pois.py` takes about 10 minutes for the whole world on 2 cores: 63M point-in-country tests, mostly in row
  groups along coasts and borders (detailed countries' interiors are assigned by whole 0.25° grid cells). The
  detailed countries' merged outlines are cached in `data/outlines.pkl`. `build_coffee.py` reads its country from
  the master in 1 to 16 seconds.
