"""Packs the shared picture of the small things for the page.

    python tools/lod-small/pack-sheet.py <folder with colour.png, surface.png and sheet.json> <folder for the result> [--only webp|astc]

The two pictures and the list of places come from the scripts that draw them. The result is laid over public/:

    props/small/sheet-*.webp        for computers: colour, the two slopes and the last channel, each as a picture of its own,
                                    because webp halves the resolution of colours and a canvas loses them where alpha is 0
    props/small/sheet.astc.*.bin    for phones: both layers with their mips, blocks of 8 x 8, gzip

Layer 0: rgb a factor of light, (byte/128)^2.2; alpha the roughness, a factor byte/128, but in the places with holes how much of
the pixel is there. Layer 1: r and a the slope along u and v, v = (byte-128)/127, slope = v*|v|.

Needs Pillow and numpy, for phones astc-encoder-py 0.1.12.
"""
import gzip
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

MARGIN, CHUNK = 4, 368 * 1024
# How much worse a block may get for being the same as an earlier one, which gzip then stores in three bytes.
ALIKE = (.65, 8.5)


def read(folder):
    colour = np.asarray(Image.open(folder / "colour.png").convert("RGBA"))
    surface = np.asarray(Image.open(folder / "surface.png").convert("RGB"))
    areas = json.loads((folder / "sheet.json").read_text(encoding="utf8"))["areas"]
    size = colour.shape[0]
    alpha = surface[..., 2].copy()
    for a in areas.values():
        if a.get("cut"):
            x, y, w, h = a["rect"]
            wide = 0 if a.get("repeat") else MARGIN
            at = slice(max(0, y - MARGIN), y + h + MARGIN), slice(max(0, x - wide), min(size, x + w + wide))
            alpha[at] = colour[..., 3][at]
    one = np.dstack([colour[..., :3], alpha])
    two = np.dstack([surface[..., 0]] * 3 + [surface[..., 1]])
    return one, two


def half(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def mips(one, two):
    """The mean of the light and of the slopes, not of the bytes."""
    c = np.dstack([(one[..., :3] / 128.) ** 2.2, one[..., 3:].astype(float)])
    v = (two[..., [0, 3]] - 128.) / 127
    s = v * np.abs(v)
    while True:
        b = np.dstack([128 * c[..., :3] ** (1 / 2.2), c[..., 3:]])
        t = 128 + 127 * np.sign(s) * np.sqrt(np.abs(s))
        yield [np.rint(np.clip(p, 0, 255)).astype(np.uint8) for p in (b, np.dstack([t[..., 0]] * 3 + [t[..., 1]]))]
        if len(c) == 1:
            return
        c, s = half(c), half(s)


def alike(a, data, back, one):
    """Blocks that look nearly like one shortly before are replaced by it."""
    h, w, _ = a.shape
    n, m = h // 8, w // 8
    cut = lambda p: p.reshape(n, 8, m, 8, 4).transpose(0, 2, 1, 3, 4).reshape(n * m, -1)[:, slice(None) if one else np.r_[[i for i in range(256) if i % 4 in (0, 3)]]].astype(np.float32)
    want, have = cut(a), cut(back)
    blocks = np.frombuffer(data, np.uint8).reshape(n * m, 16).copy()
    own = ((want - have) ** 2).sum(1)
    ring, looks, names, at = 96, np.full((96, want.shape[1]), 1e4, np.float32), [None] * 96, 0
    taken = 0
    for i in range(n * m):
        e = ((looks - want[i]) ** 2).sum(1)
        k = int(e.argmin())
        if e[k] <= own[i] * (1 + ALIKE[0]) + ALIKE[1] * want.shape[1]:
            blocks[i] = names[k]
            taken += 1
        else:
            looks[at], names[at] = have[i], blocks[i].copy()
            at = (at + 1) % ring
    return blocks.tobytes(), taken / (n * m)


def phone(one, two, to):
    from astc_encoder import ASTCConfig, ASTCContext, ASTCImage, ASTCProfile, ASTCSwizzle, ASTCType
    context, rgba = ASTCContext(ASTCConfig(ASTCProfile.LDR, 8, 8, 1, 60)), ASTCSwizzle.from_str("RGBA")
    packet = bytearray()
    for level in mips(one, two):
        for layer, a in enumerate(level):
            size = len(a)
            data = context.compress(ASTCImage(ASTCType.U8, size, size, data=a.tobytes()), rgba)
            if size >= 64:
                out = ASTCImage(ASTCType.U8, size, size)
                context.decompress(data, out, rgba)
                back = np.frombuffer(out.data, np.uint8).reshape(size, size, 4)
                data, share = alike(a, data, back, layer == 0)
                print("  ", size, "layer", layer, "off by", np.sqrt(((a[..., [0, 3]].astype(float) - back[..., [0, 3]]) ** 2).mean((0, 1))).round(1), f"alike {share:.2f}", flush=True)
            packet.extend(data)
    names, total = [], 0
    for i in range(0, len(packet), CHUNK):
        data = gzip.compress(bytes(packet[i:i + CHUNK]), 9, mtime=0)
        name = f"sheet.astc.{len(names)}.bin"
        (to / name).write_bytes(data)
        names.append(name)
        total += len(data)
    print("phone:", len(names), "files", total // 1000, "kB,", len(packet) // 1000, "kB on the card")


def computer(one, two, to):
    total = 0
    for name, picture, quality in (("colour", one[..., :3], 80), ("across", two[..., 0], 52), ("along", two[..., 3], 52), ("last", one[..., 3], 78)):
        path = to / f"sheet-{name}.webp"
        Image.fromarray(picture.copy()).save(path, quality=quality, method=6)
        total += path.stat().st_size
        print("  ", name, path.stat().st_size // 1000, "kB")
    print("computer:", total // 1000, "kB")


def main():
    folder, to = Path(sys.argv[1]), Path(sys.argv[2]) / "public/props/small"
    only = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--only" else ""
    to.mkdir(parents=True, exist_ok=True)
    one, two = read(folder)
    if only != "astc":
        computer(one, two, to)
    if only != "webp":
        phone(one, two, to)


if __name__ == "__main__":
    main()
