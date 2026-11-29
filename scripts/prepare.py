"""Convert a post folder's slides to Instagram-ready JPEGs (1080x1350, sRGB).

Usage: python scripts/prepare.py posts/2026-11-29 [more folders...]
Writes _site/<folder>/slide1.jpg ... and validates caption.txt.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

W, H = 1080, 1350
MAX_SLIDES = 20          # Meta: carousels are limited to 20 items
MAX_CAPTION = 2200       # Instagram caption limit
MAX_HASHTAGS = 30
MAX_BYTES = 8 * 1024 * 1024
SLIDE_RE = re.compile(r"^slide(\d+)\.(png|jpe?g|webp)$", re.IGNORECASE)  # slide-carousel-preview.png is ignored


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


def slides_in(folder: Path):
    found = {}
    for p in folder.iterdir():
        m = SLIDE_RE.match(p.name)
        if m:
            n = int(m.group(1))
            if n in found:
                fail(f"{folder}: two files for slide {n} ({found[n].name}, {p.name})")
            found[n] = p
    if not found:
        fail(f"{folder}: no slide1.png ... slideN.png files found")
    nums = sorted(found)
    if nums != list(range(1, len(nums) + 1)):
        fail(f"{folder}: slides must be numbered 1..N with no gaps, found {nums}")
    if len(nums) < 2:
        fail(f"{folder}: a carousel needs at least 2 slides, found 1")
    if len(nums) > MAX_SLIDES:
        fail(f"{folder}: {len(nums)} slides; Instagram allows at most {MAX_SLIDES}")
    return [found[n] for n in nums]


def to_jpeg(src: Path, dst: Path):
    im = Image.open(src)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    if im.size != (W, H):
        ratio = im.width / im.height
        if abs(ratio - W / H) > 0.01:
            print(f"::warning::{src.name} is {im.width}x{im.height}, not 4:5. "
                  f"Padding to 1080x1350 so nothing is cropped.")
            pad = im.getpixel((0, 0))
            im = ImageOps.pad(im, (W, H), method=Image.LANCZOS, color=pad)
        else:
            im = im.resize((W, H), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    for q in (92, 85, 75):
        im.save(dst, "JPEG", quality=q, optimize=True, progressive=False)
        if dst.stat().st_size <= MAX_BYTES:
            return
    fail(f"{src.name} is still over 8 MB as JPEG")


def check_caption(folder: Path):
    cap = folder / "caption.txt"
    if not cap.exists():
        fail(f"{folder}: caption.txt is missing")
    text = cap.read_text(encoding="utf-8").strip()
    if not text:
        fail(f"{folder}: caption.txt is empty")
    if len(text) > MAX_CAPTION:
        fail(f"{folder}: caption is {len(text)} characters; the limit is {MAX_CAPTION}")
    tags = re.findall(r"#\w+", text)
    if len(tags) > MAX_HASHTAGS:
        fail(f"{folder}: caption has {len(tags)} hashtags; the limit is {MAX_HASHTAGS}")


def main(folders):
    for f in folders:
        folder = Path(f.strip("/"))
        if not folder.is_dir():
            fail(f"folder not found: {folder}")
        check_caption(folder)
        slides = slides_in(folder)
        for i, s in enumerate(slides, 1):
            to_jpeg(s, Path("_site") / folder / f"slide{i}.jpg")
        print(f"{folder}: {len(slides)} slides converted to 1080x1350 JPEG")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        fail("usage: prepare.py <folder> [folder...]")
    main(sys.argv[1:])
