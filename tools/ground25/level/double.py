"""Where two grounds lie above one another. Everything that is no ground is taken away first; then rays go straight down every
25 cm and count the layers that are left.

    python double.py SITE OUT.json [--jobs 8] [--box x0 z0 x1 z1] [--around ENTRIES.json] [--work FOLDER]

SITE: public folder, or several, best first; only read. Ground: the earth, and every piece that lies on it (less than 12 cm above
over most of its area) or goes on level with it beside it (8 cm), and so on from piece to piece. Buildings, plants, water, tables,
benches and roofs are none. Kinds of the result:
  open     the upper ground ends in the air: beside its rim one looks in below it. Level rays against the rim (now with
           everything there, so that walls and sides count) meet nothing at two of three heights, and
           looking down one sees the lower ground there, no step, wall or floor
  through  the two go through one another: beside one another now this one, now that one is on top
  flicker  both at one height (0.8 mm; lines and slabs laid 2 mm higher are no fault), of different colour
  hidden   30 cm or more between them, closed all round: nobody sees it
OUT: areas, worst first [{n, kind, x, z, y, box, cells, gap (m, middle), side (where one stands to see it),
top, low: [kind, colour, file, area], rim: its places and
the way to the lower ground, only of open and through}]"""
import argparse, tempfile
from scipy import ndimage
import crossings as X
from crossings import *
from apart import green

NEAR, LOW, FLAT, LEAST = 2.5, .06, .0008, .2      # gap at most and at least, one height, m2 of a piece
LIES, BESIDE, DEEP = .12, .08, .3
KINDS = 'open', 'through', 'flicker', 'hidden'


def grounds(d, y, may):
    """which pieces are ground: from the earth to what lies on it or beside it"""
    N, is_ = len(may), np.zeros(len(may), bool)
    is_[0] = True
    size = np.bincount(d[d >= 0], minlength=N)
    for _ in range(40):
        g = (d >= 0) & is_[d]
        new = np.zeros(N, bool)
        on = np.zeros(N, 'i8')
        for k in range(d.shape[2]-1):                                # lies on it
            m = (d[..., k] >= 0) & ~g[..., k]
            low = np.where(g, y, -np.inf)[..., k+1:].max(2)
            m &= y[..., k]-low < LIES
            on += np.bincount(d[..., k][m], minlength=N)
        new |= on > .5*np.maximum(size, 1)
        for a, b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            for a, b in ((a, b), (b, a)):
                for k in range(d.shape[2]):
                    m = (d[a][..., k] >= 0) & ~g[a][..., k]
                    if m.any():
                        m &= (g[b] & (np.abs(y[b]-y[a][..., k:k+1]) < BESIDE)).any(2)
                        new[d[a][..., k][m]] = True
        new &= may & ~is_
        if not new.any():
            break
        is_ |= new
    return is_


def walls(s):
    """every face of the square, also the steep ones"""
    out = [X.LAID] if len(X.LAID) else []
    for f in s.src:
        if f['what'] == 'cell':
            v, i, _, _ = X.SHOWN.cell(f['name'])
            out.append(v[i])
        else:
            out.append(f['file'].v[f['file'].t])
    p = np.concatenate(out)
    return p[s.near(p.min(1), p.max(1))]




