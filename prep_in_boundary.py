"""Region boundaries for India -> data/boundary/in-districts.geojson, WGS84, one feature per district with a `label`.
Shapes: geoBoundaries gbOpen IND ADM2 (Pathways Data, from the Local Government Directory, lgdirectory.gov.in, 2021, ODbL): 735 units, i.e. 734
districts and one called "DATA NOT AVAILABLE" for the parts of Jammu and Kashmir under Pakistani or Chinese administration. They follow the coastline.
Land border: where the file runs over 100 km2 or more of what Natural Earth's de facto borders give China or Pakistan (or show as a territory of its
own: the Siachen Glacier), it is cut back to Natural Earth's line, as China's file is in prep_cn_boundary.py, and the regions never overlap China's.
The borders with Nepal, Bhutan, Bangladesh and Myanmar stay as in the file: the differences there are strips 2 to 4 km wide where Natural Earth is
drawn coarsely (it puts the Indian towns of Moreh, Raxaul and Karimganj on the wrong side), and the neighbours' own files mostly don't claim them.
The one place where the file is off is western Bhutan: it takes in most of the town of Phuentsholing (cut out by hand) and the edge of Samtse and
Gomtu (there Natural Earth's line is used).
What is left of the "DATA NOT AVAILABLE" unit on the Indian side of Natural Earth's line goes to the districts it touches.
Names: the file mixes census spellings and older names; NAMES has the official names of 2021 (Prayagraj, Gurugram, Bengaluru Urban...). States come
from Natural Earth by overlap, checked against the number of districts each state had. Labels: "Pune, Maharashtra", "South Delhi, Delhi".
Left as in the file: Aurangabad, Osmanabad and Ahmednagar (Maharashtra) and Hoshangabad (Madhya Pradesh), renamed after 2021, and later splits.
Usage: prep_in_boundary.py   (after prep_cn_boundary.py)"""
import collections, json, math, os, urllib.request
import shapefile, shapely
from shapely.geometry import shape, mapping
SRC, CN = "data/boundary/geoBoundaries-IND-ADM2.geojson", "data/boundary/cn-counties.geojson"     # 49 MB
URL = "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/IND/ADM2/geoBoundaries-IND-ADM2.geojson"
if not os.path.exists(SRC): urllib.request.urlretrieve(URL, SRC)
NAMES = {
    "Allahabad": "Prayagraj", "Faizabad": "Ayodhya", "Jyotiba Phule Nagar": "Amroha", "Kanshiram Nagar": "Kasganj", "Mahamaya Nagar": "Hathras", "Samli": "Shamli",
    "Sant Ravidas Nagar (Bhadohi)": "Bhadohi", "Kheri": "Lakhimpur Kheri", "Bara Banki": "Barabanki", "Gurgaon": "Gurugram", "Mewat": "Nuh", "Muktsar": "Sri Muktsar Sahib",
    "Hardwar": "Haridwar", "Garhwal": "Pauri Garhwal", "Lahul & Spiti": "Lahaul and Spiti", "Leh(Ladakh)": "Leh", "Badgam": "Budgam", "Bandipore": "Bandipora", "Baramula": "Baramulla",
    "Punch": "Poonch", "Shupiyan": "Shopian",
    "Bangalore": "Bengaluru Urban", "Bangalore Rural": "Bengaluru Rural", "Belgaum": "Belagavi", "Bellary": "Ballari", "Chikmagalur": "Chikkamagaluru", "Gulbarga": "Kalaburagi",
    "Mysore": "Mysuru", "Shimoga": "Shivamogga", "Tumkur": "Tumakuru",
    "Ahmadabad": "Ahmedabad", "Ahmadnagar": "Ahmednagar", "Banas Kantha": "Banaskantha", "Sabar Kantha": "Sabarkantha", "Dohad": "Dahod", "Kachchh": "Kutch", "Mahesana": "Mehsana",
    "Panch Mahals": "Panchmahal", "The Dangs": "Dang", "Bid": "Beed", "Buldana": "Buldhana", "Gondiya": "Gondia", "Mumbai": "Mumbai City",
    "Khandwa (East Nimar)": "Khandwa", "Khargone (West Nimar)": "Khargone", "Narsimhapur": "Narsinghpur", "Agar": "Agar Malwa", "Baloda Bazar": "Baloda Bazar-Bhatapara",
    "Dakshin Bastar Dantewada": "Dantewada", "Uttar Bastar Kanker": "Kanker", "Kabeerdham": "Kabirdham", "Gaurella Pendra Marwahi": "Gaurela-Pendra-Marwahi",
    "Chittaurgarh": "Chittorgarh", "Dhaulpur": "Dholpur", "Ganganagar": "Sri Ganganagar", "Jalor": "Jalore", "Jhunjhunun": "Jhunjhunu",
    "Anugul": "Angul", "Baudh": "Boudh", "Debagarh": "Deogarh", "Jagatsinghapur": "Jagatsinghpur", "Jajapur": "Jajpur", "Kendujhar": "Keonjhar", "Baleshwar": "Balasore",
    "Barddhaman": "Purba Bardhaman", "Paschim Barddhaman": "Paschim Bardhaman", "Darjiling": "Darjeeling", "Haora": "Howrah", "Hugli": "Hooghly", "Koch Bihar": "Cooch Behar",
    "Maldah": "Malda", "North Twenty Four Parganas": "North 24 Parganas", "South Twenty Four Parganas": "South 24 Parganas", "Puruliya": "Purulia",
    "Kaimur (Bhabua)": "Kaimur", "Pashchim Champaran": "West Champaran", "Purba Champaran": "East Champaran", "Kodarma": "Koderma", "Pashchimi Singhbhum": "West Singhbhum",
    "Purbi Singhbhum": "East Singhbhum", "Sahibganj": "Sahebganj",
    "Karbi Anglong East": "Karbi Anglong", "Karbi Anglong West": "West Karbi Anglong", "Ribhoi": "Ri-Bhoi", "Sipahijula": "Sepahijala", "Aravali": "Aravalli",
    "Hydrabad": "Hyderabad", "Bhadradri": "Bhadradri Kothagudem", "Jayashankar": "Jayashankar Bhupalpally", "Jogulamba": "Jogulamba Gadwal", "Komaram Bheem": "Kumuram Bheem Asifabad",
    "Medchal": "Medchal-Malkajgiri", "Rangareddy": "Ranga Reddy", "Warangal (R)": "Warangal Rural", "Warangal (U)": "Warangal Urban", "Yadadri Bhongiri": "Yadadri Bhuvanagiri",
    "Kadapa(YSR)": "YSR Kadapa", "Sri Potti Sriramulu Nellore": "Nellore",
    "Chengalputtu": "Chengalpattu", "Kancheepuram": "Kanchipuram", "Kanniyakumari": "Kanyakumari", "The Nilgiris": "Nilgiris", "Thoothukkudi": "Thoothukudi", "Thiruvallur": "Tiruvallur",
    "Thiruvarur": "Tiruvarur", "Tirupathur": "Tirupattur", "Nicobars": "Nicobar", "North  & Middle Andaman": "North and Middle Andaman", "Dadra & Nagar Haveli": "Dadra and Nagar Haveli"}
