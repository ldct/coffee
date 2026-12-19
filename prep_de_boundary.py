"""Region boundaries for Germany -> data/boundary/bkg-DE-KRS-VG250.geojson, WGS84, one feature per Kreis with a `label`.
Shapes: BKG VG250 (Verwaltungsgebiete 1:250 000, Stand 01.01., layer VG250_KRS, ETRS89/UTM32; © GeoBasis-DE / BKG, Datenlizenz
Deutschland – Namensnennung – Version 2.0), from https://daten.gdz.bkg.bund.de/produkte/vg/vg250_ebenen_0101/aktuell/
vg250_01-01.utm32s.shape.ebenen.zip (67 MB; only VG250_KRS.* and VG250_LAN.* are kept, in data/boundary/vg250/).
Only the land parts (GF=4) are used, i.e. without the North Sea / Baltic coastal waters and Lake Constance: 401 Kreise
(Landkreise, Kreise, kreisfreie Städte and Stadtkreise, incl. Region Hannover, Städteregion Aachen, Regionalverband Saarbrücken).
Labels keep kreisfreie Stadt and Landkreis apart: "München, Bayern" (city), "Landkreis München, Bayern", "Kreis Dithmarschen,
Schleswig-Holstein", "Rhein-Sieg-Kreis, Nordrhein-Westfalen"; the city states are just "Berlin", "Hamburg", "Bremen".
Usage: prep_de_boundary.py"""
import json, os, urllib.request, zipfile, io, re
import shapefile, pyproj, shapely
from shapely.geometry import shape, mapping
D = "data/boundary/vg250"
URL = "https://daten.gdz.bkg.bund.de/produkte/vg/vg250_ebenen_0101/aktuell/vg250_01-01.utm32s.shape.ebenen.zip"
if not os.path.exists(f"{D}/VG250_KRS.shp"):
    os.makedirs(D, exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(URL).read()))
    for n in z.namelist():
        if re.search(r"/VG250_(KRS|LAN)\.", n): open(f"{D}/{os.path.basename(n)}", "wb").write(z.read(n))
tr = pyproj.Transformer.from_crs(25832, 4326, always_xy=True)
def wgs(g): return shapely.transform(g, lambda xy: __import__("numpy").column_stack(tr.transform(xy[:, 0], xy[:, 1])))
states = {rec["SN_L"]: rec["GEN"] for rec in shapefile.Reader(f"{D}/VG250_LAN.shp").records() if rec["GF"] == 4}
r = shapefile.Reader(f"{D}/VG250_KRS.shp")
feats = []
for s, rec in zip(r.shapes(), r.records()):
    if rec["GF"] != 4: continue                     # land only
    name, bez, st = rec["GEN"], rec["BEZ"], states[rec["SN_L"]]
    if bez in ("Landkreis", "Kreis") and not re.search(r"kreis|^Region|^Städteregion|^Regionalverband", name, re.I):
        name = f"{bez} {name}"                         # "Landkreis München", "Kreis Dithmarschen"
    label = name if name == st else f"{name}, {st}"   # Berlin, Hamburg, Bremen (city)
    g = wgs(shape(s.__geo_interface__)).simplify(0.0002)   # ~20 m
    feats.append({"type": "Feature", "properties": {"ars": rec["ARS"], "name": rec["GEN"], "bez": bez, "state": st, "label": label},
                  "geometry": mapping(g)})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/boundary/bkg-DE-KRS-VG250.geojson", "w"), ensure_ascii=False)
print(len(feats), "Kreise")
