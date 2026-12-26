"""Shared by the scripts of this folder: settings, survey, ground as triangles.
Folders outside the repository come from tools/ground25/local.json (git-ignored;
the environment variable GROUND25_LOCAL may name another file): data = folder of
the exchange (this part writes to data/steps, data/steps/lines.json holds the mapped
lines of the flights), survey = ground25.npy and surface25.npy, lists = flights.csv
and walls.csv"""
import csv
import json
import os
import sys
from pathlib import Path

for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(k, '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = json.loads(Path(os.environ.get('GROUND25_LOCAL', HERE.parent/'local.json')).read_text(encoding='utf8'))
DATA = Path(LOCAL['data'])
OUT = DATA/'steps'
W = OUT/'w'
LEVEL = .125                               # level of the 2025 survey where the map part gives none


def rows(name):
    return list(csv.DictReader(open(Path(LOCAL['lists'])/name, encoding='utf-8-sig')))


def listed():
    """the measured list, and behind it added.json: things found after it, in the same form"""
    want = json.loads(Path(LOCAL['measured']).read_text(encoding='utf8'))
    have = {q['id'] for q in want}
    return want+[q for q in json.loads((HERE/'added.json').read_text(encoding='utf8')) if q['id'] not in have]


def measured():
    """the list as it is built. Things of left-out.json (leave.py) are not built: their use becomes "hold", so the ground
    there stays as it is on the live site. With "only" in the settings (one.sh) it holds nothing but these ids"""
    want = [q for q in listed() if not LOCAL.get('only') or q['id'] in LOCAL['only']]
    f = HERE/'left-out.json'
    left = json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    one = {q.get('build_once') or q['id']: left[q['id']] for q in want if q['id'] in left}
    for q in want:
        why = left.get(q['id']) or one.get(q.get('build_once') or q['id'])
        if why and q['use'].startswith('build'):
            q.update(use='hold', why='left out: '+why, left_out=True)
    return want


def lines():
    return {f"{f['src']}-{f['id']}": f for f in json.loads((OUT/'lines.json').read_text(encoding='utf8'))['flights']}


_grid = {}


def survey(x, z, name='ground25'):
    """raw height of the survey, bilinear between cell centres, no level offset"""
    if name not in _grid:
        _grid[name] = np.load(Path(LOCAL['survey'])/f'{name}.npy', mmap_mode='r')
    g = _grid[name]
    r, c = np.asarray(z, 'f8')+927-.5, np.asarray(x, 'f8')+1564-.5
    i, j = np.floor(r).astype(int), np.floor(c).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < g.shape[0]-1) & (j < g.shape[1]-1)
    i, j, u, v = np.where(ok, i, 0), np.where(ok, j, 0), r-i, c-j
    a, b, d, e = (np.asarray(g[i+p, j+q], 'f8') for p, q in ((0, 0), (0, 1), (1, 0), (1, 1)))
    return np.where(ok, a*(1-u)*(1-v)+b*(1-u)*v+d*u*(1-v)+e*u*v, np.nan)


_map = {}


def field(name, x, z, fill=np.nan):
    """value of data/map/<name>.npy, bilinear between cell centres; None where the map is not there"""
    if not _map:
        f = DATA/'map'/'grid.json'
        _map['grid'] = None if os.environ.get('OWN_CHANGE') or not f.exists() else json.loads(f.read_text(encoding='utf8'))
    g = _map['grid']
    if g is None:
        return None
    if name not in _map:
        _map[name] = np.load(DATA/'map'/f'{name}.npy')
    a, (h, w) = _map[name], g['shape']
    u, v = (np.asarray(x, 'f8')-g['corner'][0])/g['step']-.5, (np.asarray(z, 'f8')-g['corner'][1])/g['step']-.5
    ok = (u > -.5) & (v > -.5) & (u < w-.5) & (v < h-.5)
    u, v = np.clip(np.where(ok, u, 0), 0, w-1.001), np.clip(np.where(ok, v, 0), 0, h-1.001)
    i, j = v.astype(int), u.astype(int)
    p, q = v-i, u-j
    r = sum(np.nan_to_num(a[i+m, j+n].astype('f8'))*s*t for m, s in ((0, 1-p), (1, p)) for n, t in ((0, 1-q), (1, q)))
    return np.where(ok, r, fill)


def level(x, z):
    """add this to the raw survey to get the top of the paving of the model"""
    f = field('lift', x, z, LEVEL)
    return LEVEL if f is None else f


