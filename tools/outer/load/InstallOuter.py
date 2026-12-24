"""Put homes, village, hedges, curbs and woods round the campus into the campus files.

Blender 4.5 in background, in this order:
  --factory-startup -P InstallOuter.py -- --copy        libraries and scripts from OUTER_STAGE to Blender/Modules and Scripts
  Blender/Modular/Campus.blend -P Scripts/InstallOuter.py -- --link
  Blender/Modular/Campus.blend -P Scripts/InstallOuter.py -- --verify
OUTER_STAGE is the folder with the finished Outer*.blend and Outer*.py, UBC_CAMPUS names the campus if the script does not lie in its
Scripts yet. Every library holds one collection, OUTER_HOMES and so on; those that are there are linked, nothing else in Campus.blend is
touched. --verify counts and measures against OuterCheck.json (written by --copy) and changes nothing. A file goes to Build/Outer/<time>
before it is replaced, and nothing starts unless the disk has three times that much free. `--only homes,edges` takes some of them.
"""
from datetime import datetime
from pathlib import Path
import json
import os
import shutil
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('UBC_CAMPUS') or HERE.parent).resolve()
MODULAR, MODULES = ROOT/'Blender/Modular', ROOT/'Blender/Modules'
STAGE = Path(os.environ.get('OUTER_STAGE') or MODULES).resolve()
CAMPUS, CHECK = MODULAR/'Campus.blend', 'OuterCheck.json'
PARTS = ('homes', 'village', 'edges', 'ground', 'woods')
WORK = ROOT/'Build/Outer'/datetime.now().strftime('%Y%m%d-%H%M%S')
module = lambda part: f'Outer{part.capitalize()}.blend'
group_name = lambda part: 'OUTER_'+part.upper()


def replace(pending):
    """Swap in all new files, or put every old one back."""
    size = sum(max(new.stat().st_size, path.stat().st_size if path.exists() else 0) for path, new in pending.items())
    free = shutil.disk_usage(ROOT).free
    if free < 3*size:
        raise SystemExit(f'Stopped: {free/1e9:.1f} GB free, {3*size/1e9:.1f} GB wanted for {size/1e6:.0f} MB of files')
    WORK.mkdir(parents=True, exist_ok=True)
    before = {path: WORK/('before-'+path.name) for path in pending if path.exists()}
    for path, saved in before.items():
        shutil.copy2(path, saved)
    try:
        for path, new in pending.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(new, path)
    except Exception:
        for path in pending:
            if path in before:
                shutil.copy2(before[path], path)
            elif path.exists():
                path.unlink()
        raise
    print('Replaced', [str(p.relative_to(ROOT)) for p in pending], 'backups in', WORK, flush=True)


def measure(objects):
    """Numbers that change when a library is not the one that was tested."""
    meshes = [o for o in objects if o.type == 'MESH']
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for ob in meshes:
        c = np.array(ob.bound_box) @ np.array(ob.matrix_world)[:3, :3].T+np.array(ob.matrix_world)[:3, 3]
        low, high = np.minimum(low, c.min(0)), np.maximum(high, c.max(0))
    return dict(objects=len(objects), meshes=len({o.data.name for o in meshes}), faces=sum(len(o.data.polygons) for o in meshes),
                box=[round(float(v), 2) for v in (*low, *high)])


