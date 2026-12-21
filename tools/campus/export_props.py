"""Read-only export from the linked Blender 4.5 production assembly.

blender -b --factory-startup --disable-autoexec /path/to/Modular/Campus.blend \
    --python-exit-code 1 -P tools/campus/export_props.py -- --output /path/to/props-cache

site.json and site.raw use the props_pack.py interchange. The garden beds use
a separate instance manifest so their 37 source meshes are stored only once.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import Palette

# Blender east, north, up to the web viewer's east, up, south (metres).
FRAME = np.array([[1., 0., 0.], [0., 0., 1.], [0., -1., 0.]])
# Other streams own the regional ground, road paint, shells and understorey.
EXCLUDE = ("SM_Beaty_", "ENV_", "VEG_", "Trees |", "Street trees", "Lawn |", "Leaf litter |",
           "Planting | Shrubs and low planting", "Road markings |")
SKIP_LAYERS = ("06 |", "06b |", "Campus | Individual buildings")


def collect(layer, selected):
    if layer.exclude or layer.collection.hide_render or layer.collection.name.startswith(SKIP_LAYERS):
        return
    for ob in layer.collection.objects:
        if ob.hide_render or ob.type not in {"MESH", "FONT", "CURVE"}:
            continue
        if ob.name.startswith(EXCLUDE) or "tree_id" in ob or ob.get("uid"):
            continue
        # A 9 mm offset card for Blender's ground-floor photo projection
        # would cover the browser's existing parallax and lit windows.
        if ob.get("ground_windows") or ob.name.startswith("Glass | Ground "):
            continue
        if ob.is_missing or not ob.data or ob.data.is_missing:
            raise ValueError(f"Missing linked data for {ob.name}")
        selected.add(ob)
    for child in layer.children:
        collect(child, selected)


def read(items, prop, width, dtype="f"):
    a = np.empty((len(items), width), dtype=dtype)
    items.foreach_get(prop, a.ravel())
    return a


def write_json(file, obj):
    file.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf8")


def garden(beds, output):
    """Keep geometry-node placements in their original prototype order.

    p and n are local to the prototype. rgba is face-linear LeafTint including
    its transmission mix. Each placement is [model,x,y,z,yaw,scaleX,scaleY,scaleZ]
    in Three coordinates, with positive yaw around Y in radians.
    """
    groups = {ob.modifiers[0].node_group for ob in beds}
    if len(groups) != 1:
        raise ValueError(f"Expected a single shared nursery, found {len(groups)}")
    node = next(n for n in groups.pop().nodes if n.type == "COLLECTION_INFO")
    library = node.inputs["Collection"].default_value
    models = []
    for ob in library.objects:
        me = ob.data
        verts = read(me.vertices, "co", 3) @ FRAME.T
        normals = read(me.vertices, "normal", 3) @ FRAME.T
        faces = read(me.loop_triangles, "vertices", 3, "i")
        corners = read(me.loop_triangles, "loops", 3, "i")
        rgba = read(me.color_attributes["LeafTint"].data, "color", 4)[corners]
        if not np.all(rgba == rgba[:, :1]):
            raise ValueError(f"Nonuniform leaf face colour on {me.name}")
        models.append(dict(name=ob.name, p=verts.tolist(), t=faces.tolist(),
                           n=normals.tolist(), rgba=rgba[:, 0].tolist()))
    entries = []
    count = 0
    for ob in beds:
        me = ob.data
        ids = read(me.attributes["variety"].data, "value", 1, "i").ravel()
        spin = read(me.attributes["spin"].data, "vector", 3)
        scale = read(me.attributes["size"].data, "vector", 3)[:, [0, 2, 1]]
        world = np.asarray(ob.matrix_world)
        if not np.allclose(world[:3, :3], np.eye(3)) or np.any(spin[:, :2]):
            raise ValueError(f"Non-yaw rotation or transformed bed in {ob.name}")
        points = (read(me.vertices, "co", 3) + world[:3, 3]) @ FRAME.T
        rows = [[int(i), *xyz] for i, xyz in zip(ids, np.column_stack((points, spin[:, 2], scale)).tolist())]
        entries.append(dict(name=ob.name, placements=rows))
        count += sum(len(models[i]["t"]) for i in ids)
    write_json(output / "garden.json", dict(models=models, beds=entries))
    print("Garden", len(models), "models", len(entries), "beds",
          sum(len(b["placements"]) for b in entries), "placements", count, "triangles", flush=True)


def rgb8(linear):
    return np.rint(255. * np.clip(linear, 0., 1.)**(1. / 2.2)).astype("u1")


def split_tint(xyz, faces, tint):
    # A single Blender point can belong to adjacent faces with different
    # Entry finishes. Split only colour seams, leaving normals per corner.
    ink = np.ascontiguousarray(tint.reshape(-1, 3))
    key = faces.ravel().astype("i8")
    for value in ink.T:
        key = (key << 8) | value
    _, keep, inverse = np.unique(key, return_index=True, return_inverse=True)
    return xyz[faces.ravel()[keep]], inverse.reshape(faces.shape).astype("<i4"), ink[keep]


def print_tint(me, slots, ids, corners, cache):
    # The prop shader has no UV attribute. Filter the actual banner artwork
    # onto its 16 x 18 cloth grid, retaining the metal's standard swatches.
    slot = next((i for i, m in enumerate(slots) if m and m.name == "Walk atlas | Print"), None)
    if slot is None:
        return None
    atlas = next(n.image for n in slots[slot].node_tree.nodes if n.type == "TEX_IMAGE" and n.image)
    if atlas not in cache:
        w, h = atlas.size
        if min(w, h) < 1:
            raise ValueError(f"Missing atlas {atlas.filepath}")
        a = np.empty(w * h * 4, "f")
        atlas.pixels.foreach_get(a)
        cache[atlas] = a.reshape(h, w, 4)[:, :, :3]
    image = cache[atlas]
    size = np.array(image.shape[1::-1])
    mask = ids == slot
    uv = read(me.uv_layers.active.data, "uv", 2)[corners[mask]]
    coords, inverse = np.unique(np.rint(uv.reshape(-1, 2) * size).astype(int),
                                axis=0, return_inverse=True)
    # Stay inside each atlas patch, including vertices on the hem.
    samples = []
    l, b = np.maximum(0, coords.min(axis=0))
    r, t = np.minimum(size, coords.max(axis=0))
    for x, y in coords:
        region = image[max(b, y-12):min(t, y+12), max(l, x-9):min(r, x+9)]
        samples.append(region.mean(axis=(0, 1)))
    col = np.rint(255. * np.clip([Palette.sample(m)[:3] for m in slots], 0., 1.)).astype("u1")
    ink = np.repeat(col[ids, None, :], 3, axis=1)
    ink[mask] = rgb8(np.asarray(samples))[inverse].reshape(-1, 3, 3)
    return ink


def tint(me, slots, xyz, faces, ids, corners, cache):
    # Blender's point and corner colour attributes are linear. Flow and
    # Room encode shader parameters, not colours.
    attrs = me.color_attributes
    for key in ("Entry finish", "Service finish", "Summer", "LeafTint", "Cedar", "Bank tone",
                "Batch tone", "Patina"):
        attr = attrs.get(key)
        if attr is None:
            continue
        if key == "Patina" and (len(slots) != 1 or slots[0] is None or slots[0].name not in {
                "Wells | Summer foliage", "Wells | Dark inner branches", "Wells | Spent leaves and bark"}):
            continue
        rgb = read(attr.data, "color", 4)[:, :3]
        if key == "Batch tone":
            edge = me.attributes.get("Arris")
            if edge and edge.domain == attr.domain:
                rgb *= 1. + .11 * read(edge.data, "value", 1)
            rgb *= [.255, .247, .229]
        if attr.domain == "POINT":
            return xyz, faces, rgb8(rgb)
        if attr.domain != "CORNER":
            raise ValueError(f"Unexpected {attr.domain} tint on {me.name}")
        ink = rgb8(rgb)[corners]
        color = np.zeros((len(xyz), 3), dtype="u1")
        color[faces] = ink
        if np.array_equal(color[faces], ink):
            return xyz, faces, color
        return split_tint(xyz, faces, ink)
    ink = print_tint(me, slots, ids, corners, cache)
    return (xyz, faces, None) if ink is None else split_tint(xyz, faces, ink)


def swatch(mat):
    name = mat.name if mat else ""
    rgb = Palette.sample(mat)
    # New spillway finishes correspond to the established water/foam
    # families. Their "Flow" attribute contains phase, width, spray.
    if name in {"Terraces | Runoff", "Terraces | Curtain", "Terraces | Ripple"}:
        rgb = (*rgb[:3], 6)
    elif name in {"Terraces | Filaments", "Terraces | Foam"}:
        rgb = (*rgb[:3], 7)
    elif name == "Nursery | Broadleaf shrubs":
        rgb = (*rgb[:3], 8)
    return [name, *rgb]


def slots_for(evaluated):
    # Linked modular meshes use proxy materials while the actual scene
    # applies the full shaders on the object slots.
    return [s.material.original if s.material else None for s in evaluated.material_slots] or [None]


def refresh_palette(objects, graph, output):
    """Re-sample a matching export after changing only the Palette rules."""
    file = output / "site.json"
    data = json.loads(file.read_bytes())
    sources = {ob.name: ob for ob in objects}
    materials = {}
    for name, *_ in data["objects"]:
        slots = slots_for(sources[name].evaluated_get(graph))
        materials.update(dict.fromkeys(slots))
    palette = [swatch(mat) for mat in materials]
    if [m[0] for m in palette] != [m[0] for m in data["materials"]]:
        raise ValueError("Material order changed. Run a full export.")
    print("Refreshed", sum(a != b for a, b in zip(palette, data["materials"])), "material entries")
    data["materials"] = palette
    temp = file.with_suffix(".json.tmp")
    write_json(temp, data)
    temp.replace(file)


def extract(ob, graph, materials, cache, stream):
    evaluated = ob.evaluated_get(graph)
    me = evaluated.data if ob.type == "MESH" else evaluated.to_mesh()
    try:
        if not me.polygons:
            return None
        me.calc_loop_triangles()
        world = FRAME @ np.asarray(evaluated.matrix_world, dtype=np.float64)[:3]
        points = read(me.vertices, "co", 3)
        xyz = (points @ world[:, :3].T + world[:, 3]).astype("<f4")
        if not np.isfinite(xyz).all():
            raise ValueError(f"Invalid coordinates on {ob.name}")
        normals = read(me.corner_normals, "vector", 3) @ np.linalg.inv(world[:, :3])
        normals /= np.maximum(1.e-10, np.linalg.norm(normals, axis=1, keepdims=True))
        faces = read(me.loop_triangles, "vertices", 3, "i")
        corners = read(me.loop_triangles, "loops", 3, "i")
        if np.linalg.det(world[:, :3]) < 0:
            faces = faces[:, ::-1]
            corners = corners[:, ::-1]
        snorm = np.rint(normals[corners] * 127.).astype("i1")
        slots = slots_for(evaluated)
        remap = np.array([materials.setdefault(m, len(materials)) for m in slots], "<u2")
        ids = read(me.loop_triangles, "material_index", 1, "i").ravel()
        xyz, faces, ink = tint(me, slots, xyz, faces, ids, corners, cache)
        for part in (xyz, faces, snorm, remap[ids]):
            stream.write(part.tobytes())
        if ink is not None:
            stream.write(ink.tobytes())
        return [ob.name, len(xyz), len(faces), ink is not None]
    finally:
        if ob.type != "MESH":
            evaluated.to_mesh_clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE.parents[1] / "test-results/modular/props-cache")
    parser.add_argument("--scene", help="Override the local Main Mall assembly")
    parser.add_argument("--palette-only", action="store_true", help="Refresh swatches on an unchanged scene")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    scene = bpy.data.scenes[args.scene] if args.scene else next(
        s for s in bpy.data.scenes if not s.library and s.get("main_mall_walk"))
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    selected = set()
    collect(bpy.context.view_layer.layer_collection, selected)
    beds = sorted((ob for ob in selected if ob.get("bed_id")), key=lambda ob: ob.name)
    selected.difference_update(beds)
    print("Assembly", scene.name, len(scene.objects), "objects. Static candidates", len(selected), flush=True)
    output = args.output
    if args.palette_only:
        return refresh_palette(selected, graph, output)
    output.mkdir(exist_ok=True, parents=True)
    garden(beds, output)
    rows, materials, cache, empty = [], {}, {}, []
    raw = output / "site.raw.tmp"
    with raw.open("wb") as stream:
        for i, ob in enumerate(sorted(selected, key=lambda ob: ob.name)):
            if i % 250 == 0:
                print(i, ob.name, stream.tell(), flush=True)
            row = extract(ob, graph, materials, cache, stream)
            if row:
                rows.append(row)
            else:
                empty.append(ob.name.split(" | ")[0])
    palette = [swatch(m) for m in materials]
    if len(palette) >= 4096 or sum(r[1] for r in rows) >= 2**27:
        raise ValueError("Scene exceeds props_pack vertex or material limits")
    size = sum(n * (15 if tinted else 12) + c * 23 for _, n, c, tinted in rows)
    if raw.stat().st_size != size:
        raise ValueError("Incorrect site.raw byte count")
    meta = output / "site.json.tmp"
    write_json(meta, dict(objects=rows, materials=palette))
    raw.replace(output / "site.raw")
    meta.replace(output / "site.json")
    print("Skipped empty meshes and instance sources", Counter(empty))
    print("Exported", len(rows), "objects", sum(r[2] for r in rows), "triangles",
          len(palette), "materials", size, "bytes", flush=True)


if __name__ == "__main__":
    main()
