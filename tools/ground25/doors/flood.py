"""Where a visitor who leaves a door first sets foot on the ground.  From the sill over landings, stairs and ramps, in
cells of 0.25 m, up to 9 m out and never back behind the wall; steps as in src/walk.js.  WORK/feet.json"""
from base import *
import measure
from measure import pick, UP, DOWN
from concurrent.futures import ProcessPoolExecutor
from embreex import rtcore_scene as rs
from embreex.mesh_construction import TriangleMesh

C, N, OUT_ = .25, 25, 36                      # cells: +-6 m along the wall, 9 m out


def levels(tri, x, z, o):
    """All heights over each place, highest first: rows of (place, height, triangle)"""
    sc = rs.EmbreeScene()
    m = TriangleMesh(sc, (tri-o).astype('f4'))
    y = np.full(len(x), 60., 'f4')
    alive, out = np.arange(len(x)), []
    t = tri-o
    for _ in range(40):
        p = np.stack([x[alive]-o[0], y[alive], z[alive]-o[2]], 1).astype('f4')
        d = np.zeros_like(p)
        d[:, 1] = -1
        i = sc.run(p, d, query='INTERSECT')
        ok = i >= 0
        alive, i, p = alive[ok], i[ok], p[ok]
        if not len(alive):
            break
        a, b, c = t[i, 0], t[i, 1]-t[i, 0], t[i, 2]-t[i, 0]
        det = b[:, 0]*c[:, 2]-b[:, 2]*c[:, 0]
        det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        px, pz = p[:, 0]-a[:, 0], p[:, 2]-a[:, 2]
        h = a[:, 1]+(px*c[:, 2]-pz*c[:, 0])/det*b[:, 1]+(pz*b[:, 0]-px*b[:, 2])/det*c[:, 1]
        h = np.minimum(h, p[:, 1])
        out.append((alive.copy(), h+o[1], i))
        y[alive] = h-.004
    return out