def one(q):
    s, x0, z0 = open_square(q, 2.)
    if s.empty:
        return [], 0
    P, most, n = s.P, 8, SIDE+1
    floor = (P['area'] >= LEAST) & (P['kind'] != POND) & (P['kind'] != HOUSE) & (P['slope'] < .45) & ~green(P['ink'])
    floor[[*WATER, KERB, PAINT]] = False
    f = np.flatnonzero(~s.fine & floor[s.piece])
    if not len(f):
        return [], 0
    r = s.cast(f)
    X_, Z_ = np.meshgrid(x0+(np.arange(n)+.5)*GRID+.0013, z0+(np.arange(n)+.5)*GRID+.0007)
    x, z = X_.ravel(), Z_.ravel()
    g = Cast(r.p[:np.searchsorted(f, s.ng)]).first(x, z, np.full(len(x), s.high+5))[1]
    own = np.append(np.where(s.piece[f] < THING, 0, s.piece[f]), -9)      # the ground is one piece, whatever grows on it
    i, y = r.through(x, z, g+2.2, g-3, most, own)
    d, y = own[i].reshape(n, n, most), y.reshape(n, n, most)
    floor = grounds(d, y, floor)
    # only the grounds are left, the highest first
    gone = (d < 0) | ~floor[d]
    o = np.argsort(gone, axis=2, kind='stable')
    d, y = (np.take_along_axis(np.where(gone, w, v), o, 2) for v, w in ((d, -9), (y, np.nan)))
    gap = y[..., :-1]-y[..., 1:]
    two = (d[..., 1:] >= 0) & (gap < NEAR)
    hidden = int((two & (gap > LOW)).any(-1)[:-1, :-1].sum())
    out = []
    add = lambda k, a, b, gg, pa, pb, to=(0, 0), low=None: out.extend(zip([k]*len(a), a.tolist(), b.tolist(), gg.tolist(), pa.tolist(), pb.tolist(), [to]*len(a), (np.zeros(len(a)) if low is None else low).tolist()))
    # one height
    m = (d[..., 1] >= 0) & (gap[..., 0] < FLAT) & (P['ink'][d[..., 0]] != P['ink'][d[..., 1]])
    m[-1] = m[:, -1] = False
    a, b = np.nonzero(m)
    add(2, x0+(b+.5)*GRID, z0+(a+.5)*GRID, gap[..., 0][m], d[..., 0][m], d[..., 1][m], low=y[..., 1][m])
    big = two & (gap > DEEP)
    m = big.any(-1)
    m[-1] = m[:, -1] = False
    a, b = np.nonzero(m)
    k = big[m].argmax(1)
    add(3, x0+(b+.5)*GRID, z0+(a+.5)*GRID, gap[m][np.arange(len(k)), k], d[m][np.arange(len(k)), k], d[m][np.arange(len(k)), k+1], low=y[m][np.arange(len(k)), k+1])
    # an edge in the air
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    w = walls(s)
    o0 = w.mean((0, 1))
    scene = rs.EmbreeScene()
    TriangleMesh(scene, (w-o0).astype('f4'))
    wn = np.cross(w[:, 1]-w[:, 0], w[:, 2]-w[:, 0])
    def seen(x, z, top, y):
        if not len(x):
            return np.zeros(0, bool)
        o = np.c_[x, top, z]
        j = scene.run((o-o0).astype('f4'), np.tile(np.float32([1e-5, -1, 1e-5]), (len(x), 1)), query='INTERSECT')
        h = w[j, 0, 1]-((x-w[j, 0, 0])*wn[j, 0]+(z-w[j, 0, 2])*wn[j, 2])/np.where(np.abs(wn[j, 1]) < 1e-9, 1e-9, wn[j, 1])
        return (j >= 0) & (np.abs(np.minimum(h, top)-y) < .1)
    for di, dj in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        c = np.s_[max(-di, 0):n-max(di, 0), max(-dj, 0):n-max(dj, 0)]
        e = np.s_[max(di, 0):n-max(-di, 0), max(dj, 0):n-max(-dj, 0)]
        dc, yc, de, ye = d[c], y[c], d[e], y[e]               # c: below the upper ground, e: beside it
        for k in range(most-1):
            A, B, h = dc[..., k], dc[..., k+1], yc[..., k]-yc[..., k+1]
            m = (B >= 0) & (h > LOW) & (h < NEAR) & ~(np.abs(ye-yc[..., k:k+1]) < BESIDE).any(-1) & (de[..., 0] >= 0) & (np.abs(ye[..., 0]-yc[..., k+1]) < .5*h)
            u, v = np.nonzero(m)
            # wide enough, and nothing overhead
            iu, iv = u+max(-di, 0), v+max(-dj, 0)
            wide = np.ones(len(u), bool)
            for t in (1, 2):
                a, b = iu-di*t, iv-dj*t
                on = (a >= 0) & (a < n) & (b >= 0) & (b < n)
                a, b = a.clip(0, n-1), b.clip(0, n-1)
                wide &= ~on | (np.abs(y[a, b]-yc[u, v, k][:, None]) < .1).any(-1)
            o = np.c_[x0+(iv-dj+.5)*GRID, yc[u, v, k]+.12, z0+(iu-di+.5)*GRID]
            j = scene.run((o-o0).astype('f4'), np.tile(np.float32([1e-5, 1, 1e-5]), (len(u), 1)), query='INTERSECT') if len(u) else np.zeros(0, int)
            roof = w[j, 0, 1]-((o[:, 0]-w[j, 0, 0])*wn[j, 0]+(o[:, 2]-w[j, 0, 2])*wn[j, 2])/np.where(np.abs(wn[j, 1]) < 1e-9, 1e-9, wn[j, 1])
            ok = wide & ((j < 0) | (roof-o[:, 1] > 1.6))
            m[u[~ok], v[~ok]] = False
            u, v = u[ok], v[ok]
            if not len(u):
                continue
            px, pz = x0+(v+max(-dj, 0)+.5)*GRID, z0+(u+max(-di, 0)+.5)*GRID
            free = np.zeros(len(u), int)
            for t in (.25, .5, .75):
                hy = np.maximum(yc[..., k+1][m], ye[..., 0][m])
                hh = hy+(yc[..., k][m]-hy)*t
                a = np.c_[px+dj*GRID*1.2, hh, pz+di*GRID*1.2]
                dr = np.tile(np.float32([-dj, 1e-5, -di]), (len(u), 1))
                j = scene.run((a-o0).astype('f4'), dr, query='INTERSECT')
                nd = (wn[j]*dr).sum(1)
                far = ((w[j, 0]-a)*wn[j]).sum(1)/np.where(np.abs(nd) < 1e-12, 1e-12, nd)
                free += (j < 0) | (far > .6)
            ok = (free >= 2) & seen(px+dj*GRID, pz+di*GRID, yc[..., k][m]+1.6, ye[..., 0][m]) & seen(px, pz, yc[..., k][m]+1.6, yc[..., k][m])
            add(0, px[ok], pz[ok], h[m][ok], A[m][ok], B[m][ok], (dj, di), ye[..., 0][m][ok])
    # through one another
    R = s.crossings(x0, z0, SIDE, SIDE)
    if len(R):
        a, b = R[:, 3], R[:, 4]
        ok = floor[a] & floor[b] & (np.maximum(R[:, 5], R[:, 6]) > 60) & ((a >= THING) | (b >= THING))
        R = R[ok]
        R = R[seen(x0+(R[:, 0]+.5)*GRID, z0+(R[:, 1]+.5)*GRID, R[:, 7]/1e3+1.6, R[:, 7]/1e3)]
        add(1, x0+(R[:, 0]+.5)*GRID, z0+(R[:, 1]+.5)*GRID, np.maximum(R[:, 5], R[:, 6])/1e4, R[:, 3], R[:, 4], low=R[:, 7]/1e3)
    word = {}
    def tell(p):
        if p not in word:
            word[p] = (int(P['kind'][p]), int(P['ink'][p]), name(s, p), round(float(P['area'][p]), 1) if p >= THING else 0)
        return word[p]
    return [(k, a, b, h, tell(u), tell(v), to, w) for k, a, b, h, u, v, to, w in out if sh.contains_xy(AREA, a, b)], hidden


