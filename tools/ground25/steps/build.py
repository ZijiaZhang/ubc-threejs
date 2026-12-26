"""New steps and retaining walls for a list of places, with the ground below them.
  node world.mjs out <public> <box> <work>
  python build.py places/<name>.json <work> <public> <overlay public>
  node world.mjs in <public> <work> <overlay public>
A place file: box, key (number of the new object files), flights [{id, half, kerb, rail, hide..}] by their number in flights.csv (line,
steps and drops come from the lists, positions from the fit to the survey), walls [{id, face,
foot, top, soil ..}], hide {group numbers of old objects}, plants on the earth behind walls."""
import shapely as sh
from lib import *
from old import Old
from fit import climb, fit, known, profile
from solid import Path2, Solid, Stairs, offset, wall

HARD = (10, 12, 13, 14, 15, 16, 17)
PATCH = (0x86, 0x83, 0x7c, 0)
LIFT = .004
APPROACH = 1.5


class Ground:
    def __init__(self, work):
        self.x = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
        self.kind = np.fromfile(work/'finish.u8', 'u1').reshape(-1, 2)[:, 0]
        self.i = np.fromfile(work/'index.u32', '<u4').reshape(-1, 3).astype(int)
        k = self.kind[self.i[:, 0]]
        self.i, self.k = self.i[k != 20], k[k != 20]
        self.y = self.x[:, 1].copy()
        self.moved = np.zeros(len(self.x), bool)

    def tri(self, sel=slice(None)):
        t = self.x[self.i[sel]].copy()
        t[:, :, 1] = self.y[self.i[sel]]
        return t

    def height(self, x, z, box, pad=2.):
        s = near(self.tri(), box, pad)
        t, y = Mesh(self.tri(s)).hit(x, z)
        return np.where(t >= 0, s[np.maximum(t, 0)], -1), y

    def paving(self, line, pad=9.):
        """paved surface the line runs on, as one polygon"""
        g = sh.LineString(line)
        s = near(self.tri(), g.bounds, pad)
        s = s[np.isin(self.k[s], HARD)]
        P = sh.polygons(self.x[self.i[s]][:, :, [0, 2]])
        P = sh.union_all(sh.buffer(P[sh.area(P) > 1e-6], .003))
        parts = [q for q in sh.get_parts(P) if q.distance(g) < .3]
        return sh.union_all(parts).buffer(-.003)


def lay(G, st, shift=0., rise=0.):
    """bring the ground under and around one Stairs; shift, rise: by how much it moves right
    before the foot and right behind the top, eased over APPROACH; returns what it did"""
    p = st.path
    tree = sh.STRtree(sh.points(p.q))
    x, z = G.x[:, 0], G.x[:, 2]
    b = st.polygon(1.8).bounds
    c = np.flatnonzero((x > b[0]-2) & (x < b[2]+2) & (z > b[1]-2) & (z < b[3]+2))
    P = sh.points(x[c], z[c])
    k = tree.nearest(P)
    s = p.s[k]+((np.c_[x[c], z[c]]-p.q[k])*p.d[k]).sum(1)
    on, rim = sh.dwithin(st.polygon(), P, .03), sh.dwithin(st.polygon(), P, .16)
    hard = np.isin(G.kind[c], HARD)
    N = np.maximum(np.interp(s, st.nose[:, 0], st.nose[:, 1]), st.y0)
    y = G.y[c].copy()
    # the way up to the foot meets the first step
    l, r = st.off(np.clip(s, st.s0, st.end))
    side = ((np.c_[x[c], z[c]]-p.at(s))*(p.at(s, 1.)-p.at(s))).sum(1)
    lane = (side < l+.2) & (side > -r-.2) & (s < st.s0) & (s > st.s0-APPROACH)
    y[lane] += shift*smooth(1-(st.s0-s[lane])/APPROACH)
    lane = (side < l+.2) & (side > -r-.2) & (s > st.end-.05) & (s < st.end+APPROACH)
    y[lane] += rise*smooth(1-(s[lane]-st.end)/APPROACH)
    under = on & (hard | sh.contains_properly(st.polygon(-.05), P)) & (s > st.s0-.02)
    y[under] = np.minimum(y, st.under(s))[under]
    edge = rim & ~under & (s > st.s0-.02) & (s < st.end+.02)
    y[edge] = np.clip(y, N-.35, N+.03)[edge]
    G.moved[c] |= np.abs(y-G.y[c]) > 1e-6
    G.y[c] = y
    # no ground may look through the steps
    b = st.polygon().bounds
    X, Z = np.meshgrid(np.arange(b[0], b[2], .08), np.arange(b[1], b[3], .08))
    m = sh.contains_xy(st.polygon(-.01), X, Z)
    X, Z = X[m], Z[m]
    k = tree.nearest(sh.points(X, Z))
    q = p.s[k]+((np.c_[X, Z]-p.q[k])*p.d[k]).sum(1)
    top = np.full(len(q), np.nan)
    for a, e, ya, yb in st.treads:
        i = (q >= a) & (q <= e)
        top[i] = ya+(yb-ya)*(q[i]-a)/max(e-a, 1e-6)
    ok = np.isfinite(top)
    X, Z, top = X[ok], Z[ok], top[ok]
    st.cover = X, Z, top
    for turn in range(12):
        t, h = G.height(X, Z, b)
        over = np.where(t >= 0, h-top+LIFT, -1)
        bad = over > 0
        if not bad.any():
            break
        for f in np.unique(t[bad]):
            d = over[(t == f) & bad].max()
            v = G.i[f]
            v = v[sh.dwithin(st.polygon(), sh.points(G.x[v, 0], G.x[v, 2]), .05 if turn < 6 else .4)]
            G.y[v] -= d+.01
            G.moved[v] = True
    return dict(points=len(X), through=int(bad.sum()), worst=round(float(over.max()), 3))


