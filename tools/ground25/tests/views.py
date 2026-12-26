"""The list of pictures of every area, chosen by script.
    python views.py            start places, doors, flights of steps, walls, and
                               controls where nothing should change
    python views.py again      looks for better places for the views that are blocked
    python views.py change     adds the eight places where map/change.npy moves
                               the ways most
writes TESTS/views/<A>.json. A list is made once and kept, so that the pictures
before stay valid. Views can be added by hand in TESTS/views/<A>.more.json with
the same keys: id (any new one), name, view [x, z, yaw, pitch], optional look
(day, dusk or phone). Their pictures before are taken at the next check."""
import csv

import shapely
from scipy import ndimage as nd

from lib import *

STEP = 1.
OUT = TESTS/'views'


def change():
    """Survey + offset - present ground on a 1 m grid, smoothed over 3 m, with the surface kind"""
    x = np.arange(-1280+.5, 2304, STEP)
    z = np.arange(-1024+.5, 3328, STEP)
    X, Z = np.meshgrid(x, z)
    g = Ground((-1280, -1024, 2304, 3328))
    y, h = Down(g.a).at(X.ravel(), Z.ravel(), g.a[:, :, 1].astype('f8'))
    kind = np.where(h >= 0, g.kind[h], 255).reshape(X.shape)
    d = (survey(X.ravel(), Z.ravel())+level_offset()-y).reshape(X.shape)
    ok = np.isfinite(d)
    w = nd.uniform_filter(ok.astype('f8'), 3)
    s = np.where(ok & (w > .6), nd.uniform_filter(np.where(ok, d, 0), 3)/np.maximum(w, 1e-9), 0)
    return X, Z, s, kind


def wanted():
    return [(a, AREAS[a]) for a in [q for q in sys.argv[1:] if q in AREAS] or EIGHT]


class List:
    """Targets of an area, no two closer than room"""

    def __init__(self, area, taken=()):
        self.area, self.box, self.todo, self.taken = area, AREAS[area], [], list(taken)

    def inside(self, x, z):
        b = self.box
        return b[0] <= x < b[2] and b[1] <= z < b[3]

    def add(self, id, name, x, z, room=18, **more):
        if self.inside(x, z) and all(np.hypot(x-p, z-q) > room for p, q in self.taken):
            self.todo.append(dict(id=id, name=name, x=round(float(x), 2), z=round(float(z), 2), **more))
            self.taken.append((x, z))
            return True

    def aim(self, least=-3):
        a, b = (TESTS/'views'/f'{self.area}.{k}.tmp' for k in ('targets', 'aimed'))
        a.write_text(json.dumps(self.todo))
        subprocess.run(['node', str(HERE/'aim.mjs'), str(a), str(b)], check=True, stdin=subprocess.DEVNULL)
        r = json.loads(b.read_text())
        a.unlink()
        b.unlink()
        good = []
        for t in r:
            best = sight(t, t.pop('tries', []), least)
            if best:
                good.append({**t, **best})
        print(self.area, len(good), 'views aimed, without a clear view:', [t['name'] for t in r if t['id'] not in [g['id'] for g in good]], flush=True)
        return good


def trunks():
    r = Site().raw('trees/cells/trunks.bin')
    n = len(r)//35
    X = lambda k: np.stack([np.frombuffer(r, 'u1', n, (5+4*k+i)*n) for i in range(4)], 1).copy().view('<f4').ravel().astype('f8')
    return np.stack([X(0), X(2)], 1)


TRUNKS = trunks()


