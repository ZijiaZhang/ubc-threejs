"""Open the campus ground and garden walls below the open ground floors.

python -X utf8 tools/campus/open_ground.py      after GroundRooms.py in ubc-blender
python -X utf8 tools/campus/open_ground.py --check     nothing is written

Reads Build/Post/GroundShell/<CODE>/ground.json for every building in
src/rooms.json and writes
  src/open-ground.json   the outlines for each terrain cell, which
                         src/open-ground.js cuts while loading, and the version
                         of each changed tile of props
  public/props/...       tiles in which the triangles of garden walls that stand
                         in a room are shrunk to points
  public/trees/cells/  trees moved off the glass in trunks.bin, and shrubs and
                         ground cover taken out of the rooms. The campus never
                         showed what grew below a closed building.
Neither changes the number of vertices or the order of the triangles that the
lightmap of the campus was baked for.

Every run starts from the tiles of a release, BASE or --base, never from the
working copy, so it can be repeated. The buildings that src/rooms.json of that
release lists are open in its tiles already: their outlines are written again,
their garden walls, trees and plants stay as the release has them. --again ESB
takes a changed plan of one of them once more; what the release has taken away
for it does not come back. Tiles that another branch has changed since: merge
that branch with its tiles and run with --base <its commit>. A release that
holds the rooms of this one becomes the next BASE.

export_rooms.py reads the ground as it was when the scene of its light was made
(SCENE), or the old terrain would stay in the rooms and darken them.
"""
import argparse
from contextlib import contextmanager
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
# Beside the repository, also for a work copy that lies within it
CAMPUS = next((p for q in ROOT.parents if (p := q/'ubc-blender/UBC_Campus').is_dir()), ROOT.parent/'ubc-blender/UBC_Campus')
SHELL = CAMPUS/'Build/Post/GroundShell'
sys.path[:0] = [str(CAMPUS/'Scripts'), str(ROOT/'tools/campus')]
BASE = 'a7b7f323'       # the release with the ground of 2025 and twelve open floors
SCENE = 'ca19ff81'      # test-results/gpu-bake/scene was made from these tiles
TURN = [1, -1, 1]       # x, y, z of the web to east, north, height and back

import atlas_meshes
from GroundCut import cut, in_site


@cache
def stored(commit, name):
    """A file of a release."""
    return subprocess.run(['git', 'show', f'{commit}:{name}'], cwd=ROOT, check=True, capture_output=True).stdout


def original(name, commit):
    """A tile as a release has it."""
    return gzip.decompress(stored(commit, f'public/{name}.bin'))


@contextmanager
def release(commit):
    """atlas_meshes reads the ground and the props of a release."""
    old = atlas_meshes._json, atlas_meshes._data
    atlas_meshes._json = lambda name: json.loads(stored(commit, 'public/'+name))
    atlas_meshes._data = lambda row: original(row['id'], commit)
    atlas_meshes._lawn_edges.cache_clear()
    try:
        yield
    finally:
        atlas_meshes._json, atlas_meshes._data = old
        atlas_meshes._lawn_edges.cache_clear()


def rows(kind, box):
    """Meshes of a kind that reach into a box of east and north."""
    (x0, y0), (x1, y1) = box
    for row in atlas_meshes.list_meshes():
        l, t, r, d = row['box'][:4]
        if row['kind'] == kind and r > x0 and l < x1 and -t > y0 and -d < y1:
            yield row


def campus(points):
    return points.astype('f8')[..., [0, 2, 1]]*TURN


def web(points):
    return (points*TURN)[..., [0, 2, 1]]


def extent(ground):
    """East and north of everything the record speaks of."""
    points = [p for piece in ground['pieces'] for p in piece]
    if ground['site']:
        c, s = np.cos(np.radians(ground['turn'])), np.sin(np.radians(ground['turn']))
        for r in ground['site']:
            for u, v in r[0] if len(r) == 3 else ((r[0], r[1]), (r[3], r[1]), (r[3], r[4]), (r[0], r[4])):
                points.append((ground['origin'][0]+c*u-s*v, ground['origin'][1]+s*u+c*v))
    return np.min(points, 0), np.max(points, 0)


