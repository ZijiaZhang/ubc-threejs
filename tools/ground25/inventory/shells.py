"""Step 11: the building shells and the ground at their walls. Shells never move; the ground at them may move
only as far as their walls go down and their floors allow.
-> shells.json: one row per shell with the level areas near the ground and the depth of the walls below the ground,
   walls.npz: every half metre of wall near the ground: x, z, lowest wall, ground outside, wanted change, change of map/change.npy"""
import shapely
from concurrent.futures import ProcessPoolExecutor
from lib import *

FAR = 1.6          # openings and high plinths: a wall that ends further above the ground is no foot


def start():
    global GR, C, NOW, POLY
    from decide import Change, outlines
    import collections
    GR, C, NOW = Ground(), Change(), Change('change')
    b, p, own = outlines()
    q = collections.defaultdict(list)
    for a, k in zip(p, own):
        q[b[k]['id']].append(a)
    POLY = {k: shapely.union_all(v) for k, v in q.items()}


def one(f):
    s, rgba, _, index = tile(site(f['path']))
    p = s/8192+np.array(f['origin'])
    q = p[index]
    n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
    area = np.linalg.norm(n, axis=1)/2
    up = n[:, 1]/np.maximum(2*area, 1e-12)
    r = dict(uid=f['name'], code=f['code'], path=f['path'], origin=np.round(f['origin'], 3).tolist(), box=np.round([p[:, 0].min(), p[:, 2].min(), p[:, 0].max(), p[:, 2].max()], 1).tolist(), y=np.round([p[:, 1].min(), p[:, 1].max()], 2).tolist())
    c = q.mean(1)
    # Level faces near the ground: floors, steps, landings, plazas
    w = np.flatnonzero((np.abs(up) > .9) & (area > 1e-5))
    g = GR.at(c[w, 0], c[w, 2])
    d = c[w, 1]-g
    a = area[w]
    r['level_near_ground_m2'] = round(float(a[np.abs(d) < .6].sum()), 1)
    r['level_on_ground_m2'] = round(float(a[(d > -.03) & (d < .2)].sum()), 1)
    m = (d > -.03) & (d < .2) & (up[w] > 0)
    v = C.at(c[w[m], 0], c[w[m], 2])
    ok = np.isfinite(v)
    if ok.any():
        r['change_at_level_faces'] = [round(float(x), 2) for x in np.percentile(np.repeat(v[ok], np.clip(a[m][ok]*4, 1, 400).astype(int)), [5, 50, 95])]
    # Walls: the lowest point in every half metre near the outline
    w = np.flatnonzero((np.abs(up) < .3) & (area > 1e-5))
    e = np.concatenate([np.stack([q[w, i], q[w, (i+1) % 3]], 1) for i in range(3)]) if len(w) else np.empty((0, 2, 3))
    out = np.empty((0, 6))
    o = POLY.get(f['name'])
    if len(e) and o is not None:
        long = np.hypot(e[:, 0, 0]-e[:, 1, 0], e[:, 0, 2]-e[:, 1, 2])
        k = np.clip(np.ceil(long/.25).astype(int), 1, 800)+1
        own = np.repeat(np.arange(len(e)), k)
        t = (np.arange(len(own))-np.repeat(np.cumsum(k)-k, k))/(k[own]-1)
        x = e[own, 0]*(1-t[:, None])+e[own, 1]*t[:, None]
        i = np.floor(x[:, [0, 2]]*2).astype('i8')
        key = (i[:, 0]+20000)*100000+i[:, 1]+20000
        by = np.lexsort((x[:, 1], key))
        first = np.flatnonzero(np.r_[True, np.diff(key[by]) > 0])
        x = x[by[first]]
        near = shapely.distance(shapely.boundary(o), shapely.points(x[:, 0], x[:, 2])) < .7
        x = x[near]
        if len(x):
            # The ground just outside: the lowest of four places 0.35 m around that lie outside the outline
            G, V, W = (np.full((len(x), 5), np.nan) for _ in range(3))
            for j, (a_, b_) in enumerate(((.35, 0), (-.35, 0), (0, .35), (0, -.35), (0, 0))):
                X, Z = x[:, 0]+a_, x[:, 2]+b_
                m = ~shapely.contains_xy(o, X, Z) if j < 4 else np.ones(len(x), bool)
                G[m, j] = GR.at(X[m], Z[m])
                V[m, j] = C.at(X[m], Z[m])
                W[m, j] = NOW.at(X[m], Z[m])
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                g, v, w_ = np.nanmin(G, 1), np.nanmedian(V, 1), np.nanmedian(W, 1)
            m = np.isfinite(g) & (x[:, 1]-g < FAR)
            out = np.c_[x[m, 0], x[m, 2], x[m, 1], g[m], v[m], w_[m]]
    if len(out):
        deep = out[:, 3]-out[:, 2]
        foot = deep > -.05
        r['wall_cells'] = int(foot.sum())
        r['wall_below_ground'] = np.round(np.percentile(deep[foot], [1, 5, 25, 50]), 2).tolist() if foot.any() else None
        # Feet that lie in the ground today and would come out: of the wanted change, and of the change with all holds
        for name, k in (('foot_would_show', 4), ('foot_shows', 5)):
            left = deep+out[:, k]
            bad = foot & np.isfinite(out[:, k]) & (left < -.01) & (out[:, k] < -.02)
            r[name] = int(bad.sum())
            if bad.any():
                i = np.flatnonzero(bad)[np.argmin(left[bad])]
                r['worst_'+name] = np.round([out[i, 0], out[i, 1], out[i, 2], left[i]], 2).tolist()
    return r, out


def main():
    t0 = time.time()
    F = lists()['buildings']
    order = sorted(range(len(F)), key=lambda k: -(SITE/'public'/F[k]['path']).stat().st_size)
    rows, walls = [None]*len(F), [None]*len(F)
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for k, (r, w) in zip(order, pool.map(one, [F[k] for k in order], chunksize=2)):
            rows[k], walls[k] = r, w
    (OUT/'shells.json').write_text('[\n'+',\n'.join(json.dumps(r) for r in rows)+'\n]')
    n = [len(w) for w in walls]
    np.savez_compressed(OUT/'walls.npz', cells=np.concatenate(walls).astype('f4'), first=np.r_[0, np.cumsum(n)], uid=np.array([r['uid'] for r in rows]))
    print(len(rows), 'shells, wall cells at the ground', sum(r.get('wall_cells', 0) for r in rows), 'feet that would show', sum(r.get('foot_would_show', 0) for r in rows), 'in', sum(r.get('foot_would_show', 0) > 0 for r in rows), 'shells; with the holds', sum(r.get('foot_shows', 0) for r in rows), 'in', sum(r.get('foot_shows', 0) > 0 for r in rows), round(time.time()-t0), 's')
    for r in sorted(rows, key=lambda r: -r.get('foot_shows', 0))[:15]:
        print(r['code'], r['uid'], r.get('foot_would_show'), r.get('foot_shows'), 'of', r.get('wall_cells'), r.get('wall_below_ground'), r.get('worst_foot_shows'))


if __name__ == '__main__':
    main()
