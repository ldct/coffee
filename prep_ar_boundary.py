"""Region boundaries for Argentina -> data/boundary/ar-departments.geojson, WGS84, one feature per department with a `label`.
Sources: geoBoundaries gbOpen ARG ADM2 (Instituto Geográfico Nacional via OCHA ROLAC, 2020, CC BY 3.0 IGO; 70 MB) for the shapes, and the national address
service Georef (datos.gob.ar, also from the IGN, CC BY 4.0; 1 MB, coarser shapes) for the official names, the provinces and two missing units.
The file has 525 units: the departments, the 135 partidos of Buenos Aires province and the 15 comunas of the city of Buenos Aires. Itatí (Corrientes) is merged
into San Luis del Palmar in it, and Tolhuin (Tierra del Fuego, split off in 2017) into Río Grande and Ushuaia; both are cut out with Georef's shape: 527 regions.
Not in the file, and not in the regions: Georef's "Islas del Atlántico Sur" and "Antártida Argentina", which are separate units in Natural Earth and the world view.
In the Southern Patagonian Ice Field, where part of the border isn't settled, the regions stop at Natural Earth's line.
Labels: "Rosario, Santa Fe", "Capital, Salta", "Comuna 14 (Palermo), Ciudad de Buenos Aires".
Usage: prep_ar_boundary.py"""
import collections, json, math, os, subprocess
import shapely
from shapely.geometry import shape, mapping
SRC = {"geoBoundaries-ARG-ADM2.geojson": "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/ARG/ADM2/geoBoundaries-ARG-ADM2.geojson",
       "georef-ARG-departamentos.geojson": "https://infra.datos.gob.ar/georef/departamentos.geojson"}
for fn, url in SRC.items():      # curl: geoBoundaries answers Python's urllib with 403
    if not os.path.exists(f"data/boundary/{fn}"): subprocess.run(["curl", "-fsSL", "-o", f"data/boundary/{fn}", url], check=True)
BARRIOS = {1: "Retiro, San Nicolás", 2: "Recoleta", 3: "Balvanera, San Cristóbal", 4: "La Boca, Barracas", 5: "Almagro, Boedo", 6: "Caballito", 7: "Flores", 8: "Villa Lugano",
           9: "Mataderos, Liniers", 10: "Floresta, Versalles", 11: "Villa Devoto", 12: "Villa Urquiza, Saavedra", 13: "Belgrano, Núñez", 14: "Palermo", 15: "Villa Crespo, Chacarita"}   # the best-known ones
CITY, TDF = "Ciudad de Buenos Aires", "Tierra del Fuego"
COUNT = {"Buenos Aires": 135, "Santiago del Estero": 27, "Córdoba": 26, "Corrientes": 25, "Chaco": 25, "Salta": 23, "La Pampa": 22, "Santa Fe": 19, "San Juan": 19, "Mendoza": 18, "La Rioja": 18,
         "Entre Ríos": 17, "Misiones": 17, "Tucumán": 17, "Neuquén": 16, "Catamarca": 16, "Jujuy": 16, CITY: 15, "Chubut": 15, "Río Negro": 13, "San Luis": 9, "Formosa": 9, "Santa Cruz": 7, TDF: 3}

def load(fn): return json.load(open(f"data/boundary/{fn}"))["features"]
def km2(g): return shapely.transform(g, lambda c: c * [math.cos(math.radians(g.centroid.y)), 1]).area * 111.2 ** 2
def polys(g): return shapely.union_all([p for p in shapely.get_parts(shapely.get_parts(shapely.make_valid(g))) if p.geom_type == "Polygon"])   # collections can hold MultiPolygons
def prov(p): return {"Ciudad Autónoma de Buenos Aires": CITY}.get(p, TDF if p.startswith(TDF) else p)

