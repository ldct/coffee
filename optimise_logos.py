"""Shrink logo PNGs in place, keeping their names: pngquant (lossy palette, quality 80-100, metadata such as ICC profiles
stripped; a logo that can't reach that quality is left as it is), then optipng (lossless). Without pngquant/optipng
(apt install pngquant optipng) it falls back to Pillow's optimize. fetch_logos.py runs this on every logo it saves.
Usage: optimise_logos.py [FILE.png ...]   (default: every file in web/logos/)"""
import glob, os, shutil, subprocess, sys

def optimise(path):
    if shutil.which("pngquant"):
        subprocess.run(["pngquant", "--quality=80-100", "--speed", "1", "--strip", "--skip-if-larger", "--force",
                        "--output", path, "--", path], stderr=subprocess.DEVNULL)   # exit 98/99 = not smaller/good enough: unchanged
    if shutil.which("optipng"):
        subprocess.run(["optipng", "-quiet", "-fix", "-o5", "-strip", "all", path])   # best effort
    elif not shutil.which("pngquant"):
        from PIL import Image
        im = Image.open(path); im.load(); im.info.pop("icc_profile", None); im.save(path, optimize=True)

if __name__ == "__main__":
    files = sys.argv[1:] or sorted(glob.glob("web/logos/*.png"))
    before = sum(map(os.path.getsize, files))
    for f in files: optimise(f)
    after = sum(map(os.path.getsize, files))
    print(f"{len(files)} logos: {before / 1e6:.2f} MB -> {after / 1e6:.2f} MB")
