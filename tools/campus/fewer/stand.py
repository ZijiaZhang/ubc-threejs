"""Where a visitor can be with his eyes: every half metre, on up to five floors above one another (ground, stairs,
terraces, decks, bridges, porches), connected by steps like his own; before the windows of the open ground floors;
and the way of the camera in the film.

Plants do not count as floor or wall here: one can walk among low ones, and a place too many only keeps leaves."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess

from street import *           # noqa: F401,F403
from find import Plants
from solids import Solids
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

STEP, EYE, HEAD, RISE, LEVELS = .5, 1.62, 1.75, .38, 5
X0, Z0, NX, NZ = -904., -1152., 6016, 7424          # the grid: columns of half a metre
PART = 128


class Rays:
    """first triangle a ray meets; t (n,3,3)"""

    def __init__(self, t):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.o = t.reshape(-1, 3).mean(0).astype('f8') if len(t) else np.zeros(3)
        self.t = t
        self.scene = rs.EmbreeScene()
        if len(t):
            TriangleMesh(self.scene, (t-self.o).astype('f4'))

    def hit(self, o, d):
        if not len(self.t):
            return np.full(len(o), -1)
        return self.scene.run((o-self.o).astype('f4'), d.astype('f4'), query='INTERSECT')

    def far(self, o, d, i):
        """distance to the plane of the triangle i that was hit"""
        t = self.t[i].astype('f8')
        n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        q = (n*d).sum(1)
        return ((t[:, 0]-o)*n).sum(1)/np.where(np.abs(q) < 1e-12, 1e-12, q)


_kept = {}


def _part(a):
    layers, work, ix, iz = a
    if not _kept:
        full_speed()
        _kept.update(site=Site(layers), plants=Plants(work), solids=Solids(work))
    S, P, B = (_kept[k] for k in ('site', 'plants', 'solids'))
    x0, z0 = X0+ix*STEP, Z0+iz*STEP
    x1, z1 = x0+PART*STEP, z0+PART*STEP
    g, h = B.box('ground', x0, z0, x1, z1), B.box('house', x0, z0, x1, z1)
    if not len(g):
        return None
    T = []
    for f in S.tiles():
        b = f['box']
        if f['tier'] > 1 or b[2] < x0 or b[0] > x1 or b[3] < z0 or b[1] > z1:
            continue
        p, c, _, i = S.tile(f['path'])
        q = p[i]
        lo, hi = q.min(1)/8192, q.max(1)/8192
        k = (hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 2] > z0) & (lo[:, 2] < z1) & (c[i[:, 0], 3] & 15 != 8)
        q, w = q[k], c[i[k]]
        T.append((q[P.ask(q, w) < 0]/8192).astype('f4'))
    t = np.concatenate([g, h, *T])
    ng, nh = len(g), len(g)+len(h)
    R = Rays(t)
    X, Z = np.meshgrid(x0+(np.arange(PART)+.5)*STEP, z0+(np.arange(PART)+.5)*STEP)
    X, Z = X.ravel(), Z.ravel()
    top, n = np.full(len(X), 400.), np.zeros(len(X), int)
    last = np.full(len(X), 999.)
    out, kind = np.full((len(X), LEVELS), np.nan, 'f4'), np.zeros((len(X), LEVELS), 'u1')
    live = np.arange(len(X))
    for _ in range(40):
        if not len(live):
            break
        o = np.c_[X[live], top[live], Z[live]]
        d = np.tile([[1e-5, -1., 1e-5]], (len(live), 1))
        i = R.hit(o, d)
        live, o, d, i = live[i >= 0], o[i >= 0], d[i >= 0], i[i >= 0]
        if not len(live):
            break
        y = top[live]-R.far(o, d, i)
        y = np.minimum(y, top[live])
        v = t[i].astype('f8')
        m = np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0])
        level = np.abs(m[:, 1]) > .6*np.linalg.norm(m, axis=1)
        ok = level & (last[live]-y > HEAD) & (n[live] < LEVELS)
        q = live[ok]
        out[q, n[q]] = y[ok]
        kind[q, n[q]] = np.where(i[ok] < ng, 1, np.where(i[ok] < nh, 2, 3))
        n[q] += 1
        last[live] = y
        top[live] = y-.004
        live = live[(i >= ng) & (n[live] < LEVELS)]          # nothing below the ground
    return ix, iz, out.reshape(PART, PART, LEVELS), kind.reshape(PART, PART, LEVELS)


def rooms(S, src):
    """eyes just outside the glass of the open ground floors, at the height of whoever stands inside"""
    codes = json.loads((Path(src)/'rooms.json').read_text(encoding='utf8'))
    houses = {}
    for b in S.json('places.json')['buildings']:
        for k in ('uid', 'id'):
            if k in b:
                houses[b[k]] = b['polygons']
    out, lost = [], []
    for code, uid in codes.items():
        try:
            r = S.json(f'rooms/{code.lower()}/index.json')
        except FileNotFoundError:
            lost.append(code)
            continue
        w = r['walk']
        level = {round(float(w['floor']), 2)}
        for d in w.get('decks', []):
            h = d.get('level', d.get('height', 0)) if isinstance(d, dict) else 0
            if isinstance(h, (int, float)) and 1.5 < h < 9:
                level.add(round(w['floor']+h, 2))
        if uid not in houses:
            lost.append(code)
            continue
        for ring in houses[uid]:
            q = np.array(ring, float)
            a = np.sum(q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1])
            for p0, p1 in zip(q, np.roll(q, -1, 0)):
                l = np.hypot(*(p1-p0))
                if l < .2:
                    continue
                u = (p1-p0)/l
                out_ = np.array([u[1], -u[0]])*(1 if a > 0 else -1)
                s = np.arange(.25, l, .5)
                for h in level:
                    out.append(np.c_[p0+u*s[:, None]+out_*.35, np.full(len(s), h)][:, [0, 2, 1]])
    return (np.concatenate(out) if out else np.zeros((0, 3))), lost


FILM = """import {pathToFileURL as u} from 'node:url'
const src=process.argv.at(-1),{take}=await import(u(src+'/film-shots.js')),{pose}=await import(u(src+'/film-rail.js')),out=[]
for (let t=0;t<=take.seconds;t+=.2) {const p=pose(take,t);out.push([p.x,p.y,p.z])}
console.log(JSON.stringify(out))"""


def _code(i, j, y):
    return (i.astype('i8')*4096+j)*4096+y


def _lone(work, cell, y):
    """planting (every two metres) without a floor to stand on within six metres and four metres of height"""
    p = np.load(work/'p.npy', mmap_mode='r')[::5, 0]/8192.
    k = np.unique(np.c_[(p[:, 2]-Z0)//2, (p[:, 0]-X0)//2, p[:, 1]].astype('i4'), axis=0)
    t = np.unique(_code(cell[:, 0]//4, cell[:, 1]//4, y.astype('i4')))
    out = np.ones(len(k), bool)
    for i, j in np.argwhere(np.hypot(*np.mgrid[-3:4, -3:4]) < 3.3)-3:
        for h in range(-4, 3):
            w = np.flatnonzero(out)
            c = _code(k[w, 0]+i, k[w, 1]+j, k[w, 2]+h)
            q = np.minimum(np.searchsorted(t, c), len(t)-1)
            out[w[t[q] == c]] = False
    return k[out]


def make(layers, work, src, jobs=4):
    work = Path(work)
    parts = [(layers, str(work), i, j) for i in range(0, NX, PART) for j in range(0, NZ, PART)]
    y, kind = np.full((NZ, NX, LEVELS), np.nan, 'f4'), np.zeros((NZ, NX, LEVELS), 'u1')
    with ProcessPoolExecutor(jobs) as e:
        for r in e.map(_part, parts, chunksize=4):
            if r:
                i, j, a, b = r
                y[j:j+PART, i:i+PART], kind[j:j+PART, i:i+PART] = a, b
    # what hangs together by steps
    on = ~np.isnan(y)
    num = np.full(y.shape, -1, 'i4')
    num[on] = np.arange(on.sum(), dtype='i4')
    A, B = [], []
    for a, b, p, q in ((y[1:], y[:-1], num[1:], num[:-1]), (y[:, 1:], y[:, :-1], num[:, 1:], num[:, :-1])):
        for m in range(LEVELS):
            for n in range(LEVELS):
                with np.errstate(invalid='ignore'):
                    w = np.abs(a[..., m]-b[..., n]) < RISE
                A.append(p[..., m][w])
                B.append(q[..., n][w])
    A, B = np.concatenate(A), np.concatenate(B)
    count, part = connected_components(coo_matrix((np.ones(len(A), 'i1'), (A, B)), shape=(on.sum(),)*2), directed=False)
    size = np.bincount(part)
    house = np.bincount(part, kind[on] == 2)/size
    good = size == size.max()
    good |= (size >= 250) & (house < .2)                    # terraces whose stairs the grid does not find
    # gardens on roofs, where no stairs were found: whoever gets there stands beside the plants
    cell, yy = np.argwhere(on), y[on]
    keep = good[part]
    lone = _lone(work, cell[keep], yy[keep])
    if len(lone):
        c = _code(cell[:, 0]//4, cell[:, 1]//4, yy.astype('i4'))
        want = np.unique(np.concatenate([_code(lone[:, 0]+i, lone[:, 1]+j, lone[:, 2]+h) for i in (-1, 0, 1) for j in (-1, 0, 1) for h in (-2, -1, 0)]))
        q = np.minimum(np.searchsorted(want, c), len(want)-1)
        near = np.zeros(count, bool)
        near[part[(want[q] == c) & ~keep]] = True
        near &= size >= 8
        print('roofs with planting: places', len(lone), 'pieces of floor', int((near & ~good).sum()), 'with', int(size[near & ~good].sum()))
        good |= near
    keep = good[part]
    print('floors', on.sum(), 'in', count, 'pieces; reached', int(size.max()), 'and', int(keep.sum()-size.max()), 'on', int(good.sum()-1), 'other pieces')
    f = np.full(y.shape, np.nan, 'f4')
    v = y[on]
    v[~keep] = np.nan
    f[on] = v
    # the windows: into a free floor of their column
    w, lost = rooms(Site(layers), src)
    if len(w):
        i, j = np.floor((w[:, 0]-X0)/STEP).astype(int), np.floor((w[:, 2]-Z0)/STEP).astype(int)
        for a, b, h in zip(i, j, w[:, 1]):
            if 0 <= a < NX and 0 <= b < NZ:
                c = f[b, a]
                if not (np.abs(c-h) < .25).any() and np.isnan(c).any():
                    c[np.flatnonzero(np.isnan(c))[0]] = h
    # filled floors first
    f = np.take_along_axis(f, np.argsort(np.isnan(f), axis=2, kind='stable'), 2)
    np.save(work/'floors.npy', np.rint(np.nan_to_num(f, nan=0.)*100).astype('u2'))        # centimetres, 0: nothing
    r = subprocess.run(['node', '--input-type=module', '-e', FILM, '--', str(Path(src).resolve())], capture_output=True, text=True)
    film = np.array(json.loads(r.stdout)) if r.returncode == 0 and r.stdout.strip() else np.zeros((0, 3))
    np.save(work/'film.npy', film)
    print('windows', len(w), 'rooms without', lost, 'film', len(film), r.stderr[-300:])


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('layers')
    a.add_argument('work')
    a.add_argument('--src', default=str(TOOLS.parent/'src'), help='the source of the page, for the film and the ground floors')
    a = a.parse_args()
    t = time.time()
    make(a.layers, a.work, a.src)
    print(round(time.time()-t), 's')