def one(q):
    if q.get('level') is None:
        return None
    x0, z0, nx, nz, s = q['x'], q['z'], q['nx'], q['nz'], q['level']
    cx, cz = x0+4.5*nx, z0+4.5*nz
    a = np.array(measure.live[pick(measure.li, cx, cz, 9)], 'f8')
    j = pick(measure.fi, cx, cz, 9)
    b = np.array(measure.floors[j], 'f8')
    if not len(a) and not len(b):
        return None
    tri = np.concatenate([a, b])
    own = np.r_[np.zeros(len(a), int), 1+measure.names[measure.src[j]].astype(int)]        # 0 terrain, 1 site object, 2 shell
    u, v = np.meshgrid((np.arange(2*N+1)-N)*C, (np.arange(OUT_)+.5)*C, indexing='ij')
    x, z = x0+nx*v-nz*u, z0+nz*v+nx*u
    H = [[] for _ in range(u.size)]
    for k, h, i in levels(tri, x.ravel(), z.ravel(), np.array([cx, s, cz])):
        for c, y, o in zip(k.tolist(), h.tolist(), own[i].tolist()):
            H[c].append((y, o))
    # Paving within 6 cm of the terrain is terrain.  Low beams are ignored, the walker of the site does so too
    G = []
    for r in H:
        t = next((y for y, o in r if o == 0), None)
        G.append([(y, o == 0 or (t is not None and y-t < .06)) for y, o in r if t is None or y > t-.02])
    W = OUT_
    seen, queue, feet = {}, [], []
    for v0 in range(3):                       # across the leaf; its own pieces fill the first cells
        for c in range(-2, 3):
            k = (c+N)*W+v0
            best = [(y, soil) for y, soil in G[k] if -DOWN <= y-s <= .3]
            if best:
                y, soil = best[0]
                seen[(k, round(y, 2))] = 0
                if soil:
                    feet.append((k, y, s, 0, 0, 1))
                else:
                    queue.append((k, y, 0))
        if len(seen) > 1:
            break
    n = 0
    while n < len(queue):
        k, y, d = queue[n]
        n += 1
        i, r = divmod(k, W)
        for e, f in ((i, r+1), (i-1, r), (i+1, r), (i, r-1)):
            if not (0 <= e <= 2*N and 0 <= f < W):
                continue
            m = e*W+f
            best = [(h, soil) for h, soil in G[m] if -DOWN <= h-y <= UP]
            if not best:
                continue
            h, soil = best[0]
            key = (m, round(h, 2))
            if key in seen:
                continue
            seen[key] = d+1
            if soil:
                feet.append((m, h, y, d+1, e-i, f-r))
            else:
                queue.append((m, h, d+1))
    out = dict(at_once=any(f[3] == 0 for f in feet), floor=len(queue), low=round(min([y for _, y, _ in queue] or [s]), 3), high=round(max([y for _, y, _ in queue] or [s]), 3), feet=[])
    if out['at_once'] or not feet:
        return out
    # Places to step down, by the length of the way; cells side by side are one place
    F = np.array([(x.ravel()[k], z.ravel()[k], h, y, d*C, nx*df-nz*de, nz*df+nx*de) for k, h, y, d, de, df in feet])
    F = F[F[:, 4] < F[:, 4].min()+3]
    # A step one can also go up again is the way; the side of a landing one could only jump off is not, unless there is nothing else
    for most in (.24, UP):
        m = np.abs(F[:, 3]-F[:, 2]) <= most
        if m.any():
            F = F[m]
            break
    out['jump'] = bool(not m.any())
    while len(F) and len(out['feet']) < 3:
        g = np.zeros(len(F), bool)
        g[np.argmin(F[:, 4])] = True
        for _ in range(12):
            g |= (np.hypot(F[:, :1]-F[g, 0], F[:, 1:2]-F[g, 1]).min(1) < .4) & (np.abs(F[:, 3]-F[g, 3].mean()) < .25)
        f, F = F[g], F[~g]
        if len(f) < 2:
            continue
        v = f[:, 5:7].mean(0)
        v = v/max(np.hypot(*v), 1e-6) if np.hypot(*v) > .2 else np.array([nx, nz])
        # The part of a long edge that is nearest to the door
        f = f[np.argsort(f[:, 4])[:14]]
        m = f[:, :2].mean(0)
        w = np.ptp((f[:, :2]-m)@np.array([-v[1], v[0]]))+C
        near = f[np.argsort((f[:, :2]-m)@v)[:max(2, len(f)//3)]]
        m = m+v*((near[:, :2]-m)@v).mean()-v*C/2
        out['feet'].append(dict(x=round(float(m[0]), 3), z=round(float(m[1]), 3), nx=round(float(v[0]), 4), nz=round(float(v[1]), 4), width=round(float(w), 2), sill=round(float(np.median(f[:, 3])), 3), way=round(float(f[:, 4].min()), 2)))
    return out


if __name__ == '__main__':
    D = json.loads((WORK/'doors1.json').read_text())
    with ProcessPoolExecutor(JOBS, initializer=measure.start) as pool:
        R = list(pool.map(one, D, chunksize=20))
    feet = []
    for q, r in zip(D, R):
        for k, f in enumerate((r or {}).get('feet', [])):
            feet.append(dict(f, door=f"{q['door']}/{k+1}", building=q['building'], uid=q['uid'], how='foot'))
        q['way'] = {k: r[k] for k in ('at_once', 'floor', 'low', 'high', 'jump')if k in r} if r else None
    measure.everything(feet)
    # Ways into the rooms: from the middle of the opening, the outer end lies about 1.2 m in front of it
    rooms = json.loads((WORK/'rooms.json').read_text())
    for p in rooms:
        a, b = np.array(p['inner']), np.array(p['outer'])
        n = (b-a)/np.hypot(*(b-a))
        m = (a+b)/2
        p.update(door=f"{p['room'].lower()}-{p['i']}", building=p['room'], x=round(float(m[0]), 3), z=round(float(m[1]), 3), nx=round(float(n[0]), 4), nz=round(float(n[1]), 4), how='room')
    measure.everything(rooms)
    (WORK/'rooms1.json').write_text(json.dumps(rooms))
    (WORK/'doors1.json').write_text(json.dumps(D))
    (WORK/'feet1.json').write_text(json.dumps(feet))
    print(len(R), 'doors;', sum(bool(r and r['at_once']) for r in R), 'step on the ground at once,', sum(bool(r and r['feet']) for r in R), 'over a landing or steps to', len(feet), 'places,',
          sum(bool(r and not r['feet'] and not r['at_once']) for r in R), 'reach no ground')
