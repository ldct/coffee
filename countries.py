"""Per-country settings for the coffee maps. The order of COUNTRIES is the order of the combined map (points, regions,
jump buttons). To add a country, add an entry here and its maps/coffee-CC.* files; build_combined.py, build_world.py
and make_pages.py pick it up from this file.

a3: Natural Earth ADM0_A3 code (the country is left out of the country-level world view).
short/center/zoom/aggMaxZoom/regionNoun: jump button label, where it flies to, zoom at which regions give way to dots,
        and what a region is called in the legend. Everything else is derived from the country code CC:
  data/pois/cc=CC/ (the country's POIs in the master, build_pois.py), maps/coffee-CC.overrides.json, maps/coffee-CC.chains.json,
  data/coffee-CC.ndjson, web/coffee-CC/.

outline: the country's own border, which decides which POIs in the master are the country's (build_pois.py): a .shp or
        GeoJSON file, or "regions" for the union of the regions. Rerun build_pois.py after changing it.
        outline_drop: Natural Earth countries (cc) to cut out of the outline, e.g. US territories.
select: SQL over table `pois` returning type, id, name, brand, qid, amenity, shop, cuisine, opening_hours, website, lon, lat
        (and optionally `strict`, see below). `?` is bound to the overrides' exclude_re.
strict: if the query returns a boolean `strict` column, a place is kept only if it is strict itself, or it belongs to a
        chain (wikidata / NSI / curated) at least half of whose places are strict. Lets France drop bars tagged as cafés
        while keeping untagged branches of real coffee chains.
"""

# The US selection is unchanged from the original build_coffee_us.py.
US_SELECT = """
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM r
WHERE ((amenity = 'cafe' AND NOT (list_contains(cz,'bubble_tea') AND NOT list_contains(cz,'coffee_shop'))
                         AND NOT regexp_matches(txt, 'bubble|boba|matcha|tea house|tea room|cat rescue'))
    OR shop LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (list_contains(cz,'coffee_shop')
        OR regexp_matches(txt, 'coffee|espresso|dunkin|starbucks|tim hortons|caribou|dutch bros|biggby|scooter''s|peet''s|7 brew|ziggi|human bean|black rock'))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
"""

# Japan: amenity=cafe is used for coffee shops and kissaten, so take all of it (minus bubble tea, manga/net cafés etc.
# via exclude_re).
JP_SELECT = """
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM r
WHERE ((amenity = 'cafe' AND NOT (list_has_any(cz, ['bubble_tea','ice_cream']) AND NOT list_contains(cz,'coffee_shop')))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND list_contains(cz,'coffee_shop')))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
"""

# France: most amenity=cafe are bars / bistros / bar-tabacs. A place is `strict` (a coffee shop) if its name says coffee,
# it is a coffee shop/roaster (shop=coffee), or it is tagged cuisine=coffee_shop with no sign of being a bar or restaurant.
FR_BAR = r"""(regexp_matches(txt, '\b(bar|tabac|brasserie|bistr?ot?|pmu|pub|balto|civette|taverne|estaminet|buvette|guinguette|bodega|cave|vins?|bi[eè]res?|beer|lounge|club|snack|restaurant|resto)\b')
   OR regexp_matches(txt, '(^|\| )(le |la |l.|les )?(grand )?caf[eé] (des?|du|de la|de l.) ')
   OR coalesce(shop,'') IN ('tobacco','newsagent')
   OR list_has_any(cz, ['french','regional','pizza','burger','kebab','crepe','friture','italian','seafood'])
   OR coalesce(map_extract(drinks,'beer')[1],'') IN ('yes','served') OR coalesce(map_extract(drinks,'wine')[1],'') IN ('yes','served')
   OR regexp_matches(coalesce(opening_hours,''), '-(2[3-4]|0[0-4]):'))"""
FR_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat,
  (regexp_matches(txt, 'coffee|coffea|espresso|expresso|torr[eé]fa|br[uû]lerie|barista|latte|kaff?ee|roaster')
   OR coalesce(shop,'') LIKE '%coffee%'
   OR (list_contains(cz,'coffee_shop') AND NOT {FR_BAR})) AS strict
FROM r
WHERE ((amenity = 'cafe' AND NOT (list_has_any(cz, ['bubble_tea','tea','ice_cream']) AND NOT list_contains(cz,'coffee_shop')))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND list_contains(cz,'coffee_shop')))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','tobacco')
  AND NOT regexp_matches(txt, ?)
"""

# Canada and Mexico: like the US (amenity=cafe is mostly coffee shops), with their own coffee chains for fast-food places.
def americas_select(chain_re):
    return US_SELECT.replace("coffee|espresso|dunkin|starbucks|tim hortons|caribou|dutch bros|biggby|scooter''s|peet''s|7 brew|ziggi|human bean|black rock", chain_re)
CA_SELECT = americas_select("coffee|espresso|tim hortons|starbucks|second cup|coffee time|country style|timothy''s|williams fresh|blenz|"
                            "van houtte|caf[eé] d[eé]p[oô]t|presse caf[eé]|balzac|bridgehead|jj bean|good earth|calories|tim horton")
MX_SELECT = americas_select("coffee|espresso|cafeter[ií]a|starbucks|cielito querido|punta del cielo|italian coffee|tim hortons|juan valdez|"
                            "finca santa veracruz|caffenio|andatti")
# Argentina: amenity=cafe covers coffee shops, the traditional porteño cafés, café-bars and confiterías (coffee, pastries and sandwiches at a table: Argentina's
# Café-Konditorei), which all count, also when they are just called "Bar X"; but also petrol-station shops (exclude_re), ice cream parlours, bakeries, tea houses,
# kiosks, canteens (buffet), beach clubs, roadside stops (parador) and eateries. So a café is left out if its name (AR_NOT) or cuisine says one of those, unless it
# also says café or coffee_shop is a cuisine; ice cream, kiosks and hotels (AR_NEVER) are out even then. Restaurants and fast food count if they are
# a coffee chain, or the name says coffee / cafetería (not just "café", which restaurants and pizzerias use too) or coffee_shop is a cuisine, and nothing says a meal;
# bars don't count. shop=coffee does, confectionery and chocolate shops (Havanna, Bonafide) don't. Matched on the name without accents.
AR_CHAIN = "caf+e martinez|\\| martinez$|havanna|\\| havana$|bonaf+ide|starbucks|mccafe|juan valde[sz]|dunkin|tiendas? de cafe( n1)?$|the cof+e+ ?store|\\| tostado( cafe club)?$|fonte? d.{0,2} ?oro|" \
           "establecimiento general de cafe|cafe delirante|cafe registrado|usina cafetera|\\| lattente|import coffee|negro.{1,3}cueva de cafe|sao medialunas|\\| (parador )?atalaya|\\| nucha$"
AR_COFFEE = "cof+e|cofe+\\b|cafeter|cafe de especialidad|espres+o\\b|expresso\\b|barista|roaster|tostador|tostadero|\\blatte\\b|cap+uc+ino|kaffe|koffie|casa de cafe|cafe al paso|molienda|" + AR_CHAIN
AR_CAFE = "caf+e|cafi\\b|\\bkaf+e|kafe\\b|\\bfeca\\b|" + AR_COFFEE
AR_NEVER = "helad|gelat|ice ?cream|yogh?urt|\\bgrido\\b|freddo|persicco|cremolat+i|la veneciana|rapa ?nui|munchi|shelato|chocorisimo|\\bchungo|\\| iceland|faricci|bianco (&|y|e) nero|" \
           "kiosc|kiosk|drugstore|mini ?mercado|mini ?market|autoservicio|supermerc|internet|\\bcyber|ciber ?cafe|locutorio|\\bcats?\\b|board ?game|juegos de mesa|\\bpeloter|" \
           "hotel|hostel|hosteria|bed & b|lavadero|sanitarios|ferreteria|tattoo|tcg|vending|expendedora|boba|bubble|burbuj"
AR_NOT = "panader|panific|\\bbaker|backerei|boulang|medialuna|\\bpan (de|y|&|caliente)|\\bpain (du|de)|waffle|crepe?r|\\bcrepes?\\b|donut|dona(s|t)\\b|churr|cubanitos|chocolat|alfajor|cup ?cake|cookie|bagel|" \
         "casa de te\\b|salon de te\\b|\\bte (y|&|con) |\\bty te\\b|\\btea|hebras|tisanas|\\bmate(ra|s|ria)?\\b|yerba|licuad|\\bjuice|jugos|jugueria|smoothie|\\bacai\\b|oakberry|" \
         "pizz|parril+a|burger|hamburg|empanad|sandwic|lomit|\\blomos?\\b|panch(o|er)|sushi|asad(o|or|itos)|\\bgrill|brochette|\\bpastas?\\b|trattor|rotiser|fiambrer|minutas|vianda|comidas?\\b|comedor|cantina|bodegon|restaur|" \
         "resto\\b|restobar|\\btacos?\\b|arepa|\\bsalad|\\bwok\\b|gluten|cervec|birra|\\bbeer|\\bpub\\b|vermu|vinoteca|\\bvinos\\b|\\bwine|cocktail|karaoke|\\bpool\\b|billar|bowling|boliche|" \
         "buff?et|facultad|universidad|colegio|escuela|aulas|estudiantes?$|\\bclub (atletic|social|deport|independ|atlanta|buenos)|asociacion|jockey|sede |predio|hospital|camping|balneario|parador|refugio|cabana|estancia|complejo|" \
         "regaler|vivero|librer|museo|teatro|market\\b|mercado|gimnasio|combustible|almacen de pizz|open 25|zona franca|banca|\\bservicio"
AR_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(strip_accents(coalesce(brand,'') || ' | ' || trim(replace(coalesce(name[1],''), chr(160), ' ')))) txt, list_transform(coalesce(cuisine, []), lambda x: lower(strip_accents(trim(x)))) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{AR_CHAIN}') chain, regexp_matches(txt, '{AR_COFFEE}') coffee, regexp_matches(txt, '{AR_CAFE}') cafe, regexp_matches(txt, '{AR_NEVER}') never,
             regexp_matches(txt, '{AR_NOT}') other, list_has_any(cz, ['coffee_shop','coffee','cafe','cafeteria','cafetaria','cafe_de_especialidad']) coffee_cz,
             list_has_any(cz, ['pizza','italian_pizza','burger','grill','chicken','barbecue','steak_house','empanada','empanadas','pasta','noodles','noodle','italian','argentinian','regional','international','american','spanish',
                               'local','fish','seafood','sushi','asian','hot_dog','hotdog','fries','friture','diner','tapas','minutas','lunch','buffet','comida_preparada','mexican','japanese','arab','vegetarian','vegan']) meal,
             list_has_any(cz, ['ice_cream','tea','teahouse','bubble_tea','juice','sandwich','bagel','waffle','crepe','pancake','savory_pancakes','donut','chocolate','chocolates','churro','bakery','salad','wine','alcohol','beer','acai']) notcoffee FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (chain OR (NOT never AND NOT (list_has_any(cz, ['ice_cream','bubble_tea','teahouse']) AND NOT (cafe OR coffee_cz))
                                        AND (((coffee OR cafe OR coffee_cz) AND coalesce(shop,'') NOT IN ('convenience','kiosk','ice_cream'))
                                             OR coffee
                                             OR (NOT other AND NOT meal AND NOT notcoffee
                                                 AND coalesce(shop,'') NOT IN ('bakery','convenience','kiosk','ice_cream','tea','chocolate','confectionery','supermarket','car','mobile_phone','video_games','garden_centre','clothes','wine'))))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND coalesce(amenity,'') NOT IN ('restaurant','fast_food','bar','pub','ice_cream','cafe') AND NOT never)
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (NOT never AND NOT other AND NOT meal AND (coffee OR (coffee_cz AND NOT notcoffee))))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
"""
# UK and Ireland: amenity=cafe is mostly coffee shops, tea rooms and greasy spoons, so the US selection, with the local coffee
# chains for fast-food places. Pret A Manger counts (it is one of the big three or four coffee sellers on the high street);
# Greggs (a bakery), supermarket, garden-centre, IKEA and pub cafés don't (exclude_re / ignore_qids in the overrides).
UKIE_SELECT = americas_select("coffee|espresso|costa|starbucks|caff[eè] nero|pret a manger|\\bpret\\b|black sheep|esquires|muffin break|"
                              "tim hortons|joe & the juice|joe and the juice|insomnia|butlers|bewley|coffee angel|o''briens|puccino")

