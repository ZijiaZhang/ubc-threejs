"""Spatially stream the evaluated non-building meshes from export_props.py."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import re
import struct

import numpy as np

BASE = Path(__file__).resolve().parents[2] / "test-results/modular"
CACHE = BASE / "props-cache"
OUT = BASE / "raw/props"
HEDGE = "Parterre | Clipped boxwood"
# Large surfaces, midsize fittings, fine detail. Each triangle is stored exactly once.
CELL = np.array([96, 48, 24], dtype="f")
LEAVES = re.compile("leaf|leaves|hedge|flower|grass|evergreen|foliage|sprays?|salal|fern|ivy|sedge|turf")
WATER = {"pond", "water", "reflected sky", "reflecting water", "olive water", "riffle", "water glint", "eye"}
FOAM = {"water spray", "aerated crests", "spray", "drops"}

# Keep the glass class in the low nibble (collision, reflection and lighting)
# and flag only exposed panes in the high bit. A tint can otherwise turn a
# clear balustrade into the same swatch as an opaque panel or a lamp lens.
CLEAR = {
    "Entrance | Clear glass", "Arrival | Laminated glass", "Bosque | Patio guard glass",
    "Lam | Tower clear", "Field | lam north glass", "Shop | Glazing",
}


def swatch(row):
    name, r, g, b, family = row
    finish = name.casefold().split(" | ")[-1]
    if name in CLEAR:
        family = 0x81
    elif finish in WATER:
        family = 6
    elif finish in FOAM:
        family = 7
    elif finish == "weathered plaza units":
        family = 9
    elif LEAVES.search(finish):
        family = 8
    elif family in (0, 4) and any(k in finish for k in
            ("stone", "brick", "coping", "concrete", "grit", "aggregate", "paving", "granite", "tread", "paver")):
        family = 4
    return [round(min(1., max(0., c))*255) for c in (r,g,b)] + [family]


def read(stream, dtype, *shape):
    return np.fromfile(stream, dtype=dtype, count=int(np.prod(shape))).reshape(shape)


def partition(row):
    name, xyz, faces, normals, ids, offset = row
    a, b, c = xyz[faces].transpose(1, 0, 2)
    area2 = np.linalg.norm(np.cross(b-a,c-a), axis=1)
    height = np.maximum(abs(a[:,1]-b[:,1]), abs(a[:,1]-c[:,1]))
    # Keep whole faces around clock details and thin standing rails.
    far = (area2 > .075) | ((area2 > .007) & (height > .33))
    mid = (area2 > .003) | ((area2 > .0003) & (height > .10))
    if name.startswith(("CLCK |", "LCR |", "Main Mall | Disc luminaire", HEDGE,
                        "KAIS | Engineering cairn",
                        "MM walk | Walk light", "MM walk | Blue pennant", "MM walk | Greenway lantern")):
        far[:] = True
    if name.startswith(("Buck Fountain |", "Buck detail |", "Piper |")):
        mid[:] = True
    tier = np.where(far, 0, np.where(mid, 1, 2))
    pos = (a[:,::2] + b[:,::2] + c[:,::2]) / (3 * CELL[tier,None])
    tx, tz = np.floor(pos).astype("i").T
    key = (tier*4096 + tx+2048)*4096 + tz+2048
    order = np.argsort(key, kind="stable")
    splits = np.flatnonzero(np.diff(key[order])) + 1
    # Use original point + split corner normal + material as the vertex identity.
    out = {}
    for select in np.split(order, splits):
        first = select[0]
        k = (int(tier[first]), int(tx[first]), int(tz[first]))
        points = faces[select].ravel()
        n = normals[select].reshape(-1, 3)
        material = np.repeat(ids[select], 3)
        vertex = (points.astype("i8")+offset)*4096 + material
        for component in n.T:
            vertex = vertex*256 + component.astype("i8") + 127
        out[k] = (vertex, xyz[points])
    return out


def encode(item, palette, tints):
    (tier, x, z), batches = item
    packed, keep, index = np.unique(np.concatenate([b[0] for b in batches]),
                                    return_index=True, return_inverse=True)
    points = np.concatenate([b[1] for b in batches])[keep]
    # Preserve sub-millimetre joints on the fountain veneer and plaza slabs.
    points = np.rint(points*8192.)/8192.
    normals = ((packed[:, None] >> np.array([16,8,0])) & 255) - 127
    colour = palette[(packed >> 24) & 4095]
    point_tint = tints[packed >> 36]
    use_tint = (point_tint[:,3] == 1) & (colour[:,3] == 9) | (point_tint[:,3] == 2)
    colour[use_tint,:3] = point_tint[use_tint,:3]
    assert np.isfinite(points).all()
    n = len(points)
    binary = b"".join((struct.pack("<II", n, index.size), points.astype("<f4").tobytes(),
                       colour.tobytes(), normals.astype("i1").tobytes(), bytes(n%4),
                       index.astype("<u2" if n<65536 else "<u4").tobytes()))
    content = gzip.compress(binary, compresslevel=3, mtime=0)
    path = OUT / f"{tier}_{x}_{z}.bin"
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
    low = np.floor(points.min(axis=0)).astype(int)
    high = np.ceil(points.max(axis=0)).astype(int)
    return [tier, x, z, low[0].item(), low[2].item(), high[0].item(), high[2].item(),
            index.size//3, len(content)]


def boxwood(palette_id):
    """Retain the detailed rounded hedge and bake its actual silhouette."""
    with (BASE / "body.bin").open("rb") as stream:
        n, m = map(int, read(stream, "<u4", 2))
        xyz = read(stream, "<f4", n, 3)
        colour = read(stream, "u1", n, 4)
        normal = read(stream, "i1", n, 3)
        stream.read(n%4)
        faces = read(stream, "<u2" if n<65536 else "<u4", m//3, 3)
        assert not stream.read(1) and m%3 == 0 and faces.max() < n
        assert np.all(colour == [66,94,40,8]) and np.isfinite(xyz).all()
        return xyz, faces, normal[faces], np.full(m//3, palette_id, dtype="<u2")


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    source = json.loads((CACHE / "site.json").read_text(encoding="utf8"))
    palette = np.array([swatch(row) for row in source["materials"]], dtype="u1")
    shell = boxwood(len(palette))
    palette = np.vstack([palette, np.array([66,94,40,10], dtype="u1")])
    assert len(palette) <= 4096
    hedges = [obj for obj in source["objects"] if obj[0] == HEDGE]
    if len(hedges) != 1 or hedges[0][2] != 6788:
        raise ValueError("Garden geometry changed. Review the boxwood override before replacing it.")
    tints = np.zeros((sum(obj[1] for obj in source["objects"]) + len(shell[0]), 4), dtype="u1")
    buckets = defaultdict(list)
    offset = objects = triangles = 0
    with (CACHE / "site.raw").open("rb") as stream, ThreadPoolExecutor(max_workers=5) as pool:
        pending = []
        def collect():
            for key, batch in pending.pop(0).result().items():
                buckets[key].append(batch)
        for name, vertices, count, tinted in source["objects"]:
            xyz = read(stream, "<f4", vertices, 3)
            faces = read(stream, "<i4", count, 3)
            normals = read(stream, "i1", count, 3, 3)
            ids = read(stream, "<u2", count)
            colours = read(stream, "u1", vertices, 3) if tinted else None
            if not count or name.startswith("Road markings |"):
                continue
            if name == "Crescent | Flag and plinth":
                # The browser integrates the cloth in the wind. Keep the
                # plinth and hardware without freezing a second pose here.
                cloth = [i for i, row in enumerate(source["materials"])
                         if row[0] in {"Plaza | Maple", "Plaza | Linen"}]
                keep = ~np.isin(ids, cloth)
                faces, normals, ids = faces[keep], normals[keep], ids[keep]
                count = len(faces)
            if name == HEDGE:
                xyz, faces, normals, ids = shell
                vertices, count = len(xyz), len(faces)
            elif colours is not None:
                tints[offset:offset+vertices,:3] = colours
                tints[offset:offset+vertices,3] = 1 if np.any(palette[ids,3] == 9) else 2
            pending.append(pool.submit(partition, (name, xyz, faces, normals, ids, offset)))
            offset += vertices
            triangles += count
            objects += 1
            if len(pending) >= 10:
                collect()
        while pending:
            collect()
        assert offset < 2**27 and not stream.read(1)
        print("Packing", objects, "objects", triangles, "triangles", len(buckets), "chunks", flush=True)
        chunks = list(pool.map(lambda item: encode(item, palette, tints), sorted(buckets.items())))
    assert sum(row[-2] for row in chunks) == triangles
    (OUT / "index.json").write_text(json.dumps(chunks, separators=(",",":")), encoding="utf8")
    for i in range(3):
        selected = [row for row in chunks if row[0]==i]
        print("Level", i, len(selected), sum(r[-2] for r in selected), "triangles",
              sum(r[-1] for r in selected), "bytes")


if __name__ == "__main__":
    main()
