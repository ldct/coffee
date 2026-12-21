# Performance

Short version: the page fetches only what the view needs. Opening `/coffee/` on the US downloads about 0.6 MB of map
data (it was 9.9 MB when every country's shapes, shops and names were fetched up front), and panning costs 1 to 2 ms
a frame (it was 17 to 40 ms). The design should keep both roughly flat as countries are added.

## What the page downloads

At the start, whatever the view: `chains.json` (1,800 chains, 30 KB sent), `countries.geojson` (outlines, chain totals,
the 1° cells that have shops; 50 KB) and `world.json` (country-level counts for the rest of the world; 100 KB).
Then, per country, only once it is in view (a country is in view if one of its cells is):

| What | When | Size (brotli) |
|---|---|---|
| region shapes, `regions.pmtiles` | tiles in view, from zoom 2 | up to ~180 KB a tile; ~350 KB for the US view |
| region counts, `CC/regions.json` | from zoom 2 (`worldMaxZoom` − 0.5) | 4 to 35 KB (US) |
| shops and names, `CC/points.bin` + `CC/names.json` | from `aggMaxZoom` − 0.75 | US 1.3 MB, most countries 100 to 500 KB |
| shop dots, `coffee.pmtiles` | tiles in view, from `aggMaxZoom` | ~1 MB for a dense view |

Measured with Chrome on the VM (bytes on the wire, without the basemap and logos): US at zoom 3.6 0.61 MB, the
world at zoom 1.2 0.23 MB, western Europe at zoom 5.5 0.51 MB, the US east coast at zoom 6 (dots) 2.8 MB.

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

Data files are precompressed (`compress.py`, see below) and sent with `Cache-Control: public, max-age=300` and
`Last-Modified`, so repeat visits get `304`s.

### Adding countries

Nothing at the start grows much with more countries: `countries.geojson` gains an outline and its cells (the US has
880 cells), `chains.json` gains the new chains. Region shapes are vector tiles, so their cost depends on the view,
not on the number of countries. Region ids are plain feature ids in the tiles (no `u16` limit any more; per country,
`web/coffee-CC/county.bin` is still `u16`, so up to 65,535 regions in one country).

## Panning

`update()` in `web/app.js` runs on every animation frame while the map moves. Per country in view it counts
whichever level is showing: the shops (typed arrays of lon, lat and chain index, bucketed into 1° grid cells when
they load, so only cells overlapping the view are looked at, and points in cells wholly inside it aren't tested),
the regions' precomputed counts, or the country's totals. Chains are counted into an `Int32Array` by index. The
bar, list, header, dot-layer visibility and map filters are only touched when what they show has changed.

Measured with SwiftShader on this VM, `update()` while panning: 0.5 ms at world zoom, 1 to 2 ms on the US or
Europe, about 6 ms zoomed into a city, where most of it is rebuilding the list. Before: 17 to 40 ms. The JS heap is
about 140 MB after load, most of it MapLibre (it was higher while all 539 logo badges were built at the start).

To measure in a real browser on the VM (the browser tool has no WebGL), `~/gltest/` has Chrome headless shell with
SwiftShader: `node shot.js URL out.png WAIT_MS 'JS expression'` (screenshot, console, result) and
`node netshot.js URL WAIT_MS` (bytes on the wire per file).

## What's left

- **Smaller shapes.** TopoJSON stores each shared border once instead of twice. Less important now that shapes are
  tiled; tippecanoe already simplifies per zoom (`--detect-shared-borders` keeps neighbours' edges identical).
- **Names before they're needed.** `names.json` (US 0.8 MB) loads with the shops, but is only needed for the list
  and the text filter. It could wait until either is used.

## Limits to keep in mind

- `regions.pmtiles` is built with `--no-feature-limit --no-tile-size-limit`, because every region has to survive to
  get its colour. The biggest tile is ~180 KB (zoom 3, North America). Adding many small regions in one place
  (communes, Gemeinden) would grow these; check the sizes, e.g. with the `pmtiles` Python package.
- `coffee.pmtiles` is built with `--drop-densest-as-needed`, so at low zoom not every shop is drawn. That's
  fine because the regions are shown there instead, but don't be surprised by gaps if you lower `aggMaxZoom`.
- The share bar and region colours come from `points.bin` and `regions.json`, not from the tiles, so they always
  count every shop regardless of what tippecanoe dropped.

## Build-side costs

Not user-facing, but useful when planning a rebuild:

- `build_world.py` takes about a minute. `fetch_logos.py` takes 1 to 2 minutes per country. tippecanoe takes
  20 to 60 seconds.
- `data/` is 4.6 GB (mostly the row groups and the DuckDB files), `.rangecache/` another 0.6 GB. The VM has a
  25 GB disk. Raw boundary downloads can be large (the Philippines files were 500 MB each); the prep scripts
  re-download them if missing, so they can be deleted once the prepared GeoJSON exists.