# South Korea: amenity=cafe is mostly coffee shops, but also study cafés, kids' cafés (indoor playgrounds), board-game, room
# and animal cafés, bingsu/dessert cafés and bubble tea (exclude_re). Fast food / restaurants count if they say coffee or are a coffee
# chain (Dunkin', Ediya…); not for "카페" alone, which restaurants use too (분식카페, snack bars).
KR_SELECT = JP_SELECT.replace("list_contains(cz,'coffee_shop')))\n  AND coalesce(shop,'')",
    "(list_contains(cz,'coffee_shop') OR regexp_matches(txt, 'coffee|espresso|커피|starbucks|스타벅스|dunkin|던킨|ediya|이디야|빽다방|투썸|twosome'))))\n  AND coalesce(shop,'')")
assert KR_SELECT != JP_SELECT

# Australia and New Zealand: amenity=cafe is mostly coffee shops (and brunch cafés), so the US selection, with the local coffee
# chains for fast-food places. Soul Origin counts (a food-and-coffee chain like Pret). Left out (exclude_re / ignore_qids):
# petrol-station coffee (7-Eleven, Ampol Foodary, Wild Bean, Z), bakeries (Bakers Delight, Brumby's, Banjo's, Hollywood Bakery),
# pie shops (Pie Face), doughnuts (Donut King), juice and acai bars (Boost, Cali Press), chocolate cafés (Max Brenner, Lindt),
# bubble tea and churros.
AUNZ_SELECT = americas_select("coffee|espresso|starbucks|gloria jean|coffee club|zarraffa|hudsons|michel''s|muffin break|jamaica blue|"
                              "\\bd[oô]me\\b|cibo|merlo|di bella|muzz buzz|soul origin|columbus|robert harris|esquires|mojo|altezano|"
                              "coffee culture|cotti|toby''s estate|mccaf[eé]|barista")

# Thailand: amenity=cafe is mostly coffee shops (plus bubble tea, Thai-tea stalls, bakeries and dessert cafés, dropped via exclude_re),
# so the US selection, with Thai coffee words and chains for fast-food places. Café Amazon (at PTT petrol stations) and Inthanin
# (Bangchak stations) count: they are the country's biggest coffee chains.
TH_SELECT = americas_select("coffee|espresso|กาแฟ|คอฟฟี่|starbucks|สตาร์บัคส์|amazon|อเมซอน|punthai|พันธุ์ไทย|black canyon|แบล็คแคนยอน|"
                            "inthanin|อินทนิล|doi chaang|ดอยช้าง|chao doi|ชาวดอย|wawee|วาวี|arabitia|d''oro|coffee club|dunkin|tom n toms|barista")

# Vietnam: amenity=cafe is mostly ordinary street cafés and coffee shops ("cà phê", also spelt cafe, café, caphe, cf), which count, but
# also milk tea and lemon tea (trà sữa, trà chanh), juice and smoothies (nước ép, sinh tố), dessert (chè, kem) and eateries (quán ăn,
# cơm, phở, bún, bánh mì…). A café with such a name is left out unless the name also says coffee, and so are karaoke, billiards and
# gaming places; one whose cuisine is only tea, dessert or food too. Matched twice, on the name with diacritics (chè = dessert, che =
# to cover; phở = noodles, phố = street; ga = station, gà = chicken) and without (many names are typed that way). "Giải khát"
# (refreshments) stalls sell coffee and count. Restaurants and fast food count if the name says coffee / cà phê ("cafe" alone is
# usually a restaurant for tourists) and nothing about food, or they are a coffee chain. Tea chains, internet cafés etc. are in exclude_re.
VN_COFFEE = "cof+e|\\bca ?phe\\b|caphe|\\bca fe\\b|\\bka ?phe|espresso|expresso|cappuc|capuc|barista|roaster|latte\\b|кофе"      # no diacritics
VN_CAFE = VN_COFFEE + "|caf+e|\\bkaf+[ei]|\\bcf\\b|\\bcfe|\\bcafs?\\b|кафе"
VN_CHAINS = "highlands|starbucks|trung nguyen|phuc long|katinat|ong bau|three o.?clock|viva (star|reserve|to go)|urban station|\\bmilano\\b|\\bguta\\b|dunkin|mccaf|arabica"
VN_NOT = " (trà|chá|chè|kem|bún|lẩu|ốc|m[ìỳ]|gà|bò|chay|bia|xôi|cháo|bếp|vịt|cơm|phở) |sữa (chua|đậu)|đá bào|tàu hủ|tào phớ|đậu (hủ|nành)|rau (má|câu)|sinh tố|nước (ép|mía|dừa|mát|đá)|bánh|" \
         "nướng|hải sản|hủ tiếu|ăn vặt|quán ăn|tiệm ăn|đồ ăn|ẩm thực|nhậu|căn tin|nhà hàng|nhà nghỉ|trường (tiểu|trung) học|thẩm mỹ|công ty|bất động sản|sàn gỗ|столов|пиц|ресторан|стейк|茶"
VN_NOT_A = "\\bteas?\\b|tea(house|room|pub|press|fox)|[a-z]tea\\b|\\b(may|cing|qing|min|zao|ma)(cha| cha)\\b|\\b(hong )?tra (sua|chanh|da|dao|tac|tien|hoa|cuc|quan|that|dau)\\b|\\bcha tra|boba|matcha|" \
           " che |ice ?cream|gelato|yogh?urt|dessert|bingsu|flan\\b|sua chua|soya|sinh to\\b|nuoc (ep|mia|dua)|juice|smoothie|\\bdonut|waffle|crepe|bakery|patisserie|cake|banh (mi|xeo|trang|canh|ngot)|" \
           "\\bcom (tam|ga|nieu|van phong|bac|binh dan)|\\bpho (bo|ga|24)\\b|\\bbun (bo|cha|rieu)|\\blau (de|bo|ga)\\b|hai san|\\bbo ne\\b|\\bbep\\b|quan an\\b|tiem an\\b|do an\\b|an vat|quan chay|nha hang|" \
           "restaurant|\\bfood|cuisine|canteen|kitchen|eatery|buffet|hot ?pot|grill|pizza|burger|\\bbbq\\b|steak|seafood|noodle|sushi|vegan|vegetarian|bubble|milk ?tea|karaoke|billiard|\\bbida|\\bbi a\\b|\\bbeer|" \
           "\\bbar\\b|\\bpub\\b|cocktail|massage|\\bspa\\b|hotel|hostel|homestay|gaming|\\bgames?\\b|\\bnet\\b|internet|cyber|e-?sport|pickleball"
VN_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, nfc_normalize(lower(coalesce(brand,'') || ' | ' || coalesce(name[1],''))) txt, coalesce(cuisine, []) cz FROM pois),
a AS (SELECT *, ' ' || regexp_replace(txt, '[^\\pL\\pN]+', ' ', 'g') || ' ' words, replace(strip_accents(txt), 'đ', 'd') plain FROM r),   -- RE2's \\b is ASCII-only
s AS (SELECT *, regexp_matches(plain, '{VN_COFFEE}') coffee, regexp_matches(plain, '{VN_CAFE}') cafe, regexp_matches(plain, '{VN_CHAINS}') chain,
             regexp_matches(words, '{VN_NOT}') OR regexp_matches(plain, '{VN_NOT_A}') other FROM a)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (cafe OR chain
                              OR (NOT other AND coalesce(shop,'') NOT IN ('beverages','tea','bakery')
                                  AND (list_contains(cz,'coffee_shop') OR len(cz) = 0 OR list_has_any(cz, ['coffee','cafe'])))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (coffee AND NOT other))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience')
  AND NOT regexp_matches(txt || ' | ' || plain, ?)
"""

# Philippines: amenity=cafe is mostly coffee shops, but also milk tea shops (on every corner, often with tea puns: "Serendipitea"),
# carinderias, canteens and other eateries, and internet cafés (pisonet). Like Taiwan, a café whose name says tea, or whose cuisine
# is tea / bubble tea or Filipino food, is left out unless it also says coffee; tea brands without such a word, eateries and internet
# cafés are in exclude_re. Fast food and restaurants count if they say coffee or are a coffee chain. Dunkin' counts (as in the US
# and Korea), and so does J.CO Donuts & Coffee; Krispy Kreme, bakeries (Café France, Red Ribbon, Goldilocks), convenience-store and
# petrol-station coffee don't.
PH_COFFEE = "coffee|\\bcof|kof+i|kop+i|kape|espresso|latte\\b|brew|barista|starbucks|dunkin|\\bbo''s|tim hortons|seattle''s best|" \
            "but first|\\bzus\\b|figaro|j\\.? ?co\\b|highlands coffee|toby''s|tomoro|tom n toms|mccaf[eé]|don mac+h?iato"
PH_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{PH_COFFEE}') coffee FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR (NOT list_has_any(cz, ['bubble_tea','milk_tea','tea','ice_cream','juice'])
                                         AND (list_contains(cz,'coffee_shop') OR NOT list_has_any(cz, ['filipino','regional','chicken','barbecue','noodle','burger','pizza']))
                                         AND coalesce(shop,'') NOT IN ('beverages','tea')
                                         AND NOT regexp_matches(txt, '\\btea|tea\\b|\\bcha\\b|milk ?tea|bubble|boba|pearl|naicha'))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (list_contains(cz,'coffee_shop') OR coffee)))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience')
  AND NOT regexp_matches(txt, ?)
"""

# Malaysia: amenity=cafe is mostly coffee shops, but also bubble tea and milk tea (Tealive, Chagee, Mixue…), dessert and bingsu
# cafés, kopitiams and other eateries. "Kopitiam" / "kedai kopi" / 茶室 literally mean "coffee shop": a café with such a name is a
# traditional coffee shop and counts (and so do kopitiam chains such as OldTown White Coffee anywhere). Other cafés are left out if
# the name says tea, dessert, juice etc. or it looks like an eatery (restoran, warung, kantin, nasi…, or a food cuisine without
# coffee_shop), unless the name also says coffee / kopi. Fast food and restaurants count only if the name says coffee or kopi
# beyond the generic "kopitiam" (Malaysian restaurants tagged cuisine=coffee_shop are mostly kopitiam eateries) or they are a
# coffee chain (Dunkin', J.CO, Big Apple Donuts & Coffee, Hometown Hainan Coffee). Secret Recipe (cakes and meals), Krispy Kreme,
# bakeries, convenience-store and petrol-station coffee (deli2go, Mesra) are left out via exclude_re.
MY_KOPITIAM = "kopi ?tia[mn]|kedai kopi|warung kopi|茶室|茶餐|咖啡店|咖啡室|coffee ?shop"
MY_COFFEE = "coffee|\\bkof+[iy]|\\bkop+[iy]|ngopi|kahwa|c[aà] ?ph[eê]|espresso|latte\\b|barista|咖啡|珈琲|starbucks|\\bzus\\b|" \
            "luckin|cotti|tomoro|kenangan|bask bear|old ?town white|pak hailam|hailam kopi|richiamo|\\bhwc\\b|tim hortons|arabica|dunkin|j\\.? ?co\\b|" \
            "big apple|mccaf[eé]|gloria jean|o''briens|\\bcosta\\b|\\bd[oô]me\\b"
MY_EATERY = "restoran|restaurant|warung|gerai|kantin|canteen|kafeteria|cafeteria|cafetería|dewan makan|medan selera|food ?court|" \
            "kedai makan|nasi|\\bmee\\b|mee ?sup|\\bmi\\b|bihun|kuey ?teow|koay ?teow|laksa|porridge|bubur|roti canai|capati|chapati|" \
            "tosai|thosai|satay|\\bsate\\b|seafood|ikan bakar|\\bbbq\\b|steamboat|burger|pizza|sushi|ramen|claypot|tom ?yam|bak kut teh|" \
            "dim sum|chicken rice|noodle|udang|ikan|ketam|\\bcrab\\b|ayam|daging|lontong|briyani|biryani|mamak|koperasi|grocery|mart\\b|饭|面|粥|菜|肉"
MY_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois),
s AS (SELECT *, regexp_matches(regexp_replace(txt, '{MY_KOPITIAM}', '', 'g'), '{MY_COFFEE}') coffee,
             regexp_matches(txt, '{MY_KOPITIAM}') kopitiam FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR kopitiam
                              OR (NOT list_has_any(cz, ['bubble_tea','milk_tea','tea','ice_cream','juice','dessert','frozen_yogurt'])
                                  AND (list_contains(cz,'coffee_shop') OR NOT list_has_any(cz, ['malaysian','chinese','regional','local','indian','mamak',
                                       'noodle','chicken','seafood','thai','japanese','korean','burger','pizza','asian','nasi_lemak','rice','halal']))
                                  AND coalesce(shop,'') NOT IN ('beverages','tea')
                                  AND NOT regexp_matches(txt, '\\btea\\b|tea$|\\bteh\\b|\\bcha\\b|milk ?tea|bubble|boba|dessert|bingsu|cendol|ais kacang|tong sui|糖水|茶|奶|冰|\\b(?:{MY_EATERY})'))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND coffee))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience')
  AND NOT regexp_matches(txt, ?)
