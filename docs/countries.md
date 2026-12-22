# Country notes

The exact selection rules for each country are in the main README ("How the countries differ") and in
`countries.py`. This file is the background: where the boundaries came from and what went wrong getting them,
the calls that could reasonably have gone the other way, and the problems we know about but left alone.

Shop and chain counts are from the December 2026 build.

## Rules that apply everywhere

These were settled early on, and the later countries followed them. Keep them consistent: the share bar adds
countries together, so one country counting petrol stations would distort the totals.

- Petrol-station, supermarket, convenience-store, department-store and IKEA coffee doesn't count. The exception
  is a real coffee chain that happens to sit in petrol stations (Café Amazon in Thailand, Richiamo in Malaysia).
- Dunkin' counts. So do other doughnut-and-coffee chains that call themselves coffee shops (J.CO, Big Apple).
  Krispy Kreme and Mister Donut don't.
- Bakeries don't count, unless the brand is mainly a coffee chain (85°C in Taiwan, Donutes).
- Food-and-coffee chains count if coffee is a big part of the business: Pret (UK), Soul Origin (Australia),
  Haferkater (Germany), Gregory's and Everest (Greece).
- McCafé counts where it's mapped as its own café. McDonald's restaurants don't.
- Bubble tea, tea houses, ice cream, juice bars, Nespresso boutiques, and internet/cat/board-game/kids' cafés
  are out everywhere.
- A chain's colour on the combined map comes from the first country (in `countries.py` order) that defines it.
  Setting a different colour for Starbucks in a later country does nothing.
- Chains are joined across countries by id. Two different chains with the same name need different ids, or
  they get merged: New Zealand's Columbus Coffee is `lnzcolumbuscoffee` so it doesn't merge with France's
  Columbus Café, and NZ's Coffee Culture is `coffeeculturenz` for the same reason with Canada's.

### Generic names turning into fake chains

The local-chain finder groups repeated names that sit close together. In the US that finds real regional
chains. In the UK it found 810 "chains" like "Sam's Cafe" and "The Coffee Pot". The fix
(`local_require_shared` in the overrides file, used by gb, ie, au, nz, de and all the countries added since except sg and cn) only accepts a group if at least two of its places, and a
fifth of them, share a brand tag or website domain. Real regional chains that fail that test go in the
country's `curated.json` by hand. Expect to do this for any English-speaking country.

Japan, Korea and Taiwan use a different guard: a group needs four or more places and a name that looks like a
coffee brand ("…珈琲", "…커피", "…咖啡").

### Generic words matching foreign chains

Several times a common phrase matched an unrelated chain's Name Suggestion Index entry: "Coffee Time" kept
matching the Canadian chain (in Thailand and Malaysia), "black" matched Black Canyon, and "Aroma", "Coffee
House", "The Larder" and "Barista" matched other chains in the UK. When a chain shows up in a country it has
never operated in, check it against `ignore_qids` and `generic_tokens` first.

---

## United States

Counties from the Census Bureau's cartographic boundary files (`cb_2023_us_county_20m`). The selection is the
original one and the template for most other countries: `amenity=cafe`, `shop=coffee`, and fast food that
serves coffee. `maps/coffee-curated.chains.json` is mostly Pittsburgh independents, from when this was a
Pittsburgh map.

## Canada

Regions are the 293 census divisions. Two traps:

- geoBoundaries' Canada "ADM2" is 76 economic regions, not census divisions. Always check the unit count.
- Statistics Canada's 2021 boundary files refuse downloads that don't look like a browser, so we use the 2016
  files from the federal FTP mirror (`ftp.maps.canada.ca`). They're FileGDB in a Lambert projection and are
  the *digital* boundaries, which extend out over the sea and cover the Arctic Ocean up to the pole.
  `prep_ca_boundary.py` reprojects them and clips them to Natural Earth's land outline.

Tim Hortons leads almost everywhere except around Vancouver (Starbucks). 253 shops fall just outside the
clipped outline and are snapped to the nearest division; that's normal for coastal shops.

## Mexico

2,457 municipios from geoBoundaries (2012, World Bank). The raw file is 149 MB, so it's simplified on load.
State names come from Natural Earth; one Natural Earth feature has an empty name and has to be skipped, and
"Distrito Federal" is renamed to "Ciudad de México".

Mexico is sparse in OpenStreetMap: about 5,700 shops across 2,457 municipios, so most of the country shows no
colour. That's the data, not a bug.

Many Mexican chains have no Wikidata item and appear under several spellings, so they're curated: Caffenio,
Cielito Querido, D'Volada, La Flor de Córdoba, Tierra Garat, Bola de Oro. "Italian Coffee", "The Italian
Coffee Company" and so on are merged with aliases. Santa Clara is an ice-cream chain with cafés and is left
out; it would otherwise rank third.

## Argentina

527 regions: 377 departments, the 135 partidos of Buenos Aires province and the 15 comunas of the city of Buenos Aires, from geoBoundaries ADM2 (the
Instituto Geográfico Nacional's file of 2020 via OCHA). The API says 526 units, the file has 525, and the comunas are already in it. Itatí (Corrientes) is merged into San Luis del
Palmar, and Tolhuin (Tierra del Fuego, split off in 2017) into Río Grande and Ushuaia; `prep_ar_boundary.py` cuts both out with the shapes of Georef, the
government's address service, which is also from the IGN. Georef's own shapes are too coarse to use for everything (gaps and overlaps of a few hundred metres), but its names and
provinces are right, and about 25 names in the first file aren't (Anelo, Pilnaniyeu, La Capital for Juan Martín de Pueyrredón). geoBoundaries' ADM1 is traced from a Wikimedia picture and no use.
Many names repeat (eleven departments are called Capital, five each 25 de Mayo and 9 de Julio), so labels carry the province. A comuna's label names its best-known barrios, because few people know the
numbers. The city holds 1,517 of the shops, the province around it 1,023.

**What is in and out.** The Falkland Islands / Malvinas, South Georgia and the South Sandwich Islands are disputed between Argentina and the UK. The map takes no position; it follows
Natural Earth, like the rest of the world view, where they are separate units. They are not in the geoBoundaries file; Georef has them and the Antarctic sector as two departments, which are left out.

**Borders.** Part of the border with Chile in the Southern Patagonian Ice Field has not been settled, and Natural Earth shows that part as a unit of its own. The source file goes further
west, so the regions stop at Natural Earth's line there (2,154 km² of ice, no shop). Everywhere else the source is better than Natural Earth, which had Villa O'Higgins (Chile), a bit of
Foz do Iguaçu (Brazil) and Asunción's riverside in Argentina, and parts of Puerto Iguazú, Alba Posse and Bernardo de Irigoyen (Argentina) in Brazil. Two cafés came in from Brazil (one, at the Iguazú falls, has Havanna's tag), two went
to Chile and one to Paraguay. Clorinda, Posadas, La Quiaca, Paso de los Libres, Gualeguaychú, Colón, Concordia and Martín García are in; Encarnación, Villazón, Uruguaiana, Fray Bentos, Paysandú and Salto are out.

