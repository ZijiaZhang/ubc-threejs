"""Every model before and after, by rays, from where a visitor sees it: 1.5 m and 5 m away, by day and in the evening.
The difference is the share of the model's picture where the colour is clearly another one (sum of the three
channels off by more than 60 of 765, after a blur of three dots), the measure of the first trial."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from street import *           # noqa: F401,F403
from find import Plants
from see import SUNS
from solids import Solids
from stand import X0, Z0, NX, NZ, STEP, EYE
import numpy as np
from PIL import Image
from scipy import ndimage

# fitted to pictures of the page on a phone: what faces away from the sun is nearly black there
LIGHT = dict(day=(SUNS[0], (3., 2.3, 1.5), (.12, .14, .15), (169, 192, 216)), gold=(SUNS[1], (4., 1.5, .45), (.13, .15, .16), (226, 190, 170)))
SELF = 1.                                                                    # its shadow map is too coarse for leaf on leaf (m)
VIEWS = ((1.5, .0022), (5., .0018))
_kept = {}


def shine(n, l, v, nl, a2=.78**4):
    """white rim against the sun: GGX of a rough surface, as three.js has it, times pi"""
    h = l+v
    h /= np.maximum(np.linalg.norm(h, axis=1), 1e-6)[:, None]
    nv, nh, vh = (np.clip((x*y).sum(1), 0, 1) for x, y in ((n, v), (n, h), (v, h)))
    g = .5/np.maximum(nl*np.sqrt(a2+(1-a2)*nv*nv)+nv*np.sqrt(a2+(1-a2)*nl*nl), 1e-4)
    return a2/((nh*nh*(a2-1)+1)**2)*g*(.04+.96*(1-vh)**5)*nl


def lin(c):
    return (np.asarray(c, 'f4')/255.)**2.2


class Scene:
    def __init__(self, t, n, c, leaf):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.t, self.n, self.c, self.leaf = t, n, c, leaf
        self.o = t.reshape(-1, 3).mean(0).astype('f8')
        self.s = rs.EmbreeScene()
        TriangleMesh(self.s, (t-self.o).astype('f4'))

    def hit(self, o, d):
        return self.s.run((o-self.o).astype('f4'), d.astype('f4'), query='INTERSECT')

    def picture(self, eye, look, w, h, pixel, light, spp=5, ao=.55):
        z = eye-look
        z = z/np.linalg.norm(z)
        x = np.cross([0, 1, 0], z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        L, sun, amb, sky = LIGHT[light]
        r = np.random.default_rng(1)
        U, V = np.meshgrid(np.arange(w)-w/2, h/2-np.arange(h)-1)
        U, V = U.ravel(), V.ravel()
        acc, first = np.zeros((w*h, 3)), []
        for k in range(spp):
            j, dd = r.random(2), r.normal(size=(w*h, 3))
            dd /= np.linalg.norm(dd, axis=1)[:, None]
            d = ((U+(k+j[0])/spp)*pixel)[:, None]*x+((V+((k*3) % spp+j[1])/spp)*pixel)[:, None]*y-z
            d /= np.linalg.norm(d, axis=1)[:, None]
            i = self.hit(np.broadcast_to(eye, d.shape), d)
            first.append(i)
            g = np.flatnonzero(i >= 0)
            col = np.broadcast_to(lin(sky)*.9, d.shape).copy()
            if len(g):
                t = self.t[i[g]].astype('f8')
                a, e1, e2 = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
                f = np.cross(e1, e2)
                q = (f*d[g]).sum(1)
                D = ((a-eye)*f).sum(1)/np.where(np.abs(q) < 1e-18, 1e-18, q)
                P = eye+d[g]*D[:, None]
                ff = np.maximum((f*f).sum(1), 1e-24)
                v = np.clip((np.cross(e1, P-a)*f).sum(1)/ff, 0, 1)
                u = np.clip((np.cross(P-a, e2)*f).sum(1)/ff, 0, 1)
                W = np.stack([np.clip(1-u-v, 0, 1), u, v], 1)[:, :, None]
                N = (self.n[i[g]]*W).sum(1)
                N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]
                N = np.where((N*d[g]).sum(1)[:, None] > 0, -N, N)
                f /= np.sqrt(ff)[:, None]
                f = np.where((f*d[g]).sum(1)[:, None] > 0, -f, f)
                O = P+f*.002
                nl = np.maximum((N*L).sum(1), 0)
                lit = self.hit(O+L*SELF, np.broadcast_to(L, O.shape)) < 0
                b = dd[g]+f
                b /= np.maximum(np.linalg.norm(b, axis=1), 1e-6)[:, None]
                m = self.hit(O, b)
                far = np.linalg.norm(self.t[np.maximum(m, 0)].mean(1)-O, axis=1)
                occ = np.where((m >= 0) & (far < .7), 1-far/.7, 0)
                c = shine(N, L, -d[g], nl)[:, None]*lit[:, None]*np.array(sun)+(self.c[i[g]]*W).sum(1)*(np.array(amb)*(.65+.35*N[:, 1:2])*(1-ao*occ)[:, None]+np.array(sun)*(nl*lit)[:, None])
                col[g] = c
            acc += np.clip(col/(col+.6)*1.35, 0, 1)**(1/2.2)
        return (acc/spp).reshape(h, w, 3), first


def differ(A, B, w):
    f = lambda P: ndimage.uniform_filter(P*255, (3, 3, 1))
    d = np.abs(f(A)-f(B)).sum(2)
    return float((d[w] > 60).mean()) if w.any() else 0., [round(float(x), 1) for x in (B[w].mean(0)-A[w].mean(0))*255] if w.any() else [0, 0, 0]


def cutout(S, P, box, ask):
    """street triangles in a box: places, normals, colours, foliage, object (before) """
    T, N, C, F, O = [], [], [], [], []
    x0, z0, x1, z1 = box
    for f in S.tiles():
        b = f['box']
        if b[2] < x0 or b[0] > x1 or b[3] < z0 or b[1] > z1:
            continue
        p, c, n, i = S.tile(f['path'])
        q = p[i]
        k = np.flatnonzero((q[:, :, 0].max(1) > x0*8192) & (q[:, :, 0].min(1) < x1*8192) & (q[:, :, 2].max(1) > z0*8192) & (q[:, :, 2].min(1) < z1*8192))
        if not len(k):
            continue
        T.append((q[k]/8192).astype('f4'))
        N.append(n[i[k]]/np.float32(127))
        C.append(lin(c[i[k]][:, :, :3]))
        F.append(c[i[k, 0], 3] & 15 == 8)
        O.append(P.ask(q[k], c[i[k]]) if ask else np.full(len(k), -1))
    return [np.concatenate(x) for x in (T, N, C, F, O)]


def flat(t, rgb):
    f = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    f /= np.maximum(np.linalg.norm(f, axis=1), 1e-12)[:, None]
    return t, np.repeat(f[:, None], 3, 1), np.broadcast_to(np.array(rgb, 'f4'), t.shape), np.zeros(len(t), bool)


def _start(before, after, work):
    if not _kept:
        full_speed()
        w = Path(work)
        _kept.update(a=Site(before), b=Site(after), P=Plants(work), solids=Solids(work), floors=np.load(w/'floors.npy', mmap_mode='r'))
        _kept['a'].cap = _kept['b'].cap = 1.2e9


def one(o, places, out, w=280, h=210, spots=1):
    """places (n,2): middles of the model's triangles"""
    S, T, P, B, floors = (_kept[k] for k in ('a', 'b', 'P', 'solids', 'floors'))
    r = np.random.default_rng(o)
    res, pics, eyes = {}, [], {}
    g, m = np.unique(np.floor(places/2).astype(int), axis=0, return_counts=True)
    for spot in range(min(spots, len(g))):
        c = (g[np.argsort(-m)[spot]]+.5)*2
        box = (c[0]-9, c[1]-9, c[0]+9, c[1]+9)
        old = cutout(S, P, box, True)
        new = cutout(T, P, box, False)
        rest = [flat(B.box('ground', *box), (.1, .13, .06)), flat(B.box('house', *box), (.28, .27, .25))]
        A, C = (Scene(*[np.concatenate([x[k]]+[y[k] for y in rest]) for k in range(4)]) for x in (old, new))
        mine = np.r_[old[4] == o, np.zeros(len(A.t)-len(old[4]), bool)]
        mid = A.t[mine].mean(1)
        mid = mid[(np.abs(mid[:, [0, 2]]-c) < 1.3).all(1)]
        if not len(mid):
            continue
        t = mid[r.choice(len(mid), min(160, len(mid)), replace=False)]
        for dist, pixel in VIEWS:
            n = 400
            a, d = r.random(n)*2*np.pi, dist*(.6+.5*r.random(n))
            j = t[r.integers(len(t), size=n)]
            x, z = j[:, 0]+d*np.sin(a), j[:, 2]+d*np.cos(a)
            i0, i1 = np.floor((x-X0)/STEP).astype(int).clip(0, NX-1), np.floor((z-Z0)/STEP).astype(int).clip(0, NZ-1)
            f = floors[i1, i0]/100.
            y = np.where((f > 0) & (np.abs(f+EYE-j[:, 1:2]) < max(2.5, dist*.8)), f, -1).max(1)
            ok = y > 0
            e = np.c_[x, y+EYE, z][ok]
            if not len(e):
                e = t[:20]+[0, .9, 0]+np.c_[np.sin(a[:20]), np.zeros(20), np.cos(a[:20])][:len(t[:20])]*dist*.8
            best = (-1,)
            for q in e[:90]:
                v = t-q
                l = np.linalg.norm(v, axis=1)
                i = A.hit(np.broadcast_to(q, v.shape), v/l[:, None])
                s = (i >= 0) & mine[i] & (l < dist*1.6)
                # nobody holds his nose into the leaves: the way is free for half the distance
                near = (i >= 0) & (np.linalg.norm(A.t[np.maximum(i, 0)].mean(1)-q, axis=1) < dist*.45)
                if near.mean() > .02:
                    s &= False
                if s.sum() > best[0]:
                    best = int(s.sum()), q, t[s].mean(0) if s.any() else t.mean(0)
            _, e, L = best
            eyes.setdefault(str(dist), [[round(float(x), 3) for x in q] for q in (e, L)])
            for light in ('day', 'gold'):
                pa, first = A.picture(e, L, w, h, pixel, light)
                pb, _ = C.picture(e, L, w, h, pixel, light)
                k = np.mean([np.where(i >= 0, mine[i], False) for i in first], 0).reshape(h, w) > .3
                k = ndimage.binary_dilation(k)
                off, col = differ(pa, pb, k)
                key = '%s %s' % (dist, light)
                if off >= res.get(key, (0,))[0]:
                    res[key] = off, col, float(k.mean())
                pics.append(np.concatenate([pa, np.ones((h, 4, 3)), pb], 1))
    if not pics:
        return o, {}
    im = np.concatenate([np.concatenate([pics[i], np.ones((h, 10, 3)), pics[i+1]], 1) for i in range(0, len(pics), 2)])
    Image.fromarray(np.uint8(np.clip(im*255, 0, 255))).save(Path(out)/f'{o}.jpg', quality=86)
    return o, dict(res, eyes=eyes)