"""

# Singapore: like Malaysia, with two differences. "Coffee shop", "coffeeshop" and "kopitiam" are also what Singaporeans call an eating
# house of hawker stalls, so a restaurant or fast-food place with only such a name (or "coffee house", a hotel restaurant) doesn't
# count; one mapped as amenity=cafe does, unless it looks like an eatery. The kaya-toast-and-kopi chains (Ya Kun, Toast Box, Killiney,
# Fun Toast, Heavenly Wang…) count wherever they're mapped, like Malaysia's kopitiam chains. Hawker centres, food courts and their
# operators (Kopitiam, Koufu, Foodfare…) are left out via exclude_re.
SG_COFFEE = MY_COFFEE + "|ya ?kun|toast ?box|killiney|fun ?toast|heavenly wang|kaffe ?& ?toast|bacha\\b|\\btcc\\b"
SG_KOPITIAM = MY_KOPITIAM + "|coffee ?house"
SG_SELECT = MY_SELECT.replace(MY_COFFEE, SG_COFFEE).replace(MY_KOPITIAM, SG_KOPITIAM)

# Indonesia: like Malaysia. A warkop (warung kopi), kedai kopi or kopitiam is a coffee stall or coffee shop, so a café with such a name counts
# (one mapped as a restaurant or fast food only if the name also says coffee beyond that). "Kedai" alone is just "little shop" and
# "cafe & resto" just a café, so they don't count against a place; a warung without kopi, an angkringan / wedangan (rice-and-snack cart),
# burjo / warmindo (instant-noodle stall), rumah makan, bakso, seblak etc. is an eatery, and es / jus / susu / jamu / wedang drinks stalls
# aren't coffee either. Point Coffee (the counter inside Indomaret) and Bean Spot (Alfamart's) are convenience-store coffee, left out
# via exclude_re like CITY CAFE in Taiwan; so are Warunk Upnormal (noodles) and internet cafés (warnet).
ID_KOPITIAM = MY_KOPITIAM + "|warkop|waroeng kopi|warung kupi|kedai kupi|kede kopi"
ID_COFFEE = MY_COFFEE + "|\\bcof+e+\\b|\\bcof+ie|kof+ie|\\bkup[iy]\\b|ko+pie?\\b|roastery|janji jiwa|kenangan|excelso|biggby|maxx cof|black canyon|djournal"
ID_EATERY = MY_EATERY + "|wa+r(u|oe)n[gk]|angkring|wedang|burjo|warmindo|indomie|mie\\b|rumah makan|rm\\b|lalap|bakso|baso\\b|bakmi|soto\\b|sop\\b|" \
            "seblak|geprek|pecel|penyet|gado|rujak|rawon|gudeg|pempek|siomay|batagor|martabak|terang bulan|ketoprak|pujasera|bebek|lele\\b|sambal|tahu\\b|" \
            "gorengan|pisang|donat|roti\\b|kue\\b|es\\b|jus\\b|susu\\b|bandrek|jamu\\b|jahe\\b|kelapa muda|degan\\b|dawet|duren|sarapan|jajanan|kuliner|" \
            "kebab|sosis|dim ?sum|steak|shabu|katering|catering|toko\\b|sembako|tempat umum|pancong"
ID_SELECT = MY_SELECT.replace(MY_COFFEE, ID_COFFEE).replace(MY_KOPITIAM, ID_KOPITIAM).replace(MY_EATERY, ID_EATERY) \
    .replace("['malaysian',", "['indonesian','javanese','sundanese','balinese','padang','daerahregional','friture','fish','noodles','steak_house','malaysian',") \
    .replace('brand, "brand:wikidata" AS qid', "CASE WHEN wrong_tag THEN NULL ELSE brand END AS brand, CASE WHEN wrong_tag THEN NULL ELSE \"brand:wikidata\" END AS qid") \
    .replace("kopitiam FROM r)", "kopitiam, regexp_matches(txt, 'kedai maccina|pace papua') wrong_tag FROM r)")   # independents tagged as Coffee Bean
assert all(x in ID_SELECT for x in (ID_COFFEE, ID_KOPITIAM, ID_EATERY, "'indonesian'", "wrong_tag THEN", "wrong_tag FROM"))

# Taiwan: amenity=cafe is mostly coffee shops, but also the hand-shaken tea / bubble tea shops that are on every corner (50 Lan,
# CoCo, Ching Shin…), breakfast shops, shaved-ice and dessert places. Places whose name says tea (茶, "tea"), juice, ice, breakfast
# etc. are left out unless it also says coffee; tea brands without such a word are in exclude_re. amenity=cafe + shop=beverages
# (drink stands) only counts if it says coffee. Fast food, restaurants and bakeries count if they say coffee or are a coffee chain
# (85°C, a bakery-café chain, is one of the big three coffee sellers). Convenience-store coffee (7-Eleven's CITY CAFE / Café!N,
# FamilyMart's Let's Café) is left out, like petrol-station coffee elsewhere.
TW_COFFEE = "咖啡|珈琲|coffee|caf[eé]|espresso|kaff?ee|barista|starbucks|星巴克|85度|85°|louisa|路易莎|cama|伯朗|mr\\.? ?brown|丹堤|dante|怡客|ikari|西雅圖|客美多|komeda|多那之|donutes"
TW_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{TW_COFFEE}') coffee FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR (NOT list_has_any(cz, ['bubble_tea','tea','ice_cream','juice','breakfast','dessert','shaved_ice'])
                                         AND coalesce(shop,'') NOT IN ('beverages','tea')
                                         AND NOT regexp_matches(txt, '茶|\\btea\\b|tea$|bubble|boba|珍珠|手搖|飲料|飲品|果汁|juice|冰|早餐|breakfast|漢堡|豆花|芋圓|仙草|甜湯|鬆餅|甜甜圈|donut|doughnut'))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (list_contains(cz,'coffee_shop') OR coffee))
    OR (coalesce(shop,'') IN ('bakery','pastry') AND regexp_matches(txt, '85度|85°|85c|多那之|donutes')))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience')
  AND NOT regexp_matches(txt, ?)
"""

# Mainland China: more than a third of amenity=cafe isn't a coffee shop, mostly hand-shaken tea and bubble tea (Mixue, Heytea, Chagee, Nayuki, ChaPanda, Guming...). A café
# is left out if its name says tea, milk tea, juice, ice, dessert, bakery or food, or its cuisine is one of those, unless it also says coffee
# (咖啡, 咖, coffee, café) or is a coffee chain; tea brands without such a word, and internet (网咖), cat and board-game cafés, are in
# exclude_re. Unnamed cafés count, as elsewhere. Restaurants, fast food, bars and bakeries count only as coffee chains (Shanghai and Beijing
# branches are often mapped as restaurants) or, for restaurants and fast food, if the name says coffee and nothing about food or drink.
CN_CHAIN = "星巴克|starbucks|瑞幸|luckin|库迪|cotti|幸运咖|lucky ?cup|挪瓦|nowwa|manner|\\bm ?stand|咖世家|\\bcosta\\b|tims|tim ?hortons|天好咖啡|太平洋咖啡|pacific ?coffee|" \
           "皮爷|peet|% ?arabica|seesaw|肯悦|\\bk ?coffee|85 ?度 ?c|85 ?°|85c|\\bwagas\\b|mccaf[eé]|麦咖啡|blue ?bottle|grid ?coffee|比星|唐恩都乐|dunkin|" \
           "algebraist|代数学家|一尺花园|上岛咖啡|两岸咖啡|名典咖啡|迪欧咖啡|maan ?coffee"
CN_COFFEE = CN_CHAIN + "|咖啡|咖[^喱利]|咖$|珈琲|cof+e|cof+i|caf+[eé]|caffè|espresso|barista|roaster|latte|kaff?ee|кофе|커피|카페"
CN_STRICT = "咖啡|咖吧|珈琲|cof+e+|espresso|roaster"          # for restaurants: "cafe" alone is usually a restaurant
CN_NOT = "茶|\\bteas?\\b|[a-z]tea\\b|\\btea ?(house|room|bar)|2tea|teabucks|\\bcha\\b|奶|乳|柠檬|檸檬|lemon|果汁|鲜果|水果|juice|smoothie|饮|飲|冰|雪|\\bice\\b|gelato|甜|糖|仙草|豆花|豆浆|双皮|芋圆|酸奶|yogh?urt|dessert|bubble|boba|matcha|抹茶|" \
         "蛋糕|面包|麵包|烘焙|西饼|饼|糕|bakery|cake|\\bbread|餐|饭|飯|面馆|拉面|面庄|米线|米粉|粉店|火锅|烧烤|烤|小吃|包子|馒头|饺|寿司|壽司|披萨|砂锅|锅|煲|豆腐|熏酱|海鲜|川味|香辣|厨|馄饨|粥|汤|串|鸡|鸭|鱼|虾|肉|牛|羊|菜|食|酒|" \
         "restaurant|\\bfoods?\\b|noodle|pizza|burger|kitchen|\\bbar\\b|\\bpub\\b|bistro|\\bbbq\\b|grill|seafood|vegan|muslim|лапш|столов|шашл|ресторан|пельмен|чифан|кафе|малатан|пекарн|пиц|" \
         "patisserie|boulangerie|\\bbagel|taproom|malatan|bibimbap|cookie|steak|\\bbakers?\\b|braised|eatery|canteen|canyin|cuisine|d[ai]+ry queen|jazz club|cigar|бургер|пивн|йогурт|утка|шведск|西点|菓子|东南亚|米行|\\bspa\\b|vape|" \
         "网吧|棋牌|桌球|台球|健身|足浴|足道|宾馆|酒店|民宿|客栈|公寓|会所|会馆|公司|超市|便利|小区|公园|广场|大厦|花园$|식당|" \
         "电信|移动|联通|营业厅|圆通|速递|快递|充值|出租|售楼|接待|学院|号楼|驾校|琴行|装饰|饰|造型|美容|电动车|机车|服务中心|服务站|居民委|管理处|养老院|图书馆|自习|安全局|国安局|热力"
CN_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{CN_COFFEE}') coffee, regexp_matches(txt, '{CN_CHAIN}') chain, regexp_matches(txt, '{CN_STRICT}') strictly, regexp_matches(txt, '{CN_NOT}') other FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR (NOT other AND coalesce(shop,'') NOT IN ('beverages','tea','bakery','confectionery')
                                         AND (len(cz) = 0 OR list_has_any(cz, ['coffee_shop','coffee','cafe'])))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (strictly AND NOT other)))
    OR ((amenity IN ('bar','pub') OR shop IN ('bakery','pastry','beverages')) AND chain))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience')
  AND NOT regexp_matches(txt, ?)