def along(st):
    """function: length along the path of any place"""
    tree = sh.STRtree(sh.points(st.path.q))

    def f(x, z):
        k = tree.nearest(sh.points(x, z))
        return st.path.s[k]+((np.c_[x, z]-st.path.q[k])*st.path.d[k]).sum(1)
    return f


def surface(G, faces, x, z):
    """what one walks on today: ground, or paving up to .15 m above it"""
    x, z = np.atleast_1d(x), np.atleast_1d(z)
    y = G.height(x, z, [x.min(), z.min(), x.max(), z.max()])[1]
    if faces is not None:
        h = faces.hit(x, z, np.nan_to_num(y)+.15)[1]
        y = np.where(np.isfinite(h) & (h > y), h, y)
    return y


def dips(G, first, st, around=2.5):
    """paved triangles of the ground that went down beside the steps: (triangle, depth)"""
    P = st.polygon()
    s = near(first.tri(), P.bounds, around)
    s = s[np.isin(G.k[s], HARD)]
    d = (first.y-G.y)[G.i[s]].max(1)
    s, d = s[d > .012], d[d > .012]
    return [(t, v, q) for t, v in zip(s, d) if (q := sh.make_valid(sh.Polygon(G.x[G.i[t]][:, [0, 2]])).difference(st.polygon(.1))).area > .004]


def patch(S, G, first, st, faces, ink):
    """covers what sank beside the steps with paving at the old height, where slabs lay on it"""
    D = dips(G, first, st)
    n = 0
    for t, v, q in D:
        c = first.x[first.i[t]].copy()
        for g in sh.get_parts(q):
            if g.geom_type != 'Polygon' or g.area < .002:
                continue
            for h in sh.get_parts(sh.constrained_delaunay_triangles(g)) if len(g.interiors) or not g.convex_hull.equals_exact(g, 1e-3) and g.convex_hull.area > g.area*1.001 else [g]:
                r = sh.get_coordinates(h.exterior)[:-1]
                m = r.mean(0)
                y = np.linalg.solve(np.c_[c[:, [0, 2]], np.ones(3)], c[:, 1])
                e = r[:, 0]*y[0]+r[:, 1]*y[1]+y[2]
                u, w = faces.hit(m[:1], m[1:], m@y[:2]+y[2]+.12)
                over = u[0] >= 0 and w[0] > m@y[:2]+y[2]
                now = np.linalg.solve(np.c_[c[:, [0, 2]], np.ones(3)], G.y[first.i[t]])
                if not over and np.r_[m, 1]@(y-now) < .25:          # plain ground: its own paving goes down with it
                    continue
                S.fan(np.c_[r[:, 0], e+(w[0]-(m@y[:2]+y[2]) if over else 0)+.004, r[:, 1]], PATCH)
                n += 1
    return n, round(sum(q.area for _, _, q in D), 2)