def sight(t, tries, least=-3):
    """The first of the places with an open view: the middle ray gets to the target, and nothing close fills the picture"""
    from heights import gather
    tries = [q for q in tries if q['score'] > least]
    if not tries:
        return
    P, _, tag, _, S = gather((t['x']-15, t['z']-15, t['x']+15, t['z']+15), None)
    # Thin leaves in front are no harm, trunks and boards are: count only what is not a plant
    A = np.concatenate([P[((tag & 15) != 6) & ~np.isin(tag >> 4 & 3, (1, 2))], S]).astype('f8')
    if not len(A):
        return tries[0]
    D = Down(A)
    best = None
    for q in tries:
        x, z, yaw, pitch = q['view']
        u, v = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(-.3, .3, 7))
        a, p = yaw-u.ravel(), pitch+v.ravel()
        d = np.stack([-np.sin(a)*np.cos(p), np.sin(p), -np.cos(a)*np.cos(p)], 1)
        o = np.repeat([[x, q.get('eye', 0), z]], len(d), 0)
        far = D.sc.run((o-D.o).astype('f4'), d.astype('f4'), query='DISTANCE')
        w = np.hypot(t['x']-x, t['z']-z)
        middle = far.reshape(7, 9)[2:5, 3:6]
        # A trunk within 5 m near the middle of the picture
        w_, v_ = np.hypot(*(TRUNKS-[x, z]).T), TRUNKS-[x, z]
        turn = np.abs((np.arctan2(-v_[:, 0], -v_[:, 1])-yaw+np.pi) % (2*np.pi)-np.pi)
        s = q['score']-2*float(((w_ < 5) & (turn < .35)).any())-3*float((far < 2.2).mean())-2*float((far < .6*w).mean())-2*float((middle < .75*w).mean())
        if best is None or s > best[0]:
            best = (s, q, float((far < 2.2).mean()), float((middle < .75*w).mean()))
    if best[2] > .25 or best[3] > .5:
        return
    return {k: best[1][k] for k in ('view', 'score')}


def also(views, id, look):
    return [{**v, 'id': id, 'name': f"{v['name']} ({look})", 'look': look} for v in views[:1]]


def base():
    X, Z, d, kind = change()
    U = shapely.union_all([g for _, _, g in outlines()]).buffer(1.5)
    shapely.prepare(U)
    b = np.load(TESTS/'present'/'blocks.npz')['near']
    near = np.zeros((400, 400), bool)
    near[b[:, 1]+100, b[:, 0]+120] = True
    walkable = near[np.floor(Z/12.8).astype(int)+100, np.floor(X/12.8).astype(int)+120]
    hidden = shapely.contains_xy(U, X.ravel(), Z.ravel()).reshape(X.shape)
    hard = np.isin(kind, ROADS+WALKS)
    places = Site().json('places.json')['places']
    table = lambda n: list(csv.DictReader(open(Path(SET['lists'])/n, encoding='utf-8-sig')))
    flights = sorted((r for r in table('flights.csv') if r['in_model'] == 'missing'), key=lambda r: -abs(float(r['drop25'] or r['drop16'] or 0)))
    walls = sorted((r for r in table('walls.csv') if float(r['to_path'] or 99) < 12), key=lambda r: -min(3, abs(float(r['height25'] or 0)))*min(30, float(r['length'] or 0)))
    from ways import doors
    for a, box in wanted():
        if (OUT/f'{a}.json').exists():
            continue
        L = List(a)
        i, j = slice(*np.searchsorted(Z[:, 0], (box[1], box[3]))), slice(*np.searchsorted(X[0], (box[0], box[2])))
        x, z, dd = X[i, j], Z[i, j], d[i, j]
        starts = [dict(id=f'{a}-start{k+1}', name=p['name'], view=[p['x'], p['z'], p['yaw'], p['pitch']]) for k, p in enumerate(p for p in places if L.inside(p['x'], p['z']))]
        D = []
        for q in doors(a):
            m = (np.abs(x-q['x']-1.5*q['out'][0]) < 1.6) & (np.abs(z-q['z']-1.5*q['out'][1]) < 1.6)
            D.append((float(np.abs(dd[m]).max(initial=0)), q))
        n = 0
        for c, q in sorted(D, key=lambda q: -min(q[0], 1.5)*(1.5 if q[1]['type'].startswith('Main') else 1)):
            n += n < 7 and bool(L.add(f'{a}-door{n+1}', f"door {q['door']} {q['building']} {q['type']}", q['x'], q['z'], 15, out=q['out'], far=[7, 6, 9, 11]))
        n = 0
        for r in flights:
            n += n < 5 and bool(L.add(f'{a}-steps{n+1}', f"steps missing {r['id']}", float(r['foot_x']), float(r['foot_z']), 20, far=[8, 6, 10, 12]))
        n = 0
        for r in walls:
            n += n < 4 and bool(L.add(f'{a}-wall{n+1}', f"wall {r['id']}", float(r['x']), float(r['z']), 25, far=[9, 7, 11, 14]))
        calm = nd.maximum_filter(np.where(hidden[i, j], 0, np.abs(dd)), 25)
        c = np.where(hard[i, j] & walkable[i, j] & ~hidden[i, j], calm, 9)
        n = 0
        while n < 2 and c.min() < .06:
            k = np.unravel_index(np.argmin(c), c.shape)
            n += bool(L.add(f'{a}-control{n+1}', 'control, nothing should change', x[k], z[k], 40))
            c[np.hypot(x-x[k], z-z[k]) < 60] = 9
        V = L.aim()
        V = starts+V+also([v for v in V if '-door' in v['id']], f'{a}-dusk1', 'dusk')+also(starts, f'{a}-phone1', 'phone')
        (OUT/f'{a}.json').write_text(json.dumps(V, indent=1))