4,209 shops, 22% in chains; the old world view had 5,054 and 14%. The difference is petrol-station shops (over 150), ice cream parlours, bakeries, tea houses, kiosks and
eateries left out, and the chains without a Wikidata item added. Bonafide (144) leads 39 departments, Café Martínez (197) 31, Havanna (191) 22 and Starbucks (132) 12, among them Retiro,
Palermo and Recoleta. In 168 departments there are only independents, and in 243, mostly in the north and the pampas, no coffee shop is mapped. 434 shops have no name and count as independents.
All other chains have under 100 shops, so the twelve departments they lead are grey ("Other chain"), except the one McCafé leads.

**Traditional cafés count.** The porteño café, the café-bar and the confitería (coffee, pastries and sandwiches at a table) are where Argentines drink coffee, so everything mapped as a
café counts unless its name or cuisine says it is something else. "Bar Británico" and "Bar Seddon" count, and so does a pastelería, like the Konditorei in Germany. A few cafés
notables mapped as `bar` or `restaurant` are lost, because nothing in the data sets them apart from other bars.

**Petrol stations.** Full (YPF), Spot! (Axion), Shell Select and the Automóvil Club's cafés are out, as elsewhere. Full would have been the fifth-largest chain.

**Sweets makers with cafés.** Havanna (alfajores), Bonafide (chocolate, and a coffee roaster) and Balcarce (desserts) count where a branch is mapped as a café; the
handful mapped only as a confectionery shop don't. SÃO (croissants and coffee, Mar del Plata), Nucha and Sablé Paris (pâtisserie cafés) and Atalaya (the coffee-and-croissant stop on the road to the coast) count too.
Out are Le Pain Quotidien (17, as in France, Mexico and Turkey), Le Blé (22), Brioche Dorée and Gontran Cherrier as bakeries, La Panera Rosa as a restaurant, Tea Connection (12) as a tea house,
Maru Botana (cakes) and the takeaway croissant shops (Medialunas del Abuelo, Calentitas). Le Blé is the closest call: it serves coffee at tables, but sells itself as a bakery.
Wales came to Chubut, so there are Welsh tea houses in Gaiman; they are out like the other tea houses.

**Same names.** Four places called Costa have the British chain's tag and aren't it (two are in a small town in Santa Cruz), so the tag is ignored, as are Coffee Time's and Espresso House's. One of the Balcarces
(Salta) may just be named after its street. "Havana" and "Martínez" alone are taken as Havanna and Café Martínez. Rita, La Tolva, Negro and Pani repeat within
Buenos Aires and are taken to be chains; Alma, Ambar, Molina, Cuadra, Crisol and Cafeto repeat without proof and aren't.

## Japan

Municipalities from geoBoundaries, prefecture names from Natural Earth. This is where the non-Latin name
handling started (`unicode_names`, longest-prefix matching, branch suffixes like "渋谷店"). Korea, Taiwan and
Thailand reuse it, so changes to `norm()` need Japan rebuilt and compared.

Old-style kissaten names (ひまわり, フレンド) repeat all over the country and aren't chains, hence the
stricter local-chain rule. 珈琲館 is both a chain and the generic word for "coffee house", so it only matches
exactly (`exact_only`).

## South Korea

250 si/gun/gu from KOSTAT (2018), via the southkorea/southkorea-maps repository. geoBoundaries KOR ADM2 was
not usable: it has 228 units, is missing Yeonggwang-gun entirely, and Natural Earth puts about a dozen units in
the wrong province. KOSTAT's English names are run together and sometimes wrong, so `prep_kr_boundary.py`
borrows English names from the geoBoundaries polygon that overlaps most. Gunwi-gun is put in Daegu (moved
there in 2023).