def flight(G, q, F, L):
    """Stairs of one row of the lists, or None with the reason"""
    k = q['id']
    line, a, b = climb(q.get('line') or L[k]['line'], F[k])
    path = Path2(line, q.get('soft', .5))
    s, y = profile(path)
    n, d = known(F[k])
    if q.get('steps'):
        n, d = q['steps'], q.get('drops') or [sum(d)*v/sum(q['steps']) for v in q['steps']]
    rows_, rms = fit(s, y, n, d, a, b)
    area = G.paving(line)
    if area.is_empty:
        return None, 'no paving below the line'
    t, u, v = path.reach(area, q.get('half', 2.))
    on = (t > rows_[0][0]-.3) & (t < rows_[-1][0]+(rows_[-1][1]-1)*rows_[-1][2]+.3)
    u, v = (np.minimum(w, max(q.get('spread', 1.3)*np.median(w[on]), .6)) for w in (u, v))
    st = Stairs(path, rows_, (t, u, v), q.get('kerb', .14), q.get('apron', .9))
    return st, dict(id=k, rms=round(rms, 3), flights=[[round(float(v), 3) for v in r] for r in rows_], steps=sum(r[1] for r in rows_), foot=round(st.y0, 2), top=round(st.y1, 2),
                    width=[round(float(v), 2) for v in (np.min(t*0+u+v), np.median(u+v), np.max(u+v))])


def write(S, key, name, work, tiles):
    p, c, n, i = S.arrays()
    p.tofile(work/f'{name}.p.f32'), c.tofile(work/f'{name}.c.u8'), n.tofile(work/f'{name}.n.i8'), i.tofile(work/f'{name}.i.u32')
    lo, hi = p.min(0), p.max(0)
    tiles.append(dict(name=name, key=key, box=[int(np.floor(lo[0])), int(np.floor(lo[2])), int(np.ceil(hi[0])), int(np.ceil(hi[2]))], span=float(hi[1]-lo[1]), corners=len(p), triangles=len(i)))


