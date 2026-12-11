#!/usr/bin/env python3
"""Create Vita-compatible indexed PNG artwork from the original supplied WebP files."""
from pathlib import Path
import sys
from PIL import Image

src, out = map(Path, sys.argv[1:])
live = out / "livearea" / "contents"
live.mkdir(parents=True, exist_ok=True)
res = Image.Resampling.LANCZOS

def save_png(image, path, size):
    image = image.convert("RGB").resize(size, res)
    image = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    image.save(path, optimize=True, bits=8)
    with Image.open(path) as check:
        assert check.size == size and check.mode == "P"
    print(f"LiveArea: {path.name} {size[0]}x{size[1]} indexed PNG")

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
    save_png(img,live/"startup.png",(280,158))
(live/"template.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<livearea style="a1" format-ver="01.00" content-rev="1">
  <livearea-background><image>bg.png</image></livearea-background>
  <gate><startup-image>startup.png</startup-image></gate>
</livearea>
""",encoding="utf-8")