def seen():
    """what the look at the real places says: id -> dict(place, real, exists, sure, ground, later)"""
    out = {}
    for f in sorted((DATA/'reality').glob('seen-*.json')):
        try:
            a = json.loads(f.read_text(encoding='utf8'))
        except ValueError:                     # being written just now
            print('not readable now:', f.name)
            continue
        for r in a if isinstance(a, list) else a.values():
            t = r.get('things') or []
            for q in [dict(v, id=i) for i, v in t.items()] if isinstance(t, dict) else t:
                out[q['id']] = dict(place=r['place'], real=r['real'], exists=q.get('exists'), sure=r['sure'], ground=r['ground'], later=r.get('later', ''))
    return out


class Mesh:
    """Triangles (n,3,3) hit by rays from above or below"""

    def __init__(self, tri):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.t = tri.astype('f8')
        a, b, c = self.t[:, 0], self.t[:, 1], self.t[:, 2]
        self.keep = np.flatnonzero(np.abs((b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])) > 1e-7)
        self.o = np.array([self.t[:, :, 0].mean(), 0, self.t[:, :, 2].mean()]) if len(tri) else np.zeros(3)
        self.scene = rs.EmbreeScene()
        TriangleMesh(self.scene, (self.t[self.keep]-self.o).astype('f4'))

    def _hit(self, x, z, top):
        o = np.stack([x-self.o[0], np.broadcast_to(top, x.shape), z-self.o[2]], 1).astype('f4')
        d = np.zeros_like(o)
        d[:, 1] = -1
        i = self.scene.run(o, d, query='INTERSECT')
        return np.where(i >= 0, self.keep[np.maximum(i, 0)], -1)

    def hit(self, x, z, top=300.):
        """triangle below each point (-1: none) and the height there"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        s, x, z = x.shape, x.ravel(), z.ravel()
        top = np.broadcast_to(np.asarray(top, 'f8'), s).ravel()
        i = self._hit(x, z, top)
        for a, b in ((.003, .001), (-.003, .002), (.001, -.003)):
            m = np.flatnonzero(i < 0)
            if len(m):
                i[m] = self._hit(x[m]+a, z[m]+b, top[m])
        a, b, c = (self.t[i, k] for k in range(3))
        det = (b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])
        det = np.where(np.abs(det) < 1e-12, np.nan, det)
        v = ((x-a[:, 0])*(c[:, 2]-a[:, 2])-(z-a[:, 2])*(c[:, 0]-a[:, 0]))/det
        w = ((z-a[:, 2])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 2]-a[:, 2]))/det
        y = a[:, 1]+np.clip(v, -.01, 1.01)*(b[:, 1]-a[:, 1])+np.clip(w, -.01, 1.01)*(c[:, 1]-a[:, 1])
        return i.reshape(s), np.where(i < 0, np.nan, y).reshape(s)


def footprints():
    """outlines of the buildings as shapely polygons with their codes"""
    import shapely as sh
    P, C = [], []
    for b in json.loads((ROOT/'public/places.json').read_text(encoding='utf8'))['buildings']:
        g = sh.Polygon()
        for ring in b['polygons']:
            if len(ring) >= 3:
                g = g.symmetric_difference(sh.make_valid(sh.Polygon(ring)))
        P.append(g)
        C.append(b.get('code') or b.get('name') or '')
    return np.array(P, object), C


def ground(name='now'):
    return np.fromfile(W/f'{name}.f32', '<f4').reshape(-1, 3, 3), np.fromfile(W/f'{name}.k', 'u1')


def near(tri, box, pad=0.):
    lo, hi = tri.min(1), tri.max(1)
    return np.flatnonzero((hi[:, 0] > box[0]-pad) & (lo[:, 0] < box[2]+pad) & (hi[:, 2] > box[1]-pad) & (lo[:, 2] < box[3]+pad))


class Squares:
    """finds the triangles of a box quickly: sorted by the 32 m square of their first corner"""

    def __init__(self, tri, size=32):
        self.t, self.n = tri, size
        i, j = np.floor(tri[:, 0, 0]/size).astype(int), np.floor(tri[:, 0, 2]/size).astype(int)
        k = (i+4096)*8192+j+4096
        self.order = np.argsort(k, kind='stable')
        self.k = k[self.order]

    def box(self, b, pad=0.):
        n = self.n
        out = []
        for i in range(int(np.floor((b[0]-pad)/n))-1, int(np.floor((b[2]+pad)/n))+2):
            for j in range(int(np.floor((b[1]-pad)/n))-1, int(np.floor((b[3]+pad)/n))+2):
                k = (i+4096)*8192+j+4096
                a, e = np.searchsorted(self.k, k), np.searchsorted(self.k, k, 'right')
                out.append(self.order[a:e])
        q = np.concatenate(out)
        return np.sort(q[near(self.t[q], b, pad)])


def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*t*(t*(6*t-15)+10)


def area_of(x, z):
    """letter of the area a place lies in"""
    for b in json.loads((DATA/'blocks.json').read_text(encoding='utf8')):
        if b['box'][0] <= x < b['box'][2] and b['box'][1] <= z < b['box'][3]:
            return b['name']
    return '-'


# kinds of the ground's faces as the page draws them (src/ground.js: 1 and 6 bark mulch, the others up to 8 grass), and the
# slabs of the walks as it lays them: metres of a slab, colours, joint.
# WORN: loose pavers (src/paver-finish.js) come out this much darker than the same slabs of the ground beside them, their
# weathering has no paths kept clean by feet. Measured in pictures of four places in sun and shade, taken back here
KIND = {**dict.fromkeys((12, 16, 17), 'walk'), **dict.fromkeys((11, 13, 14, 15, 21, 22, 23), 'road'), **dict.fromkeys((9, 10), 'gravel'), **dict.fromkeys((0, 2, 3, 4, 5, 7, 8), 'lawn'), **dict.fromkeys((1, 6), 'bed')}
SLAB, JOINT = {12: .6, 17: .6, 16: 1.8}, (0x3f, 0x3b, 0x35, 0)
STONES = ((0x76, 0x6c, 0x62), (0x68, 0x62, 0x5e), (0x7c, 0x70, 0x68), (0x6e, 0x68, 0x60), (0x72, 0x6a, 0x64))
TURN = np.array([[.88294759, .46947156], [-.46947156, .88294759]])
WORN = np.array([.73, .68, .64])**(1/2.2)
# Laid asphalt has the finish of loose paving that carries (11), in ONE colour. A plain finish (0, 3) gets the scan of
# cast concrete with the marks of its formwork from the page and never the baked light of the ground: pale, brownish,
# striped. Finish 11 has grain without such marks and takes the baked light of the ground where the plan of that light
# reaches. The page sorts loose paving into batches by colour, so shades of one colour would show as patches. The colour
# is the one that comes out like the asphalt of the ground beside it, measured in pictures by day
ASPHALT = (0x4a, 0x4e, 0x52, 11)


class Sod:
    """Lawn and earth laid again at their old height are no objects: the page lays them into the ground itself, with
    its own grass and earth and the baked light of the triangle they lie over (src/open-ground.js). A ground with
    face (number of each of its triangles in index.u32) and laid = [] collects the pieces; world.mjs in writes them."""

    def sod(self, t, pieces, kind=255):
        """pieces (3, 3) over triangle t, seen from above; kind: another surface than that of the triangle"""
        for q in np.asarray(pieces, 'f8').reshape(-1, 3, 3):
            self.laid.append((int(self.face[t]), kind, q if np.cross(q[1]-q[0], q[2]-q[0])[1] > 0 else q[::-1]))

    def sods(self, since=0):
        return np.array([q[2] for q in self.laid[since:]], 'f8').reshape(-1, 3, 3)

    def save_sods(self, work):
        np.array([q[:2] for q in self.laid], '<u4').reshape(-1, 2).tofile(work/'laid.u32')
        self.sods().astype('<f4').tofile(work/'laid.f32')


def slab_pieces(g, size):
    """a flat piece (x, z) cut into the slabs of the ground around it: corners, colour with finish, how far below (joints)"""
    import shapely as sh
    q = sh.transform(g, lambda c: (np.c_[c[:, 0]-10.44009164, -c[:, 1]-55.54872128]@TURN.T-[12.25, -17.95])/size)
    b = np.floor(q.bounds).astype(int)
    for i in range(b[0], b[2]+1):
        for j in range(b[1], b[3]+1):
            r = np.random.default_rng((i+5000)*10007+j+5000)
            k = STONES[r.integers(5)] if size < 1 else (0x74, 0x71, 0x6a)
            c = tuple(int(v) for v in np.clip(np.array(k)/WORN*(.92+.16*r.random()), 0, 255))
            for a, joint in [(a, j_) for j_, w in ((True, 0.), (False, .004/size)) for a in sh.get_parts(q.intersection(sh.box(i+w, j+w, i+1-w, j+1-w)))]:
                if a.geom_type != 'Polygon' or a.area*size**2 < .0008:
                    continue
                a = a.simplify(.002/size)
                round_ = not len(a.interiors) and a.convex_hull.area < 1.003*a.area
                for z in [a] if round_ else sh.get_parts(sh.constrained_delaunay_triangles(a)):
                    w = (sh.get_coordinates(z.exterior)[:-1]*size+[12.25, -17.95])@TURN+[10.44009164, 55.54872128]
                    w[:, 1] *= -1
                    yield w, JOINT if joint else (*c, 9), .008 if joint else 0.
