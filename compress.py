"""Precompress what the pages fetch: writes FILE.br (brotli -q 11) and FILE.gz (gzip -9) next to every compressible file in
web/, so serve/coffeeserve can send them as they are instead of gzipping on the fly at BestSpeed. Only files that are
missing or older than their source are redone. Run last, after make_pages.py (and again after editing app.js/agg.js/style.css).
web/coffee-CC/ are per-country build outputs that no page fetches; they are skipped."""
import os, re, subprocess, sys
EXT = {".json", ".geojson", ".bin", ".js", ".css", ".html", ".svg"}
done = 0
for root, dirs, files in os.walk("web"):
    dirs[:] = [d for d in dirs if not (root == "web" and re.fullmatch(r"coffee-[a-z]{2}", d))]
    for fn in files:
        p = os.path.join(root, fn)
        if os.path.splitext(fn)[1] not in EXT or os.path.getsize(p) < 1024: continue
        for suf, cmd in ((".br", ["brotli", "-q", "11", "-f", "-o", p + ".br", p]), (".gz", ["gzip", "-9", "-n", "-k", "-f", p])):
            if not os.path.exists(p + suf) or os.path.getmtime(p + suf) < os.path.getmtime(p):
                subprocess.run(cmd, check=True); done += 1
                if "-v" in sys.argv: print(p + suf, os.path.getsize(p), "->", os.path.getsize(p + suf))
print(done, "files compressed")