IN_STATE = {("Bijapur", "Karnataka"): "Vijayapura", ("Raigarh", "Maharashtra"): "Raigad", **{(n, "Delhi"): f"{n} Delhi" for n in ("Central", "East", "North", "North East", "North West", "South",
            "South East", "South West", "West")}, **{(f"{n} District", "Sikkim"): f"{n} Sikkim" for n in ("East", "North", "South", "West")}}
STATE = {"Mahe": "Puducherry", "Yanam": "Puducherry", "Karaikal": "Puducherry", "Puducherry": "Puducherry", "Daman": "Dadra and Nagar Haveli and Daman and Diu",
         "Diu": "Dadra and Nagar Haveli and Daman and Diu", "Lakshadweep": "Lakshadweep"}                    # small places, off Natural Earth's shapes
SHORT = {"Dadra and Nagar Haveli and Daman and Diu": "Daman and Diu", "Andaman and Nicobar": "Andaman and Nicobar Islands"}
COUNT = {       # as of 2020: the file doesn't have Charkhi Dadri (Haryana, 2016, still in Bhiwani) or Noklak (Nagaland, 2021, still in Tuensang)
         "Andhra Pradesh": 13, "Arunachal Pradesh": 25, "Assam": 33, "Bihar": 38, "Chhattisgarh": 28, "Goa": 2, "Gujarat": 33, "Haryana": 21, "Himachal Pradesh": 12, "Jharkhand": 24,
         "Karnataka": 30, "Kerala": 14, "Madhya Pradesh": 52, "Maharashtra": 36, "Manipur": 16, "Meghalaya": 11, "Mizoram": 11, "Nagaland": 11, "Odisha": 30, "Punjab": 22, "Rajasthan": 33,
         "Sikkim": 4, "Tamil Nadu": 38, "Telangana": 33, "Tripura": 8, "Uttar Pradesh": 75, "Uttarakhand": 13, "West Bengal": 23, "Andaman and Nicobar": 3, "Chandigarh": 1,
         "Dadra and Nagar Haveli and Daman and Diu": 3, "Delhi": 11, "Jammu and Kashmir": 20, "Ladakh": 2, "Lakshadweep": 1, "Puducherry": 4}

# east of the Bhutan Gate; Jaigaon, on the other side of the street, stays in India
PHUENTSHOLING = shapely.Polygon([(89.3805, 26.87), (89.3805, 26.858), (89.383, 26.856), (89.3862, 26.8512), (89.3862, 26.848), (89.396, 26.848), (89.396, 26.87)])

def km2(g): return g.area * 12365 * math.cos(math.radians(g.centroid.y)) if not g.is_empty else 0
def polys(g, least=0): return shapely.union_all([p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type == "Polygon" and km2(p) > least])

