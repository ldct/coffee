"""Region boundaries for mainland China -> data/boundary/cn-counties.geojson, WGS84, one feature per county or district with a `label`.
Shapes and English names: geoBoundaries gbOpen CHN ADM3 (OpenStreetMap, 2017, ODbL; clipped to the coastline): the county level (city
districts, county-level cities, counties, banners) as it was in 2017, 2,864 units. (Its ADM2 is an older county file in which a city's districts
are one unit, so all of central Beijing or Shanghai would be a single region.) Left out: the units in Hong Kong and Macau (separate in the world
view) and the Paracel Islands (reefs far out at sea, no shops).
Land border: where the file runs over 100 km2 or more of what Natural Earth's de facto borders give India or Bhutan, it is cut back to Natural
Earth's line, so that the shops there stay in the country that runs the place. Weizhou Island, which the file lacks, is added to Beihai's
Haicheng District from Natural Earth.
Names: the province and prefecture-level city come from OCHA's prefecture boundaries (HDX cod-ab-chn, 2024, FAO, CC BY-IGO) by overlap. These are
off by several km in places, so provinces are checked against Natural Earth's and the districts that came out wrong are listed in PARENT.
Labels: districts with their city, "Xihu District, Hangzhou", "Chaoyang District, Beijing"; the rest with their province, "Kunshan City, Jiangsu",
"Yangshuo County, Guangxi", and "Wei County (Handan), Hebei" where a province has two of the name.  Usage: prep_cn_boundary.py"""
import collections, json, math, os, re, urllib.request, zipfile
import shapefile, shapely
from shapely.geometry import shape, mapping
SRC, OCHA = "data/boundary/geoBoundaries-CHN-ADM3.geojson", "data/boundary/hdx-chn_admin_boundaries.geojson.zip"     # 89 MB, 8 MB
URLS = {SRC: "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/CHN/ADM3/geoBoundaries-CHN-ADM3.geojson",
        OCHA: "https://data.humdata.org/dataset/17a2aaa2-dea9-4a2e-8b3f-92d1bdfb850c/resource/0482e938-69db-4df9-a33d-8ad0fa7046bc/download/chn_admin_boundaries.geojson.zip"}
for path, url in URLS.items():
    if not os.path.exists(path): urllib.request.urlretrieve(url, path)
DROP = re.compile("^(Kwai Tsing|Central and Western|Eastern|Wan Chai|Wong Tai Sin|Yau Tsim Mong|Southern|Sham Shui Po|Kwun Tong|Kowloon City) District$|"
                  "堂區|路氹|^Macau$|西沙群岛")
NAMES = {   # names without (or with the wrong) type of unit, or not in English
    "Zhenyuan District": "Zhenyuan County", "Yuhua Districty": "Yuhua District", "Nanshan district": "Nanshan District", "Longnan Xian": "Longnan County",
    "Cangnan City": "Cangnan County", "Huanjiang Maonanzu Zizhixian": "Huanjiang Maonan Autonomous County", "Morin Dawa Daur": "Morin Dawa Daur Autonomous Banner",
    "Shàngyú Shì": "Shangyu District", "费县 Feixian": "Fei County", "和田市 (Hotan)خوتەن شەھىرى": "Hotan City", "霍尔果斯市": "Khorgos City", "铁门关市": "Tiemenguan City",
    "虎丘区": "Huqiu District", "雙臺子區 (Shuāngtáizi Qū)": "Shuangtaizi District", "兴隆台区 (Xīnglóngtái Qū)": "Xinglongtai District", "矿区": "Kuangqu District",
    "下陆区": "Xialu District", "金湾区": "Jinwan District", "珠山区": "Zhushan District", "康巴什区": "Kangbashi District",
    **{f"{n} Qu": f"{n} District" for n in ("Tianyuan", "Shifeng", "Lusong", "Hetang")},
    **{n: f"{n} District" for n in ("Yizhou", "Chongli", "Dawa", "Wanzhou", "Qingyunpu", "Jimo", "Tongnan", "Honggu", "Lin'an", "Tieshan", "Zhaoyang", "Wanquan", "Liaozhong",
                                    "Liangzhou", "Huazhou", "Huangzhou", "Liangping", "Hailar", "Dingtao")},
    **{n: f"{n} City" for n in ("Daye", "Delingha", "Ergun", "Fuyu", "Fuyuan", "Genhe", "Zhalantun", "Ningxiang", "Panzhou", "Kokdala", "Korla", "Yakeshi", "Jinghong", "Leping",
                                "Jiangyou", "Pingquan", "Longchang", "Lingyuan", "Manzhouli")},
    **{n: f"{n} County" for n in ("Antu", "Fengjie", "Qiaojia", "Yongshan", "Yunyang", "Taihe", "Wuxi", "Ludian", "Yunxi", "Yangxin", "Yarkant", "Wushan", "Shanshan", "Zhong",
                                  "Zhenxiong", "Yiliang", "Yanjin", "Suijiang", "Shuifu", "Weixin", "Horinger", "Lhatse", "Lanling", "Gulang", "Pingwu", "Dêqên")}}
