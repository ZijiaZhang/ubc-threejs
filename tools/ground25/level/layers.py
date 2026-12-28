"""What lies on what in one square of the campus: ground as the page shows it, object files, buildings, as one list of faces
that look up, each hanging on corners of the files. The plan never changes, only heights do, so a point has the same faces
above one another before and after, and its heights follow from the changes `dy` of the corners."""
import shutil
import subprocess
import tempfile
import zlib
from pieces import *

GRID, SIDE = .25, 256                                     # m; cells of a square: 64 m, corners at multiples of 64 m from CORNER
CORNER = -904., -1152.
BAND, LEVEL = .4, .6                                      # surfaces less than 40 cm apart belong together; how flat a floor is
HOUSE, THING = 200, 100                                   # kinds: ground below 100, things 100 + finish, buildings 200
WATER, POND = (18, 19), THING+6
SHEET_INK = (123, 123, 121)
RINGS = {(90, 95, 95), (83, 103, 48), (69, 57, 39)}       # pads round trees, turf, soil: their rims dip into the lawn on purpose


def shown_ground(site, box, folder):
    """The ground as the page draws it (../shown.mjs) into files: corners, triangles, kinds, triangle of the file"""
    rows = [c for c in cells(site) if meet(c['box'], box)]
    # the code that belongs to the site, it also reads the edge of the lawns and the openings beside it
    code = next((q/'../tools/ground25/shown.mjs' for q in site.layers if (q/'../tools/ground25/shown.mjs').is_file()), TOOLS/'ground25/shown.mjs')
    keep = [[], [], [], []]
    at, nv, nt = {}, 0, 0
    for n in range(0, len(rows), 90):
        w = Path(tempfile.mkdtemp(dir=folder))
        (w/'list.json').write_text(json.dumps([dict(path=r['path'], name=r['name'], box=r['box']) for r in rows[n:n+90]]))
        subprocess.run(['node', str(code.resolve()), f'{w}/g', f'{w}/list.json', *map(str, site.layers)], check=True, stdout=subprocess.DEVNULL)
        got = [np.fromfile(f'{w}/g.{k}', t) for k, t in zip('viks', ('<f4', '<u4', 'u1', '<u4'))]
        a = b = 0
        for r in json.loads((w/'g.json').read_text()):
            at[r['name']] = (nv+a, nv+a+r['nv'], nt+b, nt+b+r['m'])
            a, b = a+r['nv'], b+r['m']
        for k, q in zip(keep, got):
            k.append(q)
        nv, nt = nv+a, nt+b
        shutil.rmtree(w)
    for name, q in zip('viks', keep):
        np.save(Path(folder)/f'shown-{name}.npy', np.concatenate(q))
    (Path(folder)/'shown.json').write_text(json.dumps(at))


class Shown:
    def __init__(self, folder):
        self.at = json.loads((Path(folder)/'shown.json').read_text())
        v, i, k, s = (np.load(Path(folder)/f'shown-{n}.npy', mmap_mode='r') for n in 'viks')
        self.v, self.i, self.k, self.s = v.reshape(-1, 3), i.reshape(-1, 3), k, s

    def cell(self, name):
        a, b, c, d = self.at[name]
        return np.asarray(self.v[a:b], 'f8'), np.asarray(self.i[c:d], 'i8'), np.asarray(self.k[c:d]), np.asarray(self.s[c:d], 'i8')


def laid_lawn(site):
    try:
        raw = site.raw('ground/cells/laid.bin')
    except FileNotFoundError:
        return np.zeros((0, 3, 3))
    T, i = [], 0
    while i < len(raw):
        rows, n = struct.unpack_from('<II', raw, i+4)
        T.append(np.frombuffer(raw, '<f4', 9*n, i+12+20*rows).reshape(-1, 3, 3))
        i += 12+20*rows+36*n
    return np.concatenate(T).astype('f8')


def together(p):
    """number of every corner; corners at one place (a millimetre) are one"""
    q = np.round(p*1000).astype('i8')
    return np.unique(q[:, 0]*73856093 ^ q[:, 1]*19349663 ^ q[:, 2]*83492791, return_inverse=True)[1]


