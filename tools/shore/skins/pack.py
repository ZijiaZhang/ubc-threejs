"""Pack the four computed reliefs of the shore (reliefs.mjs) for the page.

    node reliefs.mjs <raw>; python pack.py <raw> <public/shore>

Four rows (sand, stones, litter, bank) of four grey tiles (slope east, slope
north, tone, height): a WebP blurs colour, but not grey. Nothing here is a
photograph, so there is no licence to name.
"""
import sys, os
import numpy as np
from PIL import Image
raw, out = sys.argv[1:3]
a = np.fromfile(raw, 'u1').reshape(4, 1024, 1024, 4)
for size, quality, name in ((1024, 41, 'reliefs.webp'), (512, 44, 'reliefs-512.webp')):
    b = a if size == 1024 else np.rint(a.reshape(4, size, 2, size, 2, 4).mean((2, 4), dtype='f4')).astype('u1')
    sheet = np.concatenate([np.concatenate([layer[..., c] for c in range(4)], 1) for layer in b], 0)
    part = os.path.join(out, name + '.part')
    Image.fromarray(sheet).convert('RGB').save(part, 'webp', quality=quality, method=6)
    os.replace(part, os.path.join(out, name))
    print(name, os.path.getsize(os.path.join(out, name)))
