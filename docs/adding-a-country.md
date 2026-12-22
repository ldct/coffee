# Adding a country

A country is one entry in `countries.py` plus its files in `maps/`. `build_combined.py`, `build_world.py` and
`make_pages.py` read the country list from `countries.py`, so nothing else needs editing. The order of
`COUNTRIES` is the order of the combined map: where two outlines overlap, the earlier country gets the place, and a chain's
colour comes from the first country that has it. Only the US and Japan have a jump button (`jump`).

The Canada/Mexico commit (`03b3907`) is the smallest complete example. Germany (`3284408`) is the most
involved one.

## 1. Pick the regions

Aim for something like US counties: a few hundred to a couple of thousand units, each with enough shops to
have a leader. Start with geoBoundaries:

    https://www.geoboundaries.org/api/current/gbOpen/<ISO3>/ADM2/

The response gives `admUnitCount`, the source and the download URL. **Check the count before using it.** "ADM2"
means different things in different countries, and it was wrong more often than right:

| Country | geoBoundaries ADM2 | What we used |
|---|---|---|
| Canada | 76 economic regions | 293 census divisions (StatCan) |
| Germany | 38 Regierungsbezirke | 401 Kreise (BKG) |
| China | 2,391 old counties, cities' districts merged | 2,848 counties and districts (ADM3) |
| India | 735 districts, one of them the part of Kashmir outside India's control | the other 734, cut back at the disputed borders |
| Turkey | 999 units according to the API, but the file has the official 973 | same |
| Argentina | 525 of the 527 departments, partidos and comunas; two are merged into neighbours | same, with those two cut out (Georef) |
| Poland | 380 powiats and cities, a dozen names in English | same |
| Greece | ADM3: 326 municipalities traced from a picture | 332 municipalities and Mount Athos (ELSTAT) |
| South Africa | 52 districts | 213 municipalities (ADM3) |
| Philippines | 87 provinces | 1,647 municipalities (ADM3) |
| South Korea | 228 units, one missing | 250 si/gun/gu (KOSTAT) |
| Taiwan | 368 townships | same |

National statistics or mapping agencies are usually better, but expect friction: StatCan blocks scripted
downloads, Taiwan's ministry server timed out, and several agencies only offer FileGDB or Shapefiles in a
national projection (`pyogrio` and `pyproj` are in `.venv` for that).

Also check whether the boundaries stop at the coast. "Digital" boundaries (Canada, New Zealand) extend over
the sea and look wrong on the map; clip them to land. If labels need a state or province name, either the
source has a code for it, or Natural Earth admin-1 can supply it by overlap (see `parent` in `countries.py`).
Natural Earth got about a dozen Korean districts wrong, so check a few.

If preparing the boundaries takes more than a couple of lines, write a `prep_CC_boundary.py` that downloads and
converts them. Put the result in `data/boundary/` (not in git) and note the source and licence in the README.

## 2. Get the shops

The POI master (`data/pois/`, see the README) already has every country, tagged with Natural Earth's borders:
`.venv/bin/python q.py CC 'SELECT count(*) FROM pois'` should work straight away. Once the `countries.py`
entry has an `outline` (step 3), rerun

    .venv/bin/python build_pois.py

(about 10 minutes) so the country's own outline decides which POIs are its, rather than Natural Earth's 1:10m
borders, which are off by a few km along rivers. Points Natural Earth puts in the country but the outline
leaves out end up in `cc=CC-x`; check that folder isn't hiding a real part of the country.

## 3. The countries.py entry

Copy the closest existing entry. The fields that need thought:

- `select`: the SQL that decides what counts as a coffee shop. `US_SELECT` works where `amenity=cafe` mostly
  means coffee shops. Countries where it often means something else need their own: France (bars), Taiwan and
  the Philippines (tea shops, eateries), Malaysia (kopitiams), Germany (bakeries, ice cream).
- `nsi_include`: which Name Suggestion Index entries apply. Lower-case ISO2 plus the M49 region codes that
  cover the country ("001" world, "150" Europe, "142" Asia, "035" South-East Asia, "053" Australia/NZ…).