def changes(ground):
    """Old triangles of the baked scene that go, new ones, and the old number of
    each new one, in metres x, y, z of the web."""
    with release(SCENE):
        return opened(ground)


def opened(ground):
    old, new, parent = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))], [np.zeros(0, int)]
    if not ground['pieces'] and not ground['site']:
        return old[0], new[0], parent[0]
    count = 0
    if ground['pieces']:
        for row in rows('ground', extent(ground)):
            xyz, faces, *_ = atlas_meshes._read(row, False)
            tri = campus(xyz[faces])
            keep, more, source = cut(tri, ground['pieces'])
            number = np.cumsum(~keep)-1
            old.append(web(tri[~keep]))
            new.append(web(more))
            parent.append(count+number[source])
            count += int((~keep).sum())
    if ground['site']:
        for row in rows('prop', extent(ground)):
            xyz, faces, _ = atlas_meshes._vertex_tile(atlas_meshes._data(row))
            old.append(xyz[faces][in_site(campus(xyz[faces]), ground)].astype('f8'))
    return np.concatenate(old), np.concatenate(new), np.concatenate(parent)


def trunks(commit):
    """The rows of the campus trees, see src/plant-codec.js: 35 bytes each, all
    first bytes together, then all second bytes."""
    raw = original('trees/cells/trunks', commit)
    rows = np.frombuffer(raw, 'u1').reshape(35, -1).T.copy()
    return rows, rows[:, 5:17].copy().view('<f4'), rows[:, 17:35].copy().view('<i2').reshape(-1, 3, 3)


def moves(ground, roots):
    """Which tree of a plan is which row, with its new root and scale."""
    out = []
    for x, y, x1, y1, scale in ground.get('trees', []):
        d = np.hypot(roots[:, 0]-x, roots[:, 2]+y)
        assert d.min() < .4, f'No tree at {x}, {-y}'
        i = int(d.argmin())
        out.append((i, roots[i]+np.array([x1-x, 0, y-y1], 'f4'), scale))
    return out


def crowns(ground):
    """Old root, new root, scale and radius of the crown of each tree that moves
    in the baked scene."""
    models = json.loads(stored(SCENE, 'public/trees/cells/index.json'))['models']
    rows, roots, axes = trunks(SCENE)
    return [(roots[i], root, scale, .53*models[rows[i, 4] & 127]['width']*np.hypot(axes[i, 0, 0], axes[i, 2, 0])/2048) for i, root, scale in moves(ground, roots)]


def plant(ground, base):
    """The packed trees with those of the plans in their new places."""
    rows, roots, axes = trunks(base)
    for g in ground:
        for i, root, scale in moves(g, roots):
            rows[i, 5:17] = root.astype('<f4').view('u1')
            rows[i, 17:35] = np.rint(axes[i]*scale).astype('<i2').ravel().view('u1')
    return rows.T.tobytes()


def within(points, u, v):
    """Which places lie in a polygon."""
    out, last = np.zeros(u.shape, bool), points[-1]
    for a in points:
        with np.errstate(all='ignore'):
            out ^= ((a[1] > v) != (last[1] > v)) & (u < (last[0]-a[0])*(v-a[1])/(last[1]-a[1])+a[0])
        last = a
    return out