feats = json.load(open(SRC))["features"]; assert len(feats) == 735
names = [f["properties"]["shapeName"].strip() for f in feats]
geoms = list(shapely.coverage_simplify([shape(f["geometry"]) for f in feats], 0.0005))                   # ~50 m, neighbours keep a common border
ne = {f["properties"]["ADM0_A3"]: shape(f["geometry"]).buffer(0) for f in json.load(open("data/boundary/ne_10m_admin_0_countries.geojson"))["features"]}
tree = shapely.STRtree(geoms); union = shapely.union_all(geoms)
for a3 in ("CHN", "KAS", "PAK"):
    cut = [p for p in shapely.get_parts(union.intersection(ne[a3])) if km2(p) >= 100]
    print("cut back to Natural Earth's border with", a3, [(round(km2(p)), round(p.centroid.x, 1), round(p.centroid.y, 1)) for p in cut])
    cut = shapely.union_all(cut)
    for i in tree.query(cut, predicate="intersects"):
        b = km2(geoms[i]); geoms[i] = polys(geoms[i].difference(cut), 1)
        if b - km2(geoms[i]) > 20: print("  ", names[i], round(b), "->", round(km2(geoms[i])))
cn = shapely.union_all([shape(f["geometry"]) for f in json.load(open(CN))["features"]])                  # the slivers under 100 km2: China's regions stay as they are
for i in tree.query(cn, predicate="intersects"):
    b = km2(geoms[i]); geoms[i] = polys(geoms[i].difference(cn), 1)
    if b - km2(geoms[i]) > 5: print("   China's regions keep", round(b - km2(geoms[i])), "km2 at", names[i])
bt = shapely.union_all([ne["BTN"].intersection(shapely.box(88.9, 26.6, 89.35, 27.1)), PHUENTSHOLING])
for i in tree.query(bt, predicate="intersects"):
    b = km2(geoms[i]); geoms[i] = polys(geoms[i].difference(bt), 1); print("   Bhutan's southwest:", round(b - km2(geoms[i]), 1), "km2 off", names[i])
k = names.index("DATA NOT AVAILABLE"); rest = shapely.get_parts(polys(geoms[k].intersection(ne["IND"]), 1))
del names[k], geoms[k]
print("Indian side of the unnamed unit:", [(round(km2(p)), round(p.centroid.x, 2), round(p.centroid.y, 2)) for p in rest])
tree = shapely.STRtree(geoms)
for p in rest:                          # a strip along several districts: each gets the part nearest to it
    near = [i for i in tree.query(p.buffer(0.001), predicate="intersects")]
    if not near: print("   dropped", round(km2(p)), p.centroid.wkt); continue
    pts = [shapely.Point(c) for i in near for c in shapely.get_coordinates(shapely.segmentize(geoms[i].boundary.intersection(p.buffer(0.01)), 0.005))]
    own = [i for i in near for _ in shapely.get_coordinates(shapely.segmentize(geoms[i].boundary.intersection(p.buffer(0.01)), 0.005))]
    pt = shapely.STRtree(pts); got = collections.defaultdict(list)
    if len(near) == 1: got[near[0]].append(p)
    else:
        for c in shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(pts), extend_to=p.envelope)):
            got[own[int(pt.nearest(c.representative_point() if not len(q := pt.query(c, predicate="contains")) else pts[q[0]]))]].append(c.intersection(p))
    for i, parts in got.items():
        geoms[i] = polys(shapely.union_all([geoms[i], *parts]).buffer(1e-6).buffer(-1e-6)); print("  ", round(sum(map(km2, parts)), 1), "km2 to", names[i])

r = shapefile.Reader("data/boundary/ne_10m_admin_1_states_provinces.shp")
states = [(shape(s.__geo_interface__).buffer(0), rec["name"]) for s, rec in zip(r.shapes(), r.records()) if rec["adm0_a3"] == "IND"]
out, per, seen = [], collections.Counter(), set()
for name, g in zip(names, geoms):
    st = STATE.get(name) or max(states, key=lambda t: (t[0].intersection(g).area, -t[0].distance(g)))[1]
    new = IN_STATE.get((name, st)) or NAMES.get(name, name); seen |= {name, (name, st)}; per[st] += 1
    lab = new if new == st else f"{new}, {SHORT.get(st, st)}"
    if name in ("Chandigarh", "Lakshadweep", "Dadra & Nagar Haveli"): lab = new
    out.append({"type": "Feature", "properties": {"label": lab, "state": st}, "geometry": mapping(g)})
print(len(out), "districts; states that differ from the official number:", {s: (per[s], COUNT.get(s)) for s in per.keys() | COUNT.keys() if per[s] != COUNT.get(s)})
print("names not in the file", [n for n in [*NAMES, *IN_STATE, *STATE] if n not in seen])
dup = [l for l, n in collections.Counter(f["properties"]["label"] for f in out).items() if n > 1]; print("duplicate labels", dup)
out = json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 5))
for f in out:
    g = shape(f["geometry"])
    if not g.is_valid: f["geometry"] = mapping(polys(g.buffer(0)))
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/in-districts.geojson", "w"), ensure_ascii=False)
assert len(out) == 734 and not dup and per == COUNT
