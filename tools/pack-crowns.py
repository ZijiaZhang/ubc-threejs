"""Writes public/ground/Crowns.webp: where the crowns of the campus trees are, for
the leaves and the moss on walks and roads, see litter() in src/gpu-ground.js.

    python tools/pack-crowns.py [folder with public/]

Made from the list of the trees alone. Run it after that list changes. 1024 px
over 4096 m on the address of ground/Condition.png, white where no tree stands
(the compressed road masks of phones with WebGL have no crowns, which reads as
white). A conifer drops little on a walk and counts for less than half.
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIZE, PAD, CONIFER = 4096, 1024, .45
root = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "public"
models = json.loads((root / "trees/cells/index.json").read_text(encoding="utf8"))["models"]
mall = {row[0]: row for row in json.loads((root / "trees/mall.json").read_text(encoding="utf8"))}
# Byte planes, see restoreRows() in src/plant-codec.js: id, species, root, axes.
raw = np.frombuffer(gzip.decompress((root / "trees/cells/trunks.bin").read_bytes()), "u1")
rows = raw.reshape(35, -1).T
place = rows[:, 5:17].copy().view("<f4")
axes = rows[:, 17:35].copy().view("<i2") / 2048
cover = np.zeros((SIZE, SIZE), "f4")
for i, (kind, (x, _, z), a) in enumerate(zip(rows[:, 4], place, axes)):
    if i in mall:
        radius, share = mall[i][2] / 2, 1
    elif kind < len(models):
        radius = max(1.2, models[kind]["width"] * np.hypot(a[0], a[6]) / 2)
        share = CONIFER if "fir" in models[kind]["name"] else 1
    else:
        radius, share = 5, 1
    u, v = x + PAD, z + PAD
    left, right, top, bottom = int(u - radius), int(u + radius) + 2, int(v - radius), int(v + radius) + 2
    if left < 0 or top < 0 or right > SIZE or bottom > SIZE:
        continue
    y, x = np.mgrid[top:bottom, left:right]
    disc = np.clip((1.05 - np.hypot(x + .5 - u, y + .5 - v) / radius) * 4, 0, 1) * share
    cover[top:bottom, left:right] = np.maximum(cover[top:bottom, left:right], disc)
out = root / "ground/Crowns.webp"
image = Image.fromarray((255 - cover * 255).round().astype("u1")).resize((1024, 1024), Image.BOX)
image.transpose(Image.FLIP_TOP_BOTTOM).save(out, quality=55, method=6)
print(len(rows), "trees", out.stat().st_size, "bytes")
