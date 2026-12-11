#!/usr/bin/env python3
"""Create Vita-compatible indexed PNG artwork from the original supplied WebP files."""
from pathlib import Path
import sys
from PIL import Image, ImageChops, ImageDraw

src, out = map(Path, sys.argv[1:])
live = out / "livearea" / "contents"
live.mkdir(parents=True, exist_ok=True)
res = Image.Resampling.LANCZOS

def save_png(image, path, size, alpha=False):
    image = image.convert("RGBA" if alpha else "RGB").resize(size, res)
    method = Image.Quantize.FASTOCTREE if alpha else Image.Quantize.MEDIANCUT
    image = image.quantize(colors=256, method=method)
    image.save(path, optimize=True, bits=8)
    with Image.open(path) as check:
        assert check.size == size and check.mode == "P"
        if alpha:
            opacity = check.convert("RGBA").getchannel("A")
            assert opacity.getextrema()[0] == 0, "Missing transparent background"
            assert opacity.getextrema()[1] == 255, "Logo must remain opaque"
            assert "transparency" in check.info, "Missing indexed PNG tRNS"
    print(f"LiveArea: {path.name} {size[0]}x{size[1]} indexed PNG" + (" with alpha" if alpha else ""))

def startup_alpha(image):
    """Key only near-white matte connected to the image exterior.
    Preserve yellow/blue artwork and enclosed white details; resize RGBA
    before quantizing, so edges blend naturally with the LiveArea.
    """
    rgba = image.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] < 255:
        return rgba
    w, h = rgba.size
    mask = Image.new("L", (w, h))
    mask.putdata([
        255 if min(r, g, b) >= 225 and max(r, g, b) - min(r, g, b) <= 30 else 0
        for r, g, b, a in rgba.getdata()
    ])
    padded = Image.new("L", (w + 2, h + 2), 255)
    padded.paste(mask, (1, 1))
    ImageDraw.floodfill(padded, (0, 0), 128)
    exterior = padded.crop((1, 1, w + 1, h + 1))
    alpha = exterior.point(lambda v: 0 if v == 128 else 255)
    rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), alpha))
    return rgba

# Keep the entire wide logo; extend its edge colours vertically rather
# than stretching or cutting the original artwork.
with Image.open(src / "bg.webp") as source:
    bg = source.convert("RGB")
w,h=840,500
scaled=bg.resize((w,round(bg.height*w/bg.width)),res)
top=(h-scaled.height)//2
assert top>=0
bottom=h-top-scaled.height
canvas=Image.new("RGB",(w,h))
if top:
    canvas.paste(scaled.crop((0,0,w,1)).resize((w,top)),(0,0))
canvas.paste(scaled,(0,top))
if bottom:
    canvas.paste(scaled.crop((0,scaled.height-1,w,scaled.height)).resize((w,bottom)),(0,top+scaled.height))
save_png(canvas,live/"bg.png",(840,500))
with Image.open(src/"icon0.webp") as img:
    save_png(img,out/"icon0.png",(128,128))
with Image.open(src/"startup.webp") as img:
    save_png(startup_alpha(img),live/"startup.png",(280,158),alpha=True)
(live/"template.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<livearea style="a1" format-ver="01.00" content-rev="1">
  <livearea-background><image>bg.png</image></livearea-background>
  <gate><startup-image>startup.png</startup-image></gate>
</livearea>
""",encoding="utf-8")
