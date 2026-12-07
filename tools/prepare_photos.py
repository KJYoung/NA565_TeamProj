"""Shrink room photos for the web and strip their metadata (GPS location, camera details).

Rotates each image upright from its EXIF orientation, fits it within 1200 px, and saves it as a JPEG
(quality 82) in place; .png files become .jpg next to the original, which is then removed.
Files already under 300 kB, at most 1200 px and with no metadata are left alone.

usage: python3 tools/prepare_photos.py [docs/scans/photos]
"""
import sys
from pathlib import Path
from PIL import Image, ImageOps

root = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/scans/photos")
for f in sorted(p for p in root.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
    src = Image.open(f)
    if f.suffix.lower() != ".png" and f.stat().st_size < 300_000 and max(src.size) <= 1200 and not src.getexif():
        continue
    im = ImageOps.exif_transpose(src).convert("RGB")
    im.thumbnail((1200, 1200), Image.LANCZOS)
    out = f.with_suffix(".jpg")
    im.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    if out != f:
        f.unlink()
    print(f"{f} -> {out.name} {im.size[0]}x{im.size[1]}, {out.stat().st_size // 1000} kB")