def rooms(code, ground, base):
    """A test for points x, y, z of the web that lie in the rooms of a building, or
    also in its porches and on the paths through it."""
    walk = json.loads((SHELL/code/'walk.json').read_text(encoding='utf8'))
    places = json.loads(stored(base, 'public/places.json'))['buildings']
    outline = [r for b in places if b['code'] == code for r in b['polygons']]
    c, s = np.cos(np.radians(ground['turn'])), np.sin(np.radians(ground['turn']))
    zones = [z['points'] if isinstance(z, dict) else z for z in walk['zones']]
    zones = [z if isinstance(z[0], (list, tuple)) else [(z[0], z[1]), (z[2], z[1]), (z[2], z[3]), (z[0], z[3])] for z in zones]

    def test(p, porches=True):
        x, y = p[:, 0]-ground['origin'][0], -p[:, 2]-ground['origin'][1]
        u, v, z = c*x+s*y, -s*x+c*y, p[:, 1]-walk['floor']
        own = np.any([within(q, p[:, 0], p[:, 2]) for q in outline], 0)
        out = np.zeros(len(p), bool)
        if porches:
            out = np.any([within(q, u, v) for q in zones]+[within(q, p[:, 0], -p[:, 2]) for q in ground['pieces']], 0) & (z > -6) & (z < 12)
        for b in (q['box'] for q in walk['spaces']):
            out |= own & (u > b[0]) & (u < b[3]) & (v > b[1]) & (v < b[4]) & (z > b[2]-1.5) & (z < b[5])
        return out
    return test


def weed(book, base, put):
    """The cells of shrubs and ground cover without what grows in the rooms, or
    beside them with its leaves through the wall. Over a porch they may lean."""
    index = json.loads(stored(base, 'public/trees/cells/index.json'))
    cells, half = index['cells'], np.array([m['size'][0]/2 if 'size' in m else .5 for m in index['models']])
    tests = [(rooms(c, g, base), g['origin']) for c, g in book.items()]
    for cell in cells:
        name = 'trees/cells/'+cell['name']
        near = [t for t, (x, y, *_) in tests if cell['x0'] < x+120 and cell['x1'] > x-120 and cell['z0'] < -y+120 and cell['z1'] > -y-120]
        if not near:
            continue
        raw = original(name, base)
        rows = np.frombuffer(raw, 'u1').reshape(35, -1).T.copy()
        roots = rows[:, 5:17].copy().view('<f4')
        gone = np.any([t(roots) for t in near], 0)
        axes = rows[:, 17:35].copy().view('<i2').reshape(-1, 3, 3)[:, 0]/2048
        reach = np.minimum(.8*half[rows[:, 4] & 127]*np.linalg.norm(axes, axis=1), .9)
        for a in np.arange(12)*np.pi/6:
            leaf = roots+np.stack((np.cos(a)*reach, 0*reach+.1, np.sin(a)*reach), 1)
            gone |= np.any([t(leaf, False) for t in near], 0)
        if gone.any():
            ids = rows[:, :4].copy().view('<u4').ravel().cumsum(dtype='u4')[~gone]
            rows = rows[~gone]
            rows[:, :4] = np.diff(ids, prepend=np.uint32(0)).astype('<u4').view('u1').reshape(-1, 4)
            raw = rows.T.tobytes()
            print(name, int(gone.sum()), 'plants in rooms gone,', len(rows), 'stay')
        put(name, raw)


def shrink(raw, ground):
    """A tile whose triangles within the site regions are points."""
    xyz, faces, _ = atlas_meshes._vertex_tile(raw)
    gone = np.zeros(len(faces), bool)
    for g in ground:
        gone |= in_site(campus(xyz[faces]), g)
    # Slivers of things that only touch the region share corners with what stays
    whole = int(gone.sum())
    while (edge := gone & np.isin(faces, faces[~gone]).any(1)).any():
        gone &= ~edge
    assert whole-gone.sum() <= max(5, .01*whole), 'A wall that goes is joined to one that stays'
    if not gone.any():
        return None, 0
    ids = np.unique(faces[gone])
    n = len(xyz)
    out = bytearray(raw)
    for axis in range(3):
        at = 8+4*n*axis
        p = atlas_meshes._zigzag(atlas_meshes._planes(raw, at, n)).cumsum(dtype='i4')
        p[ids] = p[ids[0]]
        d = np.diff(p, prepend=np.int32(0))
        z = ((d << 1) ^ (d >> 31)).view('u4')
        out[at:at+4*n] = b''.join((z >> 8*k & 255).astype('u1').tobytes() for k in range(4))
    assert struct.unpack_from('<II', out) == struct.unpack_from('<II', raw)
    check, same, _ = atlas_meshes._vertex_tile(bytes(out))
    rest = np.setdiff1d(np.arange(n), ids)
    assert (same == faces).all() and np.array_equal(check[rest], xyz[rest]) and np.ptp(check[ids], 0).max() == 0
    return bytes(out), int(gone.sum())