The most chain-heavy country on the map: about a third of shops are in chains (Starbucks, Mega, Ediya,
Twosome, Compose, Paik's). Starbucks leads 98 regions, Ediya 33.

Restaurants only count if they say coffee or are a coffee chain; "카페" on its own isn't enough because snack
restaurants (분식카페) use it too. Joseon Dabang (12 places, all in Yeosu) is curated but might just be an
old-style 다방 name rather than a chain. Local chains are shown under their Hangul names because OSM has no
English names for them.

## Taiwan

368 townships and districts from geoBoundaries (which is that level, despite being "ADM2"), including Penghu,
Kinmen, Matsu and Pratas. English names come from the Ministry of the Interior township file; the ministry's
server timed out, so we use the copy in the taiwan-atlas package. `simplify` is low (0.001) so Taipei's
districts keep their shape.

Bubble tea is the main problem. Tea shops are on every corner and many are tagged as cafés, so any café whose
name says tea, juice, shaved ice or breakfast is dropped unless it also says coffee, and about 40 tea brands
without such a word are excluded by name. That removes over a thousand places. Convenience-store coffee
(CITY CAFE, Café!N, Let's Café) is out, like petrol-station coffee elsewhere.

85°C (a bakery-café chain known for sea-salt coffee) counts and leads more townships (91) than Starbucks (80).

Several small local chains only have Chinese names (雪球咖啡, 品皇咖啡, 金礦咖啡…); some may not be real
chains. Brand colours for 85°C, Louisa, cama and Dante were guessed.

## Australia

544 Local Government Areas (2024) from the ABS online map service. Islands outside the mainland and Tasmania
(Christmas, Cocos, Norfolk) are left out. The ACT has no councils, so it's one region, "Canberra, ACT".

93% of shops are independent. Leaders are split: Gloria Jean's and The Coffee Club lead 23 LGAs each, Dôme leads
Perth, Zarraffa's parts of Queensland.

The one big judgement call is **Donut King**, left out as a doughnut shop. It sells plenty of coffee and
including it would add about 74 shops. If Dunkin' counts, there's an argument for Donut King too.

## New Zealand

67 territorial authorities (2026) from Stats NZ. Like Canada's, Stats NZ's standard boundaries run out to sea;
a separate Stats NZ layer already clipped to land is used to cut them back. The Chatham Islands are across the
antimeridian and need their own bounding box.

Auckland is a single region holding about a third of the country's shops. Stats NZ has a version split into 21
local boards (87 regions in total), which would show more detail if anyone cares.

## Thailand

928 amphoe from geoBoundaries (Royal Thai Survey Department via OCHA). Bangkok's 50 khet are separate. The raw
file is 266 MB.

Café Amazon (PTT petrol stations) is the national coffee chain and is counted despite the petrol-station rule;
so is Inthanin (Bangchak stations). All Café (7-Eleven) isn't. Café Amazon leads almost everywhere except
central Bangkok and Phuket (Starbucks).

Thai script needed two code changes: branch names come *after* "สาขา" ("branch"), so there's a
`branch_prefix` setting that drops that word and everything after it; and the punctuation stripper had been
deleting Thai vowel and tone marks.

Known loose ends: the Doi Chaang rule had to be tightened so it doesn't match the resort and other businesses
named after the mountain. "Delicafe" (~9 places, spread out) might be a chain; nobody checked. Inthanin's
logo is a red flower and is probably right.

## Vietnam

706 districts from geoBoundaries ADM2 (OCHA / Government of Viet Nam). Vietnam merged its 63 provinces and abolished the
districts in 2025. The old districts are a good size for this map, so we use them, with the 63 old provinces in the labels. The file is dated 2020 but is really a bit older: it has 708 of the 713 districts of the
late 2010s, without the five split off in 2015 (Phú Riềng, Long Mỹ town, Ia H'Drai, Duyên Hải town, Kỳ Anh town, which are
part of the districts they came from), and it still has Quận 2, Quận 9 and Thủ Đức apart. The number of districts per province
is otherwise right.

The shapes' names have no diacritics, and 22 names occur in more than one province (ten districts are called Châu Thành).
OCHA's gazetteer has the same 708 units with Vietnamese names, provinces and areas, so `prep_vn_boundary.py` joins the two on
name and area. Natural Earth puts 18 districts in the wrong province (Cần Thơ's in Hậu Giang, Mê Linh in Vĩnh Phúc), so it is
only used as a check.

The two archipelago districts (Hoàng Sa, Trường Sa) are left out: the file draws them as about 190 reef outlines up to 900 km
from the mainland, and no shop is mapped there. Places on those islands stay with whatever country Natural Earth gives them.
Côn Đảo, Phú Quốc, Phú Quý, Lý Sơn, Cồn Cỏ and Bạch Long Vĩ are in.

8,859 shops, 10% in chains; the old world view had 9,552 and 6%. The difference is mostly tea shops, juice
stalls, dessert shops and eateries left out, and local chains without a Wikidata item added. Highlands Coffee (285) leads 50 districts,
Trung Nguyên 20, Milano 12 and The Coffee House 10. In 386 districts there are only independents, and 211 have no coffee shop
mapped. About 2,000 of the shops have no name in OpenStreetMap; as elsewhere they count as independents. Of the main chains
here only Highlands, Starbucks and Coffee Bean have the 100 shops a chain needs for its own colour in the region view, so the districts other Vietnamese chains
lead are grey ("Other chain").

**Trung Nguyên** is a chain (Trung Nguyên Legend, the E-Coffee franchise) and also a roaster whose signs hang on many
independent cafés. OpenStreetMap doesn't say which is which. A place counts (73) if it is called Trung Nguyên or E-Coffee, or
has the brand tag; one with its own name in front ("Cherry Garden - Trung Nguyên E Coffee") is an independent. Some of the 73
are surely independents with only the sign. Milano (43) and Napoli (10) are cheap franchises with the same doubt, treated the
same way. MeTrang, Tigon and "Cafe Buôn Ma Thuột" (eight in Cần Thơ) look like suppliers or a generic name and aren't chains.

**Phúc Long and Katinat count** though they sell as much tea as coffee: both call themselves coffee and tea houses. Phê La
(oolong tea) and La Boong don't. "Giải khát" (refreshments) stalls count, because coffee is the usual thing to order there;
juice and sugar-cane stalls don't. About 50 cafés in the Central Highlands called "Dl …" or "Dly …" are dealers (đại lý) in
farm produce and are out.

Vietnamese needed one code change: đ doesn't decompose like the other letters and was simply dropped from names, so
`letters` maps it to d (it does nothing for other countries). Also, `\b` in DuckDB's regexes only knows ASCII, so "trà" has no
word boundary after it; `VN_SELECT` matches whole words on a copy of the name with single spaces. Diacritics carry meaning
(chè is a dessert, phở is noodles but phố is a street), so the name is tested both with and without them.

Known loose ends: some shops are mapped twice (Nhẹ Cafe's 6 are 4 shops). One
"Cafe Công" (a person's name) counts as Cộng. Coffee Time is ignored, as in Thailand and Malaysia. Cafés in Nha Trang with Russian names count unless
they say canteen or restaurant.

Natural Earth's border was off here too: about 430 places Natural Earth had in China (Móng Cái, Trà Cổ, Lũng Cú, Bản Giốc),
with six cafés, and one in Cambodia moved to Vietnam, and 20 places around Bavet, Cambodia (casinos, hotels), left it. No café on the
Cambodian, Lao or Chinese side was taken in.

## China

Mainland China: 2,848 counties, county-level cities and city districts from geoBoundaries ADM3, which is OpenStreetMap as of 2017.
geoBoundaries' ADM2 also looks like counties (2,391) but merges all the districts of each city into one unit and misspells many
names, so it is no use here. ADM3 matches the official number of units per province in 2017 closely. City districts merged or
renamed since (Hangzhou's in 2021, for example) are the old ones, and the central districts of Dalian and of Hohhot are one unit
each in the file. Prefecture-level cities and provinces for the labels come from OCHA's file. Three pairs of counties in one
province have the same name in pinyin (Wei, Qi, Yiliang), so those labels name the prefecture-level city too. The file mislabels
Yixing as a second Taixing; the script corrects it by position.

**What is in and out.** Hong Kong and Macau are separate units in the world view, as before, so the file's units there are left
out. Taiwan is its own detailed country and keeps all its shops and townships, including Kinmen, Matsu and Pratas; the Chinese
file doesn't overlap them. The island groups of the South China Sea are not in the regions: the file's one unit there (the
Paracels) is left out, as Vietnam's two archipelago districts are, and no café is mapped there. Weizhou Island was missing and
is added from Natural Earth.

**Borders.** Several borders are disputed and the map takes no position on them; it follows Natural Earth's de facto lines, like
the rest of the world view. The source file covers about 72,000 km² that Natural Earth gives India (67,300 km² of it Arunachal
Pradesh, the rest six pieces of 150 to 1,600 km² in the west) and about 2,500 km² that it gives Bhutan. Those pieces are cut
off at Natural Earth's line, which keeps about 1,000 mapped places, six of them cafés, in India. Slivers under 100 km² are left as they are.
Aksai Chin is on the Chinese side in Natural Earth and in the file, and stays there; India's file covers it too and is cut back (see India).

9,545 shops, 51% in chains; the old world view had 10,277 and 44%. The difference is mostly eateries, tea and dessert shops and
places mapped as a café by mistake left out, and local chains added. Starbucks (2,051) leads 287 regions, Luckin (1,593) 205, Cotti 23 and Lucky Cup 13. In
246 regions there are only independents, and in 2,039 of the 2,848 no coffee shop is mapped at all: OpenStreetMap is thin in China, and
these numbers are far below the real ones (Luckin says it has over 20,000 shops). Starbucks looks bigger than Luckin only
because it is mapped better. About 2,300 shops have no name and count as independents. Lucky Cup, Wagas, M Stand and the smaller chains
have under 100 shops, so the regions they lead are grey ("Other chain").

**Tea chains don't count**, though some sell a coffee or two: Mixue (1,400 places), Heytea, Chagee, Nayuki, Guming, ChaPanda, CoCo,
Auntea Jenny. More than a third of the `amenity=cafe` places are left out, mostly these. Lucky Cup, Mixue's sister brand, sells coffee and counts.

**Calls that could go the other way:** Wagas (a café-restaurant), 85°C (as in Taiwan), KCOFFEE (KFC's coffee brand, only where it is mapped as
its own café; many are counters in a KFC), Lavazza's cafés, Yichi Garden, and the older coffee-and-steak chains (UBC 上岛, 两岸, 迪欧)
all count. "Coffee Time" is ignored, as elsewhere. "蓝山" (Blue Mountain) and "云南小粒咖啡" (a kind of bean) are common names, not chains.
Local chains need only three places here, because chains are mapped so thinly.

Known loose ends: some shops are mapped twice (two of WeLucky's five are one shop). Reclaimed land newer than Natural Earth and the
2017 file (Zhuhai's Yeli Island, Hainan's Haihua Island) and a few small islands are in no region; three cafés there, one a Starbucks, are lost.

Natural Earth's border was off here too: Suifenhe and Heihe (Russia), and parts of Zhuhai (Macau) and Shenzhen (Hong Kong), were on the
wrong side. That added about 50 coffee shops to China, one of them (unnamed, in Hekou) from Vietnam.

## Philippines

1,647 cities and municipalities from geoBoundaries PHL ADM3, with the City of Manila split into its 14
districts because that's how the file comes. ADM2 is the 87 provinces and is only used for labels. Raw files
are about 500 MB each; only the prepared `ph-municipalities.geojson` is needed for builds.

Dunkin' (472) narrowly beats Starbucks (445) and leads 99 municipalities. Milk tea shops are excluded the same
way as in Taiwan, including Big Brew and Black Scoop, though Wikipedia calls Black Scoop a coffee chain. Some
Dunkin' branches carry a Mister Donut brand tag by mistake and are put back under Dunkin'.

Two stray matches are left in: "Highlands de Busay Cafe" counts as Highlands Coffee and "Gloria Cafe" as
Gloria Jean's.

## Malaysia

160 districts from geoBoundaries (citypopulation.de). Putrajaya isn't separate in that file, so it's cut out of
Sepang using the state-level shape. Kulaijaya is renamed Kulai.

Kopitiams were the hard part. "Kopitiam" literally means "coffee shop", and traditional ones are hawker-style
eateries. Cafés with kopitiam / kedai kopi / 茶室 in the name count, and kopitiam chains (OldTown, Hometown
Hainan) count wherever they're mapped. The ~660 kopitiams tagged as restaurants don't, unless the name says
coffee. Eatery words (restoran, warung, nasi, mee…) drop a café unless it also says coffee.

Secret Recipe is out as a cake-and-meals chain; it would add about 180 shops and be the fourth-biggest chain.
`name_prefix` strips "Restoran", "Kedai Kopi" etc. from the front of names so "Restoran OldTown White Coffee"
matches OldTown. The ZUS logo on Commons is white-on-transparent, so it was re-rendered on navy.

## Singapore

The 55 URA planning areas from geoBoundaries ADM2 (Master Plan 2014). They follow the coast and include the offshore
islands, but also land the plan reclaims, some of which is still water (off Simpang, Sungei Kadut and Pulau Ubin). It
doesn't show, because those areas have no shops. The ADM0 file has no reclamation but leaves out real islands and the
Tuas port, so it wasn't used for clipping. Ten areas have no coffee shop.

1,364 shops, 45% in chains. The old world view had 1,681, because it took every café; the difference is bakery cafés,
soya bean, eateries, tea shops without a tea tag and food courts. Starbucks (144) leads about half the areas that have a
chain. Ya Kun (89), Coffee Bean (86) and Toast Box (84) share most of the rest.

**Kaya toast chains count** (Ya Kun, Toast Box, Fun Toast, Killiney, Heavenly Wang), as kopitiam chains do in Malaysia:
they sell kopi first. Without them Singapore would lose about 240 shops. "Coffee shop" in Singapore usually means an
eating house full of hawker stalls, so restaurants with such a name don't count, but about ten cafés with one do. Coffee
Hive (8) has a food menu too and is kept because most branches are mapped as cafés. Tiong Bahru Bakery and Cedele are
out as bakery cafés.

The country is 45 km across, so regions stay until zoom 10.5. `regions.pmtiles` stops at zoom 7 and is overzoomed;
its grid is about 75 m, roughly a pixel at 10.5, so the borders still look clean. Going much above that would need more
zoom levels in the tiles.

The region view only gives a chain its own colour if it has 100 shops across the detailed countries (`NATIONAL` in
`web/agg.js`). Ya Kun and Toast Box fall just short, so the areas they lead are grey ("Other chain"); a click shows
the name.

Johor Bahru and Woodlands are kept apart by the two countries' own outlines, which don't overlap. No Malaysian shop
moved. The boba map at `/boba-singapore/` is separate and has its own data.

## Indonesia

The 416 kabupaten and 98 kota from geoBoundaries ADM2 (BPS, 2020). The file has 519 units: four are lakes and
reservoirs, left out, and one is a forest on Mount Ungaran, added to Semarang regency. The names needed care. 26
kabupaten share their name with a kota next door ("Kota Bogor", "Kabupaten Bogor"), while "Kota Baru" in Kalimantan
Selatan is a kabupaten (Kotabaru). Four units have their new names (Toba, Pasangkayu, Kepulauan Tanimbar, Mahakam Ulu).
Natural Earth still has the 33 provinces of 2012, so Kalimantan Utara and the four Papuan provinces of 2022 are listed in
`prep_id_boundary.py`, which checks the number of regions per province. The reclaimed islands off north Jakarta (PIK) are
newer than the shapes and are added as two rough boxes; without them the cafés there would be lost.

8,595 shops, 13% in chains; the old world view had about 9,800 and 9%. The difference is warungs, noodle stalls, bubble
tea and Point Coffee. Starbucks (304) leads 48 regions and Kopi Kenangan (137) 17. In 236 regions there are only
independents, and 154, mostly in Papua, Maluku and inland Kalimantan, have no coffee shop mapped.

**Point Coffee doesn't count.** It would be the third-biggest chain (about 95 shops). It is the coffee counter inside
Indomaret, run by the same company, and 87 of the 97 places are mapped within 60 m of an Indomaret, so it is
convenience-store coffee like CITY CAFE in Taiwan. The same goes for Bean Spot in Alfamart (45).

**Warkop count**, about 700 of them: the word is short for warung kopi, coffee stall, though many sell instant noodles
too. Without kopi, a warung is an eatery and is out, as are angkringan and warmindo. "Kedai" just means a small shop and
is as often a third-wave coffee bar as a food stall, so it doesn't decide anything.

Dropped as restaurants rather than coffee chains: The People's Cafe and Warunk Upnormal (branches that say coffee, or
just "Upnormal", stay). Biggby really does have a few shops in Jakarta. Cafe Coffee Day (7, scattered) has never traded in
Indonesia as far as we know, so its tag is ignored and the shops count as independents. Two independents tagged as Coffee
Bean are untagged in `ID_SELECT`. Janji Jiwa, TOMORO, Fore and Tuku are below the 100 shops a chain needs for its own
colour in the region view, so the regions they lead are grey ("Other chain").

BPS's borders with Malaysia, Timor-Leste and Papua New Guinea are better than Natural Earth's: 34 places, mostly schools, markets
and border posts with Indonesian names, moved from Timor-Leste to Indonesia. No coffee shop in Malaysia moved, and Batam
is in Indonesia. About 3,000 places on small islands and the coast (Gili, Bunaken, Nusa Lembongan) that Natural Earth put
in the open sea are now in Indonesia.

## India

734 districts from geoBoundaries ADM2, which comes from the government's Local Government Directory (2021). The unit count is right,
but the file mixes census spellings and old names (Allahabad, Gurgaon, Bangalore, "Hydrabad"), so `prep_in_boundary.py` has a table of the
official names of 2021; Aurangabad, Osmanabad, Ahmednagar and Hoshangabad were renamed later and keep the names in the file. Seven names
exist in two states (Aurangabad, Balrampur, Bijapur, Bilaspur, Hamirpur, Pratapgarh, Raigarh), so every label has the state. The states come from
Natural Earth, and the script checks the number of districts in each. Charkhi Dadri (still in Bhiwani), Noklak and the many districts created
since 2021 are missing. The Andaman and Nicobar Islands and Lakshadweep are in.

**Borders.** Several are disputed and the map takes no position on them; as with China it follows Natural Earth's de facto lines. The source file
covers about 77,000 km² that Natural Earth gives Pakistan (one unit named "DATA NOT AVAILABLE"), 37,900 km² that it gives China (31,000 of
it Aksai Chin, 5,200 the Shaksgam valley, the rest five pieces of 160 to 660 km²) and the Siachen Glacier (2,100 km²), which Natural Earth shows as a
unit of its own. Those are cut off. Smaller overlaps with China's regions go to China's, which come first in `countries.py`. The 1,300 km² of
that unnamed unit on the Indian side of Natural Earth's line went to the neighbouring districts. No coffee shop changed between India, China and Pakistan;
one each moved from Nepal, Bhutan and Myanmar to India, all in border towns (Sunauli, Jaigaon, Moreh).

The other land borders are *not* cut to Natural Earth's line, although the file runs over it by 100 km² or more in 16 places. Those are strips 2 to 4 km
wide where Natural Earth is drawn coarsely: its line puts the Indian towns of Moreh, Raxaul and Karimganj in Myanmar, Nepal and Bangladesh, and
Bangladeshi, Nepali and Bhutanese towns (Kakarbhitta, Samdrup Jongkhar) in India. The exception is southwest Bhutan, where the file is the
one that's off: it had most of Phuentsholing in India, so that town is cut out by hand and the stretch around Samtse and Gomtu uses Natural Earth's line.

7,454 shops, 18% in chains; the old world view had 11,088 and 8%. The difference is tea stalls and tea chains, bakeries, juice bars and
eateries left out, and Third Wave, Blue Tokai and the restaurant-tagged Indian Coffee Houses joined up. Café Coffee Day (484) leads 106 districts,
Indian Coffee House (107) 20, mostly in Kerala and Madhya Pradesh, and Starbucks (197) 13. In 220 districts there are only independents, and in
342, mostly in the north and the north-east, no coffee shop is mapped. Bengaluru has 873, more than any other district.

**Tea chains don't count**, as elsewhere, even though chai is what most Indian cafés sell: Chaayos (58), Chai Point (45, a top-five chain in the old
world view), Chai Sutta Bar, Dessi Cuppa, Tea Time, Tea Post and the amruttulya shops. A tea stall counts only if its name says coffee too.

**Indian Coffee House** is run by a dozen or so separate workers' co-operatives, but it is one well-known name and shown as one chain. It
is mostly mapped as a restaurant, which is why the old world view had only half of them. Places named after it by others can't be told apart.

**Calls that could go the other way:** Nescafé (kiosks, mostly on campuses, that carry only that name) counts as a chain, although a Nescafé or Lavazza sign
at another café doesn't. Cafe Durga (cold coffee, Pune) and Madras Coffee House count as chains; Kumbakonam Degree Coffee, Madras Filter Coffee
and Irani Cafe are common names and don't. Unnamed cafés (about 1,360) count as independents, though many must be tea stalls.
Shops that sell ground coffee (`shop=coffee`, "Coffee Works") count, as roasters do elsewhere. A `cuisine` of `regional` or `indian` without
`coffee_shop` is taken as an eatery. German Bakery and other bakeries are out, and so are Theobroma, Glen's Bakehouse, The Chocolate Room and Smoor.

Café Coffee Day has closed many branches since 2019, and OpenStreetMap may still show some of them; none is marked closed in the data, so they all count.
Barista has the id `baristaindia`, because the US map's `barista` is a chain from Portland. That US chain wrongly carries the Indian
chain's Wikidata id, so the few Baristas in Sri Lanka and Nepal in the world view still show as the Portland one. Four juice shops in Kerala are tagged as Joe & The
Juice; the tag is ignored. Third Wave, Barista, Blue Tokai and Nescafé have under 100 shops, so the regions they lead are grey ("Other chain").

## Turkey

973 districts (ilçe) from geoBoundaries ADM2, which comes from OpenStreetMap (2021). Its API says 999 units, but the file has the official 973, and
every province has its official number, so there was nothing extra to remove. They follow the coastline without gaps or overlaps. 24 small
islands (Uzunada, İmralı, islets off İzmir and Marmaris) were only in the province file and are added to the nearest district. Fener Adası (one café), Kekova and
a few islets are in neither and are left out. Lakes Van, Tuz and Beyşehir are part of the districts around them, so they are coloured too. The 51 central districts are all
called "Merkez" and 24 other names occur in two or three provinces, so every label has the province. A trap in the preparation: rounding made a few shapes
invalid, and `make_valid` can return a collection with a MultiPolygon inside; looking only one level deep for polygons silently threw away Küçükçekmece and Ayvalık.
The script now checks the areas.

**Borders** follow the source, which is better than Natural Earth: Kapıkule's border station (with a Kahve Dünyası) moved from Greece to Turkey and the Turkish
side of Sarp (one café) from Georgia. Kobane and Kasab in Syria and Kastanies in Greece, which Natural Earth partly had in Turkey, left it. The princes' islands
off Istanbul, partly missing from Natural Earth, are in, which adds about 40 cafés. The Greek islands are all outside. Kastellorizo isn't in Natural Earth at all: its
places used to fall to Turkey; now that Greece has its own outline, its four cafés count there. Cafés that move from a detailed country to one that isn't, such as Syria,
aren't in the world view's totals either, because `build_world.py` goes by Natural Earth's borders. Northern Cyprus stays a unit of its own in the world view.

10,153 shops, 16% in chains; the old world view had 13,730 and 8%. The difference is tea houses, bakeries, dessert places and eateries left out, and about 60 chains
without a Wikidata item added. Starbucks (426) leads 92 districts, Kahve Diyarı 13, Gloria Jean's 12, On On Kafe 11, all in and around Balıkesir. In 325
districts there are only independents, and in 427 no coffee shop is mapped. Kahve Diyarı, On On Kafe and the other local chains have under 100 shops, so the regions they lead are grey ("Other chain").

**Kahve or kahvehane.** "Kahve" means coffee, but a kahvehane or kıraathane is a neighbourhood tea house where men play cards, and so is
a village's köy kahvesi. Those are out, along with çay evi, çay ocağı and çay bahçesi, association and club lokals, guild coffee houses (Polis
Kahvesi, Berberler Kahvesi) and the 55 cafés just called "Kahve": the same reasoning as for Singapore's eating houses called "Coffee Shop". Malaysia's
kopitiams, which do count, live off their coffee. Every other "… Kahvesi" counts, because coffee brands use the word too (Yemen Kahvesi, Gönül Kahvesi, Viyana
Kahvesi). Some of those, above all the ones named after a person or a village, will be tea houses.

**Mado and Özsüt don't count.** Mado (154, second in the old world view) sells Maraş ice cream, baklava and breakfast; OpenStreetMap's tag for it is `coffee_shop`, but the shared
rule on ice cream and dessert chains fits it better, as with Santa Clara in Mexico and Secret Recipe in Malaysia. Özsüt (puddings), Bolulu Hasan Usta,
Hafız Mustafa, Simit Sarayı (bakery), Chocolabs (chocolate) and the restaurants Midpoint and BigChefs are out too.

**Calls that could go the other way:** Beltur, the city of Istanbul's own cafés, counts as a chain; other cities' social facilities (sosyal tesis) are out as
canteens. "Kafeterya" and "kantin" are out as canteens, although some kafeteryas are ordinary cafés. The House Cafe counts although it serves full meals. Kahve
Dükkanı, Kahve Deposu, Kahve Sokağı and Osmanlı Kahvecisi repeat in many cities but are descriptive names with no sign of being one company, so they are independents.
Shops that sell nuts and coffee (kuruyemiş) are out. Unnamed cafés (about 2,200) count, though many must be tea houses.

**Same names, other companies.** Turkey's Coffee Lab (Ankara, `coffeelabtr`) isn't the Greek one whose Wikidata id it often carries, so that tag is ignored. Arabica
Coffee House (`arabicacoffeehouse`, 47) isn't % Arabica (8). Colombia Coffee and Colambia Coffee are kept apart. Coffee 1919 is Kocatepe's. Lavazza and Julius Meinl tags are signs of the
supplier. On On Kafe, Mozart Cafe (Ankara) and Fredonia (Marmaris) are local chains.

Turkish needed no code change: the dotless ı was dropped from names like Vietnam's đ, so `letters` maps it to i (İ is taken apart correctly).

## South Africa

213 municipalities (205 local, 8 metropolitan) from geoBoundaries ADM3, which is the Municipal Demarcation Board's file of 2020; ADM2 is the 52 districts.
The file is clean: official counts per province, no gaps or overlaps, coastline followed, Robben Island in, Prince Edward Islands not in it. About fifteen
names were misspelt or old (Mafikeng, Ventersdorp/Tlokwe, Greater Tubatse/Fetakgomo) and are fixed. Emalahleni exists in two provinces, so labels carry the province.
The metros are one region each. Cape Town, Johannesburg and Tshwane hold half the shops, and that is a limit of this level. The board also publishes wards, but
they are numbered, not named, and there are over 4,000.

**Lesotho** is a hole in South Africa. `build_combined.py` used to fill every hole in a country's outline, so Lesotho would have been painted over
at world zoom and a click there would have opened both countries' popups. It now keeps holes over 1 square degree. The largest hole in any other country is
0.37 (a gap in the simplified US counties), so no other outline changed. A smaller enclave would need a lower limit or a check against Natural Earth.

**Borders** follow the source: Qacha's Nek in Lesotho, which Natural Earth partly had in South Africa, moved out, and the rest camps on the South African side of the
Kgalagadi park (Twee Rivieren, Nossob) moved in from Botswana. Ficksburg, Ladybrand, Musina, Komatipoort and Alexander Bay are in; Maseru, Maputsoe,
Beitbridge, Ressano Garcia and Oranjemund are out.

1,545 shops, 27% in chains; the old world view had 1,720 and 17%. The rise is mostly Mugg & Bean branches mapped as restaurants, untagged Vida e Caffè
and Seattle branches, and the chains without a Wikidata item. Mugg & Bean (97) leads 22 municipalities, Vida e Caffè (76) and Bootlegger (83) 8 each. Bootlegger leads Cape Town, Mugg & Bean the other
metros. In 67 municipalities there are only independents, and in 93 no coffee shop is mapped, mostly in the former homelands and the Northern Cape. Every
local chain has under 100 shops, so the regions they lead are grey ("Other chain").

**Mugg & Bean counts** although it serves full meals: it calls itself a coffee shop, OpenStreetMap's tag for it is `cafe` with `coffee_shop`, and 68 of its 97
branches are mapped that way. Tashas, News Cafe, Life Grand Cafe, Cappuccinos, Papachino's and Nino's are restaurants or bars first and are out.

**Cafe as a corner shop.** A South African "cafe" can be a shop that sells bread, airtime and fried food. Names that say so are out (Corner Cafe, spaza, tuck shop,
supermarket, take away), but "Central Cafe" or "Kareedouw Cafe" can't be told apart from a coffee shop and count. So do the 100 cafés without a name. Farm
stalls and tea gardens are out unless the name or cuisine says coffee, like tea rooms in the UK; some of them do serve coffee and cake.

**Petrol stations.** Vida e Caffè and Seattle Coffee Company have branches in Shell and Caltex shops, which count as real chains. Torrador (7) is what Vida e Caffè
runs at most Shell stations and has its own name and Wikidata item, so it stays separate from Vida. Wild Bean (BP) is out, as in Australia.

**Same names.** "The Daily" (7 of the 11) is taken to be The Daily Coffee Café, a franchise with about 30 branches. "Dulce" is Dulcé Café, "Plato" is Platō Coffee. The three
Costas may not all be the British chain, but nothing says otherwise. Naked, Co.fi and Roast Republic repeat two or three times without proof of being chains.

## France

Départements from geoBoundaries (IGN), and the outline of metropolitan France is their union. Overseas
départements are counted at country level as "France (overseas)".

Most French `amenity=cafe` are bars, bistros and bar-tabacs. The `strict` filter in `countries.py` keeps only
places that clearly are coffee shops, plus untagged branches of chains that are mostly coffee shops. That turns
about 17,000 cafés into about 2,600 coffee shops, so France looks empty next to Germany. That's deliberate.

## United Kingdom

361 local authority districts (December 2024) from ONS, the BUC (ultra-generalised, clipped) version. Labels include
the nation ("Leeds, England", "Cardiff, Wales"), taken from the district code.

Costa leads 309 of 361 districts, so the region view is nearly all one colour. Starbucks leads 44, mostly London
and the east Midlands, and Pret leads 9 in central London. 637 shops fall just outside the clipped coastline and
are snapped to the nearest district.

Supplier brands are a trap: ordinary independents get tagged with Lavazza or similar `brand:wikidata` because
of the sign outside. Those tags are ignored. The same happened in Germany with Lavazza and Julius Meinl.

A few "Toast" cafés in Edinburgh are lumped in with the Essex chain of that name. "Pear Tree Cafe" and "Alma"
pass the shared-website test without being real chains.

## Ireland

31 local authorities from Tailte Éireann (2024): the 26 counties, with Dublin split into four and Cork and
Galway into city and county. Northern Ireland is part of the UK entry. Costa leads most counties, Insomnia six.

## Germany

401 Kreise from BKG's VG250, land parts only (coastal waters and Lake Constance removed). geoBoundaries' DEU
ADM2 is the 38 Regierungsbezirke, and ADM3 has 428 units that don't match, so neither was used. Labels
keep cities and districts of the same name apart: "München, Bayern" vs "Landkreis München, Bayern".

German cafés are mostly real cafés, unlike France's. The traditional Café-Konditorei (coffee and cake) is kept,
which is why Germany has 26,817 shops. Bakery chains are detected from the data rather than listed by hand: a
brand counts as a bakery if at least 30% of its German locations are tagged `shop=bakery`.

**Tchibo is the questionable one.** Its shops are tagged `shop=coffee`, which counts in every country, and most
have a coffee bar next to the clothes and kitchenware. It leads 137 of 401 Kreise, often with just one or two
shops. Drop it and Coffee Fellows takes over most of those. Café Extrablatt (a café-bar chain) also counts.

Eiscafés needed a list of the stock Italian names that don't contain "Eis" (Venezia, Cortina, Dolomiti, San
Remo…). Balzac, Black Sheep and Bonanza barely exist in OSM's German data, so they don't show up.

## Poland

380 regions, the 314 powiats and the 66 cities with powiat status, from geoBoundaries ADM2 (OpenStreetMap, 2017). The file has the right number of both in each voivodeship, no
gaps or overlaps, and follows the coast: the Vistula and Szczecin lagoons and the Bay of Puck are left out, Hel and the Vistula Spit are in. Only a dozen names needed fixing, which are in English
("Colberg County" is the powiat kołobrzeski). A city and the powiat around it often share a name ("Poznań", "powiat poznański"), and ten powiat names occur twice, so labels carry the
voivodeship: "powiat opolski, lubelskie". The regions are simplified together (`coverage_simplify`); one by one, neighbours drift apart and the outline gets some 3,000 slivers.

**Borders.** Natural Earth had seven cafés of the Kaliningrad region in Poland and three of Słubice in Germany; the outline puts both right (Germany loses those three, one of which, a chocolate
lounge, doesn't count here). `build_world.py` goes by Natural Earth's borders again, though, so those seven and nine
or so Czech and Slovak ones the outline also moves out are now in no country's count. Zgorzelec, Gubin, Kostrzyn, Świnoujście, Cieszyn and Terespol are in; Görlitz, Guben, Frankfurt, Ahlbeck, Český Těšín and Brest are out. Eight cafés within 500 m of the
outline are still counted in Poland because Natural Earth says so (step 3 in `build_pois.py`): three in Český Těšín (Avion, Love Cakes, Torg Coffee), three elsewhere in Czechia or on its border,
one in Slovakia and one on the Neisse in Germany. They were in Poland before, too.

4,708 shops, 13% in chains; the old world view had 5,697 and 9%. The difference is about a thousand cafés left out (petrol-station shops, ice cream, bakeries, tea houses, bubble tea,
eateries), and the chains without a Wikidata item added. Costa (96), Starbucks (89) and Caffè Nero (88, still mapped as Green Caffè Nero) are nearly level; Caffè Nero leads Warsaw with 62 of its 88. In 264
regions there are only independents, and in 39, many of them rural ones in the north-east, no coffee shop is mapped. The other 77 are led by Cukiernia Sowa (11), So! Coffee and Costa (10 each), McCafé (9), Starbucks and White Bear
Coffee (7 each), usually with one or two shops. No chain reaches 100 shops. 326 shops have no name and count as independents.

**The cukiernia is the main judgement call.** It is a pastry shop, often with tables and coffee, so it is treated like the Café-Konditorei in Germany: it counts where it is mapped as a café, also as a
"kawiarnia-cukiernia", and not where it is only `shop=pastry`. So Cukiernia Sowa counts with 38 of its places (over 100 are only shops), and Dybalski, Fit Cake, Nakielny, A. Blikle, Batida and
Deseo count too. Karmello (chocolate, with cafés) follows the same rule.

**Bakeries and ice cream.** A bakery (piekarnia) is out unless the name also says coffee, and bakery chains are found from the data as in Germany. That leaves out Gorąco Polecam, Vincent, Familijna and
Lajkonik (Kraków), the closest call: it calls its branches cafés, but half of them are mapped as bakeries. Paul and Artisan are just under the 30% mark and are left out by name. The same test with `amenity=ice_cream` finds
Grycan, Sopelek and Lodomania. Chocolate lounges (E. Wedel, Mount Blanc) are out, as chocolate cafés are elsewhere.

**Petrol stations and shops.** Stop Cafe (Orlen) and Wild Bean Cafe (BP), the fourth and fifth largest "chains" before, are out, as are Moya, Shell, Circle K, Żabka Café, Inmedio, 1 Minute and Empik Café. Many have no
brand tag, so they are matched by name.

**Klubokawiarnie** (café, bar and events) count; German bar-cafés don't, but the name itself says kawiarnia, and in the data nothing sets them apart from other cafés.

**Same names.** The Polish Columbus Coffee (three in Szczecin) is `columbuscoffeepl`, apart from New Zealand's and France's. Lajkonik in ulica Szewska has Costa's tag. MTPcafe (7) is the catering on the Poznań trade
fair grounds and not a chain. Kawka, Mała Czarna, Kawa na Ławę, Filiżanka, Cafe Chopin and Caffe Venezia repeat all over the country without being one.

## Greece

333 regions, the 332 municipalities (dimoi) of 2021 and Mount Athos, from the Hellenic Statistical Authority (ELSTAT), which drew them for the 2021 census. geoBoundaries' ADM3 has
326 units traced from a Wikimedia picture of 2010, with about 115 points each, and wasn't used; the government's geodata.gov.gr timed out. ELSTAT's file has no gaps or overlaps, follows the coast and has every inhabited island,
also those missing from Natural Earth (Kastellorizo, Agistri, Fourni, Elafonisos, the Diapontian Islands). ELSTAT says the lines are for statistics and are not evidence of
administrative boundaries. Its English spelling is its own ("Aghios", "Pireas"), so about 80 names are changed to the usual ones. Every label has the region.

**Borders.** 17 cafés that no country counted are now in: Kastellorizo's four and 13 on islands Natural Earth lacks. Two more came from North Macedonia (the Evzoni
border station and Niki) and one from Albania, so those two countries went from 526 to 524 and from 2,521 to 2,520 in the world view. None went the other way, and none is counted nowhere.
Turkey's 10,153 are the same shops as before. The two outlines overlap by 14 km² in slivers along the Evros, without a café; Turkey comes first in `countries.py` and gets them. Kastanies, Kipoi, Evzoni and Promachonas are in;
Edirne, İpsala, Gevgelija and Kulata are out. Cyprus isn't part of this and stays in the world view (980).

12,324 shops, 11% in chains; the old world view had 12,439 and 5%. About 690 cafés are left out, about 610 coffee shops mapped as fast food, shops or (8) restaurants come in, and chains without
a Wikidata item are added. Gregory's (278) leads 47 municipalities, Coffee Island (245) 35, Mikel (140) 27, strongest around Larissa where it began, and Everest (92) 12. In 180 there are
only independents, and in 4 no coffee shop is mapped. Chains under 100 shops (Everest, Coffee Berry, Coffee Lab…) are grey in the region view ("Other chain"). About 2,950 shops, a quarter, have no name
and count as independents, more than in most countries.

**Kafeneia and bars.** How many of the places mapped as a café each choice concerns, by name:

| Name says | Counted | Left out |
|---|---|---|
| kafeneio | 191 | 1 |
| bar, of any kind | 200, which also say café or coffee | 104 |
| of those, beach bar | 7 | 33 |
| zacharoplasteio, patisserie | 18 | 3 |
| kylikeio, canteen | 2 | 28 |
| kantina (food truck) | 0 | 18 |
| anapsyktirio (refreshments, often in a park) | 15 | 1 |
| bougatsa | 6 | 24 |
| snack | 38 | 22 |
| ouzeri, tsipouro | 14 | 3 |
| taverna, restaurant | 22 | 32 |

A kafeneio is where Greeks have always gone for coffee, unlike the Turkish kahvehane, which is a tea house, so it counts. Many also serve ouzo and food, so
"kafeneio-ouzeri" counts as a café, but not when it is mapped as a restaurant. In "cafe bar" the café comes first; a plain "bar" is out although some of them serve coffee all day.

**Gregory's and Everest count** (370 shops together, over a quarter of all the chain shops). Both sell coffee and snacks to go. Gregory's is clearly a coffee chain as well. Everest is the closest call: it is known for its
sandwiches, but calls itself a leading brand in the Greek snack and coffee market. Pret and Soul Origin are the precedent. Without Everest the total falls by 92.

**Left out:** 4all (convenience shops, 44, the fifth largest "chain" in the old world view), Goody's (burgers, also the "Goody's – Flocafé" ones), Veneti and other bakeries, Dodoni (ice cream), CoCo (bubble tea).

**Same names.** Mikro, Aroma, Corner, Plateia, To Steki, Platanos, Passaggio and State repeat all over the country without being one company, so they are independents, and so is a
restaurant called Costa. Lavazza and Julius Meinl tags are signs of the supplier. The UK's Coffee Island shops are a chain of their own there (`lgbcoffeeisland`), as is Canada's Mikel (`lcamikelcoffee`); joining them
to the Greek ones would need an alias in those countries' files.

**Greek script** needed no change to shared code. `letters` maps each Greek letter to Latin ones before names are compared, so accents, capitals and script make no difference. In the SQL, `GR_LATIN` does the same,
because `\b` doesn't know Greek letters. Beware of short words inside others once in Latin letters: "raki" is in "θεατράκι" and "omilos" in "Anemomilos".