def areas(L):
    """places less than 1.5 m apart belong together"""
    out = []
    for k, kind in enumerate(KINDS):
        Q = [r for r in L if r[0] == k]
        if not Q:
            continue
        p = np.array([r[1:4] for r in Q])
        c = np.floor((p[:, :2]-CORNER)/GRID).astype(int)
        lo = c.min(0)-8
        c -= lo
        m = np.zeros(c.max(0)+9, bool)
        m[c[:, 0], c[:, 1]] = True
        lab = ndimage.label(ndimage.binary_dilation(m, np.ones((3, 3)), iterations=3), np.ones((3, 3)))[0][c[:, 0], c[:, 1]]
        o = np.argsort(lab, kind='stable')
        for g in np.split(o, np.flatnonzero(np.diff(lab[o]))+1):
            q = p[g]
            mid = q[np.argmin(np.hypot(*(q[:, :2]-q[:, :2].mean(0)).T))]
            most = lambda i: list(collections.Counter(Q[j][i] for j in g).most_common(1)[0][0])
            cells_ = len({tuple(v) for v in c[g]})
            rim = {} if kind in ('hidden', 'flicker') else dict(rim=sorted({(round(Q[j][1], 2), round(Q[j][2], 2), *Q[j][6]) for j in g}))
            out.append(dict(kind=kind, x=round(mid[0], 1), z=round(mid[1], 1), box=[round(float(v), 1) for v in (*q[:, :2].min(0), *q[:, :2].max(0))],
                            cells=cells_, gap=round(float(np.median(q[:, 2])), 3), **rim, top=most(4), low=most(5),
                            side=[int(sum(Q[j][6][i] for j in g)) for i in (0, 1)], y=round(Q[g[np.argmin(np.hypot(*(q[:, :2]-q[:, :2].mean(0)).T))]][7], 2)))
    size = {'open': lambda o: o['cells']*GRID*min(o['gap'], .5), 'through': lambda o: o['cells']*GRID*.15, 'flicker': lambda o: o['cells']*GRID**2*.1, 'hidden': lambda o: o['cells']*1e-6}
    for o in out:
        o['worth'] = round(size[o['kind']](o), 3)
    out.sort(key=lambda o: -o['worth'])
    return [dict(n=n+1, **o) for n, o in enumerate(out)]


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('site'); a.add_argument('out'); a.add_argument('--jobs', type=int, default=8)
    a.add_argument('--box', type=float, nargs=4); a.add_argument('--work'); a.add_argument('--around', help='only squares near these entries of breaks.py')
    a = a.parse_args()
    t0 = time.time()
    folder = a.work or tempfile.mkdtemp()
    Path(folder).mkdir(parents=True, exist_ok=True)
    L = squares(Site(a.site), a.box)
    if a.around:
        q = sh.union_all([sh.Polygon(z['polygon']) for e in json.loads(Path(a.around).read_text(encoding='utf8')) for z in e['zones']]).buffer(3)
        L = [(i, j) for i, j in L if q.intersects(sh.box(CORNER[0]+64*i, CORNER[1]+64*j, CORNER[0]+64*i+64, CORNER[1]+64*j+64))]
    if not (Path(folder)/'shown.json').is_file():
        shown_ground(Site(a.site), around(L), folder)
    print(len(L), 'squares, ground', round(time.time()-t0), 's', flush=True)
    got, hidden = [], 0
    with ProcessPoolExecutor(min(a.jobs, len(L)), initializer=begin, initargs=(a.site, folder)) as pool:
        for k, (r, h) in enumerate(pool.map(one, L, chunksize=2)):
            got += r; hidden += h
            if k % 100 == 99:
                print(k+1, round(time.time()-t0), 's', len(got), flush=True)
    A = areas(got)
    Path(a.out).write_text(json.dumps(dict(hidden_m2=round(hidden*GRID**2), areas=A)), encoding='utf8')
    print({k: (sum(r[0] == i for r in got), sum(o['kind'] == k for o in A)) for i, k in enumerate(KINDS)}, 'hidden m2', round(hidden*GRID**2), round(time.time()-t0), 's')