def copy(parts):
    assert STAGE != MODULES, 'Name the folder with the finished libraries in OUTER_STAGE'
    WORK.mkdir(parents=True, exist_ok=True)
    pending, book = {}, {}
    old = MODULES/CHECK
    if old.exists():
        book = json.loads(old.read_bytes())
    def stage(source, target):
        if target.exists() and target.read_bytes() == source.read_bytes():
            return
        pending[target] = Path(shutil.copy2(source, WORK/source.name))
    for part in parts:
        source = STAGE/module(part)
        if not source.exists():
            print('No', source.name, 'yet', flush=True)
            continue
        bpy.ops.wm.open_mainfile(filepath=str(source))
        group = bpy.data.collections.get(group_name(part))
        assert group, f'{source.name} has no collection {group_name(part)}'
        outside = [l.filepath for l in bpy.data.libraries]
        assert not outside or part == 'woods', (source.name, outside)
        images = [i.filepath for i in bpy.data.images if i.source == 'FILE' and not i.packed_file and not (MODULES/i.filepath.removeprefix('//')).exists()]
        assert not images, (source.name, 'pictures that are not packed', images)
        bpy.context.view_layer.update()
        book[part] = measure(list(group.all_objects))
        print(part, book[part], flush=True)
        stage(source, MODULES/source.name)
    for source in sorted({*STAGE.glob('Outer*.py'), *HERE.glob('Outer*.py'), Path(__file__).resolve()}, key=lambda p: p.name):
        stage(source, ROOT/'Scripts'/source.name)
    text = (json.dumps(book, indent=1)+'\n').encode()
    if not old.exists() or old.read_bytes() != text:
        pending[old] = WORK/CHECK
        pending[old].write_bytes(text)
    if pending:
        replace(pending)
    else:
        print('Everything is there already')


def assemble(parts, edit):
    assert Path(bpy.data.filepath).resolve() == CAMPUS.resolve(), 'Open Blender/Modular/Campus.blend'
    scene = bpy.context.scene
    book = json.loads((MODULES/CHECK).read_bytes())
    others = {c.name for c in scene.collection.children if not c.name.startswith('OUTER_')}
    count = {c.name: len(c.all_objects) for c in scene.collection.children}
    new = False
    for part in parts:
        name, path = group_name(part), MODULES/module(part)
        if not path.exists():
            continue
        group = scene.collection.children.get(name)
        if group is None and edit:
            with bpy.data.libraries.load(str(path), link=True, relative=True) as (source, dest):
                assert name in source.collections, (path.name, source.collections)
                dest.collections = [name]
            group = dest.collections[0]
            scene.collection.children.link(group)
            new = True
        assert group and group.library, name+' is not linked, run --link'
        assert Path(bpy.path.abspath(group.library.filepath)).resolve() == path.resolve() and group.library.filepath.startswith('//'), name
        assert not group.hide_render, name
        objects = list(group.all_objects)
        meshes = [o for o in objects if o.type == 'MESH']
        assert meshes and not any(o.is_missing or o.data and o.data.is_missing for o in objects), name
        assert all(s.material and not s.material.is_missing for o in meshes for s in o.material_slots), name
        bpy.context.view_layer.update()
        now, want = measure(objects), book[part]
        print(name, 'linked' if new else 'found', now, flush=True)
        assert all(now[k] == want[k] for k in ('objects', 'meshes', 'faces')) and np.abs(np.subtract(now['box'], want['box'])).max() < .02, (now, want)
    assert others == {c.name for c in scene.collection.children if not c.name.startswith('OUTER_')}
    assert all(len(scene.collection.children[n].all_objects) == k for n, k in count.items()), 'Something else changed'
    missing = [l.filepath for l in bpy.data.libraries if not Path(bpy.path.abspath(l.filepath)).exists()]
    assert not missing, missing
    if new:
        WORK.mkdir(parents=True, exist_ok=True)
        bpy.context.preferences.filepaths.save_version = 0
        # Library paths stay relative to the final place.
        assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(WORK/CAMPUS.name), copy=True, compress=True, relative_remap=False)
        replace({CAMPUS: WORK/CAMPUS.name})
    elif edit:
        print('Everything is linked already')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    parts = args[args.index('--only')+1].split(',') if '--only' in args else PARTS
    assert set(parts) <= set(PARTS), parts
    if '--copy' in args:
        copy(parts)
    elif '--link' in args or '--verify' in args:
        assemble(parts, '--link' in args)
    else:
        raise SystemExit('Supply --copy, --link or --verify')