def main():
    spec, work = json.loads(Path(sys.argv[1]).read_text(encoding='utf8')), Path(sys.argv[2])
    public, over = sys.argv[3], sys.argv[4]
    G, F, L = Ground(work), {r['id']: r for r in rows('flights.csv')}, lines()
    first = Ground(work)                                   # the ground before any change
    old = Old(public, spec['box'], first.tri())
    faces, ink = old.faces()
    faces = Mesh(faces) if len(faces) else None
    S, R, log, plants, tiles, ways, push = Solid(), Solid(), [], [], [], [], []
    rng = np.random.default_rng(5)
    for q in spec.get('flights', []):
        st, info = flight(G, q, F, L)
        if st is None:
            log.append(dict(id=q['id'], left_out=info))
            continue
        side = np.linspace(-.6, .6, 5)
        q0, q1 = st.path.at(st.s0-.1, side), st.path.at(st.end+.05, side)
        now = surface(first, faces, q0[:, 0], q0[:, 1]), surface(first, faces, q1[:, 0], q1[:, 1])
        st.join(float(np.nanmedian(now[1])))
        info['joins'] = dict(foot=round(float(st.y0-np.nanmedian(now[0])), 3), top=round(float(st.y1-np.nanmedian(now[1])), 3))
        shift = float(st.y0-np.nanmedian(now[0]))
        shift = shift if abs(shift) > .02 else 0.
        info['ground'] = lay(G, st, shift)
        if faces is not None:
            info['patched'] = patch(S, G, first, st, faces, ink)
        s = along(st)
        if shift:
            t = np.linspace(st.s0-APPROACH, st.s0, 9)
            l, r = st.off(np.full(9, st.s0))
            lane = sh.make_valid(sh.Polygon(np.r_[st.path.at(t, l+.1), st.path.at(t, -r-.1)[::-1]]))
            old.shift(lane, lambda x, z: shift*smooth(1-(st.s0-s(x, z))/APPROACH))
        info['paving_lowered'] = old.cap(st.polygon(.04), lambda x, z: np.maximum(st.under(s(x, z))-.03, st.y0-.004), moss=st.polygon(.1))
        info['paving_through'] = old.through(*st.cover, st.polygon())
        info['plants_removed'] = old.plants(st.polygon(-.05), lambda x, z: np.full(len(x), -6.))
        st.build(S)
        t = np.r_[np.arange(st.s0-1.2, st.end+.7, .5), st.end+.7]
        for o in (0, -.45, .45):
            ways.append(dict(name=f"{q['id']} {o:+}", pts=np.round(st.path.at(t, o), 3).tolist(), y0=st.y0, y1=st.y1))
        for side in q.get('rail', []):
            st.rail(R, side)
        log.append(info)
    for q in spec.get('walls', []):
        face = np.array(q['face'], 'f8')
        foot = [G.height(face[k:k+1, 0], face[k:k+1, 1], [*face[k], *face[k]])[1][0] for k in range(len(face))] if q.get('foot') is None else q['foot']
        rear = wall(S, face, q['top'], foot, q.get('side', 1), q.get('thick', .28), soil=q.get('soil'), fall=q.get('fall', 0.))
        info = dict(id=q['id'], length=round(float(np.linalg.norm(np.diff(face, axis=0), axis=1).sum()), 1), foot=[round(float(v), 2) for v in foot], top=q['top'])
        if rear is not None:
            b, by, r, ry = rear
            strip = sh.make_valid(sh.Polygon(np.r_[face, r[::-1]]))
            grid = np.linspace(0, 1, 9)
            pts = np.array([[*(b[k]*(1-e)+b[k+1]*e)*(1-w)+(r[k]*(1-e)+r[k+1]*e)*w, (by[k]*(1-e)+by[k+1]*e)*(1-w)+(ry[k]*(1-e)+ry[k+1]*e)*w] for k in range(len(b)-1) for e in grid for w in grid])
            soil = sh.STRtree(sh.points(pts[:, :2]))

            def rise(x, z):
                k = soil.nearest(sh.points(x, z))
                g = first.height(pts[k, 0], pts[k, 1], [pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()])[1]
                return np.maximum(np.nan_to_num(pts[k, 2]-g), 0)
            # what grew where the wall stands goes, what grew behind it stands on the new earth
            body = sh.make_valid(sh.Polygon(np.r_[offset(face, -.02*q.get('side', 1)), offset(face, (q.get('thick', .28)+.18)*q.get('side', 1))[::-1]]))
            behind = strip.difference(body)
            down = lambda x, z: np.full(len(x), -6.)
            info['pieces_removed'], info['pieces_lifted'] = old.lift(body, down, .02, behind, rise)
            info['plants_removed'], info['plants_lifted'] = old.plants(body, down), old.plants(behind, rise)
        for k in range(len(face)-1):
            m, d = face[k:k+2].mean(0), face[k+1]-face[k]
            u = np.array([d[1], -d[0]])/np.linalg.norm(d)*q.get('side', 1)          # towards the earth
            push.append(dict(name=f"{q['id']} {k} from below", **{'from': (m-u*1.).tolist()}, to=m.tolist(), y=float(np.mean(foot[k:k+2]))))
            back = m+u*np.max(q.get('soil') or 1.)+u*1.2
            push.append(dict(name=f"{q['id']} {k} from above", **{'from': back.tolist()}, to=m.tolist(), y=float(np.mean(q['top'][k:k+2]))))
        if rear is not None and q.get('plants'):
            for k in range(len(b)-1):
                m = max(int(np.linalg.norm(b[k+1]-b[k])/.5), 1)
                for j in range(m):
                    for w in np.arange(.22, 1., .5/max(np.linalg.norm(r[k]-b[k]), .3)):
                        e = (j+.5+.5*(rng.random()-.5))/m
                        w2 = np.clip(w+.12*(rng.random()-.5), .12, .95)
                        p0, p1 = b[k]*(1-e)+b[k+1]*e, r[k]*(1-e)+r[k+1]*e
                        h = (by[k]*(1-e)+by[k+1]*e)*(1-w2)+(ry[k]*(1-e)+ry[k+1]*e)*w2
                        x, z = p0*(1-w2)+p1*w2
                        g = G.height(np.array([x]), np.array([z]), [x, z, x, z])[1][0]
                        size = rng.uniform(.45, .85)
                        plants.append(dict(model=int(rng.choice(q['plants'])), x=float(x), z=float(z), y=float(max(h, g if np.isfinite(g) else h)-.03), turn=float(rng.random()), size=[size, size*rng.uniform(.8, 1.05), size]))
            info['plants'] = len(plants)
        log.append(info)
    key = spec['key']
    write(S, [0, *key], 'solid', work, tiles)
    if R.m:
        write(R, [1, *key], 'rails', work, tiles)
    G.y.astype('<f4').tofile(work/'y.f32')
    np.zeros(3*len(G.y), 'i1').tofile(work/'ns.i8')
    np.zeros(len(G.y), 'u1').tofile(work/'flat.u8')
    if spec.get('hide'):
        old.hide(spec['hide'], 6.)
    n = old.save(over)
    (work/'new.json').write_text(json.dumps(dict(tiles=tiles, plants=plants)))
    (work/'walk.json').write_text(json.dumps(dict(lines=ways, walls=push)))
    (work/'log.json').write_text(json.dumps(log, indent=1, default=lambda o: np.asarray(o).tolist()))
    for r in log:
        print(json.dumps(r, default=lambda o: np.asarray(o).tolist()))
    w = int(np.abs(G.y-G.x[:, 1]).argmax())
    print('largest change at', G.x[w].round(2), 'kind', G.kind[w])
    print('old object files changed', n, '; ground corners changed', int(G.moved.sum()), 'largest', round(float(np.abs(G.y-G.x[:, 1]).max()), 2), [(t['name'], t['corners'], t['triangles']) for t in tiles])


if __name__ == '__main__':
    main()
