"""Greek municipalities (dimoi) for the coffee map -> data/boundary/gr-municipalities.geojson: the 332 municipalities of 2021 and Mount Athos.
Shapes, codes and English names from ELSTAT (Hellenic Statistical Authority), census boundaries of 2021, in the Greek Grid (EPSG:2100); the first two digits
of the code are the regional unit, which gives the region. ELSTAT's transliteration is its own ("Aghios", "Pireas", "Rodos"), so names are changed to
the usual English ones. (geoBoundaries' GRC ADM3 is traced from a Wikimedia picture of 2010.) Labels: "Thessaloniki, Central Macedonia", "Chania, Crete".
Usage: prep_gr_boundary.py   (needs pyproj)"""
import io, json, os, re, subprocess, zipfile
import pyproj, shapefile, shapely
from shapely.geometry import shape, mapping
URL = "https://www.statistics.gr/documents/20181/1194366/DHMOI_2021.zip/55e3ba79-3475-70b8-5f8a-b912eeee389c"
ZIP = "data/boundary/elstat-GR-DHMOI-2021.zip"
if not os.path.exists(ZIP): subprocess.run(["curl", "-fsS", "-o", ZIP, URL], check=True)
z = zipfile.ZipFile(ZIP); part = {n[-3:]: io.BytesIO(z.read(n)) for n in z.namelist() if n[-4:] in (".shp", ".dbf", ".shx")}
r = shapefile.Reader(**part, encoding="utf-8")
# region -> last regional unit (first two digits of the code) in it
REGIONS = [("Eastern Macedonia and Thrace", 6), ("Central Macedonia", 13), ("Western Macedonia", 17), ("Epirus", 21), ("Thessaly", 26), ("Central Greece", 31), ("Ionian Islands", 36),
           ("Western Greece", 39), ("Peloponnese", 44), ("Attica", 52), ("North Aegean", 57), ("South Aegean", 70), ("Crete", 74), (None, 99)]
NAMES = {"Kerkyra and Diapontii Nissi": "Central Corfu and Diapontian Islands", "Voria Kerkyra": "North Corfu", "Notia Kerkyra": "South Corfu", "Paxi": "Paxos", "Ithaki": "Ithaca",
         "Rodos": "Rhodes", "Megisti": "Kastellorizo (Megisti)", "Thira": "Santorini (Thira)", "Ydra": "Hydra", "Pireas": "Piraeus", "Patra": "Patras", "Korinthos": "Corinth", "Sparti": "Sparta",
         "Delfi": "Delphi", "Thiva": "Thebes", "Levadia": "Livadeia", "Amaroussio": "Marousi", "Aghio Oros": "Mount Athos", "Iroiki Poli Naoussas": "Naousa", "Iera Poli Messologhiou": "Missolonghi",
         "Iroiki Nissos Psaron": "Psara", "Iroiki Nissos Kassou": "Kasos", "Inousses": "Oinousses", "Archea Olympia": "Ancient Olympia", "Oropedio Lassithiou": "Lasithi Plateau",
         "Markopoulo Messogheas": "Markopoulo", "Notio Pelio": "South Pelion", "Dytiki Mani": "West Mani", "Anatoliki Mani": "East Mani", "Dytiki Achaia": "West Achaia",
         "Dytiki Lesvos": "West Lesbos", "Anatoliki Samos": "East Samos", "Dytiki Samos": "West Samos", "Voria Kynouria": "North Kynouria", "Notia Kynouria": "South Kynouria",
         "Voria Tzoumerka": "North Tzoumerka", "Kentrika Tzoumerka": "Central Tzoumerka", "Naxos - Mikres Kyklades": "Naxos and Lesser Cyclades", "Pagheo": "Pangaio", "Aegaleo": "Egaleo",
         "Abelokipi - Menemeni": "Ampelokipoi-Menemeni", "Pylea - Chortiatis": "Pylaia-Chortiatis", "Nikea - Aghios Ioannis Rentis": "Nikaia-Agios Ioannis Rentis", "Paleo Faliro": "Palaio Faliro",
         "Peania": "Paiania", "Peonia": "Paionia", "Eordea": "Eordaia", "Kessariani": "Kaisariani", "Didymoticho": "Didymoteicho", "Trizina - Methana": "Troizinia-Methana", "Pinios": "Pineios",
         "Istiea - Aedipsos": "Istiaia-Aidipsos", "Emmanuel Pappas": "Emmanouil Pappas", "Ilio": "Ilion", "Zografos": "Zografou", "Vyron": "Vyronas", "Koropi": "Kropia", "Lavrio": "Lavreotiki",
         "Aegialia": "Aigialeia", "Ichalia": "Oichalia", "Rigas Fereos": "Rigas Feraios", "Oreokastro": "Oraiokastro", "Amynteo": "Amyntaio", "Astypalea": "Astypalaia", "Avdira": "Abdera"}
SS = [("Prossotsani", "Prosotsani"), ("Vissaltia", "Visaltia"), ("Thassos", "Thasos"), ("Alonnissos", "Alonnisos"), ("Mouressio", "Mouresi"), ("Karpenissi", "Karpenisi"), ("Meganissi", "Meganisi"),
      ("Elafonissos", "Elafonisos"), ("Monemvassia", "Monemvasia"), ("Lykovryssi", "Lykovrysi"), ("Metamorfossi", "Metamorfosi"), ("Dionyssos", "Dionysos"), ("Agathonissi", "Agathonisi"),
      ("Nissyros", "Nisyros"), ("Asteroussii", "Asterousia"), ("Chersonissos", "Hersonissos"), ("Vassilios", "Vasileios"), ("Kissamos", "Kisamos"), ("Agii ", "Agioi ")]
to_wgs = pyproj.Transformer.from_crs(2100, 4326, always_xy=True).transform
recs = [x.as_dict() for x in r.records()]; shapes = [shape(s.__geo_interface__) for s in r.shapes()]
assert len(recs) == 333 and all(g.is_valid for g in shapes)
simple = shapely.coverage_simplify(shapes, 25)               # metres, all at once, so that neighbours keep the same border
out = []
for x, g, s in zip(recs, shapes, simple):
    assert s.is_valid and abs(s.area / g.area - 1) < 0.02, x
    unit = int(x["CODE"][:2]); region = next(n for n, last in REGIONS if unit <= last)
    en = x["NAME_ENG"].replace("Municipality of ", "").strip()
    name = "Heraklion" if en == "Iraklio" and region == "Crete" else NAMES.pop(en, en)
    name = re.sub(r"\bAghi", "Agi", name).replace("Argh", "Arg").replace(" - ", "-")
    for a, b in SS: name = name.replace(a, b)
    out.append({"type": "Feature", "properties": {"code": x["CODE"], "name": name, "region": region, "label": f"{name}, {region}" if region else name},
                "geometry": mapping(shapely.transform(s, to_wgs, interleaved=False))})
assert not NAMES, NAMES                                      # every correction used
assert len({f["properties"]["label"] for f in out}) == 333
json.dump({"type": "FeatureCollection", "features": out}, open("data/boundary/gr-municipalities.geojson", "w"), ensure_ascii=False)
print(len(out), "regions"); print("; ".join(f["properties"]["label"] for f in out))