AT = {      # units to name by place: (lon, lat): label. The first two are a city's central districts in one, under the name of one of them
    (121.62, 38.92): "Dalian central districts, Liaoning", (111.67, 40.81): "Hohhot central districts, Inner Mongolia",
    (110.29, 20.02): "Xiuying District, Haikou", (119.8, 31.36): "Yixing City, Jiangsu"}      # called Donghu and Taixing in the file
PARENT = {  # (district, OCHA's prefecture): the right one
    ("Tianjia'an", "Hefei"): "Huainan", ("Xiejiaji", "Hefei"): "Huainan", ("Datong", "Hefei"): "Huainan", ("Jili", "Jiaozuo"): "Luoyang", ("Xisaishan", "Huanggang"): "Huangshi",
    ("Hainan", "Ordos"): "Wuhai", ("Hongsibao", "Zhongwei"): "Wuzhong", ("Lishan", "Liaoyang"): "Anshan", ("Tianqiao", "Dezhou"): "Jinan", ("Lunan", "Tianjin"): "Tangshan",
    ("Midong", "Changji Hui"): "Ürümqi", ("Dushanzi", "Changji Hui"): "Karamay"}
PROVINCE = {"Aksai Kazakh Autonomous County": "Gansu"}               # OCHA and Natural Earth both have it in Qinghai

def km2(g): return g.area * 12365 * math.cos(math.radians(g.centroid.y)) if not g.is_empty else 0
def short(s):
    s = re.sub(r" (Province|Municipality|(Uygur |Hui |Zhuang )?Autonomous Region|Forestry District|Prefecture|League)$", "", s)
    s = re.sub(r"( (Tibetan|Mongolian|Mongolia|Mongol|Kazak|Kirgiz|Korean|Bai|Dai|Yi|Miao|Dong|Buyi|Lisu|Qiang|Tujia|Zhuang|Hani|Jingpo|And))* Autonomous$", "", s)
    return re.sub(r"'(\w)", lambda m: "'" + m[1].lower(), s)

feats = json.load(open(SRC))["features"]; assert len(feats) == 2864
units = [[NAMES.get(n := f["properties"]["shapeName"].strip(), n), shape(f["geometry"])] for f in feats if not DROP.search(f["properties"]["shapeName"])]
a, b = sorted((u for u in units if u[0] == "Fuxing District"), key=lambda u: u[1].area)       # a 3 km2 exclave of Handan's Fuxing as a unit of its own
b[1] = b[1].union(a[1]); units = [u for u in units if u is not a]
geoms = list(shapely.coverage_simplify([g for _, g in units], 0.0005))                       # ~50 m, neighbours keep a common border