- Non-Latin names: see Japan's settings (`unicode_names`, `prefer_en`, `nsi_extra_names`) and the
  `branch_suffix` / `branch_prefix` / `name_prefix` options added for Korea, Thailand and Malaysia. Latin letters that don't decompose (đ, ł) go in `letters`
  (Vietnam, Poland), and so can a whole alphabet: Greece maps each letter to Latin ones, so aliases and local chain ids work in Latin letters. In the `select` SQL, `\b` is ASCII-only: it finds no boundary next to an accented or non-Latin letter;
  for a Latin script, match on `lower(strip_accents(translate(name, 'ıİI', 'iii')))` as Turkey does. For another alphabet, transliterate in the SQL too (`GR_LATIN`).
- `aggMaxZoom`: where regions give way to dots. Smaller regions want a higher number (US 5, Japan 7).

## 4. Overrides and curated chains

`maps/coffee-CC.overrides.json` holds colours (keyed by Wikidata id), exclusions, local generic words,
aliases and merges. Reuse the ids and colours other countries already use for the same chain (`starbucks`,
`costa`, `mccafe`…), otherwise the chain splits in two on the combined map. Remember the colour comes from
whichever country is first in `countries.py`.

`maps/coffee-CC.curated.json` is for chains with no Wikidata item: an id, a name, a colour and a regex.

## 5. Build and iterate

    .venv/bin/python build_coffee.py CC

`build_coffee.py` prints the top chains. This is where most of the time goes. Things to look for:

- The same chain under two names (fix with an alias or a curated regex).
- Chains that aren't coffee: tea, ice cream, bakeries, petrol stations, supermarkets. See the shared rules at
  the top of [countries.md](countries.md).
- Foreign chains matched by a generic phrase ("Coffee Time", "Aroma").
- Dozens of "local chains" with names like "Village Cafe": turn on `local_require_shared` and curate the real
  ones.
- The well-known national chains missing.

The country's old row in `web/coffee/world.json` (before you add it) is a useful sanity check for the totals.

## 6. Regions, logos, combine

    .venv/bin/python build_regions.py CC
    .venv/bin/python fetch_logos.py maps/coffee-CC.chains.json data/coffee-CC.ndjson   # 1-2 minutes
    .venv/bin/python build_coffee.py CC                                                # picks up the logos
    .venv/bin/python build_combined.py
    .venv/bin/python build_world.py                                                    # about a minute
    tippecanoe ...                                                                     # see README
    .venv/bin/python make_pages.py                                                     # after tippecanoe: it versions the tile URLs
    .venv/bin/python compress.py

The page no longer loads every country's shapes up front (region shapes are tiled into `web/coffee/regions.pmtiles`,
see [performance.md](performance.md)), so `simplify` is about how the borders look rather than download size; still,
check the biggest tiles if the country has thousands of small regions.

Look at the logos for the top 30 chains. `fetch_logos.py` falls back to website favicons, and it has picked up
Facebook and Instagram icons, a gambling site's favicon, photos of cups, and white-on-transparent wordmarks that
are invisible on the badge. Delete the bad ones from `web/logos/` and run `build_coffee.py` again.

## 7. Check it

The browser tool on the VM has no WebGL, so it can't render the map (`~/gltest/shot.js` can: Chrome headless shell with
SwiftShader, see [performance.md](performance.md)). Check that the page loads and the
country shows its regions, then draw the region leaders yourself: for each region in `web/coffee-CC/counties.geojson`,
take the most common non-zero chain among its points (`county.bin` + `points.bin`) and fill it with that
chain's colour. A quick PIL drawing is enough to spot a region that's coloured wrong, or a country that's
all one colour because of a bad match.

If you changed shared code (`build_coffee.py`, `build_pois.py`), rebuild the countries it could affect and
compare their output before committing.

## 8. Commit

Code, README, `maps/coffee-CC.*`, `web/coffee/` (including the new `web/coffee/CC/`), `web/coffee-CC/` and new logos.
`data/`, the `.pmtiles` files and the `.br`/`.gz` copies are gitignored.