class File:
    """One object file or building with its pieces. A piece: faces that look up and share corners. A body: all faces that do"""

    def __init__(self, raw, origin=None, high=None):
        t = codec.Tile(raw)
        self.v, self.t = t.xyz+(0 if origin is None else np.array(origin)), t.index.astype('i8')
        self.rgba, self.tag = t.rgba, t.rgba[t.index[:, 0], 3]
        p = self.v[self.t]
        self.lo, self.hi = p.min(1), p.max(1)
        n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        l = np.linalg.norm(n, axis=1)
        w, N = together(self.v), 0
        link = lambda f: number(np.r_[w[f[:, 0]], w[f[:, 0]]], np.r_[w[f[:, 1]], w[f[:, 2]]], w.max()+1)[w] if len(f) else np.zeros(len(w), 'i4')
        self.body = link(self.t)
        self.ok = (self.tag >> 4 & 3 == 0) & ~np.isin(self.tag & 15, (7, 8))
        self.up = np.flatnonzero((np.abs(n[:, 1]) > LEVEL*l) & self.ok & (True if high is None else self.lo[:, 1] < high))
        f = self.t[self.up]
        lab = link(f)[f[:, 0]] if len(f) else np.zeros(0, 'i4')
        u, first, self.piece = np.unique(lab, return_index=True, return_inverse=True)
        N = len(u)
        a = np.abs(n[self.up, 1])/2
        self.area = np.bincount(self.piece, a, N)
        slope = np.hypot(n[self.up, 0], n[self.up, 2])/np.maximum(np.abs(n[self.up, 1]), 1e-9)
        self.slope = np.bincount(self.piece, a*slope, N)/np.maximum(self.area, 1e-9)
        self.box = np.full((N, 6), np.inf)
        np.minimum.at(self.box, (self.piece, slice(0, 3)), self.lo[self.up])
        np.minimum.at(self.box, (self.piece, slice(3, 6)), -self.hi[self.up])
        self.box[:, 3:] *= -1
        self.first = f[first] if N else np.zeros((0, 3), 'i8')
        # the colour that covers most of a piece
        ink = (self.rgba[f[:, 0], :3].astype('i8')@np.array([65536, 256, 1])) if len(f) else np.zeros(0, 'i8')
        q, i = np.unique(np.c_[self.piece, ink], axis=0, return_inverse=True) if len(f) else (np.zeros((0, 2), 'i8'), np.zeros(0, int))
        s = np.bincount(i.ravel(), a, len(q))
        self.ink = np.zeros(N, 'i8')
        o = np.argsort(s, kind='stable')
        self.ink[q[o, 0]] = q[o, 1]


INK = lambda c: c[0]*65536+c[1]*256+c[2]


class Files:
    """the last files read"""

    def __init__(self, site, cap=260):
        self.site, self.cap, self.kept = site, cap, collections.OrderedDict()

    def get(self, path, *more):
        if path in self.kept:
            self.kept.move_to_end(path)
        else:
            self.kept[path] = File(self.site.raw(path), *more)
            while len(self.kept) > self.cap:
                self.kept.popitem(last=False)
        return self.kept[path]


def bary(tri, x, z):
    """weights of the corners of the triangles (n,3,3) at the points, seen from above"""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    det = (b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])
    ok = np.abs(det) > 1e-10
    det = np.where(ok, det, 1)
    v = ((x-a[:, 0])*(c[:, 2]-a[:, 2])-(z-a[:, 2])*(c[:, 0]-a[:, 0]))/det
    w = ((z-a[:, 2])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 2]-a[:, 2]))/det
    return np.where(ok[:, None], np.stack([1-v-w, v, w], 1), 1/3)


class Cast:
    """rays straight down through faces p (n,3,3)"""

    def __init__(self, p):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.p = p
        self.n = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
        self.o = p.mean((0, 1)) if len(p) else np.zeros(3)
        self.scene = rs.EmbreeScene()
        if len(p):
            TriangleMesh(self.scene, (p-self.o).astype('f4'))

    def first(self, x, z, top):
        if not len(self.p) or not len(x):
            return np.full(len(x), -1, 'i8'), np.full(len(x), np.nan)
        o = (np.c_[x, top, z]-self.o).astype('f4')
        i = self.scene.run(o, np.tile(np.float32([1e-6, -1, 1e-6]), (len(x), 1)), query='INTERSECT').astype('i8')
        a, n = self.p[i, 0], self.n[i]
        y = a[:, 1]-((x-a[:, 0])*n[:, 0]+(z-a[:, 2])*n[:, 2])/np.where(np.abs(n[:, 1]) < 1e-12, 1e-12, n[:, 1])
        return i, np.where(i < 0, np.nan, np.minimum(y, top))

    def through(self, x, z, top, low, most, own=None):
        """all faces below one another between top and low: numbers (n,most), -1 for none, and heights. own: number of the
        piece of every face; the same piece counts once, with its upper side"""
        i, y = np.full((len(x), most), -1, 'i8'), np.full((len(x), most), np.nan)
        live, at, k = np.flatnonzero(np.isfinite(top)), np.array(top, 'f8'), np.zeros(len(x), int)
        for _ in range(most+10):
            if not len(live):
                break
            j, h = self.first(x[live], z[live], at[live])
            ok = (j >= 0) & (h > low[live])
            live, j, h = live[ok], j[ok], h[ok]
            new = np.ones(len(live), bool)
            if own is not None:
                was = i[live]
                new = ~((own[was] == own[j][:, None]) & (was >= 0)).any(1)
            q = live[new]
            i[q, k[q]], y[q, k[q]] = j[new], h[new]
            k[q] += 1
            at[live] = h-.0004
            live = live[k[live] < most]
        return i, y