ne = {f["properties"]["ADM0_A3"]: shape(f["geometry"]).buffer(0) for f in json.load(open("data/boundary/ne_10m_admin_0_countries.geojson"))["features"]}
tree = shapely.STRtree(geoms); union = shapely.union_all(geoms)
for a3 in ("IND", "BTN"):
    cut = [p for p in shapely.get_parts(union.intersection(ne[a3])) if km2(p) >= 100]
    print("cut back to Natural Earth's border with", a3, [(round(km2(p)), round(p.centroid.x, 1), round(p.centroid.y, 1)) for p in cut])
    cut = shapely.union_all(cut)
    for i in tree.query(cut, predicate="intersects"):
        b = km2(geoms[i]); geoms[i] = shapely.union_all([p for p in shapely.get_parts(geoms[i].difference(cut)) if km2(p) > 1])
        if b - km2(geoms[i]) > 20: print("  ", units[i][0], round(b), "->", round(km2(geoms[i])))
for p in shapely.get_parts(ne["CHN"]):
    if p.disjoint(union) and p.distance(union) < 0.4 and km2(p) > 0.5:
        i = int(tree.nearest(p)); geoms[i] = geoms[i].union(p); print("island added to", units[i][0], round(km2(p), 1), p.representative_point().wkt)

ocha = [f for f in json.load(zipfile.ZipFile(OCHA).open("chn_admin2.geojson"))["features"] if f["properties"]["adm0_pcode"] == "CHN"]
og = [shape(f["geometry"]).buffer(0) for f in ocha]; ot = shapely.STRtree(og)
r = shapefile.Reader("data/boundary/ne_10m_admin_1_states_provinces.shp")
prov = [(shape(s.__geo_interface__).buffer(0), rec["name"]) for s, rec in zip(r.shapes(), r.records()) if rec["adm0_a3"] == "CHN"]
NE_NAMES = {"Inner Mongol": "Inner Mongolia", "Xizang": "Tibet"}
at = {int(shapely.STRtree(geoms).query(shapely.Point(p), predicate="within")[0]): v for p, v in AT.items()}; assert len(at) == len(AT)
out, used, provinces = [], set(), collections.Counter()
for i, ((name, _), g) in enumerate(zip(units, geoms)):
    j = max(ot.query(g), key=lambda j: og[j].intersection(g).area, default=None)
    if j is None or og[j].disjoint(g): j = int(ot.nearest(g))
    p = PROVINCE.get(name) or short(ocha[j]["properties"]["adm1_name"]); city = short(ocha[j]["properties"]["adm2_name"])
    if name == "Lunan District": p = "Hebei"
    q = max(prov, key=lambda t: (t[0].intersection(g).area, -t[0].distance(g)))[1]; q = NE_NAMES.get(q, q)
    if p != q: print("  Natural Earth disagrees:", name, p, "| NE", q)
    k = (name.removesuffix(" District"), city)
    if k in PARENT: city = PARENT[k]; used.add(k)
    if i in at: label = at[i]
    else: label = f"{name}, {city if name.endswith('District') and 'Forestry' not in name else p}"
    provinces[p] += 1
    out.append({"type": "Feature", "properties": {"label": label, "province": p, "city": city}, "geometry": mapping(g)})
assert used == set(PARENT), set(PARENT) - used
n = collections.Counter(f["properties"]["label"] for f in out)
for f in out:
    q = f["properties"]
    if n[q["label"]] > 1: q["label"] = q["label"].replace(",", f" ({q['city']}),"); print("  two in the province:", q["label"])
dup = [l for l, n in collections.Counter(f["properties"]["label"] for f in out).items() if n > 1]
print(len(out), "regions;", dict(provinces), "duplicate labels", dup)
print("odd labels", [f["properties"]["label"] for f in out if not re.search(r"(County|District|City|Banner), ", f["properties"]["label"])])
assert len(out) == 2848 and len(provinces) == 31 and not dup
out = json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 5))
for f in out:
    g = shape(f["geometry"])
    if not g.is_valid: f["geometry"] = mapping(g.buffer(0))          # four in Tibet, along the cut
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/cn-counties.geojson", "w"), ensure_ascii=False)
