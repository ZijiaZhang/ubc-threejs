"""Small previews of the menu photos, for the row of places in the main menu.

    python tools/menu-small.py [public/menu] [public/menu-small]

Run it again after new photos in public/menu. Needs Pillow.
"""
import re
import sys
from pathlib import Path

from PIL import Image, ImageFilter

photos = Path(sys.argv[1] if len(sys.argv) > 1 else 'public/menu')
out = Path(sys.argv[2] if len(sys.argv) > 2 else 'public/menu-small')
outer = {15, 16, 17, 18, 19}  # src/destinations.js: not offered as a start
out.mkdir(parents=True, exist_ok=True)
total = 0
for file in sorted(photos.glob('*.webp')):
    light, place = re.fullmatch(r'(\w+)-(\d+)', file.stem).groups()
    if int(place) in outer:
        continue
    small = Image.open(file).convert('RGB').resize((320, 180), Image.LANCZOS)
    small = small.filter(ImageFilter.UnsharpMask(0.6, 40, 2))
    target = out / file.name
    small.save(target, quality=66 if light == 'sun' else 70, method=6)
    total += target.stat().st_size
print(len(list(out.glob('*.webp'))), 'previews,', round(total / 1024), 'KB')