def moved():
    """The ways that the map moves most"""
    M = Path(SET['data'])/'map'
    g = json.loads((M/'grid.json').read_text(encoding='utf8'))
    x0, z0 = g['corner'] if isinstance(g['corner'], list) else (g['corner']['x'], g['corner']['z'])
    c = np.load(M/'change.npy')
    if list(c.shape) != list(g['shape']):
        raise SystemExit('map/grid.json and map/change.npy do not belong together')
    U = shapely.union_all([g for _, _, g in outlines()]).buffer(1.5)
    shapely.prepare(U)
    h = g['step']
    for a, box in wanted():
        V = json.loads((OUT/f'{a}.json').read_text())
        if any('-change' in v['id'] for v in V):
            continue
        L = List(a, [v['view'][:2] for v in V if '-start' in v['id']])
        x = np.arange(max(box[0], x0)+.5, min(box[2], x0+c.shape[1]*h), 1.)
        z = np.arange(max(box[1], z0)+.5, min(box[3], z0+c.shape[0]*h), 1.)
        X, Z = np.meshgrid(x, z)
        d = nd.uniform_filter(np.nan_to_num(np.asarray(c[np.ix_(((z-z0)/h).astype(int), ((x-x0)/h).astype(int))])), 3)
        G = Ground(box)
        t = Down(G.a).hit(X.ravel(), Z.ravel()).reshape(X.shape)
        hard = np.isin(np.where(t >= 0, G.kind[t], 255), ROADS+WALKS) & ~shapely.contains_xy(U, X.ravel(), Z.ravel()).reshape(X.shape)
        f = np.abs(d)*np.where(hard, 1, np.where(nd.binary_dilation(hard, iterations=4), .7, 0))
        n = 0
        while n < 10 and f.max() > .06:
            k = np.unravel_index(np.argmax(f), f.shape)
            n += bool(L.add(f'{a}-change{n+1}', f'ground moves {d[k]:+.2f} m', X[k], Z[k], 30))
            f[np.hypot(X-X[k], Z-Z[k]) < 30] = 0
        W = L.aim()[:8]
        (OUT/f'{a}.json').write_text(json.dumps(V+W+also(W, f'{a}-dusk2', 'dusk')+also(W[1:], f'{a}-phone2', 'phone'), indent=1))


def again():
    """Views of the lists that look at something close get another place, the others stay"""
    for a, _ in wanted():
        V = json.loads((OUT/f'{a}.json').read_text())
        L = List(a)
        L.todo = [{k: v for k, v in t.items() if k not in ('view', 'score')} for t in V if 'x' in t and 'look' not in t]
        N = {t['id']: t for t in L.aim()}
        out, moved, gone = [], [], []
        base = {v['id']: v['view'] for v in V if 'look' not in v}
        for v in V:
            if 'x' not in v:
                out.append(v)
                continue
            k = v['id'] if 'look' not in v else next(i for i, w in base.items() if w == v['view'])
            if k not in N:
                gone.append(v['id'])
            elif N[k]['view'] != v['view']:
                moved.append(v['id'])
                out.append({**v, 'view': N[k]['view'], 'score': N[k]['score']})
            else:
                out.append(v)
        (OUT/f'{a}.json').write_text(json.dumps(out, indent=1))
        print(a, len(out), 'views, other place', moved, 'taken off', gone, flush=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    again() if 'again' in sys.argv[1:] else moved() if 'change' in sys.argv[1:] else base()