"""

# India: amenity=cafe covers coffee shops and cafés, but also tea stalls (chai, tapri, chayakkada), juice, lassi and milk booths, bakeries, sweet shops,
# canteens and eateries ("hotel" means a restaurant). A café is left out if its name says one of those or a food, or its cuisine is one, unless it
# also says coffee (or kaapi, or coffee in an Indian script) or is a coffee chain; "cafe" itself doesn't settle it, but "X Cafe & Restaurant" is just a
# café. Unnamed cafés count, as elsewhere. Restaurants and fast food count only as coffee chains (Indian Coffee House is mostly mapped as a
# restaurant) or if the name says coffee and nothing about food. Tea chains (Chai Point, Chaayos, Chai Sutta Bar...), internet cafés ("cyber cafe"),
# hookah lounges, petrol-station cafés and coffee vending machines are out via exclude_re. (\b is ASCII-only here.)
IN_CHAIN = "starbucks|\\bccd\\b|caf+[eé]e? +cof+ee? +day|(^|\\| )cof+ee? ?day( |$)|barista lavazza|(^|\\| )barista( caf[eé]| coffee|$)|\\bcosta( coffee| caf[eé]|$)|tim hortons|blue tokai|third wave|" \
           "dunkin|mccaf[eé]|nescaf[eé]|gloria jean|coffee bean (&|and) tea|ind(ia|ai)n? cof+ee? ?house|araku|hatti (kaa?p+i|coffee)|\\bcafe durga\\b|कॅफे दुर्गा"
IN_COFFEE = IN_CHAIN + "|cof+e|cof+i|cofy|\\bkaa?p+[iy]\\b|kaapi|kof+e+|kaff?ee?\\b|kahve|espresso|latte\\b|barista|roaster|coffea|कॉफ|कॉफ़|कॅाफ|कोफी|காபி|காஃபி|காப்பி|ಕಾಫಿ|ಕಾಪಿ|കോഫി|കാപ്പി|కాఫీ|কফি|কॉফি|કોફી|ਕੌਫੀ|କଫି"
IN_CAFE = "caf+[eé]|कैफे|कैफ़े|कॅफे|கஃபே|ಕೆಫೆ|കഫേ|కేఫ్|ক্যাফে"
IN_TEA = "\\btea([^mk]|$)|[a-z]tea\\b|\\btee stall|chai([^tn]|$)|\\bcha+[iy]?a?\\b|chaha|chaya|theneer|teneer|\\btap+a?ri|sutta|lipton|\\bkulhad|चाय|चहा|चाहा|टी |டீ|தேநீர்|ಟೀ|ಚಹಾ|ಚಾಯ್|ചായ|ടീ|టీ|చాయ్|ছা|চা |ચા |ਚਾਹ|چائے"
IN_NOT = IN_TEA + "|juice|jucie|\\bjoos|lassi|shake|smoothie|sugar ?cane|shar?bat|sherbet|\\bsoda|cool ?bar|cool ?(drink|point|corner|land|spot|zone)|cold ?drink|coconut|\\bmilk|milma|aavin|amul|nandini|dairy|doodh|jigar ?thanda|" \
         "ice[ -]?cream|gelat|kulfi|falooda|faluda|frozen|dessert|waffle|wafle|pancake|\\bcakes?|cup ?cake|pastr|patisserie|chocola|cookie|dough?nut|\\bdonut|brownie|sweet|mithai|" \
         "baker|bac?k+[ea]ry|creamery|part?iss|kwality|\\bfruits?\\b|misthan|\\bhotal|\\bbh?ajj?i|sh?arbath?|mishta|bakes?\\b|bakehouse|baking|\\bbread|confection|\\bhotel|\\bmess\\b|canteen|cafeter|dhaba|bha[vw]an|bhoj|tiff[ie]n|darshini|upa?har|udupi|\\bdos+a|idli|idly|\\bvada|\\bpav\\b|misal|\\bpoha|thali|bir[iy]+ani|meals|kitchen|rasoi|khana|" \
         "\\bfoods?|snack|nasta|nashta|chaat|\\bchat\\b|samosa|kachori|\\bmomos?|maggie?\\b|noodle|chinese|pizza|burger|sandwich|\\brolls?\\b|frank(ie|y)|shawarma|k[ea]+bab|tandoor|chicken|mutton|\\bfish|sea ?food|\\beggs?\\b|omelet|parath|\\broti|soup|salad|grill|" \
         "\\bbbq|barbe|eatery|eateries|diner|dine|tadka|masala|cuisine|catering|\\bbar\\b|\\bpubs?\\b|brewery|\\bbeer|wine|kirana|general store|stores?\\b|\\bmart\\b|super ?market|\\bpaa?n\\b|cigar|tobacco|kudumba|" \
         "chips\\b|patties|thattu ?kada|\\bpohe|pani ?puri|golgappa|breakfast|thando+r|juicy|juise|sanack|choco|\\bice\\b|\\bcamp|travels|\\btours|\\bltd|limited|\\bcsc\\b|\\bonline|complex|होटल|ढाबा|बेकरी|बेकर्स|जूस|रस|मिठाई|भोजन|नाश्ता|वडा|மெஸ்|ஹோட்டல்|பேக்கரி|உணவ|ಹೋಟೆಲ್|ಬೇಕರಿ|ಉಪಹಾರ|ഹോട്ടൽ|ബേക്കറി|കൂൾ|హోటల్|బేకరీ|টি |হোটেল|মিষ্টি"
IN_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, list_transform(coalesce(cuisine, []), lambda x: lower(trim(x))) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{IN_CHAIN}') chain, regexp_matches(txt, '{IN_COFFEE}') coffee, regexp_matches(txt, '{IN_CAFE}') cafe, regexp_matches(regexp_replace(txt, 'cof+ee? ?bar', 'coffee', 'g'), '{IN_NOT}') other FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR ((list_contains(cz,'coffee_shop') OR NOT list_has_any(cz, ['bubble_tea','milk_tea','tea','tea_shop','chai','ice_cream','juice',
                                              'fruit_juice','dessert','cake','waffle','frozen_yogurt','chocolate','indian','south_indian','north_indian','regional','local','chinese','biryani','kebab',
                                              'pizza','burger','chicken','noodle','momo','fast_food','breakfast','asian','thai','korean','japanese','snack','snacks','vegetarian']))
                                         AND coalesce(shop,'') NOT IN ('beverages','tea','bakery','pastry','confectionery','chocolate','sweets','dairy','tobacco')
                                         AND NOT other AND NOT (regexp_matches(txt, 'rest[ao]+u?r[ae]+nt|\\brest[ao]o?\\b|\\brestro|रेस्ट') AND NOT cafe))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND (coffee OR NOT other))
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (coffee AND NOT other AND NOT regexp_matches(txt, 'rest[ao]+u?r[ae]+nt|\\brest[ao]o?\\b')))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience','supermarket')
  AND NOT regexp_matches(txt, ?)
"""

# Turkey: amenity=cafe covers coffee shops and cafés, but also tea houses and men's clubs (kıraathane, kahvehane, çay evi, çay ocağı), tea gardens (çay bahçesi),
# eateries (lokanta, kebap, pide, börek, breakfast places), bakeries and patisseries (fırın, pastane, simit), desserts and ice cream, nargile lounges and
# game halls. "Kahve" is coffee, but a kahvehane or a village's köy kahvesi is a tea house where men play cards: those don't count, nor does a place just
# called "Kahve" or "Kahvesi" (compare Singapore's eating houses called "Coffee Shop"). Any other "X Kahvesi", "Kahve Evi" or "Kahvecisi" does. A café whose name
# says one of those things, or whose cuisine is one, is left out unless it also says coffee or is a coffee chain; "cafe" / "kafe" outweighs only restaurant,
# bar, bistro, lounge, and the cuisines that say little (turkish, regional, breakfast...). Unnamed cafés count, as elsewhere. Restaurants and fast food count as coffee chains, or if the name says coffee and nothing else.
# Matched on the name in plain ASCII letters (İ, I, ı -> i; ç -> c...), so that \b works and both spellings match.
TR_CHAIN = "starbucks|kahve dunyasi|espresso ?lab|gloria jean|caff?e nero|caribou|\\bcoffy\\b|kahve diyari|kahve deryasi|arabica|tchibo|mackbear|mikel coffee|kronotrop|coffee department|" \
           "\\bcosta coffee|(^|\\| )costa$|mccafe|dunkin|robert.?s coffee|kocatepe kahve|gonul kahvesi|viyana kahvesi|kahve duragi|juan valdez|tim hortons|caffe pascucci|segafredo|\\bdozze\\b|(^|\\| )moc\\b|beltur|on on kafe|pablo artisan|schiller"
TR_TEAHOUSE = "k[iy]ra+t+h?ane|kiraat|kahve ?h?ane|koy(u|un|umuz|umun)? ?kahve|koyu.{0,12} kahvesi|mahalle(si|miz)? ?kahve|muhtar|emekli|sehit|(berber|bakkal|marangoz|sofor|esnaf|avci|balikci|polis|vakif|taraftar|[a-z]+tasli)(lar|ler)? kahve|dernek|dernegi|\\blokal|kulub|vakfi|kooperatif|" \
              "\\b[cç]ay ?(evi|ocag|bahce|salon|hane|kahve)|^ \\| (kahve|kahvesi|kahveci|kahveler)$|kahve,? ?cay|cay,? ?(ve )?kahve"
TR_COFFEE = "cof+e|cof+i|cofy|cafein|kof+i|espresso|expresso|barista|roast|kavurma kahve|\\bbrew|\\blatte\\b|\\bmoc+h?a|\\bmokka|cappuc|kaf+e+\\b|kahve|presso\\b|telve\\b|specialty|3rd wave|third wave|кофе|" + TR_CHAIN
TR_STRICT = "cof+e|espresso|barista|roaster|" + TR_CHAIN
TR_CAFE = "caf+e|kaf+e|кафе"
TR_NOT = "\\bcay|cayevi|\\bteas?\\b|tea ?(house|room)|[a-z]tea\\b|bubble|demlik|semaver|nargile|hooka|shisha|sisha|huqqa|" \
         "lokanta|lokantasi|kebap|kebab|\\bpide|pideci|borek|kahvalti|breakfast|doner\\b|donerci|kofte|corba|mangal|ocakbasi|balik|\\bfish|\\bet\\b|tavuk|pilic|chicken|pilav|manti\\b|gozleme|\\btost|durum\\b|durumcu|lahmacun|" \
         "tantuni|kokorec|kumpir|burger|pizza|iskender|izgara|\\bgrill|sofra|yemek|mutfa[kg]|kitchen|steak|sushi|makarna|noodle|sandwic|sandvic|ciger|midye|komagene|cigkofte|ayran|vejet|" \
         "\\bfirin|firini|karafirin|ekme[kg]|\\bunlu[a-z]* ma|simi[td]|\\busta(nin|si)?\\b|usta.?nin|pasta ?ev|pogaca|baker|bakes\\b|\\bpasta\\b|pastan|pastah|pastac|patis|boulang|" \
         "tatli|dondurma|ice ?cream|gelat|waffle|baklava|kunefe|muhalleb|helva|profiterol|kadayif|cikolata|chocola|choco|ekler|sutis\\b|\\bsutlu|dessert|sweet|\\bcakes?\\b|cookie|donut|lokma|\\bboza|churros|crepe|pancake|magnolia|serbet|" \
         "meyve su|\\bjuice|smoothie|vitamin|" \
         "playstation|\\bps ?[345]?\\b|\\boyun|okey|bilardo|langirt|\\bgam(e|es|ing|er)\\b|internet|\\bnet\\b|e-?spor|ganyan|iddaa|bowling|karaoke|" \
         "kantin|canteen|kafeterya|cafeter|sosyal tesis|\\btesis|ogretmen ?evi|polis ?evi|belediyesi|dugun|\\bnikah|\\botel|hotel|pansiyon|hostel|kamp(ing)?\\b|camping|bungalov|\\bmarket|\\bbufe|supermarket|tekel|kitabevi|kirtasiye|" \
         "\\bcocuk|\\bkids|anaokul|\\bkedi|\\bpet\\b|petrol|benzin|\\bopet\\b|\\bshell\\b|kuafor|emlak|eczane|\\bcami|\\btaksi\\b|insaat|muhendis|\\btic\\b|\\bltd|kutuphane|hamam|\\bspa\\b|\\bgym\\b|hali ?saha"
TR_SOFT = "restoran|restaura|restorant|\\bresto|\\bbar\\b|\\bpub\\b|\\bbeer|\\bbira|meyhane|sarap|\\bwine|lounge|bistro|\\bbeach|\\bplaj|\\bclub\\b|\\bfoods?\\b"
TR_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt0, list_transform(coalesce(cuisine, []), lambda x: lower(trim(x))) cz FROM pois),
a AS (SELECT *, lower(strip_accents(translate(coalesce(brand,'') || ' | ' || trim(coalesce(name[1],'')), 'ıİI', 'iii'))) txt FROM r),
s AS (SELECT *, regexp_matches(txt, '{TR_CHAIN}') chain, regexp_matches(txt, '{TR_STRICT}') strictly, regexp_matches(txt, '{TR_COFFEE}') coffee0, regexp_matches(txt, '{TR_TEAHOUSE}') teahouse,
             regexp_matches(txt, '{TR_CAFE}') cafe, regexp_matches(txt, '{TR_NOT}') other, regexp_matches(txt, '{TR_SOFT}') soft FROM a),
