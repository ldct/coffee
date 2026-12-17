import json, sys
from PIL import Image, ImageDraw
chains = [c for c in json.load(open(sys.argv[1])) if c.get("logo")]
sheet = Image.new("RGB", (8*140, ((len(chains)+7)//8)*160), "#ddd"); d = ImageDraw.Draw(sheet)
for i, c in enumerate(chains):
    im = Image.open("web" + c["logo"] if c["logo"].startswith("/") else "web/" + c["logo"]).convert("RGBA")
    x, y = (i % 8)*140+6, (i//8)*160+6
    sheet.paste(Image.new("RGB", (128,128), "white"), (x, y)); sheet.paste(im, (x, y), im)
    d.text((x, y+134), f"{c['id']} {im.size[0]}x{im.size[1]}", fill="black")
sheet.save(sys.argv[2])