def _run(q):
    before, after, work, out, o, places, spots = q
    _start(before, after, work)
    try:
        return one(o, places, out, spots=spots)
    except Exception:
        import traceback
        return o, traceback.format_exc()


def run(before, after, work, out, objects=None, jobs=4, spots=1):
    work, out = Path(work), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ob = np.load(work/'t.npz')['object']
    p = np.load(work/'p.npy', mmap_mode='r')
    o = np.argsort(ob, kind='stable')
    u, a = np.unique(ob[o], return_index=True)
    a = np.r_[a, len(ob)]
    r, q = np.random.default_rng(2), []
    for k in range(len(u)):
        if objects is not None and int(u[k]) not in objects:
            continue
        s = o[a[k]:a[k+1]]
        s = np.sort(s[r.integers(len(s), size=2000)]) if len(s) > 2000 else s
        m = (p[s]/8192).mean(1)[:, [0, 2]]
        q.append((before, after, str(work), str(out), int(u[k]), m, spots))
    # neighbours one after another, their files are open already
    q.sort(key=lambda x: tuple(np.floor(np.median(x[5], 0)/96)))
    f = out/'look.json'
    res = json.loads(f.read_text()) if f.exists() else {}
    with ProcessPoolExecutor(jobs) as e:
        for i, (k, v) in enumerate(e.map(_run, q, chunksize=4)):
            if isinstance(v, str):
                print(k, v, flush=True)
            else:
                res[str(k)] = v
            if i % 100 == 99:
                print(i+1, flush=True)
    f.write_text(json.dumps(res))
    return res


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('before')
    a.add_argument('after')
    a.add_argument('work')
    a.add_argument('out')
    a.add_argument('--models', default='', help='numbers from names.json, 12,55')
    a.add_argument('--spots', type=int, default=1)
    a = a.parse_args()
    t = time.time()
    r = run(a.before, a.after, a.work, a.out, {int(x) for x in a.models.split(',')} if a.models else None, spots=a.spots)
    names = json.loads((Path(a.work)/'names.json').read_text(encoding='utf8'))
    for k in (a.models.split(',') if a.models else sorted(r, key=lambda k: -max([v[0] for x, v in r[k].items() if x != 'eyes'] or [0]))[:60]):
        print(k, names[k][:44], {x: round(v[0], 4) for x, v in r.get(k, {}).items() if x != 'eyes'})
    print(round(time.time()-t), 's')
