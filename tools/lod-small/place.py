"""Step 10: every single thing of every kind of table.py: where it stands, how it is turned, its size and colours, and how
well the example of its kind covers it there.

<work>/placed.npz, <work>/materials.json"""
from concurrent.futures import ProcessPoolExecutor
import time
from live import *
import numpy as np
import fit
import merge
from kinds import colours
from merge import Units
from near import upright
from table import kinds

MODELS = Path(LOCAL['models'])                                    # what has been modelled already: <kind>.json with the place of one thing


def cached(k):
    """box of an object of props-cache/site.json, as it stood before tools/things25 moved it"""
    c = Path(LOCAL['cache'])
    o = 0
    for i, (_, v, f, own) in enumerate(json.loads((c/'site.json').read_text(encoding='utf8'))['objects']):
        if i == k:
            p = np.fromfile(c/'site.raw', '<f4', 3*v, offset=o).reshape(-1, 3)
            return np.r_[p.min(0), p.max(0)]
        o += v*(15 if own else 12)+f*23


def model(U, name):
    """x, y, z, yaw of the published thing that a finished model was made after, or None"""
    try:
        m = json.loads((MODELS/(name+'.json')).read_text(encoding='utf8'))
        at, k = np.array(m['at'], 'f8'), m['like']
    except (OSError, KeyError, ValueError):
        return None
    q = np.flatnonzero((U.z['object'] == k) & (U.unit >= 0))
    d = np.r_[U.z['lo'][q].min(0), U.z['hi'][q].max(0)]-cached(k)
    assert np.abs(d[:3]-d[3:]).max() < .02, (name, d)             # moved, not turned
    at[:3] += (d[:3]+d[3:])/2
    return at


def linear(c):
    c = np.asarray(c)/255.
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


def screen(c):
    c = np.asarray(c)
    return np.where(c <= .0031308, c*12.92, 1.055*np.maximum(c, 1e-9)**(1/2.4)-.055)*255


def materials(T):
    """colours of an example that lie close together are one material: number per triangle, colour, finish, share of the surface"""
    x = np.cross(T.t[:, 1]-T.t[:, 0], T.t[:, 2]-T.t[:, 0])
    A = np.linalg.norm(x, axis=1)/2
    u, k = np.unique(T.colour, axis=0, return_inverse=True)
    k = k.reshape(-1)
    w = np.bincount(k, A)
    head, of = [], np.empty(len(u), int)
    for i in np.argsort(-w):
        d = [np.abs(u[i, :3].astype(int)-u[h, :3]).max() if u[i, 3] == u[h, 3] else 999 for h in head]
        if d and min(d) <= 26:
            of[i] = int(np.argmin(d))
        else:
            of[i] = len(head)
            head.append(i)
    k = of[k]
    m = np.stack([np.bincount(k, A*linear(T.colour[:, c])) for c in range(3)], 1)/np.bincount(k, A)[:, None]
    return k, np.rint(screen(m)).astype(int), u[head][:, 3].astype(int), np.bincount(k, A)/A.sum()


def level(t, c, deep):
    """something flat turned level about its middle, only what is seen of it; the turn, the middle"""
    t = np.asarray(t, 'f8')
    m = t.reshape(-1, 3).mean(0)
    t, R = upright(t-m)
    for _ in range(3):
        x = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        top = t[:, :, 1].max(1)
        k = (x[:, 1] > .97*np.linalg.norm(x, axis=1)) & (top > np.quantile(top, .98)-deep)
        n = x[k].sum(0)
        q = fit.to_up(n/np.linalg.norm(n)).T
        t, R = t@q.T, q@R
    top = t[:, :, 1].max(1)
    k = top > np.quantile(top, .98)-deep
    return t[k]+m, c[k], R, m


def example(U, h, name, opt):
    """example of a kind and the origin of its own frame (x along E.axis, the long side; foot at 0)"""
    flat = opt.get('flat')
    c = colours(U, h)
    if flat:
        t, c, R, m = level(U.V[U.tris(h)], c, flat)
        E = fit.Thing(t, colour=c)
        E.axis += np.radians(opt.get('turn', 0))
        q = E.t.reshape(-1, 3)@fit.turn(-E.axis).T
        lo, hi = q.min(0), q.max(0)
        return E, E.mid+np.array([(lo[0]+hi[0])/2, hi[1], (lo[2]+hi[2])/2])@fit.turn(E.axis).T, R, m
    E = fit.Thing(U.V[U.tris(h)], colour=c, floor=U.floor[h]-.01)
    lo, hi = E.box
    known = model(U, name)
    if known is not None:
        x, y, z, yaw = known
        E.axis = np.radians(yaw)
        return E, np.array([x, y, z]), np.eye(3), E.mid
    E.axis += np.radians(opt.get('turn', 0))
    q = (E.t.reshape(-1, 3)@fit.turn(-E.axis).T)
    foot = q[q[:, 1] < q[:, 1].min()+max(.12, .12*(hi-lo)[1])] if (hi-lo)[1] > 1.3 else q
    m = np.array([(foot[:, 0].min()+foot[:, 0].max())/2, 0, (foot[:, 2].min()+foot[:, 2].max())/2])
    o = E.mid+m@fit.turn(E.axis).T
    g = U.floor[h]
    o[1] = g if lo[1]-.05 < g < lo[1]+.7 and g < hi[1]-.02 else lo[1]
    return E, o, np.eye(3), E.mid


def sized(E, k):
    """the example with another size along its own axes, about its middle"""
    M = fit.turn(-E.axis)
    F = fit.Thing(((E.t@M.T)*k)@M)
    F.axis = E.axis
    return F