geo = [(polys(shape(f["geometry"])), f["properties"]["nombre"], prov(f["properties"]["provincia"]["nombre"])) for f in load("georef-ARG-departamentos.geojson")]
OUT = ("Antártida Argentina", "Islas del Atlántico Sur")
geo = [x for x in geo if x[1] not in OUT]
tree = shapely.STRtree([g for g, _, _ in geo])
raw = [shape(f["geometry"]) for f in load("geoBoundaries-ARG-ADM2.geojson")]
geoms = [polys(g) for g in shapely.coverage_simplify(raw, 0.0005)]      # ~50 m, neighbours keep a common border
units = {}
for r, g in zip(raw, geoms):
    a, i = max((geo[i][0].intersection(r).area / r.area, i) for i in tree.query(r)); assert a > (0.5 if geo[i][1] in ("Río Grande", "San Luis del Palmar") else 0.8), (geo[i][1:], a)
    assert abs(km2(g) / km2(r) - 1) < 0.02 and geo[i][1:] not in units, (geo[i][1:], km2(r), km2(g))
    units[geo[i][1:]] = g
def cut(new, olds):              # the part of `olds` that Georef gives `new`; slivers along the outer border go with it
    n = next(g for g, a, b in geo if (a, b) == new); parts = []
    for o in olds:
        main = polys(units[o].difference(n).buffer(-0.006).buffer(0.0065).intersection(units[o]))
        part = polys(units[o].difference(main).intersection(n.buffer(0.02)))      # not the slivers and islets elsewhere along the coast
        parts.append(part); units[o] = polys(units[o].difference(part))
    units[new] = polys(shapely.union_all(parts)); print("cut out", new, round(km2(units[new])), "km2, Georef", round(km2(n)))
cut(("Itatí", "Corrientes"), [("San Luis del Palmar", "Corrientes")])
cut(("Tolhuin", TDF), [("Río Grande", TDF), ("Ushuaia", TDF)])
ush = next(g for g, a, b in geo if a == "Ushuaia")      # south of Tolhuin the file's old Río Grande reaches into what is Ushuaia now
rg = [p for p in shapely.get_parts(units["Río Grande", TDF])]; mv = [p for p in rg if p.intersection(ush).area > 0.5 * p.area]
units["Río Grande", TDF] = polys(shapely.union_all([p for p in rg if p not in mv])); units["Ushuaia", TDF] = polys(shapely.union_all([units["Ushuaia", TDF], *mv]))
print("moved to Ushuaia", [round(km2(p)) for p in mv], "km2")
ne = {f["properties"]["ADM0_A3"]: shape(f["geometry"]).buffer(0) for f in load("ne_10m_admin_0_countries.geojson")}
ice = shapely.union_all([ne["CHL"], ne["SPI"]]).intersection(shapely.box(-74, -51, -72.9, -48.8))      # SPI: Natural Earth's unit for the part without an agreed border
for k, g in units.items():
    if g.intersects(ice): units[k] = polys(g.difference(ice)); print("ice field:", k, round(km2(g) - km2(units[k])), "km2 cut off")

out = []
for (n, p), g in units.items():
    lab = f"{n} ({BARRIOS[int(n.split()[1])]})" if p == CITY else n
    out.append({"type": "Feature", "properties": {"name": n, "province": p, "label": f"{lab}, {p}"}, "geometry": mapping(g)})
per = collections.Counter(p for _, p in units)
print(len(out), "regions:", dict(per))
assert per == COUNT and len({f["properties"]["label"] for f in out}) == 527
out = json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 5))
for f in out:
    g = shape(f["geometry"])
    if not g.is_valid: f["geometry"] = mapping(polys(g)); assert polys(g).area > 0.99 * g.area, f["properties"]
G = [shape(f["geometry"]) for f in out]; u = shapely.union_all(G)
holes = [shapely.Polygon(r) for p in shapely.get_parts(u) for r in p.interiors]
print("bounds", u.bounds, "area", round(sum(map(km2, G))), "km2; overlap", round(sum(g.area for g in G) - u.area, 6), "holes over 1 km2:",
      [(round(h.centroid.x, 2), round(h.centroid.y, 2), round(km2(h))) for h in holes if km2(h) > 1])
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/ar-departments.geojson", "w"), ensure_ascii=False)
print("; ".join(sorted(f["properties"]["label"] for f in out)))
