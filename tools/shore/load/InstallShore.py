"""Put the beaches of Point Grey into the campus: ground, driftwood, stairs, woods.

Blender 4.5 in background with --factory-startup, in this order:
  -P Scripts/InstallShore.py -- --site
  Blender/UBC_Modular.blend -P Scripts/InstallShore.py -- --plants
  Blender/Modular/Campus.blend -P Scripts/InstallShore.py -- --link
  Blender/Modular/Campus.blend -P Scripts/InstallShore.py -- --verify
The first run comes from the folder with the finished work (SHORE_STAGE, with the
four Shore*.blend and ShoreSite.npz of install_data.py) and names the
campus in UBC_CAMPUS; afterwards the script lies in Scripts and finds both itself.
--site copies modules and scripts, takes the old beach out of the terrain and the
scattered shrubs off it. --plants hides the old trees there and seats the ones that
stay. --link links the four collections into Campus.blend. --verify counts and
measures and changes nothing. Every file goes to Build/Shore/<time> before it is
replaced, and nothing starts unless the disk has three times that much free.

The new ground was fitted to whole faces of the old one, the same ones that the page
closes. So the cut takes exactly those faces and leaves no gap and no sliver. It stops
when more than a few faces well inside the strip are unknown to the page.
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
STAGE = Path(os.environ.get('SHORE_STAGE') or ROOT/'Blender/Modules').resolve()
sys.path.insert(0, str(ROOT/'Scripts'))
from ModularCampus import digest

PARTS = ('Ground', 'Things', 'Built', 'Woods')
MODULAR, MODULES = ROOT/'Blender/Modular', ROOT/'Blender/Modules'
CAMPUS, SITE, HOME = MODULAR/'Campus.blend', MODULAR/'Site.json', ROOT/'Blender/UBC_Modular.blend'
DATA = 'ShoreSite.npz'
WORK = ROOT/'Build/Shore'/datetime.now().strftime('%Y%m%d-%H%M%S')
SCATTER = 'Planting | Shrubs and low planting'


def table():
    path = STAGE/DATA if (STAGE/DATA).exists() else MODULES/DATA
    return np.load(path)


def replace(pending):
    """Swap in all new files, or put every old one back."""
    WORK.mkdir(parents=True, exist_ok=True)
    size = sum(max(new.stat().st_size, path.stat().st_size if path.exists() else 0) for path, new in pending.items())
    free = shutil.disk_usage(ROOT).free
    if free < 3*size:
        raise SystemExit(f'Stopped: {free/1e9:.1f} GB free, {3*size/1e9:.1f} GB wanted for {size/1e6:.0f} MB of files')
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


def save(path):
    WORK.mkdir(parents=True, exist_ok=True)
    new = WORK/path.name
    bpy.context.preferences.filepaths.save_version = 0
    # Library paths stay relative to the final place.
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(new), copy=True, compress=True, relative_remap=False)
    return new


class Strip:
    """The new ground: its map of metre nodes and the faces that it replaces."""

    def __init__(self, data):
        rows, cols = data['shape']
        self.inside = np.unpackbits(data['inside'])[:rows*cols].reshape(rows, cols).astype(bool)
        self.deep = self.inside.copy()
        for _ in range(8):
            d = self.deep
            d[1:-1, 1:-1] = d[1:-1, 1:-1] & d[:-2, 1:-1] & d[2:, 1:-1] & d[1:-1, :-2] & d[1:-1, 2:]
        self.faces = {k[5:]: data[k] for k in data.files if k.startswith('face_')}

    def at(self, xy, deep=False):
        """True where the strip lies below campus points (east, north), deep: not at its rim."""
        c, r = np.rint(xy[:, 0]+1280).astype(int), np.rint(-xy[:, 1]+1536).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < self.inside.shape[0]) & (c < self.inside.shape[1])
        out = np.zeros(len(xy), bool)
        out[ok] = (self.deep if deep else self.inside)[r[ok], c[ok]]
        return out

    def known(self, sector, centres):
        """Which face centres belong to a face that the page closes too, within 2 cm."""
        closed = self.faces.get(sector)
        if closed is None or not len(centres):
            return np.zeros(len(centres), bool)
        def key(p, dx, dy):
            q = np.floor(p/.04+(dx, dy)).astype(np.int64)
            return q[:, 0]*(1 << 24)+q[:, 1]
        hit = np.zeros(len(centres), bool)
        for dx in (0, .5):
            for dy in (0, .5):
                hit |= np.isin(key(centres, dx, dy), key(closed, dx, dy))
        return hit


def centres(mesh, matrix):
    """East and north of the middle of every face."""
    co = np.empty(3*len(mesh.vertices), 'f4')
    mesh.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3) @ matrix[:3, :3].T+matrix[:3, 3]
    n = len(mesh.polygons)
    start, total = np.empty(n, 'i4'), np.empty(n, 'i4')
    mesh.polygons.foreach_get('loop_start', start)
    mesh.polygons.foreach_get('loop_total', total)
    corner = np.empty(len(mesh.loops), 'i4')
    mesh.loops.foreach_get('vertex_index', corner)
    return np.add.reduceat(co[corner, :2], start)/total[:, None] if n else np.zeros((0, 2))


def drop(mesh, gone):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in gone], context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def site(strip):
    """Modules, scripts, the terrain and the surface that scatters shrubs."""
    pending = {}
    WORK.mkdir(parents=True, exist_ok=True)
    def stage(source, target):
        if target.exists() and target.read_bytes() == source.read_bytes():
            return
        new = WORK/source.name
        shutil.copy2(source, new)
        pending[target] = new
    if STAGE != MODULES:
        for part in PARTS:
            stage(STAGE/f'Shore{part}.blend', MODULES/f'Shore{part}.blend')
            for source in [STAGE/f'Shore{part}.py', *sorted(HERE.parent.rglob(f'Shore{part}.py'))]:
                if source.exists():
                    stage(source, ROOT/'Scripts'/source.name)
                    break
        stage(STAGE/DATA, MODULES/DATA)
        if HERE != ROOT/'Scripts':
            stage(Path(__file__).resolve(), ROOT/'Scripts/InstallShore.py')
    book = json.loads(SITE.read_bytes())
    changed = 0
    for row in book:
        jobs = [i for i in row['items'] if (i.get('anchor') or '').startswith('ENV_SEC_') and i['anchor'][4:15] in strip.faces or i.get('anchor') == SCATTER]
        if not jobs:
            continue
        path, done = MODULAR/row['path'], []
        bpy.ops.wm.open_mainfile(filepath=str(path))
        for item in jobs:
            mesh = bpy.data.meshes[item['mesh']]
            assert digest(mesh) == item['checksum'], item['anchor']+' has been edited since Site.json was written'
            matrix = np.array(item['transform'], 'f8')
            at = centres(mesh, matrix)
            if item['anchor'] == SCATTER:
                gone = np.flatnonzero(strip.at(at))
            else:
                known = strip.known(item['anchor'][4:15], at)
                # A few faces here were joined or dropped on the way to the page.
                # Well inside the strip they lie in the new ground and go as well.
                strange = strip.at(at, deep=True) & ~known
                assert strange.sum() <= 20+.1*known.sum(), f"{item['anchor']}: {strange.sum()} faces on the strip are not the page's, first at {at[strange][0]}"
                gone = np.flatnonzero(known | strange)
            if not len(gone):
                continue
            old = len(mesh.polygons)
            drop(mesh, gone)
            print(item['anchor'], old, 'faces,', len(gone), 'taken out', flush=True)
            done.append((item, digest(mesh)))
        if not done:
            continue
        new = save(path)
        bpy.ops.wm.open_mainfile(filepath=str(new))
        for item, checksum in done:
            mesh = bpy.data.meshes[item['mesh']]
            assert digest(mesh) == checksum
            item.update(faces=len(mesh.polygons), verts=len(mesh.vertices), checksum=checksum, shore=True)
        row['size'] = new.stat().st_size
        pending[path] = new
        changed += len(done)
    if changed:
        pending[SITE] = WORK/SITE.name
        pending[SITE].write_bytes((json.dumps(book, ensure_ascii=False, indent=2)+'\n').encode())
    if pending:
        replace(pending)
        print('The old beach is out of', changed, 'meshes', flush=True)
    else:
        print('Everything of --site is installed already')


def plants(data):
    """Trees of the old woodland: hidden, or set on the new ground."""
    assert Path(bpy.data.filepath).resolve() == HOME.resolve()
    rows = data['trees']                              # east, north, new height or nan for hidden
    trees = [o for o in bpy.data.objects if o.library is None and o.name.startswith('VEG_Tree') and o.parent is None]
    at = np.array([o.get('shore_from', o.location[:])[:2] for o in trees])
    hidden = moved = lost = 0
    cell = {}
    for k, (x, y) in enumerate(at):
        cell.setdefault((int(x//2), int(y//2)), []).append(k)
    for x, y, z in rows:
        near = [k for i in (-1, 0, 1) for j in (-1, 0, 1) for k in cell.get((int(x//2)+i, int(y//2)+j), [])]
        k = min(near, key=lambda k: np.hypot(*(at[k]-(x, y))), default=None)
        if k is None or np.hypot(*(at[k]-(x, y))) > .3:
            lost += 1
            continue
        ob = trees[k]
        if 'shore_from' not in ob:
            ob['shore_from'] = ob.location[:]
        if np.isnan(z):
            hidden += not ob.hide_render
            ob.hide_render = ob.hide_viewport = True
        elif abs(ob.location.z-z) > .005:
            ob.location.z = z
            moved += 1
    print('Old trees:', hidden, 'hidden,', moved, 'seated,', lost, 'not found of', len(rows), flush=True)
    assert lost <= .02*len(rows), 'The trees are not where the page has them'
    if hidden or moved:
        replace({HOME: save(HOME)})
    else:
        print('The plants are done already')


def ground_height(objects, points):
    """Heights of the module's ground meshes below points, by triangle in 4 m squares."""
    cells = {}
    for ob in objects:
        mesh = ob.data
        mesh.calc_loop_triangles()
        co = np.empty(3*len(mesh.vertices), 'f4')
        mesh.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3) @ np.array(ob.matrix_world)[:3, :3].T+np.array(ob.matrix_world)[:3, 3]
        tri = np.empty(3*len(mesh.loop_triangles), 'i4')
        mesh.loop_triangles.foreach_get('vertices', tri)
        cells[ob.name] = (co[tri].reshape(-1, 3, 3), co.min(0), co.max(0))
    out = np.full(len(points), np.nan)
    for tri, lo, hi in cells.values():
        near = np.flatnonzero((points[:, :2] >= lo[:2]).all(1) & (points[:, :2] <= hi[:2]).all(1))
        for i in near:
            p = points[i, :2]
            t = tri[(tri[:, :, :2].min(1) <= p).all(1) & (tri[:, :, :2].max(1) >= p).all(1)]
            a, b, c = t[:, 0], t[:, 1], t[:, 2]
            det = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
            with np.errstate(divide='ignore', invalid='ignore'):
                u = ((p[0]-a[:, 0])*(c[:, 1]-a[:, 1])-(p[1]-a[:, 1])*(c[:, 0]-a[:, 0]))/det
                v = ((b[:, 0]-a[:, 0])*(p[1]-a[:, 1])-(b[:, 1]-a[:, 1])*(p[0]-a[:, 0]))/det
            ok = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1+1e-6)
            z = (a[:, 2]+u*(b[:, 2]-a[:, 2])+v*(c[:, 2]-a[:, 2]))[ok]
            if len(z):
                out[i] = z.max()
    return out