def outlines(book):
    """The outlines for each cell of the ground, for all open floors."""
    cells = {}
    for code, ground in book.items():
        if ground['pieces']:
            for row in rows('ground', extent(dict(ground, site=[]))):
                xyz, faces, *_ = atlas_meshes._read(row, False)
                keep, new, _ = cut(campus(xyz[faces]), ground['pieces'])
                if not keep.all():
                    # Only what matters to this cell
                    (l, t, r, d) = row['box'][:4]
                    near = [np.round(q, 3).tolist() for q in ground['pieces']
                            if min(p[0] for p in q) < r and max(p[0] for p in q) > l and min(p[1] for p in q) < -t and max(p[1] for p in q) > -d]
                    cells.setdefault(row['id'].split('/')[-1], []).extend(near)
                    print(code, row['id'], int((~keep).sum()), 'triangles of the ground became', len(new))
    return cells


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--base', default=BASE, help='the release whose tiles are opened')
    parser.add_argument('--again', nargs='*', default=[], metavar='CODE', help='open buildings once more that are open in the release')
    parser.add_argument('--check', action='store_true', help='say what would change and write nothing')
    args = parser.parse_args()
    base = subprocess.run(['git', 'rev-parse', '--verify', args.base+'^{commit}'], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    codes = json.loads((ROOT/'src/rooms.json').read_text(encoding='utf8'))
    book = {c: json.loads(p.read_text(encoding='utf8')) for c in codes if (p := SHELL/c/'ground.json').exists()}
    done = set(json.loads(stored(base, 'src/rooms.json')))-set(args.again)
    fresh = {c: g for c, g in book.items() if c not in done}
    print('Open in', base[:8], *sorted(done & set(codes)), '| opened now', *fresh)
    before = json.loads(stored(base, 'src/open-ground.json'))
    changed = []

    def put(name, raw):
        """A file of the base with this content, unless the working copy has it.
        A sparse one lacks what is as in the base."""
        file, body = ROOT/'public'/(name+'.bin'), stored(base, f'public/{name}.bin')
        if raw != gzip.decompress(body):
            body = gzip.compress(raw, compresslevel=9, mtime=0)
            changed.append(name)
        elif not file.exists():
            return
        if args.check or file.exists() and file.read_bytes() == body:
            return
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(body)

    with release(base):
        cells, walls = outlines(book), {}
        for code, ground in fresh.items():
            if ground['site']:
                for row in rows('prop', extent(dict(ground, pieces=[]))):
                    walls.setdefault(row['id'], []).append(ground)
    # What an earlier run changed, and this one does not, goes back to the base
    path = ROOT/'src/open-ground.json'
    now = json.loads(path.read_text(encoding='utf8'))
    tiles = dict(before['tiles'])
    for name in sorted(set(walls) | set(now['tiles'])):
        raw, count = shrink(original(name, base), walls.get(name, []))
        put(name, raw or original(name, base))
        if raw is not None:
            tiles[name] = hashlib.sha256(raw).hexdigest()[:8]
            print(name, count, 'triangles of garden walls gone')
    put('trees/cells/trunks', plant(fresh.values(), base))
    weed(fresh, base, put)
    text = json.dumps(dict(cells=cells, tiles=tiles), separators=(',', ':'))+'\n'
    if not args.check:
        path.write_text(text, encoding='utf8', newline='\n')
    same = [c for c, q in before['cells'].items() if cells.get(c) != q]
    print('Files that differ from the base:', *changed)
    print('Openings of the base that differ:', *same or ['none'])


if __name__ == '__main__':
    main()