c AS (SELECT *, chain OR strictly OR (coffee0 AND NOT teahouse) coffee FROM s)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM c
WHERE ((amenity = 'cafe' AND (coffee OR ((list_has_any(cz, ['coffee_shop','coffee','kahve']) OR NOT list_has_any(cz, ['bubble_tea','tea','çay','ice_cream','juice','dessert','tatlı','cake',
                                              'pastry','bakery','waffle','frozen_yogurt','chocolate','pancake','crepe','donut','baklava','börek','simit','bagel','kebab','köfte',
                                              'pizza','italian_pizza','burger','chicken','fast_food','seafood','fish','grill','barbecue','steak_house','friture','fries',
                                              'salad','soup','noodle','asian','sausage','hot_dog','hotdog','fish_and_chips','savory_pancakes','mexican','fine_dining','meat'])
                                              AND NOT (list_has_any(cz, ['turkish','regional','local','tost','toast','sandwich','pasta','italian','breakfast','kahvaltı','mediterranean','international','american','diner'])
                                                       AND NOT cafe))
                                         AND coalesce(shop,'') NOT IN ('beverages','tea','bakery','pastry','patisserie','confectionery','chocolate','alcohol','lottery')
                                         AND NOT teahouse AND NOT other AND NOT (soft AND NOT cafe))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND NOT teahouse)
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (strictly AND NOT other AND NOT soft))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience','supermarket')
  AND NOT regexp_matches(txt, ?)
"""

# South Africa: amenity=cafe is mostly coffee shops and brunch cafés, but "cafe" (or "kafee") is also the old word for a corner shop that sells
# bread, airtime and takeaways, and OSM has some of those as cafés, along with farm stalls (padstal), tea gardens, bakeries, bubble tea and sweets. So a
# café counts unless its name (ZA_NOT) or cuisine says it is one of these and neither says coffee ("Farmstall Coffee Shop" counts); plain "Corner Cafe"
# and "… Cafe & Take Away" don't. Restaurants and fast food count if they are a coffee-led chain (ZA_CHAIN: above all Mugg & Bean, a quarter of whose branches
# are mapped as restaurants), say coffee and nothing about food, or have coffee_shop as a cuisine without a meal. Other café-named restaurants don't.
# Chains that aren't coffee shops (Tashas, News Cafe, Kauai, Nü, Vovo Telo, WCafe, Wild Bean...) are in exclude_re. Matched on the name without accents.
ZA_CHAIN = "\\bmugg?s? ?(&|and|.?n.?) ?bean|bootlegger.?s? (coffee|durb|rand)|\\bvid[ae] [ae] ? ?caff?e|seattle coffee|\\bplato coffee|torrador|starbucks|dunkin|mccafe|motherland coffee|" \
           "house of coffees|wiesenhof|\\bfego\\b|(^|\\| )dulce( cafe)?$|the daily( coffee|$)|\\bxpresso|gloria jean|\\bcosta( coffee|$)|second cup|father coffee"
ZA_COFFEE = "cof+e|coffe|kof+ie|kof+e+|kaffee|kaf+eine|caf+eine|\\besp?resso|expresso|presso\\b|barista|coffea|\\blatte\\b|cortado|cappuc+ino|\\bbrew(s|ed)?\\b|\\bbeans?\\b|" + ZA_CHAIN
ZA_STRICT = "cof+e|kof+ie|kaffee|espresso|barista|" + ZA_CHAIN
ZA_NOT = "baker|bakkery|bakkerij|bakehouse|patisser|boulang|croissant|\\bcakes?\\b|cooki|\\bsweet|chocol|cinnebon|cinnabon|donut|doughnut|ice ?cream|gelat|froz|yogh?urt|waffle|pancake|scone|dessert|" \
         "\\bjuice|smoothie|\\bteas?\\b|tea ?(garden|room|house|shop|cafe)|teetuin|chapatea|karak|\\bchai|matcha|" \
         "padstal|padstall|farm ?stal|toeriste ?stal|farm ?shop|farmers? market|trading post|butcher|biltong|spaza|tuck ?shop|super ?mark|super ?save|big save|mini ?mark|\\bstore\\b|\\bcash\\b|coke spons|" \
         "(corner|cnr|coner) cafe$|take ?-?aways?|take ?-?out|fast ?food|\\bfish|\\bchips\\b|\\bpies?\\b|pizza|burger|\\bkota\\b|vetkoek|sushi|braai|bagels?\\b|sandwich|\\bmilk ?bar|milkshake|\\bgrill|restaura|" \
         "\\bbar( |$)|\\bpub\\b|tavern|canteen|cafeteria|kantien|hotel|guest ?house|hostel|\\bsalon\\b|\\bspa\\b|wellness|canna|motorcycle|furniture|field office|information|info hub|permanently closed|\\bspares\\b|\\bengen\\b|info cafe|muz sal|\\bcats?\\b"
ZA_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(strip_accents(coalesce(brand,'') || ' | ' || trim(coalesce(name[1],'')))) txt, list_transform(coalesce(cuisine, []), lambda x: lower(trim(x))) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{ZA_CHAIN}') chain, regexp_matches(txt, '{ZA_COFFEE}') coffee, regexp_matches(txt, '{ZA_STRICT}') strictly, regexp_matches(txt, '{ZA_NOT}') other,
             list_has_any(cz, ['coffee_shop','coffee','coffee_shop,_light meals']) coffee_cz,
             list_has_any(cz, ['pizza','burger','grill','chicken','sushi','steak_house','barbecue','fish_and_chips','seafood','fish','curry','indian','italian','japanese','mexican','fine_dining','african','pasta','buffet']) meal FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (chain OR ((coffee OR coffee_cz) AND NOT list_contains(cz,'bubble_tea'))
                              OR (NOT other AND NOT meal AND NOT list_has_any(cz, ['bubble_tea','tea','ice_cream','sorbet','juice','smoothie','dessert','cake','waffle','pancake','bakery','german_bakery',
                                                                                   'bagel','sandwich','health_food','frozen_yogurt','chocolate','donut','pies_and_coffee'])
                                  AND coalesce(shop,'') NOT IN ('bakery','convenience','supermarket','farm','biltong','butcher','tea','confectionery','furniture','sports'))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND coalesce(amenity,'') NOT IN ('restaurant','fast_food','bar','pub'))
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (NOT other AND NOT meal AND (strictly OR coffee_cz)))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
"""

# Germany: amenity=cafe is mostly real cafés: coffee shops and the traditional Café-Konditorei (coffee and cake: kept, that is the
# German café), but also bakery cafés, Eiscafés (ice-cream parlours), shisha lounges, internet cafés, canteens (Cafeteria) and
# café-restaurants. Left out: ice cream (cuisine ice_cream without coffee_shop/cake, or an Eiscafé / Gelateria name, or one of the
# stock Eiscafé names: Venezia, Cortina, Dolomiti…); bakeries, i.e. amenity=cafe + shop=bakery unless the name says Café /
# Konditorei / coffee and not Bäckerei, Backstube etc., and every branch of a bakery chain, found from the data: a brand or brand
# id of which at least 30% of all its POIs in Germany are shop=bakery (Der Beck, Junge, Kamps, BackWerk, Steinecke…); cafés whose
# cuisine is only food (pizza, kebab, burger, Asian…); the rest via exclude_re. Fast food and restaurants count only if the name says
# coffee/Kaffee/espresso or they are a coffee chain (Dunkin', Starbucks…): restaurants tagged cuisine=coffee_shop are mostly
# café-restaurants. Tchibo (shop=coffee: coffee roaster's shops, most with a coffee bar) counts, as shop=coffee does everywhere.
DE_COFFEE = "coffee|kaff?ee|espresso|barista|r[oö]st(erei|werk|haus|bar)|starbucks|dunkin|tchibo|segafredo|mccaf[eé]|coffee fellows|" \
            "einstein kaffee|balzac|woyton|espresso house|black sheep|joe (&|and) the juice|cotti|tim hortons"
DE_ICE = "eis ?-?caf|eiscaf|eisdiele|eissalon|eisbar\\b|eiscreme|eismanufaktur|eisladen|eisgarten|eiszeit|eiswerk|eispavillon|\\beis\\b|" \
         "gelat|ice ?cream|frozen|softeis|m[oö]venpick"
DE_EISCAFE = "(caf[eé] |cafe |caff[eè] |bar )?(venezia|venedig|cortina|dolomiti|dolomiten|san remo|sanremo|san marco|rialto|capri|adria|rimini|" \
             "milano|italia|firenze|portofino|sorrento|amalfi|riviera|riva|lido|garda|bellini|cristallo|piccolo|primavera|roma|toscana|" \
             "venezia [a-z]+|la piazza|dolomiti [a-z]+|bella italia|da [a-z]+)"
DE_BAKERY = "b[aä]cker|backstube|backhaus|backshop|backwaren|backmanufaktur|backerei|backst[uü]bchen|\\bbrot|brotladen|br[oö]tchen|bakery|boulangerie"
DE_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(coalesce(brand,'') || ' | ' || coalesce(name[1],'')) txt, coalesce(cuisine, []) cz FROM pois),
bk AS (SELECT lower(brand) b FROM pois WHERE brand IS NOT NULL GROUP BY 1
       HAVING count(*) FILTER (shop LIKE '%bakery%') >= greatest(2, 0.3 * count(*))),
bq AS (SELECT "brand:wikidata" q FROM pois WHERE "brand:wikidata" IS NOT NULL GROUP BY 1
       HAVING count(*) FILTER (shop LIKE '%bakery%') >= greatest(2, 0.3 * count(*))),
s AS (SELECT *, regexp_matches(txt, '{DE_COFFEE}') coffee FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe'
        AND NOT (list_has_any(cz, ['ice_cream','ice_creme','frozen_yogurt']) AND NOT list_has_any(cz, ['coffee_shop','cake','kuchen','breakfast']))
        AND NOT regexp_matches(txt, '{DE_ICE}')
        AND NOT regexp_matches(lower(coalesce(nm,'')), '^(eis ?)?{DE_EISCAFE}$')
        AND NOT (list_has_any(cz, ['bubble_tea','tea','juice','shisha','waffle','waffles','donut','crepe','pancake','chocolate','dessert'])
                 AND NOT list_has_any(cz, ['coffee_shop','coffee','cake','kuchen','breakfast']) AND NOT coffee)
        AND NOT (list_has_any(cz, ['pizza','kebab','burger','asian','chinese','vietnamese','japanese','sushi','korean','thai','indian','noodle',
                                   'turkish','arab','oriental','fish','seafood','grill','barbecue','chicken','fries','sausage','italian_pizza'])
                 AND NOT list_has_any(cz, ['coffee_shop','cake','kuchen','breakfast','coffee']) AND NOT coffee)
        AND NOT (coalesce(shop,'') LIKE '%bakery%'
                 AND NOT (regexp_matches(txt, 'caf[eé]|konditor|coffee|kaff?ee') AND NOT regexp_matches(txt, '{DE_BAKERY}'))))
    OR coalesce(shop,'') LIKE '%coffee%'
    OR (amenity IN ('fast_food','restaurant') AND coffee))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience','kiosk','supermarket','tobacco','ice_cream')
  AND coalesce(lower(brand),'') NOT IN (SELECT b FROM bk) AND lower(coalesce(nm,'')) NOT IN (SELECT b FROM bk)
  AND coalesce("brand:wikidata",'') NOT IN (SELECT q FROM bq)
  AND NOT regexp_matches(txt, '{DE_BAKERY}')
  AND NOT regexp_matches(txt, ?)
