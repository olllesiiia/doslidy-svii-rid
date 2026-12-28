#!/usr/bin/env python3
"""Вирізка запису зі скана. Оригінал не змінюється.
  crop.py scan.jpg grid.jpg --grid              сітка з відсотками, щоб знайти запис
  crop.py scan.jpg out.jpg LEFT TOP RIGHT BOTTOM [--pad 1]   межі у відсотках (0-100)"""
import argparse, os
from PIL import Image, ImageDraw, ImageFont, ImageOps
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('src'); a.add_argument('out'); a.add_argument('box', nargs='*', type=float)
a.add_argument('--grid', action='store_true'); a.add_argument('--pad', type=float, default=1)
a = a.parse_args()
if os.path.abspath(a.src) == os.path.abspath(a.out): raise SystemExit('Вихідний файл не може замінити оригінал')
im = ImageOps.exif_transpose(Image.open(a.src)).convert('RGB'); W, H = im.size
if a.grid:
    im.thumbnail((1600, 1600)); w, h = im.size; d = ImageDraw.Draw(im); f = ImageFont.load_default(18)
    for p in range(10, 100, 10):
        d.line([(w*p/100, 0), (w*p/100, h)], fill=(220, 60, 40)); d.line([(0, h*p/100), (w, h*p/100)], fill=(220, 60, 40))
        for x, y in ((w*p/100+3, 3), (3, h*p/100+2)):
            d.rectangle([x-2, y, x+24, y+20], fill='white'); d.text((x, y), str(p), fill=(180, 30, 20), font=f)
else:
    if len(a.box) != 4: raise SystemExit('Потрібні чотири межі у відсотках: LEFT TOP RIGHT BOTTOM')
    l, t, r, b = a.box
    if not (0 <= l < r <= 100 and 0 <= t < b <= 100): raise SystemExit('Межі мають бути від 0 до 100, LEFT < RIGHT, TOP < BOTTOM')
    im = im.crop((int(max(0, l-a.pad)*W/100), int(max(0, t-a.pad)*H/100), int(min(100, r+a.pad)*W/100), int(min(100, b+a.pad)*H/100)))
    if im.width > 1800: im.thumbnail((1800, 4000))
im.save(a.out, quality=88); print(a.out, im.size)
