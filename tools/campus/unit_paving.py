"""Map the Blender paving selection to vertex runs in final streamed props.

Run after pack-props.mjs. The optional argument is the packed props folder.
The sidecar maps a tile stem to [vertex_count, skip, length, ...] using relative runs.
"""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import struct

import numpy as np
import pack_props as pack
from pack_props import CACHE, read


def identity(points, normals):
    # Same 1/8192 m grid and packed, split normals as pack_props.encode.
    key = np.empty((len(points), 4), dtype="<i4")
    key[:, :3] = points
    key[:, 3] = normals
    return key.view("V16").ravel()


def selection():
    names = json.loads(Path(__file__).with_name("unit-paving.json").read_bytes())
    scene = json.loads((CACHE / "site.json").read_bytes())
    materials = [m[0] for m in scene["materials"]]
    buckets = defaultdict(list)
    objects = triangles = 0
    with (CACHE / "site.raw").open("rb") as stream:
        for name, n, count, tinted in scene["objects"]:
            if name not in names:
                stream.seek(n * (15 if tinted else 12) + count * 23, 1)
                continue
            xyz = read(stream, "<f4", n, 3)
            faces = read(stream, "<i4", count, 3)
            normals = read(stream, "i1", count, 3, 3)
            ids = read(stream, "<u2", count)
            if tinted:
                stream.seek(n * 3, 1)
            wanted = set(names[name])
            mask = np.array([m in wanted for m in materials])[ids]
            # Match UnitPaving.py using geometric normals in the Y-up frame.
            a, b, c = xyz[faces[mask]].transpose(1, 0, 2)
            cross = np.cross(b-a, c-a)
            mask[mask] = cross[:, 1] > .88 * np.linalg.norm(cross, axis=1)
            if not mask.any():
                continue
            objects += 1
            triangles += int(mask.sum())
            row = (name, xyz, faces[mask], normals[mask], ids[mask], 0)
            for key, (packed, points) in pack.partition(row).items():
                buckets[key].append(identity(np.rint(points * 8192), packed & 0xffffff))
    print("Paving selection:", objects, "objects,", triangles, "triangles,", len(buckets), "chunks", flush=True)
    return buckets


def decode(path):
    # src/tile-codec.js uses three zigzag delta streams, each in byte planes.
    raw = gzip.decompress(path.read_bytes())
    n, count = struct.unpack_from("<II", raw)
    # tools/campus/fewer may have added a part behind the indices.
    if len(raw) < 8 + 19*n + n%4 + count*(2 if n < 65536 else 4):
        raise ValueError(f"Incorrect prop layout in {path}")
    planes = np.frombuffer(raw, "u1", 12*n, 8).reshape(3, 4, n)
    delta = planes.transpose(0, 2, 1).copy().view("<u4").reshape(3, n)
    pos = np.cumsum((delta >> 1).astype("i4") ^ -(delta & 1).astype("i4"), axis=1, dtype="i4")
    pos += pos < 0  # collapse the negative-zero sentinel
    tag = np.frombuffer(raw, "u1", 4*n, 8+12*n)[3::4]
    normal = np.frombuffer(raw, "i1", 3*n, 8+16*n).reshape(n, 3).astype("i4") + 127
    packed = (normal[:, 0] << 16) | (normal[:, 1] << 8) | normal[:, 2]
    width = 2 if n < 65536 else 4
    planes = np.frombuffer(raw, "u1", width*count, 8+19*n+n%4).reshape(width, count)
    delta = planes.T.copy().view(f"<u{width}").ravel()
    faces = np.cumsum((delta >> 1).astype("i4") ^ -(delta & 1).astype("i4"), dtype="i4")
    return identity(pos.T, packed), tag, faces.reshape(-1, 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("props", type=Path, nargs="?", default=Path("public/props"))
    root = parser.parse_args().props
    cells = json.loads((root / "cells/index.json").read_bytes())
    result = {}
    vertices = runs = 0
    for key, batches in sorted(selection().items()):
        name = "_".join(map(str, key))
        targets = np.unique(np.concatenate(batches))
        files = [root / "cells" / f"{name}_{i}.bin" for i in range(len(cells.get(name, [])))]
        for path in files or [root / (name + ".bin")]:
            keys, tag, faces = decode(path)
            # Exclude glass, vegetation, water, existing masonry units and
            # specialised or flagged finishes, even at coincident vertices.
            flag = np.isin(tag, [0, 2, 4, 5])
            flag[flag] = np.isin(keys[flag], targets)
            # A material tag is interpolated. Leave an entire connected patch
            # alone if its vertices also serve unselected faces.
            while flag.any():
                selected = flag[faces].sum(axis=1)
                mixed = (selected == 1) | (selected == 2)
                if not mixed.any():
                    break
                flag[faces[mixed]] = False
            if not flag.any():
                continue
            edges = np.flatnonzero(np.diff(np.r_[False, flag, False]))
            result[path.stem] = [len(keys), *np.diff(edges, prepend=0).tolist()]
            vertices += int(flag.sum())
            runs += len(edges)//2
    if not result:
        raise RuntimeError("No matching paved surfaces in the prop export")
    out = root / "paving.bin"
    raw = json.dumps(result, separators=(",", ":")).encode()
    out.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    print(out, len(result), "tiles,", vertices, "vertices,", runs, "runs,", out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
