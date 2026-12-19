"""Region boundaries for South Korea -> data/boundary/kostat-KR-SGG2018.geojson, WGS84, one feature per region with a `label`.
Source: Statistics Korea (KOSTAT) SGIS si/gun/gu boundaries, 2018 (KOGL Type 1), as republished in
https://github.com/southkorea/southkorea-maps (kostat/2018/json/skorea-municipalities-2018-geo.json, 250 units: the 226
si/gun/gu plus Sejong, with the large cities' non-autonomous gu, e.g. Suwon's four, kept separate). Clipped to the coastline.
KOSTAT's English names are unreliable (run together, some wrong), so the English si/gun/gu name comes from the
geoBoundaries KOR ADM2 polygon (citypopulation.de names) overlapping it most; non-autonomous gu are split out of KOSTAT's
run-together name ("Seongnamsibundanggu" -> "Bundang-gu"). Province / metropolitan city from the first two digits of the code.
Labels: "Gangnam-gu, Seoul", "Bundang-gu, Seongnam-si, Gyeonggi".  Usage: prep_kr_boundary.py"""
import json, os, re, urllib.request
from shapely.geometry import shape, mapping
import shapely
SRC = "data/boundary/skorea-municipalities-2018-geo.json"
if not os.path.exists(SRC):
    urllib.request.urlretrieve("https://raw.githubusercontent.com/southkorea/southkorea-maps/master/kostat/2018/json/skorea-municipalities-2018-geo.json", SRC)
PROV = {"11": "Seoul", "21": "Busan", "22": "Daegu", "23": "Incheon", "24": "Gwangju", "25": "Daejeon", "26": "Ulsan", "29": "Sejong",
        "31": "Gyeonggi", "32": "Gangwon", "33": "North Chungcheong", "34": "South Chungcheong", "35": "North Jeolla",
        "36": "South Jeolla", "37": "North Gyeongsang", "38": "South Gyeongsang", "39": "Jeju"}
PROV_FIX = {"37310": "Daegu"}                 # Gunwi-gun joined Daegu in 2023
gb = [(shape(f["geometry"]).buffer(0), re.sub(r"\s*\[.*\]$", "", f["properties"]["shapeName"]))
      for f in json.load(open("data/boundary/geoBoundaries-KOR-ADM2.geojson"))["features"]]
tree = shapely.STRtree([g for g, _ in gb])
GB_FIX = {"Yeoju": "Yeoju-si", "Sejong-si": "Sejong"}
feats = []
for f in json.load(open(SRC))["features"]:
    p = f["properties"]; code, ko, en = p["code"], p["name"], p["name_eng"]
    g = shape(f["geometry"]).buffer(0)
    cand = tree.query(g)
    ov = [(gb[i][0].intersection(g).area, gb[i][1]) for i in cand]
    best = max(ov)[1] if ov and max(ov)[0] > 0.3 * g.area else None
    if en in {n for a, n in ov if a > 0}: best = en   # KOSTAT's name when it is plausible (Seoul's Jung-gu overlaps Jongno-gu most)
    if best is None:                          # geoBoundaries lacks Yeonggwang-gun
        assert re.fullmatch(r"[A-Z][a-z]+-(si|gun|gu)", en), (code, ko, en); best = en
    best = GB_FIX.get(best, best)
    prov = PROV_FIX.get(code, PROV[code[:2]])
    m = re.fullmatch(r"(.+시)(.+구)", ko)      # non-autonomous gu of a big city: 성남시분당구
    if m and best.endswith("-si"):
        si = best[:-3].lower()
        rest = re.sub(r"\W", "", en.lower())
        rest = rest[len(si) + 2:] if rest.startswith(si + "si") else rest     # "seongnamsibundanggu" -> "bundanggu"
        assert rest.endswith("gu"), (code, ko, en)
        gu = rest[:-2].capitalize() + "-gu"
        label = f"{gu}, {best}, {prov}"
    else:
        label = best if best == prov else f"{best}, {prov}"
    feats.append({"type": "Feature", "properties": {"code": code, "name_ko": ko, "label": label},
                  "geometry": mapping(g.simplify(0.0002, preserve_topology=True))})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/kostat-KR-SGG2018.geojson", "w"), ensure_ascii=False)
print(len(feats), "si/gun/gu")
for f in feats: print(f["properties"]["code"], f["properties"]["name_ko"], "->", f["properties"]["label"])
