"""Export the evaluated Modular/Campus.blend terrain and road paint.

blender -b --factory-startup /path/to/Modular/Campus.blend --python-exit-code 1
    -P tools/campus/export_ground.py -- --out test-results/modular/raw/ground

Feed the output directory to tools/pack-terrain.mjs. Walkway slabs, steps
and furniture belong to the props exporter. src/sedgewick-grade.js levels
the Library Garden landing and its scatter, and also upgrades older terrain
packets from before the Stair C grade was applied to Paving_015.blend.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import bpy
import numpy as np


GROUND = re.compile(r"ENV_(SEC_\d+_\d+)_.+")
PAINT = re.compile(r"Road markings \| (SEC_\d+_\d+)")
FRAME = np.array(((1., 0., 0.), (0., 0., 1.), (0., -1., 0.)))


def read(rows, attribute, width, dtype="f"):
    data = np.empty(len(rows) * width, dtype)
    rows.foreach_get(attribute, data)
    return data.reshape(-1, width) if width > 1 else data


def surface(material, paint):
    # Some geometry nodes reorder the lawn and paving slots. Use the
    # evaluated mesh assignments, never the source object's slot order.
    name = material.name
    if paint:
        for code, label in enumerate(("Worn white", "Worn yellow", "Worn blue"), 21):
            if label in name:
                return code
    else:
        match = re.search(r"Campus \| (\d\d)\b", name)
        if match:
            return int(match[1])
        if "Main Mall granite" in name:
            return 17
        if "Compacted granite" in name:
            return 10
        if "surface_index" in material:
            return int(material["surface_index"])
    raise ValueError("Unknown ground surface " + name)


def extract(obj, graph, paint):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.data
    matrix = FRAME @ np.asarray(evaluated.matrix_world, dtype="d")[:3]
    points = read(mesh.vertices, "co", 3)
    triangles = mesh.loop_triangles
    corners = read(triangles, "loops", 3, "i")
    if np.linalg.det(matrix[:, :3]) < 0:
        corners = corners[:, ::-1]
    slots = read(triangles, "material_index", 1, "i")
    kinds = np.empty(len(slots), "u1")
    names = {}
    for i in np.unique(slots):
        material = mesh.materials[int(i)]
        code = surface(material, paint)
        if not (21 <= code <= 23 if paint else 0 <= code <= 20):
            raise ValueError(f"{obj.name}: invalid ground code {code}")
        names[material.name] = code
        kinds[slots == i] = code
    loops = corners.ravel()
    vertices = read(mesh.loops, "vertex_index", 1, "i")[loops]
    verge = np.zeros(len(loops), "u1")
    if not paint:
        edge = mesh.attributes["Verge"]
        if edge.domain != "CORNER":
            raise ValueError("Expected a corner-domain Verge field on " + obj.name)
        coverage = read(edge.data, "value", 1)[loops]
        verge = np.rint(coverage.clip(0., 1.) * 255.).astype("u1")
    normals = read(mesh.corner_normals, "vector", 3)[loops] @ np.linalg.inv(matrix[:, :3])
    normals /= np.maximum(1e-10, np.linalg.norm(normals, axis=1, keepdims=True))
    if not np.isfinite(points).all() or not np.isfinite(normals).all():
        raise ValueError("Non-finite position or normal on " + obj.name)
    ns = np.rint(normals.clip(-1., 1.) * 127.).astype("i1")
    # Deduplicate only matching source vertices with equal encoded corner
    # attributes. Keep split edge normals, material seams and all 15 mm curbs.
    key = (vertices.astype("u8") << 5) | np.repeat(kinds, 3)
    for lane in (verge, *ns.view("u1").T):
        key = (key << 8) | lane
    unique, first, index = np.unique(key, return_index=True, return_inverse=True)
    xyz = points[vertices[first]] @ matrix[:, :3].T + matrix[:, 3]
    finish = np.column_stack(((unique >> 32) & 31, verge[first]))
    meta = dict(name=obj.name, mesh=obj.data.name, materials=names,
                triangles=len(triangles), sourceVertices=len(mesh.vertices))
    return (xyz.astype("<f4"), ns[first], finish.astype("u1"), index.ravel(), meta)


def save(path, ground, road):
    xyz, ns, finish, index, info = ground
    paint = 0
    if road:
        v, n, attrs, faces, info["paint"] = road
        paint = len(faces)
        index = np.concatenate((index, faces + len(xyz)))
        xyz = np.concatenate((xyz, v))
        ns = np.concatenate((ns, n))
        finish = np.concatenate((finish, attrs))
    if not len(index) or index.max() >= len(xyz) or len(index) % 3:
        raise ValueError("Invalid ground indices for " + path.name)
    index = index.astype("<u2" if len(xyz) < 65536 else "<u4")
    payload = b"".join((struct.pack("<III", len(xyz), len(index), paint),
                        xyz.tobytes(), index.tobytes(), ns.tobytes(), finish.tobytes()))
    path.write_bytes(gzip.compress(payload, compresslevel=5, mtime=0))
    if gzip.decompress(path.read_bytes()) != payload:
        raise IOError("Ground readback mismatch for " + path.name)
    info.update(vertices=len(xyz), bytes=path.stat().st_size,
                sha256=hashlib.sha256(payload).hexdigest())
    return info


def main(out):
    scene = bpy.context.scene
    ground, paint = {}, {}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        for pattern, bank in ((GROUND, ground), (PAINT, paint)):
            match = pattern.fullmatch(obj.name)
            if match:
                code = match[1]
                if code in bank:
                    raise ValueError("Duplicate ground or paint for " + code)
                bank[code] = obj
    print("Ground assembly", scene.name, len(ground), "sectors", len(paint), "markings", flush=True)
    if not ground or not paint or paint.keys() - ground.keys():
        raise ValueError("Missing ground or paint sectors. Open the assembled Campus.blend")
    out.mkdir(parents=True, exist_ok=True)
    # Evaluate only these objects. This also resolves local shape keys,
    # road crowns, settlement, lawn relief and projected road markings.
    stage = bpy.data.scenes.new("Terrain export")
    try:
        for obj in [*ground.values(), *paint.values()]:
            stage.collection.objects.link(obj)
        with bpy.context.temp_override(scene=stage, view_layer=stage.view_layers[0]):
            graph = bpy.context.evaluated_depsgraph_get()
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows = {}
                queue = {}
                for i, code in enumerate(sorted(ground)):
                    if len(queue) >= 6:
                        key = next(iter(queue))
                        rows[key] = queue.pop(key).result()
                    if i % 10 == 0:
                        print("Ground", i, "/", len(ground), code, flush=True)
                    data = extract(ground[code], graph, False)
                    marks = extract(paint[code], graph, True) if code in paint else None
                    queue[code] = pool.submit(save, out / (code + ".ubg"), data, marks)
                rows.update({k: job.result() for k, job in queue.items()})
    finally:
        bpy.data.scenes.remove(stage)
    manifest = dict(source=Path(bpy.data.filepath).name, scene=scene.name,
                    axes="Blender X,Z,-Y in metres", sectors=rows,
                    triangles=sum(r["triangles"] for r in rows.values()),
                    paint=sum(r.get("paint", {}).get("triangles", 0) for r in rows.values()),
                    bytes=sum(r["bytes"] for r in rows.values()))
    (out / "ground-meta.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    (out / "tiles.json").write_text(json.dumps(sorted(rows)), encoding="utf8")
    print("Exported", len(rows), "sectors", manifest["triangles"], "ground triangles,",
          manifest["paint"], "markings,", manifest["bytes"], "bytes", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    main(parser.parse_args(sys.argv[sys.argv.index("--") + 1:]).out.resolve())