def assemble(data, strip, edit):
    assert Path(bpy.data.filepath).resolve() == CAMPUS.resolve()
    scene = bpy.context.scene
    installed = False
    for part in PARTS:
        name, module = 'SHORE_'+part.upper(), MODULES/f'Shore{part}.blend'
        group = scene.collection.children.get(name)
        if group is None and edit:
            with bpy.data.libraries.load(str(module), link=True, relative=True) as (source, dest):
                assert name in source.collections, (module, source.collections)
                dest.collections = [name]
            group = dest.collections[0]
            scene.collection.children.link(group)
            installed = True
        assert group and group.library and Path(bpy.path.abspath(group.library.filepath)).resolve() == module.resolve(), name
        assert group.library.filepath.startswith('//') and not group.hide_render, name
        # Parts that are placed as instances lie together at the origin.
        loose = [c.name for c in group.children_recursive if c.name.endswith(('_PARTS', '_FAR')) and not c.hide_render]
        assert not loose, f'{loose} must be hidden'
        objects = list(group.all_objects)
        meshes = [o for o in objects if o.type == 'MESH']
        assert meshes and not any(o.is_missing or o.data and o.data.is_missing for o in objects), name
        assert all(s.material and not s.material.is_missing for o in meshes for s in o.material_slots), name
        print(name, 'linked' if edit and installed else 'found', len(objects), 'objects,', len({o.data.name for o in meshes}), 'meshes,',
              sum(len(o.data.polygons) for o in meshes), 'faces', flush=True)
    # Sea sheets lie in the same collection as the ground.
    ground = [o for o in scene.collection.children['SHORE_GROUND'].all_objects if o.type == 'MESH' and 'sea' not in o.name.lower()]
    points = data['probe']
    z = ground_height(ground, points)
    miss, error = int(np.isnan(z).sum()), np.abs(z-points[:, 2])
    print(f'{len(points)} heights against height.npy: {miss} without ground, median {np.nanmedian(error)*100:.1f} cm, 95 % below {np.nanpercentile(error, 95)*100:.1f} cm, largest {np.nanmax(error)*100:.1f} cm', flush=True)
    assert miss == 0 and np.nanpercentile(error, 95) < .12, 'The ground module does not match height.npy'
    left = 0
    for row in json.loads(SITE.read_bytes()):
        for item in row['items']:
            if (item.get('anchor') or '').startswith('ENV_SEC_') and item['anchor'][4:15] in strip.faces:
                mesh = bpy.data.meshes.get(item['mesh'])
                if mesh:
                    at = centres(mesh, np.array(item['transform'], 'f8'))
                    left += int((strip.known(item['anchor'][4:15], at) | strip.at(at, deep=True)).sum())
    print('Old faces left on the strip:', left, flush=True)
    assert left == 0, 'Run --site first'
    missing = [l.filepath for l in bpy.data.libraries if not Path(bpy.path.abspath(l.filepath)).exists()]
    assert not missing, missing
    if installed:
        replace({CAMPUS: save(CAMPUS)})


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    data = table()
    strip = Strip(data)
    if '--site' in args:
        site(strip)
    elif '--plants' in args:
        plants(data)
    elif '--link' in args or '--verify' in args:
        assemble(data, strip, '--link' in args)
    else:
        raise SystemExit('Supply --site, --plants, --link or --verify')