"""

# Poland: amenity=cafe is mostly real cafés (kawiarnia) and the cukiernia with tables, i.e. coffee and cake, Poland's Café-Konditorei, which count, like
# klubokawiarnie; but also ice cream parlours (lody, lodziarnia), bakeries (piekarnia), tea houses (herbaciarnia), bubble tea and matcha bars, chocolate lounges
# (pijalnia czekolady), doughnut, waffle and pancake places, milk bars and other eateries, petrol-station and convenience shops, and children's, cat and board-game cafés.
# A café is left out if its name (PL_NOT) or cuisine says one of those, unless it also says coffee (kawa, kawiarnia, coffee: PL_COFFEE); "cafe" outweighs only
# bar, bistro, restaurant, pub (PL_SOFT); petrol stations, shops, children, cats, games and bubble tea (PL_NEVER) are out even then. Bakery chains are found from the data as
# in Germany: a brand or name of which at least 30% of all POIs in Poland are shop=bakery (Gorąco Polecam, Lajkonik, Vincent, Bagietka...), or 40% amenity=ice_cream (Grycan, Sopelek...). Restaurants and fast food count if
# they are a coffee chain, or the name says coffee or coffee_shop is a cuisine, and nothing says a meal. A cukiernia mapped only as a shop (shop=pastry) doesn't count.
# Matched on the name in plain ASCII letters (ł -> l, ą -> a...), so that \b works.
PL_CHAIN = "starbucks|(^|\\| )costa( coffee)?( - .*)?$|caff?e nero|(^|\\| )so!? ?cof+e+|coffeedesk|etno cafe|mccafe|dunkin|tchibo|(^|\\| )columbus coffee|white bear|coffee karma|pozegnanie z afryka|coffeeshop company"
PL_COFFEE = "cof+e|coffa|cofi[ox]|kof+[ei]|kaf+e+|kafej|\\bkaw(a|y|e|ie|ka|ki|ke|ce|cia|kowo|usi[a-z]*|unia)\\b|\\bkaw(iar|arni|irni|iaren|ow[aeiy]|owinia)|kawiarni|kawiaren|kawiarz|\\bkav+k?a\\b|" \
            "espres+o|expres+o|barista|palarni|roaster|\\blatte\\b|cap+uc+ino|\\bmoc+a\\b|\\bflat white|" + PL_CHAIN
PL_STRICT = "cof+e|kawiarni|kawiaren|palarnia kawy|espresso|barista|\\bkaw(a|y|ka)\\b|" + PL_CHAIN      # for restaurants
PL_CAFE = "caf+e+|kaf+e|cafi\\b|" + PL_COFFEE
PL_NEVER = "\\bstop\\.? ?cafe|wild bee?a?n|orlen|circle k\\b|\\bshell\\b|\\bcafe punkt|\\bmoya (cafe|caffe)|\\b(cafe|caffe) moya|fresh corner|\\| (bliska|moya|bp|mol|amic|avia.*)$|" \
           "\\bzabka\\b|inmedio|\\| relay$|malpka express|\\| 1 minute$|empik|\\bikea|auchan|carrefour|kaufland|biedronka|mcdonald|nespresso|\\bjura\\b|saeco|ekspresy|victoria arduino|\\bsklep(ik)?$|" \
           "sala zabaw|bawial|bawiar|zabaw|dla dzieci|kinder|\\bkids?\\b|mamotu|planszow|boardowa|ludiversum|arcade|bouldering|board ?game|internet|interklub|\\bkregl|bowling|bilard|kasyno|\\blas vegas|shisha|hookah|tobacco|papieros|tyton|" \
           "koci[ae] (klubo)?k(awiarnia|limat)|koci (miet|gosc|zakat|kawiar)|kocie cafe|\\bkot(ka|y)? cafe|neko cafe|\\bmiau|\\bpurr\\b|\\bmrau|\\bmrr|mruczk|kociarni|\\bcats\\b|kawa i kot$|z klaczkiem|kocimiet|kocury|cafe kicia|lord kot|\\bcat caf|\\| kociak$|" \
           "bubble|\\bbob+a\\b|boboq|bobo ?one|comebuy|ding ?tea|\\| coco( fresh.*)?$|\\bvending|automat|hard rock"
PL_NOT = "lodziar|\\blod(y|ow|owa|owy|owka|ostany|omania|omeria|olandia)\\b|gelat|gielat|\\bice\\b|grycan|carte d.or|zielona budka|gofr|gofiar|waff[el]|nalesnik|crepe|\\bpancake|pankejk|pfannkuch|paczk|paczus|donut|\\bchurr|trdelnik|kurtosz|semifreddo|" \
         "czekolad|chocol|\\bchoco|wedel|pralin|makaronik|macaron|yog[ou]|jogurt|frozen|" \
         "herba[ct]|\\bteas?\\b|tea.?s(ty)?\\b|tea ?(house|room)|teahouse|czajown|cajovna|czajnik|\\bziol|matcha|match\\(a|" \
         "piekarn|\\bbaker|bakery|boulang|bagiet|baguette|chleb|bajg|bagel|bagl\\b|pieczyw|\\bpain\\b|croissant|\\bbulk[ai]?\\b|" \
         "pizz|kebab|kebap|burger|sushi|pierog|pierozk|obiad|\\bryb|smazaln|zapiek|hot ?dog|\\bgrill|trattor|ristor|karczm|gospoda|zajazd|oberza|tawern|jadlodaj|stolowk|kantyn|mleczny|milk bar|\\bpasta\\b|czeburek|khachapuri|ramen|\\bwok\\b|salad|kanapk|sandwich|toast|\\btost|" \
         "piwo|piwn[aeyi]|\\bbeer|browar|winiarn|\\bwin[oae]\\b|\\bwine|winotek|pijalni|kok?tail|cocktail|coctail|koktajl|\\bdrink|juice|smoothie|\\bsok(i|ow)?\\b|" \
         "hotel|hostel|pensjonat|apartament|noclegi|schronisk|camping|kemping|swietlic|dom kultury|osrodek|\\bosp\\b|\\bspa\\b|fitness|odziez|\\bsklep|kwiaciarn|owoc|warzyw|gospodarstwo|delikates|bankiet|weseln|academy|muzeum monet"
PL_SOFT = "restaur|\\bresto|\\bbistro|\\bbar\\b|\\bpub\\b|\\bclub\\b|\\bklub\\b|lounge|\\blunch|\\bfood|catering|bufet|buffet|kuchnia|kitchen|\\bdeli\\b"
PL_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, lower(strip_accents(translate(coalesce(brand,'') || ' | ' || trim(replace(coalesce(name[1],''), '"', '')), 'łŁ', 'lL'))) txt,
             lower(strip_accents(translate(coalesce(brand, name[1]), 'łŁ', 'lL'))) b, list_transform(coalesce(cuisine, []), lambda x: lower(trim(x))) cz FROM pois),
bk AS (SELECT b FROM r WHERE b IS NOT NULL GROUP BY 1 HAVING count(*) FILTER (shop LIKE '%bakery%') >= greatest(3, 0.3 * count(*))
       OR (count(*) FILTER (amenity = 'ice_cream') >= greatest(3, 0.4 * count(*)) AND NOT regexp_matches(b, 'caf|kaw'))),
s AS (SELECT *, regexp_matches(txt, '{PL_CHAIN}') chain, regexp_matches(txt, '{PL_STRICT}') strictly, regexp_matches(txt, '{PL_COFFEE}') coffee, regexp_matches(txt, '{PL_CAFE}') cafe,
             regexp_matches(txt, '{PL_NEVER}') never, regexp_matches(txt, '{PL_NOT}') other, regexp_matches(txt, '{PL_SOFT}') soft,
             list_has_any(cz, ['coffee_shop','coffee','cake','kawa','kawiarnia','ciasta','breakfast']) coffee_cz,
             list_has_any(cz, ['pizza','italian_pizza','burger','kebab','grill','barbecue','steak_house','chicken','sausage','hot_dog','hotdog','fish','seafood','fish_and_chips','friture','fries','sushi','asian','chinese','japanese',
                               'vietnamese','thai','indian','korean','noodle','ramen','mexican','turkish','greek','georgian','salad','soup','pasta','dumplings','dumpling','pierogi','zapiekanka','vegan','italian']) meal,
             list_has_any(cz, ['polish','regional','local','international','american','european','sandwich','diner','bistro','mediterranean','french','lunch','fine_dining']) vague,
             list_has_any(cz, ['ice_cream','frozen_yogurt','bubble_tea','tea','juice','waffle','waffles','gofry','donut','crepe','pancake','savory_pancakes','chocolate','bakery','bagel','shisha','smoothie']) sweet FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (coffee OR (NOT other AND NOT (soft AND NOT cafe) AND NOT ((sweet OR meal) AND NOT coffee_cz) AND NOT (vague AND NOT coffee_cz AND NOT cafe)
                                         AND NOT (coalesce(shop,'') LIKE '%bakery%' AND NOT cafe)
                                         AND coalesce(shop,'') NOT IN ('ice_cream','chocolate','tea','alcohol','wine','beverages','clothes','florist','greengrocer','gift','variety_store'))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND coalesce(amenity,'cafe') = 'cafe')
    OR (amenity IN ('fast_food','restaurant') AND (chain OR ((strictly OR list_has_any(cz, ['coffee_shop','coffee'])) AND NOT other AND NOT soft AND NOT meal AND NOT vague AND NOT sweet))))
  AND NOT never
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant','convenience','kiosk','supermarket','tobacco')
  AND coalesce(b,'') NOT IN (SELECT b FROM bk) AND coalesce(regexp_extract(txt, '[|] (.*)$', 1),'') NOT IN (SELECT b FROM bk)
  AND NOT regexp_matches(txt, ?)
"""

# Greece: amenity=cafe covers coffee shops, to-go espresso bars, sit-down kafeteries, café-bars and the kafeneio, the traditional coffee house, which all count, and
# so does a zacharoplasteio (cakes and coffee) mapped as a café, like the Konditorei in Germany. It also covers beach bars, tavernas and ouzeri, bakeries, bougatsa and crêpe
# shops, ice cream parlours, snack bars, canteens (kylikeio), food trucks (kantina) and convenience shops: left out if the name (GR_NOT) or cuisine says so, unless the name
# also says coffee / café / kafeneio or coffee_shop is a cuisine; ice cream, internet and betting cafés, playrooms and hotels (GR_NEVER) are out even then. "Bar" alone in the name is out,
# "cafe bar" and "espresso bar" are in. Restaurants and fast food count if they are a coffee chain (Gregory's and Everest too, coffee-and-snack chains like Pret), or the name says coffee (not just "καφέ" or
# "καφενείο", which restaurants use too) and nothing says a meal; bars don't count. Matched on the name in lower case without accents and in Latin letters (GR_LATIN), so that \b works.
def GR_LATIN(x):                 # "ΚΑΦΕΝΕΊΟ" -> "kafeneio", "Γρηγόρης" -> "grigoris"; the same letters as GR_LETTERS
    x = f"translate(lower(strip_accents({x})), 'αβγδεζηικλμνξοπρσςτυφω', 'avgdeziiklmnxoprsstyfo')"
    return f"replace(replace(replace({x}, 'θ', 'th'), 'χ', 'ch'), 'ψ', 'ps')"
GR_LETTERS = dict(zip("αβγδεζηθικλμνξοπρσςτυφχψωάέήίόύώϊϋΐΰ", "a v g d e z i th i k l m n x o p r s s t y f ch ps o a e i i o y o i y i y".split()))
GR_LETTERS |= {k.upper(): v for k, v in GR_LETTERS.items() if len(k.upper()) == 1}     # capitals (ΐ and ΰ have no single-letter one)
GR_CHAIN = "coffee ?island|\\bmikel\\b|coffee ?berry|coffee ?lab\\b|\\| (grigoris|gregory.?s)( mikrogeymata| coffee.*)?$|^(grigoris|gregory.?s) \\||\\| everest$|^everest \\||starbucks|mccafe|flo ?cafe|il ?toto\\b|todaylicious|today.?s( delicious.*)?$|coffee ?brands|" \
           "coffee ?way\\b|costa coffee|caffe nero|second cup|cultivos|tailor made"
GR_COFFEE = "cof+e+|cofe\\b|kof+i\\b|kofi|espres+o|barista|baristi|roaster|kaf+ekopt|kafekopt|\\blatte\\b|cap+uc+ino|freddo|torrefa|" + GR_CHAIN
GR_CAFE = "caf+e|\\bkaf+e|kafed|kafen|kafet|kafo?deio|" + GR_COFFEE
GR_NEVER = "pagot|gelat|ice ?cream|frozen|yogh?urt|\\bdodoni\\b|chillbox|haagen|inter ?net|\\bi?net caf|\\bg-?net\\b|net c@fe|battlenet|\\bcyber|gameway|games? center|paidotop|paizotop|paizopol|goody|playmania|playground|kids fun|kid.?s club|" \
           "\\bopap\\b|stoixim|stoichim|\\bhotel|xenonas|board ?game|\\| cat cafe|bubble|boba|milk tea|coco fresh|\\b4 ?all\\b|nespresso|supermarket|carwash|plyntirio|vending|\\bkapi\\b|k\\.a\\.p\\.i"
GR_NOT = "artopo|artopoleio|\\bfourno|\\bbak(e|er|ers|ery)\\b|\\bbread\\b|veneti\\b|benetis|bougats|boygats|mpoygats|mpougats|koulour|koylour|tyropit|\\bpit(a|es|ta)\\b|loukoumad|loykoymad|donut|crepe|crepa|\\bkrep|waffle|souvl|soyvl|\\bgyr(o|os|ad)|gyradik|" \
         "kreopol|psistari|psitopol|taver|\\bouzeri|oyzeri|tsipour|tsipoyr|mezed|mezodop|meze\\b|\\braki\\b|rakadik|estiator|restaur|restorant|pizz|burger|\\bgrill|\\bpasta\\b|sushi|sandwich|\\btost|\\bsnac?k|kantin|canteen|kylikei|juice|smooth|\\btea\\b|chocolat|" \
         "\\bbars?\\b|\\bmpar\\b|beach ?bar|\\bpub\\b|\\bwine|cocktail|\\bbeer|\\bmpyra|\\bclub\\b|psilika|periptero|kiosk|mini ?market|\\bmarket\\b|pantopol|ippasia|\\bomilos\\b|gipedo|vivliopol|mouseio|moyseio|museum"