class Square:
    """everything in a box. Corners of all files in one list: v, dy, src = number of the file. Faces that look up: p (as drawn),
    c (the three corners they hang on), w (their weights, ground only), kind, piece; pieces: P (dict of arrays)"""

    def __init__(self, site, files, shown, laid, box):
        self.site, self.box = site, box
        V, C, PP, K, I, S, self.src, n = [], [], [], [], [], [], [], 0
        self.w = []
        P = dict(area=[], ink=[], slope=[], box=[], kind=[], src=[])
        # ground: one piece for each kind, as a visitor sees it
        for k in range(THING):
            P['area'].append(1e6-k), P['ink'].append(-1), P['slope'].append(0.), P['box'].append([-1e9]*3+[1e9]*3), P['kind'].append(k), P['src'].append(-1)
        base = THING
        for c in cells(site):
            if not meet(c['box'], box):
                continue
            q = codec.Cell(site.raw(c['path']))
            v = q.xyz.astype('f8')
            sv, si, sk, ss = shown.cell(c['name'])
            p = sv[si]
            m = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
            on = (np.abs(m[:, 1]) > LEVEL*np.linalg.norm(m, axis=1)) & (sk != KERB) & self.near(p.min(1), p.max(1))
            p, sk, t = p[on], sk[on], q.index[ss[on]]
            own = (t == si[on]).all(1)
            w = np.tile(np.eye(3), (len(p), 1, 1))
            f = np.flatnonzero(~own)
            for k in range(3):
                w[f, k] = bary(v[t[f]], p[f, k, 0], p[f, k, 2])
            self.src.append(dict(c, what='cell', first=n, n=q.n, paint=q.index[len(q.index)-q.paint//3:]+n, kinds=q.kind))
            V.append(v); C.append(t+n); PP.append(p); K.append(sk); I.append(sk.astype('i8')); self.w.append(w)
            S.append(np.full(len(p), len(self.src)-1))
            n += q.n
        on = self.near(laid.min(1), laid.max(1)) if len(laid) else np.zeros(0, bool)
        if on.any():
            PP.append(laid[on]); C.append(np.full((on.sum(), 3), -1)); K.append(np.full(on.sum(), 5, 'u1')); I.append(np.full(on.sum(), 5))
            S.append(np.full(on.sum(), -1)); self.w.append(np.zeros((on.sum(), 3, 3)))
        self.ng = sum(map(len, PP))
        g = np.concatenate(PP)[:, :, 1] if self.ng else np.zeros((1, 3))
        self.empty = not self.ng
        if self.empty:
            return
        self.low, self.high = float(g.min()), float(g.max())
        for b in site.json('buildings/index.json'):
            o, q = np.array(b['origin']), b['bounds']
            if meet(box, (o[0]+q[0], o[2]+q[2], o[0]+q[3], o[2]+q[5])):
                f = files.get(f"buildings/{b['uid']}.bin", b['origin'], o[1]+q[1]+14)
                n, base = self.add(f, dict(path=f"buildings/{b['uid']}.bin", what='house', uid=b['uid']), HOUSE, V, C, PP, K, I, S, P, n, base)
        for t in site.tiles():
            if meet(box, t['box']) and not 980 <= t['cell'][0] < 990:
                f = files.get(t['path'])
                n, base = self.add(f, dict(t, what='tile'), THING, V, C, PP, K, I, S, P, n, base)
        self.v, self.c, self.p = np.concatenate(V), np.concatenate(C), np.concatenate(PP)
        self.kind, self.piece, self.of = np.concatenate(K), np.concatenate(I), np.concatenate(S)
        self.w = np.concatenate(self.w)
        self.P = {k: np.array(v) for k, v in P.items()}
        self.fine = np.array([s.get('tier', 0) == 2 for s in self.src]+[False])[self.of]       # bevels: seen, but no floor
        self.dy = np.zeros(len(self.v))
        self.number = {s['path']: k for k, s in enumerate(self.src)}

    def near(self, lo, hi):
        b = self.box
        return (hi[:, 0] > b[0]) & (lo[:, 0] < b[2]) & (hi[:, 2] > b[1]) & (lo[:, 2] < b[3])

    def add(self, f, src, kind, V, C, PP, K, I, S, P, n, base):
        lo, hi = f.lo[f.up], f.hi[f.up]
        on = self.near(lo, hi) & (lo[:, 1] < self.high+6) & (hi[:, 1] > self.low-2)
        u = f.up[on]
        V.append(f.v); C.append(f.t[u]+n); PP.append(f.v[f.t[u]])
        K.append(np.full(len(u), HOUSE, 'u1') if kind == HOUSE else (THING+(f.tag[u] & 15)).astype('u1'))
        I.append(f.piece[on]+base); S.append(np.full(len(u), len(self.src)))
        P['area'] += f.area.tolist(); P['ink'] += f.ink.tolist(); P['slope'] += f.slope.tolist(); P['box'] += f.box.tolist()
        P['kind'] += ([HOUSE]*len(f.area) if kind == HOUSE else (THING+(f.rgba[f.first[:, 0], 3] & 15)).tolist())
        P['src'] += [len(self.src)]*len(f.area)
        self.src.append(dict(src, first=n, n=len(f.v), file=f))
        return n+len(f.v), base+len(f.area)

    def lift(self, faces=None):
        """change of the three corners of the faces as drawn"""
        f = np.arange(len(self.c)) if faces is None else faces
        d = np.where(self.c[f] >= 0, self.dy[self.c[f]], 0)
        g = np.flatnonzero(f < self.ng)
        d[g] = np.einsum('nkc,nc->nk', self.w[f[g]], d[g])
        return d

    def now(self, faces=None):
        p = self.p.copy() if faces is None else self.p[faces].copy()
        p[..., 1] += self.lift(faces)
        return p

    def cast(self, faces):
        r = Cast(self.now(faces))
        r.faces = faces
        return r

    def crossings(self, x0, z0, nx, nz, most=12):
        """As a visitor sees it: beside one another two cells of 25 cm with another surface on top, though both surfaces go on
        in both within 40 cm. -> i, j, step (1 right, 2 down), pieces a and b on top of the two cells, gaps, height"""
        f = np.flatnonzero(~self.fine)
        r = self.cast(f)
        X, Z = np.meshgrid(x0+(np.arange(nx)+.5)*GRID+.0013, z0+(np.arange(nz)+.5)*GRID+.0007)
        x, z = X.ravel(), Z.ravel()
        g = Cast(r.p[:np.searchsorted(f, self.ng)]).first(x, z, np.full(len(x), self.high+5))[1]
        own = np.append(self.piece[f], -9)
        i, y = r.through(x, z, g+2.2, g-.5, most, own)
        d = own[i]
        d, y = d.reshape(nz, nx, most), y.reshape(nz, nx, most)
        # the highest and the lowest surface with nothing within 40 cm above
        free = np.concatenate([np.ones((nz, nx, 1), bool), y[..., :-1]-y[..., 1:] > BAND], 2) & (d >= 0)
        out = []
        for k in (free.argmax(2), most-1-free[..., ::-1].argmax(2)):
            k = k[..., None]
            top, h = np.take_along_axis(d, k, 2)[..., 0], np.take_along_axis(y, k, 2)[..., 0]
            for a, b, s in ((np.s_[:, :-1], np.s_[:, 1:], 1), (np.s_[:-1], np.s_[1:], 2)):
                A, B = top[a], top[b]
                m = (A != B) & (A >= 0) & (B >= 0)
                jb, ja = d[a] == B[..., None], d[b] == A[..., None]
                m &= jb.any(-1) & ja.any(-1)
                ga = h[a]-np.take_along_axis(y[a], jb.argmax(-1)[..., None], -1)[..., 0]
                gb = h[b]-np.take_along_axis(y[b], ja.argmax(-1)[..., None], -1)[..., 0]
                m &= (ga < BAND) & (gb < BAND) & (ga >= 0) & (gb >= 0)
                q, p = np.nonzero(m)
                out.append(np.c_[p, q, np.full(len(p), s), A[m], B[m], np.round(ga[m]*1e4), np.round(gb[m]*1e4), np.round(h[a][m]*1000)].astype('i8'))
        return np.unique(np.concatenate(out), axis=0)
