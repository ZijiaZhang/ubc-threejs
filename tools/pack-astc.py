"""Offline iOS material maps. Run from the repo root after pack-mobile.mjs.
Requires Pillow, numpy and astc-encoder-py 0.1.12. No encoder ships to the phone.
"""
from concurrent.futures import ProcessPoolExecutor
import gzip
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image
from astc_encoder import ASTCConfig, ASTCContext, ASTCImage, ASTCProfile, ASTCSwizzle, ASTCType

root = Path("public")
destination = root / "mobile/astc"
chunk = 368 * 1024


def read(path, parts):
    data = b"".join((root / part).read_bytes() for part in parts.get(path, [path]))
    return Image.open(io.BytesIO(data)).convert("RGBA")


def next_mip(a, srgb):
    h, w, _ = a.shape
    shape = (max(1, w // 2), max(1, h // 2))
    if not srgb:
        return np.asarray(Image.fromarray(a, "RGBa").resize(shape, Image.Resampling.BOX))
    # As with gl.generateMipmap, average colour in linear space and alpha directly.
    x = a.astype(np.float32) / 255
    c = x[:, :, :3]
    x[:, :, :3] = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    x = np.stack([np.asarray(Image.fromarray(channel).resize(shape, Image.Resampling.BOX))
                  for channel in x.transpose(2, 0, 1)], axis=2)
    c = x[:, :, :3]
    x[:, :, :3] = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    return np.rint(x * 255).astype(np.uint8)


def encode(job):
    key, paths, parts, srgb, premultiply, flip = job
    images = [read(p, parts) for p in paths]
    w, h = images[0].size
    depth = len(images)
    assert all(im.size == (w, h) for im in images)
    if key == "surfaceDetail":
        wear = read("./ground/PaverWear.png", parts).resize((w, h), Image.Resampling.BOX)
        for i, im in enumerate(images):
            im.putalpha(wear.getchannel(i))
    if flip:
        images = [im.transpose(Image.Transpose.FLIP_TOP_BOTTOM) for im in images]
    layers = [np.asarray(im.convert("RGBa") if premultiply else im) for im in images]
    profile = ASTCProfile.LDR_SRGB if srgb else ASTCProfile.LDR
    ctx = ASTCContext(ASTCConfig(profile, 4, 4, 1, 60))
    swizzle = ASTCSwizzle.from_str("RGBA")
    packet = bytearray()
    pixels = 0
    while True:
        height, width, _ = layers[0].shape
        for a in layers:
            image = ASTCImage(ASTCType.U8, width, height, data=a.tobytes())
            data = ctx.compress(image, swizzle)
            assert len(data) == ((width + 3) // 4) * ((height + 3) // 4) * 16
            packet.extend(data)
            pixels += width * height
        if width == height == 1:
            break
        layers = [next_mip(a, srgb) for a in layers]
    files = []
    size = 0
    stem = key.removeprefix("./").replace("/", "-")
    for i in range(0, len(packet), chunk):
        path = destination / f"{stem}.{len(files)}.bin"
        compressed = gzip.compress(packet[i:i + chunk], compresslevel=6, mtime=0)
        assert len(compressed) <= 384 * 1024
        path.write_bytes(compressed)
        files.append("./" + path.relative_to(root).as_posix())
        size += len(compressed)
    return key, [w, h, depth, files], pixels * 4, len(packet), size


def main():
    destination.mkdir(parents=True, exist_ok=True)
    maps, parts = json.loads(subprocess.check_output(["node", "--input-type=module", "-e",
        "import { mobileMaps as m,mobileParts as p } from './src/mobile-maps.js';"
        "console.log(JSON.stringify([m,p]))"]))
    forest = json.loads((root / "trees/cells/index.json").read_text(encoding="utf8"))
    leaves = {"./trees/red-oak/leaf.webp"}
    for model in forest["models"]:
        if model["kind"] == "tree":
            for surface in model["meshes"]:
                if surface.get("map") and surface.get("cut"):
                    path = forest["aliases"].get(surface["map"], surface["map"])
                    leaves.add("./trees/" + path.removesuffix(".png") + ".webp")
    jobs = []
    for url in [*maps, "./ground/mulch.jpg", "./ground/mulch-detail.jpg", "./ground/PaverWear.png"]:
        # The paired facade normals must remain drawable on a 2D canvas.
        if url.endswith(("normal1.webp", "normal3.webp", "Condition.png", "Repairs.png",
                         "grass-detail.jpg", "asphalt-detail.jpg", "grit-detail.jpg")):
            continue
        tree = url.startswith("./trees/")
        srgb = (tree and url not in leaves and not url.endswith(("leaf-detail.webp", "relief.webp"))
                or "/base" in url or url.endswith(".jpg") and "detail" not in url)
        key = maps.get(url, url)
        jobs.append((key, [key], parts, srgb, url in leaves, not tree))
    jobs.append(("roadMasks", [maps[f"./ground/{k}.png"] for k in ("Condition", "Repairs")],
                 parts, False, False, True))
    jobs.append(("surfaceDetail", [maps[f"./ground/{k}-detail.jpg"] for k in ("grass", "asphalt", "grit")],
                 parts, False, False, True))
    catalog = {}
    raw = gpu = download = 0
    with ProcessPoolExecutor(max_workers=6) as pool:
        for key, entry, original, packed, compressed in pool.map(encode, jobs):
            catalog[key] = entry
            raw += original
            gpu += packed
            download += compressed
            print(key, original, packed, compressed, flush=True)
    out = "// Generated by tools/pack-astc.py\nexport const astcMaps = "
    Path("src/astc-maps.js").write_text(out + json.dumps(catalog, indent=2) + "\n", encoding="utf8")
    print(len(catalog), "RGBA bytes", raw, "ASTC bytes", gpu, "transfer bytes", download)


if __name__ == "__main__":
    main()