GR_SELECT = f"""
WITH r AS (SELECT *, name[1] nm, {GR_LATIN("trim(coalesce(brand,'')) || ' | ' || trim(replace(coalesce(name[1],''), chr(160), ' '))")} txt, list_transform(coalesce(cuisine, []), lambda x: lower(strip_accents(trim(x)))) cz FROM pois),
s AS (SELECT *, regexp_matches(txt, '{GR_CHAIN}') chain, regexp_matches(txt, '{GR_COFFEE}') coffee, regexp_matches(txt, '{GR_CAFE}') cafe, regexp_matches(txt, '{GR_NEVER}') never,
             regexp_matches(txt, '{GR_NOT}') other, list_has_any(cz, ['coffee_shop','coffee','cafe']) coffee_cz,
             list_has_any(cz, ['pizza','italian_pizza','burger','grill','chicken','barbecue','steak_house','kebab','gyros','pasta','italian','chinese','asian','sushi','seafood','fish','sausage','hot_dog','hotdog','fries','friture','diner','tapas']) meal,
             list_has_any(cz, ['greek','regional','local','cretan','mediterranean','international']) greek,
             list_has_any(cz, ['ice_cream','frozen_yogurt','tea','bubble_tea','juice','sandwich','bagel','waffle','crepe','pancake','savory_pancakes','donut','chocolate','bakery','bougatsa','bugatsa','salad','wine','beer','açai_bowls']) notcoffee FROM r)
SELECT type, id, nm AS name, brand, "brand:wikidata" AS qid, amenity, shop, array_to_string(cz, ';') cuisine, opening_hours, website, lon, lat FROM s
WHERE ((amenity = 'cafe' AND (chain OR (NOT never AND NOT (list_has_any(cz, ['ice_cream','frozen_yogurt','bubble_tea']) AND NOT (cafe OR coffee_cz))
                                        AND (((cafe OR coffee_cz) AND coalesce(shop,'') NOT IN ('convenience','kiosk','ice_cream','supermarket') AND (coffee OR coalesce(shop,'') <> 'bakery'))
                                             OR (NOT other AND NOT meal AND NOT notcoffee
                                                 AND coalesce(shop,'') NOT IN ('bakery','convenience','kiosk','ice_cream','tea','chocolate','confectionery','supermarket','nuts','deli','games','erotic','beverages','household_linen'))))))
    OR (coalesce(shop,'') LIKE '%coffee%' AND coalesce(amenity,'') NOT IN ('restaurant','fast_food','bar','pub','ice_cream','cafe') AND NOT never)
    OR (amenity IN ('fast_food','restaurant') AND (chain OR (NOT never AND NOT other AND NOT meal AND NOT greek AND (coffee OR (amenity = 'fast_food' AND coffee_cz AND NOT notcoffee))))))
  AND coalesce(shop,'') NOT IN ('laundry','books','vacant')
  AND NOT regexp_matches(txt, ?)
"""
COUNTRIES = {
    "us": dict(
        name="United States",
        a3="USA", short="US", center=[-96, 38.5], zoom=3.6, aggMaxZoom=5, regionNoun="county",
        outline="data/boundary/cb_2023_us_nation_5m.shp",       # https://www2.census.gov/geo/tiger/GENZ2023/shp/
        outline_drop=("vi", "as", "gu", "mp", "um"),     # territories without counties in the county file (Puerto Rico has them)
        regions=dict(file="data/boundary/cb_2023_us_county_20m.shp", label="{NAMELSAD}, {STUSPS}", simplify=0.01),
        nsi_include=("001", "us", "021", "019"),
        curated="maps/coffee-curated.chains.json",
        select=US_SELECT,
    ),
    "ca": dict(
        name="Canada",
        a3="CAN", short="Canada", center=[-96, 55], zoom=3.2, aggMaxZoom=5.5, regionNoun="census division",
        outline="regions",           # census divisions, clipped to land (prep_ca_boundary.py)
        regions=dict(file="data/boundary/statcan-CAN-CD2016.geojson", label="{CDNAME}, {PR}", simplify=0.01),
        nsi_include=("001", "ca", "021", "019"),
        curated="maps/coffee-ca.curated.json",
        select=CA_SELECT,
    ),
    "mx": dict(
        name="Mexico",
        a3="MEX", short="Mexico", center=[-102, 23.5], zoom=4.6, aggMaxZoom=6.5, regionNoun="municipio",
        outline="regions",           # union of the municipios
        # municipios (geoBoundaries gbOpen MEX ADM2); state name from Natural Earth admin-1
        regions=dict(file="data/boundary/geoBoundaries-MEX-ADM2.geojson", label="{shapeName}, {parent}", simplify=0.006,
                     presimplify=0.0005,       # 149 MB file
                     parent=("data/boundary/ne_10m_admin_1_states_provinces.shp", "adm0_a3", "MEX", "name"),
                     parent_rename={"Distrito Federal": "Ciudad de México"}),
        nsi_include=("001", "mx", "013", "419", "019"),
        curated="maps/coffee-mx.curated.json",
        select=MX_SELECT,
    ),
    "ar": dict(
        name="Argentina",
        a3="ARG", short="Argentina", center=[-64.5, -39.0], zoom=3.8, aggMaxZoom=7, regionNoun="department",
        outline="regions",           # union of the departments (they follow the coastline)
        # geoBoundaries gbOpen ARG ADM2 (IGN via OCHA, 2020): 377 departments, 135 partidos of Buenos Aires province, the city's 15 comunas; labels
        # "Rosario, Santa Fe", "Capital, Salta", "Comuna 14 (Palermo), Ciudad de Buenos Aires" (prep_ar_boundary.py)
        regions=dict(file="data/boundary/ar-departments.geojson", label="{label}", simplify=0.004),
        nsi_include=("001", "ar", "019", "419", "005"),
        curated="maps/coffee-ar.curated.json",
        select=AR_SELECT,
    ),
    "jp": dict(
        name="Japan",
        a3="JPN", short="Japan", center=[137.0, 37.0], zoom=4.7, aggMaxZoom=7, regionNoun="municipality",
        outline="data/boundary/geoBoundaries-JPN-ADM0.geojson",  # https://www.geoboundaries.org/ (gbOpen JPN ADM0/ADM2)
        # municipalities; prefecture name from Natural Earth admin-1 (ne_10m_admin_1_states_provinces)
        regions=dict(file="data/boundary/geoBoundaries-JPN-ADM2.geojson", label="{shapeName}, {parent}", simplify=0.003,
                     parent=("data/boundary/ne_10m_admin_1_states_provinces.shp", "adm0_a3", "JPN", "name")),
        nsi_include=("001", "jp", "142", "030"),
        nsi_extra_names=("name:en", "brand:en", "name:ja", "brand:ja"),
        prefer_en=True,              # chain display names from NSI brand:en / name:en
        unicode_names=True,          # keep kana/kanji when normalising names
        branch_suffix="店|号店|支店",   # "ドトール 渋谷店" -> "ドトール"
        curated="maps/coffee-jp.curated.json",
        select=JP_SELECT,
    ),
    "kr": dict(
        name="South Korea",
        a3="KOR", short="South Korea", center=[127.8, 35.9], zoom=5.8, aggMaxZoom=7, regionNoun="si/gun/gu",
        outline="regions",           # union of the si/gun/gu
        # KOSTAT (SGIS) 2018 si/gun/gu, with the big cities' non-autonomous gu; English labels (prep_kr_boundary.py)
        regions=dict(file="data/boundary/kostat-KR-SGG2018.geojson", label="{label}", simplify=0.002),
        nsi_include=("001", "kr", "142", "030"),
        nsi_extra_names=("name:en", "brand:en", "name:ko", "brand:ko"),
        prefer_en=True,
        unicode_names=True,          # keep Hangul when normalising names
        branch_suffix="점|지점|본점",   # "메가MGC커피 강남점" -> "메가MGC커피"
        curated="maps/coffee-kr.curated.json",
        select=KR_SELECT,
    ),
    "tw": dict(
        name="Taiwan",
        a3="TWN", short="Taiwan", center=[120.9, 23.7], zoom=6.3, aggMaxZoom=7, regionNoun="township/district",
        outline="regions",           # union of the townships (clipped to the coastline)
        # geoBoundaries gbOpen TWN ADM2 (OSM) shapes with MOI English names: "Da'an District, Taipei" (prep_tw_boundary.py)
        regions=dict(file="data/boundary/tw-townships.geojson", label="{label}", simplify=0.001),
        nsi_include=("001", "tw", "142", "030"),
        nsi_extra_names=("name:en", "brand:en", "name:zh", "brand:zh", "name:zh-Hant"),
        prefer_en=True,
        unicode_names=True,          # keep Chinese characters; no spaces between words, so longest-prefix matching like Japan
        branch_suffix="店|門市|分店|門巿|旗艦店|概念店",   # "路易莎咖啡 台北民生店" -> "路易莎咖啡", "星巴克 信義門市" -> "星巴克"
        curated="maps/coffee-tw.curated.json",
        select=TW_SELECT,
    ),
    "au": dict(
        name="Australia",
        a3="AUS", short="Australia", center=[134.0, -27.5], zoom=3.6, aggMaxZoom=6, regionNoun="local government area",
        outline="regions",           # union of the LGAs (ABS: already follow the coastline)
        # ABS ASGS Ed. 3 Local Government Areas 2024, label "<LGA>, <state>" (prep_au_nz_boundary.py)
        regions=dict(file="data/boundary/abs-AU-LGA2024.geojson", label="{label}", simplify=0.005),
        nsi_include=("001", "au", "053", "009"),
        curated="maps/coffee-au.curated.json",
        select=AUNZ_SELECT,
    ),
    "nz": dict(
        name="New Zealand",
        a3="NZL", short="New Zealand", center=[172.5, -41.0], zoom=4.8, aggMaxZoom=6.5, regionNoun="territorial authority",
        outline="regions",           # union of the territorial authorities (clipped to land)
        # Stats NZ Territorial Authority 2026, clipped to land (prep_au_nz_boundary.py)
        regions=dict(file="data/boundary/statsnz-NZ-TA2026.geojson", label="{label}", simplify=0.003),
        nsi_include=("001", "nz", "053", "009"),
        curated="maps/coffee-nz.curated.json",
        select=AUNZ_SELECT,
    ),
    "th": dict(
        name="Thailand",
        a3="THA", short="Thailand", center=[101.0, 13.0], zoom=4.9, aggMaxZoom=7, regionNoun="district",
        outline="regions",           # union of the districts
        # amphoe and Bangkok's khet (geoBoundaries gbOpen THA ADM2, Royal Thai Survey Department via OCHA, 2019);
        # province name from Natural Earth admin-1
        regions=dict(file="data/boundary/geoBoundaries-THA-ADM2.geojson", label="{shapeName}, {parent}", simplify=0.0025,
                     presimplify=0.0005,       # 266 MB file
                     parent=("data/boundary/ne_10m_admin_1_states_provinces.shp", "adm0_a3", "THA", "name"),
                     parent_rename={"Bangkok Metropolis": "Bangkok"}),
        nsi_include=("001", "th", "142", "035"),
        nsi_extra_names=("name:en", "brand:en", "name:th", "brand:th"),
        prefer_en=True,
        unicode_names=True,          # keep Thai script; no spaces between words, so longest-prefix matching like Japan
        branch_prefix="สาขา|branch\\b",   # "คาเฟ่ อเมซอน สาขาบางนา" -> "คาเฟ่ อเมซอน"
        curated="maps/coffee-th.curated.json",
        select=TH_SELECT,
    ),
    "vn": dict(
        name="Vietnam",
        a3="VNM", short="Vietnam", center=[107.0, 16.0], zoom=4.8, aggMaxZoom=7, regionNoun="district",
        outline="regions",           # union of the districts (they follow the coastline)
        # geoBoundaries gbOpen VNM ADM2 (OCHA / Government of Viet Nam): the districts of before the 2025 reform, without the two
        # archipelago districts; labels "Hoàn Kiếm, Hà Nội", "Quận 1, Hồ Chí Minh" (prep_vn_boundary.py)
        regions=dict(file="data/boundary/vn-districts.geojson", label="{label}", simplify=0.0025),
        nsi_include=("001", "vn", "142", "035"),
        letters={"đ": "d", "Đ": "D", "Ð": "D", "ð": "d"},   # the last two are Icelandic eths, often typed for đ
        name_prefix="quan ca phe|quan cafe|quan caphe|quan coffee|tiem ca phe|tiem cafe|ca phe|cafe|caphe|cf|quan|tiem",   # "Quán cà phê Milano" -> "milano"
        curated="maps/coffee-vn.curated.json",
        select=VN_SELECT,
    ),
    "cn": dict(
        name="China",
        a3="CHN", short="China", center=[104.5, 35.5], zoom=3.5, aggMaxZoom=7, regionNoun="county/district",
        outline="regions",           # union of the counties and districts (they follow the coastline); mainland only
        # geoBoundaries gbOpen CHN ADM3 (OpenStreetMap, 2017): 2,848 districts, county-level cities, counties and banners; labels
        # "Xihu District, Hangzhou", "Kunshan City, Jiangsu" (prep_cn_boundary.py)
        regions=dict(file="data/boundary/cn-counties.geojson", label="{label}", simplify=0.012),
        nsi_include=("001", "cn", "142", "030"),
        nsi_extra_names=("name:en", "brand:en", "name:zh", "brand:zh", "name:zh-Hans"),
        prefer_en=True,
        unicode_names=True,          # keep Chinese characters; no spaces between words, so longest-prefix matching like Japan
        branch_suffix="店|分店|门店|旗舰店|概念店|总店",   # "瑞幸咖啡 万达广场店" -> "瑞幸咖啡"
        curated="maps/coffee-cn.curated.json",
        select=CN_SELECT,
    ),
    "ph": dict(
        name="Philippines",
        a3="PHL", short="Philippines", center=[122.0, 12.3], zoom=4.9, aggMaxZoom=7, regionNoun="city/municipality",
        outline="regions",           # union of the cities and municipalities
        # geoBoundaries gbOpen PHL ADM3 (NAMRIA / PSA via OCHA, 2020): 146 cities, 1,488 municipalities, Manila's 14 districts;
        # labels "Makati, Metro Manila", "Cebu City, Cebu" (prep_ph_boundary.py)
        regions=dict(file="data/boundary/ph-municipalities.geojson", label="{label}", simplify=0.002),
        nsi_include=("001", "ph", "142", "035"),
        curated="maps/coffee-ph.curated.json",
        select=PH_SELECT,
    ),
    "my": dict(
        name="Malaysia",
        a3="MYS", short="Malaysia", center=[109.5, 4.0], zoom=5.0, aggMaxZoom=7, regionNoun="district",
        outline="regions",           # union of the districts (they follow the coastline)
        # geoBoundaries gbOpen MYS ADM2 (citypopulation.de, 2020): 159 districts + Putrajaya cut out of Sepang; labels
        # "Petaling, Selangor", federal territories "Kuala Lumpur" (prep_my_boundary.py)
        regions=dict(file="data/boundary/my-districts.geojson", label="{label}", simplify=0.002),
        nsi_include=("001", "my", "142", "035"),
        name_prefix="restoran|restaurant|kedai kopi|kedai makanan dan minuman|kedai makanan|kafe|warung",   # "Restoran OldTown White Coffee"
        curated="maps/coffee-my.curated.json",
        select=MY_SELECT,
    ),
    "sg": dict(
        name="Singapore",
        # 45 km across, so regions stay until zoom 10.5 (overzoomed from regions.pmtiles' z7 tiles: 1 tile unit = ~75 m, about 1 px there)
        a3="SGP", short="Singapore", center=[103.83, 1.34], zoom=9.8, aggMaxZoom=10.5, regionNoun="planning area",
        outline="regions",           # union of the planning areas (they follow the coastline)
        # geoBoundaries gbOpen SGP ADM2 (URA Master Plan 2014): the 55 planning areas, offshore islands included (prep_sg_boundary.py)
        regions=dict(file="data/boundary/sg-planning-areas.geojson", label="{label}", simplify=0.0003),
        nsi_include=("001", "sg", "142", "035"),
        curated="maps/coffee-sg.curated.json",
        select=SG_SELECT,
    ),
    "id": dict(
        name="Indonesia",
        a3="IDN", short="Indonesia", center=[117.5, -2.3], zoom=4.2, aggMaxZoom=7, regionNoun="regency/city",
        outline="regions",           # union of the regencies and cities (they follow the coastline)
        # geoBoundaries gbOpen IDN ADM2 (BPS via OCHA, 2020): 416 kabupaten and 98 kota, lakes left out; labels "Badung, Bali",
        # "Kota Bogor, Jawa Barat", "Kabupaten Bogor, Jawa Barat" (prep_id_boundary.py)
        regions=dict(file="data/boundary/id-regencies.geojson", label="{label}", simplify=0.004),
        nsi_include=("001", "id", "142", "035"),
        curated="maps/coffee-id.curated.json",
        select=ID_SELECT,
    ),
    "in": dict(
        name="India",
        a3="IND", short="India", center=[82.5, 22.0], zoom=3.9, aggMaxZoom=6.5, regionNoun="district",
        outline="regions",           # union of the districts (they follow the coastline), cut back to Natural Earth's de facto borders
        # geoBoundaries gbOpen IND ADM2 (Local Government Directory via Pathways Data, 2021): 734 districts; labels "Pune, Maharashtra",
        # "South Delhi, Delhi" (prep_in_boundary.py)
        regions=dict(file="data/boundary/in-districts.geojson", label="{label}", simplify=0.008),
        nsi_include=("001", "in", "142", "034"),
        curated="maps/coffee-in.curated.json",
        select=IN_SELECT,
    ),
    "tr": dict(
        name="Turkey",
        a3="TUR", short="Turkey", center=[35.2, 39.0], zoom=5.2, aggMaxZoom=7, regionNoun="district",
        outline="regions",           # union of the districts (they follow the coastline)
        # geoBoundaries gbOpen TUR ADM2 (OpenStreetMap, 2021): the 973 districts (ilçe); labels "Kadıköy, İstanbul", "Merkez, Sivas" (prep_tr_boundary.py)
        regions=dict(file="data/boundary/tr-districts.geojson", label="{label}", simplify=0.005),
        nsi_include=("001", "tr", "142", "145"),
        letters={"ı": "i"},          # NFKD leaves the dotless i as it is, so it was dropped (İ does decompose)
        curated="maps/coffee-tr.curated.json",
        select=TR_SELECT,
    ),
    "za": dict(
        name="South Africa",
        a3="ZAF", short="South Africa", center=[24.7, -28.8], zoom=5.0, aggMaxZoom=6.5, regionNoun="municipality",
        outline="regions",           # union of the municipalities (they follow the coastline; Lesotho is a hole in it)
        # geoBoundaries gbOpen ZAF ADM3 (Municipal Demarcation Board via OCHA, 2020): 205 local and 8 metropolitan municipalities; labels
        # "City of Cape Town, Western Cape", "Emalahleni, Mpumalanga" (prep_za_boundary.py)
        regions=dict(file="data/boundary/za-municipalities.geojson", label="{label}", simplify=0.005),
        nsi_include=("001", "za", "002", "202", "018"),
        curated="maps/coffee-za.curated.json",
        select=ZA_SELECT,
    ),
    "fr": dict(
        name="France",
        a3="FRA", short="France", center=[2.5, 46.6], zoom=5.2, aggMaxZoom=6.5, regionNoun="département",
        outline="regions",           # union of the départements (metropolitan France incl. Corsica)
        regions=dict(file="data/boundary/geoBoundaries-FRA-ADM2.geojson", label="{shapeName}", simplify=0.005,
                     presimplify=0.0005),    # the IGN file is 124 MB; ~50 m is plenty
        nsi_include=("001", "fr", "150", "155"),
        curated="maps/coffee-fr.curated.json",
        select=FR_SELECT,
    ),
    "gb": dict(
        name="United Kingdom",
        a3="GBR", short="UK", center=[-3.0, 54.5], zoom=4.9, aggMaxZoom=6.5, regionNoun="local authority district",
        outline="regions",           # union of the districts (BUC: clipped to the coastline)
        # ONS Local Authority Districts (Dec 2024) BUC, label "<district>, <nation>" (prep_gb_ie_boundary.py)
        regions=dict(file="data/boundary/ons-UK-LAD2024.geojson", label="{label}", simplify=0.004),
        nsi_include=("001", "gb", "150", "154"),
        curated="maps/coffee-gb.curated.json",
        select=UKIE_SELECT,
    ),
    "ie": dict(
        name="Ireland",
        a3="IRL", short="Ireland", center=[-8.0, 53.4], zoom=6.0, aggMaxZoom=7, regionNoun="local authority",
        outline="regions",           # union of the local authorities
        # Tailte Éireann local authorities 2024 (26 counties; Dublin x4, Cork and Galway city/county) (prep_gb_ie_boundary.py)
        regions=dict(file="data/boundary/tailte-IE-LA2024.geojson", label="{label}", simplify=0.003),
        nsi_include=("001", "ie", "150", "154"),
        curated="maps/coffee-ie.curated.json",
        select=UKIE_SELECT,
    ),
    "de": dict(
        name="Germany",
        a3="DEU", short="Germany", center=[10.4, 51.2], zoom=5.2, aggMaxZoom=6.5, regionNoun="Kreis",
        outline="regions",           # union of the Kreise (VG250 land parts: without coastal waters and Lake Constance)
        # BKG VG250 Kreise (401: Landkreise, Kreise, kreisfreie Städte), labels "München, Bayern" / "Landkreis München, Bayern"
        # (prep_de_boundary.py)
        regions=dict(file="data/boundary/bkg-DE-KRS-VG250.geojson", label="{label}", simplify=0.0025),
        nsi_include=("001", "de", "150", "155"),
        curated="maps/coffee-de.curated.json",
        select=DE_SELECT,
    ),
    "pl": dict(
        name="Poland",
        a3="POL", short="Poland", center=[19.3, 52.0], zoom=5.5, aggMaxZoom=6.5, regionNoun="powiat",
        outline="regions",           # union of the powiats (they follow the coastline, without the lagoons)
        # geoBoundaries gbOpen POL ADM2 (OpenStreetMap, 2017): 314 powiats and 66 cities with powiat status; labels "Poznań, wielkopolskie",
        # "powiat poznański, wielkopolskie" (prep_pl_boundary.py)
        regions=dict(file="data/boundary/pl-powiaty.geojson", label="{label}", simplify=0.0025),
        nsi_include=("001", "pl", "150", "151"),
        letters={"ł": "l", "Ł": "L"},          # NFKD leaves the l with stroke as it is, so it was dropped
        curated="maps/coffee-pl.curated.json",
        select=PL_SELECT,
    ),
    "gr": dict(
        name="Greece",
        a3="GRC", short="Greece", center=[24.2, 38.4], zoom=5.9, aggMaxZoom=7, regionNoun="municipality",
        outline="regions",           # union of the municipalities (they follow the coastline, islands included)
        # ELSTAT's municipalities (dimoi) of 2021: 332 and Mount Athos; labels "Thessaloniki, Central Macedonia", "Chania, Crete" (prep_gr_boundary.py)
        regions=dict(file="data/boundary/gr-municipalities.geojson", label="{label}", simplify=0.0015),
        nsi_include=("001", "gr", "150", "039"),
        nsi_extra_names=("name:en", "brand:en", "name:el", "brand:el"),
        prefer_en=True,
        letters=GR_LETTERS,          # Greek script to Latin, so "Γρηγόρης" and "ΓΡΗΓΟΡΗΣ" both match as "grigoris"
        curated="maps/coffee-gr.curated.json",
        select=GR_SELECT,
    ),
}


def load_regions(cc):
    """[(shapely geometry, label)] for the country's aggregation regions, in file order."""
    import json, shapefile, shapely
    from shapely.geometry import shape
    R = COUNTRIES[cc]["regions"]
    if R["file"].endswith(".shp"):
        r = shapefile.Reader(R["file"])
        items = [(shape(s.__geo_interface__), rec.as_dict()) for s, rec in zip(r.shapes(), r.records())]
    else:
        tol = R.get("presimplify", 0)
        items = [(shape(f["geometry"]).simplify(tol) if tol else shape(f["geometry"]), f["properties"]) for f in json.load(open(R["file"]))["features"]]
    if R.get("parent"):              # add {parent}: name of the larger unit containing each region
        path, key, val, field = R["parent"]
        r = shapefile.Reader(path)
        ren = R.get("parent_rename", {})
        par = [(shape(s.__geo_interface__), ren.get(rec[field], rec[field])) for s, rec in zip(r.shapes(), r.records()) if rec[key] == val and rec[field]]
        tree = shapely.STRtree([g for g, _ in par])
        for g, p in items:
            p["parent"] = par[int(tree.query_nearest(g.representative_point())[0])][1]
    return [(g, R["label"].format(**p)) for g, p in items]