def job(q):
    name, h, units, opt = q
    U = merge.U
    flat = opt.get('flat')
    E, o, RE, me = example(U, h, name, opt)
    mat, ink, fin, share = materials(E)
    rows = []
    wide = opt.get('wide', .16)
    if flat:
        wide = np.array([wide, 1e-6, wide])
    for i in units:
        if i == h:
            rows.append((i, *(me+RE.T@(o-me)), np.degrees(E.axis) % 360, *(RE.T@[0, 1, 0]), 1, 1, 1, 1, 1, 0, 0, ink))
            continue
        c = colours(U, i)
        t = np.asarray(U.V[U.tris(i)], 'f8')
        R = np.eye(3)
        if flat:
            t, c, R, m = level(t, c, flat)
            T = fit.Thing(t, colour=c)
        else:
            T = fit.Thing(t, colour=c, floor=U.floor[i]-.01)
            m = T.mid
        if opt.get('lean') or flat:
            r = fit.lay(E, T, scale=bool(flat), wide=wide)
            F = E if np.allclose(r['scale'], 1) else sized(E, r['scale'])
            Q, s = fit.lean(F, T, r['a'], r['s'])
            up = Q.T@[0, 1, 0]                                    # where the upright of the example points at this place
            q = fit.to_up(up).T
            t, R = (t-m)@q.T+m, q@R
            T = fit.Thing(t, colour=c, floor=-1e9 if flat else U.floor[i]-.01)
        r = fit.lay(E, T, turns=[0.] if opt.get('lean') else ())
        if min(r['cover']) < .985:
            for q in (fit.lay(E, T, scale=True, wide=wide), fit.stretch(E, T, r['a'], r['s'], wide=wide)):
                q = max(q, fit.stretch(E, T, q['a'], q['s'], q['scale'], wide), key=fit.score)
                if fit.score(q) > fit.score(r)+.01:
                    r = q
        a, s, k = r['a'], r['s'], r['scale']
        M = fit.turn(-E.axis)
        p = -s@fit.turn(-a).T+((M@(o-E.mid))*k)@fit.turn(E.axis-a).T
        at = m+R.T@(T.mid-m+p)
        up = R.T@[0, 1, 0]
        # its colour on every material of the example
        n, j = r['back']
        own = np.full((len(ink), 3), -1)
        L = linear(T.colour[j, :3])
        g = mat[E.k[n]]
        for b in range(len(ink)):
            w = g == b
            if w.sum() >= 5:
                own[b] = np.rint(screen(np.median(L[w], 0)*.5+L[w].mean(0)*.5))
        rows.append((i, *at, np.degrees(E.axis-a) % 360, *up, *k, *r['cover'], *r['off'], own))
    return name, h, rows, dict(ink=ink.tolist(), finish=fin.tolist(), share=np.round(share, 3).tolist())


def main():
    t0 = time.time()
    z = np.load(WORK/'kinds2.npz')
    kind = z['kind']
    U = Units('units2.npz')
    n = np.bincount(np.load(WORK/'units2.npz')['unit'].clip(0))
    K = kinds(dict(zip(z['names'].tolist(), z['firsts'].tolist())))
    only = set(sys.argv[1:])
    jobs = []
    for name, _, heads, opt in K:
        if only and name not in only:
            continue
        u = np.flatnonzero(np.isin(kind, heads))
        h = heads[0]
        if model(U, name) is not None:
            m = np.array([(np.add(*U.box(i))/2)[[0, 2]] for i in u])-model(U, name)[[0, 2]]
            h = int(u[np.hypot(*m.T).argmin()])
            print(name, 'made after', h, 'which is', round(float(np.hypot(*m.T).min()), 3), 'm away')
        for q in np.array_split(u, 1+len(u)//25):
            jobs.append((name, h, q.tolist(), opt))
    jobs.sort(key=lambda j: -len(j[2])*n[j[1]])
    rows, mats = [], {}
    with ProcessPoolExecutor(3, initializer=merge.start, initargs=('units2.npz',)) as e:
        for k, (name, h, r, m) in enumerate(e.map(job, jobs)):
            rows += [(name, *q) for q in r]
            mats[name] = dict(example=h, **m)
            if k % 100 == 99:
                print(k+1, 'of', len(jobs), round(time.time()-t0), 's', flush=True)
    old = dict(np.load(WORK/'placed.npz', allow_pickle=True)) if only and (WORK/'placed.npz').is_file() else None
    out = dict(kind=np.array([r[0] for r in rows]), unit=np.array([r[1] for r in rows]), at=np.array([r[2:5] for r in rows], 'f8'), yaw=np.array([r[5] for r in rows], 'f8'),
               up=np.array([r[6:9] for r in rows], 'f8'), scale=np.array([r[9:12] for r in rows], 'f8'), cover=np.array([r[12:14] for r in rows], 'f8'),
               off=np.array([r[14:16] for r in rows], 'f8'))
    ink = np.empty(len(rows), object)
    for i, r in enumerate(rows):
        ink[i] = np.asarray(r[16])
    out['ink'] = ink
    if old:
        keep = ~np.isin(old['kind'], list(only))
        out = {k: np.concatenate([old[k][keep], v]) for k, v in out.items()}
        mats = {**json.loads((WORK/'materials.json').read_text(encoding='utf8')), **mats}
    np.savez(WORK/'placed.npz', **out)
    (WORK/'materials.json').write_text(json.dumps(mats), encoding='utf8')
    print(len(rows), 'things', round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
