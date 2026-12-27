"""Numbers and pictures of one place, before and after. Both states have the same corners, only at other heights."""
from PIL import Image, ImageDraw
from files import *

INKS = np.array([(20, 20, 24), (120, 124, 132), (176, 168, 152), (150, 130, 96), (84, 116, 84), (62, 86, 62), (190, 150, 120), (150, 150, 190)], 'f4')
BAND = .4


class State:
    """the place with these heights: gv corners of the ground, tv corners of the things"""

    def __init__(self, now, gv, tv):
        N, P, T = now, now.P, now.T
        self.now = N
        g = gv[N.G.t[N.stand]]
        self.ground = Rays(g)
        m = P.up & np.isin(P.kind[P.piece], (LOOSE, KERBS))
        self.paving = tv[T.t[P.tri[m]]]
        self.own = P.piece[m]
        x, z = N.X.ravel(), N.Z.ravel()
        self.g = self.ground.down(x, z)[1].reshape(N.X.shape)
        # everything one can stand on, with a number for each surface that hangs together
        m = P.up & (P.T.tag[P.tri] >> 4 & 3 == 0) & np.isin(P.T.cell[P.file[P.piece]] < 980, (True,))
        h = N.house
        up = np.abs(faces(h.reshape(-1, 3), np.arange(3*len(h)).reshape(-1, 3))[0][:, 1]) > .6 if len(h) else np.zeros(0, bool)
        self.all = Rays(np.concatenate([g, tv[T.t[P.tri[m]]], h[up]]))
        self.id = np.r_[np.zeros(len(g), 'i8'), P.piece[m]+1, P.n+1+self.parts(h[up])]
        self.sort = np.r_[np.zeros(len(g), 'i8'), P.kind[P.piece[m]], np.full(int(up.sum()), 9)]
        f = Rays(np.concatenate([g, self.paving]))
        # laid paving beside steps lies high above the ground cells
        band = np.maximum(BAND, np.where(N.cover >= 0, np.nan_to_num(N.top-N.g)+.3, 0)).ravel()
        self.top = f.down(x, z, np.nan_to_num(self.g.ravel(), nan=300.)+band)[1].reshape(N.X.shape)
        self.gv, self.tv = gv, tv

    @staticmethod
    def parts(t):
        if not len(t):
            return np.zeros(0, 'i8')
        q = np.rint(t.reshape(-1, 3)*1000).astype('i8')
        _, v = np.unique(q[:, 0]*73856093 ^ q[:, 1]*19349663 ^ q[:, 2]*83492791, return_inverse=True)
        v = v.reshape(-1, 3)
        return number(np.r_[v[:, 0], v[:, 0]], np.r_[v[:, 1], v[:, 2]], v.max()+1)[v[:, 0]]

    def crossings(self, area):
        """where two surfaces go through one another: both go on from cell to cell, but the upper one changes (as in the
        survey of the whole campus)"""
        N, M = self.now, 6
        shape = N.X.shape
        x, z = N.X.ravel()+.0013, N.Z.ravel()+.0007
        n = len(x)
        y, d, s = np.full((n, M), np.nan), np.full((n, M), -1, 'i8'), np.zeros((n, M), 'i8')
        ref = self.top.ravel()
        live, top, count = np.flatnonzero(np.isfinite(ref) & area.ravel()), ref+BAND, np.zeros(n, int)
        for _ in range(M+6):
            if not len(live):
                break
            i, h = self.all.down(x[live], z[live], top[live])
            ok = (i >= 0) & (h > ref[live]-BAND)
            live, i, h = live[ok], i[ok], np.minimum(h[ok], top[live[ok]])
            new = (d[live] != self.id[i][:, None]).all(1)
            q = live[new]
            y[q, count[q]], d[q, count[q]], s[q, count[q]] = h[new], self.id[i[new]], self.sort[i[new]]
            count[q] += 1
            top[live] = h-.0004
            live = live[count[live] < M]
        y, d, s = (a.reshape(*shape, M) for a in (y, d, s))
        out = np.zeros(shape, bool)
        pair = {}
        for p, q in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            A, B = d[p][..., 0], d[q][..., 0]
            jb, ja = d[p] == B[..., None], d[q] == A[..., None]
            m = (A != B) & (A >= 0) & (B >= 0) & jb.any(-1) & ja.any(-1)
            out[p] |= m
            for a, b in zip(s[p][..., 0][m], s[q][..., 0][m]):
                k = (min(a, b), max(a, b)); pair[k] = pair.get(k, 0)+1
        self.pairs = pair
        return out

    def paving_off(self):
        """m2 of laid paving in the place that lies under the ground, and that hangs more than 4 cm over it; without what
        other paving hides"""
        t = self.paving
        if not len(t):
            return 0., 0., 0.
        W = np.array([(4, 1, 1), (1, 4, 1), (1, 1, 4), (1, 1, 1)], 'f8'); W /= W.sum(1, keepdims=True)
        p = np.einsum('kc,tcd->tkd', W, t)
        a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2
        off = p[..., 1]-self.ground.down(p[..., 0].ravel(), p[..., 2].ravel())[1].reshape(p.shape[:2])
        m = sh.contains_xy(self.now.entry_poly, t.mean(1)[:, 0], t.mean(1)[:, 2]) & (self.now.P.kind[self.own] == LOOSE)
        p, off = p[m], off[m]
        lid = Rays(t).down(p[..., 0].ravel(), p[..., 2].ravel())[1].reshape(off.shape)
        w = a[m][:, None]/len(W)*~(lid > p[..., 1]+.0015)
        return float((w*(off < -.001)).sum()), float((w*(off > .04)).sum()), float(w.sum())


def lines_off(s):
    """m2 of the paint of the ground (lane lines) around the place, under the road, and more than 3 cm above it"""
    N = s.now
    t = s.gv[N.G.t[np.flatnonzero(N.near & N.G.paint)]]
    if not len(t):
        return None
    c = t.mean(1)
    a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2
    off = c[:, 1]-s.ground.down(c[:, 0], c[:, 2], c[:, 1]+.4)[1]
    return float(a.sum()), float(a[off < .001].sum()), float(a[off > .03].sum())


def wave(h, lab, d):
    """how far the floor is from straight: the middle of a lath of 2 d against its ends, largest of four directions"""
    k = max(int(round(d/STEP)), 1)
    out = np.zeros(h.shape)
    for dy, dx in ((0, k), (k, 0), (k*7//10 or 1, k*7//10 or 1), (k*7//10 or 1, -(k*7//10 or 1))):
        a, b = np.roll(h, (dy, dx), (0, 1)), np.roll(h, (-dy, -dx), (0, 1))
        ok = (np.roll(lab, (dy, dx), (0, 1)) == lab) & (np.roll(lab, (-dy, -dx), (0, 1)) == lab) & (lab >= 0)
        r = np.abs(h-(a+b)/2)
        out = np.maximum(out, np.where(ok & np.isfinite(r), r, 0))
    return out


def seam(s, area):
    """length of joints between surfaces of the ground that gape and that nothing covers"""
    N = s.now
    if not hasattr(N, 'joints'):
        G = N.G
        t = np.flatnonzero(N.near & ~G.paint & (G.kind != KERB) & (np.abs(N.nrm[:, 1]) > .15))
        q = np.rint(G.v*500).astype('i8')
        w = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)[1]
        e = np.concatenate([G.t[t][:, [i, (i+1) % 3, (i+2) % 3]] for i in range(3)])
        key = np.sort(w[e[:, :2]], 1)@np.array([w.max()+1, 1])
        _, first, count = np.unique(key, return_index=True, return_counts=True)
        e = e[first[count == 1]]
        a, b, c = (G.v[e[:, k]][:, [0, 2]] for k in range(3))
        d = b-a
        l = np.hypot(*d.T)
        n = np.maximum(np.ceil(l/.25), 1).astype(int)
        i = np.repeat(np.arange(len(e)), n)
        f = (np.arange(len(i))-np.repeat(np.cumsum(n)-n, n)+.5)/n[i]
        p = a[i]+d[i]*f[:, None]
        o = np.c_[d[:, 1], -d[:, 0]]/np.maximum(l, 1e-9)[:, None]
        o *= np.where(((c-a)*o).sum(1) > 0, -1, 1)[:, None]
        N.joints = e[i], f, p+o[i]*.004, (l/n)[i], o[i]
    e, f, p, l, o = N.joints
    j, i = N.R.cell(p[:, 0], p[:, 1])
    m = area[j, i] & (p[:, 0] > N.box[0]) & (p[:, 0] < N.box[2]) & (p[:, 1] > N.box[1]) & (p[:, 1] < N.box[3])
    e, f, p, l, o = e[m], f[m], p[m], l[m], o[m]
    y = s.gv[e[:, 0], 1]*(1-f)+s.gv[e[:, 1], 1]*f
    other = s.ground.down(p[:, 0], p[:, 1])[1]
    d = y-other                                               # this rim stands higher than its neighbour: one looks under it
    k = np.flatnonzero(np.isfinite(d) & (d > .01) & (d < .4))
    if len(k):
        # is there something upright in the joint, a kerb or the side of a slab? asked from the lower side at half height
        near = np.flatnonzero(N.near)
        t = np.concatenate([s.gv[N.G.t[near]], s.tv[N.T.t[N.P.tri]], N.house])
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        scene, z0 = rs.EmbreeScene(), t.mean((0, 1))
        TriangleMesh(scene, (t-z0).astype('f4'))
        a = np.stack([p[k, 0]+o[k, 0]*.3, (y[k]+other[k])/2, p[k, 1]+o[k, 1]*.3], 1)
        dist = scene.run((a-z0).astype('f4'), np.stack([-o[k, 0], np.zeros(len(k)), -o[k, 1]], 1).astype('f4'), query='DISTANCE')
        k = k[~(dist < .34)]
    s.open = p[k], d[k], l[k]
    return float(l[k].sum()), float(l[k][d[k] > .03].sum())


def numbers(s, lab, area, line, doors):
    N, h, out = s.now, s.top, {}
    m = area & (lab >= 0) & np.isfinite(h)
    for w in (1.5, 3., 6.):
        v = wave(h, lab, w/2)[m]*1000
        if len(v):
            out[f'off straight over {w:g} m, mm: half / 90 % / 99 % of the floor'] = '%.0f / %.0f / %.0f' % tuple(np.percentile(v, (50, 90, 99)))
            out[f'  share of the floor over 20 mm at {w:g} m'] = '%.1f %%' % (100*(v > 20).mean())
    gz, gx = (np.roll(h, -2, a)-np.roll(h, 2, a) for a in (0, 1))
    ok = m.copy()
    for a in (0, 1):
        for k in (-2, 2):
            ok &= np.roll(lab, k, a) == lab
    g = np.hypot(gx, gz)[ok & np.isfinite(gx+gz)]
    if len(g):
        out['steepness, %: half / 95 % / 99 %'] = '%.1f / %.1f / %.1f' % tuple(100*np.percentile(g/(4*STEP), (50, 95, 99)))
    s.cross = s.crossings(area)
    out['crossings of two surfaces, cells of 0.25 m'] = str(int(s.cross.sum()))+('  '+', '.join(f'{ {0: "ground", 9: "building"}.get(a, NAMES.get(a))}/{ {0: "ground", 9: "building"}.get(b, NAMES.get(b))} {c}' for (a, b), c in sorted(s.pairs.items(), key=lambda q: -q[1])[:4]) if s.pairs else '')
    out['laid paving, m2: under the ground / hanging > 4 cm / all'] = '%.1f / %.1f / %.0f' % s.paving_off()
    q = lines_off(s)
    if q:
        out['painted lines of the ground, m2: all / under the road / hanging > 3 cm'] = '%.1f / %.1f / %.1f' % q
    gap = seam(s, area)
    if gap is not None:
        out['open joints of the ground, m: over 1 cm / over 3 cm'] = '%.0f / %.0f' % gap
    step = np.zeros(h.shape, bool)
    for a in (0, 1):
        q = np.abs(h-np.roll(h, 1, a)) > .3
        step |= q & N.hard & np.roll(N.hard, 1, a)
    out['places one cannot step over (> 30 cm between cells)'] = int((step & area).sum())
    if line is not None and line['kerb'].any():
        n = line['n']
        def side(off):
            q = []
            for r in (.35, .5):
                a = np.arange(12)*np.pi/6
                q += [(N.R.cell(n[:, 0]+r*np.cos(t), n[:, 1]+r*np.sin(t))) for t in a]
            j, i = np.stack([k[0] for k in q]), np.stack([k[1] for k in q])
            v = np.where((N.road & (N.cover < 0))[j, i] == off, np.where(N.hard[j, i], h[j, i], np.nan), np.nan)
            return np.nanmedian(v, 0)
        with np.errstate(all='ignore'):
            d = (side(False)-side(True))*1000
        for name, k in (('kerb', line['kerb']), ('ramp', line['steep'])):
            v = d[k & np.isfinite(d) & sh.contains_xy(N.entry_poly, n[:, 0], n[:, 1])]
            if len(v):
                out[f'walk over road at the {name}, mm: 10 % / half / 90 %'] = '%.0f / %.0f / %.0f' % tuple(np.percentile(v, (10, 50, 90)))
    q = []
    for x, z, ox, oz, sill in doors:
        if N.entry_poly.distance(sh.Point(x, z)) < 2:
            y = float(N.R.at(np.nan_to_num(h), x+ox*.6, z+oz*.6))
            if abs(sill-y) < 1:
                q.append(round((sill-y)*1000))
    out['sill over the floor in front of doors, mm'] = ' '.join(map(str, q)) or '-'
    return out


def from_above(h, cls, scale=4, marks=None):
    """light from low in the west on heights three times as high, a line every 5 cm, a dark one every 25 cm"""
    gz, gx = np.gradient(np.nan_to_num(h, nan=np.nanmedian(h)), STEP)
    n = np.stack([-gx*3, np.ones_like(gx), -gz*3], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    l = np.array([-.8, .5, -.35]); l /= np.linalg.norm(l)
    im = INKS[cls]*(.25+.6*np.clip((n@l)/l[1], .1, 1.9)[..., None])
    im = np.repeat(np.repeat(im, scale, 0), scale, 1)
    big = np.array(Image.fromarray(np.nan_to_num(h, nan=-99).astype('f4')).resize((im.shape[1], im.shape[0]), Image.BILINEAR))
    for step, f in ((.05, .7), (.25, .55)):
        lv = np.floor(big/step)
        im[(lv != np.roll(lv, 1, 0)) | (lv != np.roll(lv, 1, 1))] *= f
    if marks is not None:
        im[np.repeat(np.repeat(marks, scale, 0), scale, 1)] = (255, 40, 40)
    return Image.fromarray(np.clip(im, 0, 255).astype('u1'))


def eye(s, pose, size=(800, 500)):
    """a plain shaded view: pose x, z, heading in degrees (0 north, 90 east), eyes 1.7 m over the floor, light from the west"""
    N, T, G = s.now, s.now.T, s.now.G
    x, z, turn_ = pose[:3]
    tilt = np.radians(pose[3] if len(pose) > 3 else -14)
    y = float(N.R.at(np.nan_to_num(s.top, nan=np.nanmedian(s.top)), x, z))+1.7
    far = np.array([T.cell[f] < 980 for f in range(len(T.files))]+[True])
    m = np.isin(T.file, np.flatnonzero(far[:-1])) & (T.tag >> 4 == 0) & (T.tag & 15 != 7)
    g = np.flatnonzero(N.near)
    t = np.concatenate([s.gv[G.t[g]], s.tv[T.t[m]], N.house])
    kind = G.kind[g]
    ink = np.concatenate([INKS[np.select([np.isin(kind, ROAD), np.isin(kind, HARD), np.isin(kind, GRAVEL), np.isin(kind, LAWN), np.isin(kind, BED)], [1, 2, 3, 4, 5], 2)],
                          T.rgba[T.t[m, 0], :3].astype('f4'), np.tile(np.float32([[196, 190, 184]]), (len(N.house), 1))])
    ink[:len(g)][G.paint[g]] = 235
    t = t+np.concatenate([np.where(G.paint[g], .004, 0), np.zeros(len(t)-len(g))])[:, None, None]*np.array([0, 1, 0])
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    scene = rs.EmbreeScene()
    o = np.array([x, y, z])
    TriangleMesh(scene, (t-o).astype('f4'))
    w, h = size[0]*2, size[1]*2
    f = w/2/np.tan(np.radians(36))
    u, v = np.meshgrid((np.arange(w)+.5-w/2)/f, -(np.arange(h)+.5-h/2)/f)
    a = np.radians(turn_)
    front, right = np.array([np.sin(a), 0, -np.cos(a)]), np.array([np.cos(a), 0, np.sin(a)])
    fw, up = front*np.cos(tilt)+np.array([0, np.sin(tilt), 0]), np.array([0, np.cos(tilt), 0])-front*np.sin(tilt)
    d = (fw+u[..., None]*right+v[..., None]*up).reshape(-1, 3)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    i = scene.run(np.zeros((len(d), 3), 'f4'), d.astype('f4'), query='INTERSECT')
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    n = np.where((n[np.maximum(i, 0)]*d).sum(1, keepdims=True) > 0, -n[np.maximum(i, 0)], n[np.maximum(i, 0)])
    l = np.array([-.75, .42, -.35]); l /= np.linalg.norm(l)
    c = ink[np.maximum(i, 0)]*(.42+.75*np.clip(n@l, 0, 1)+.12*n[:, 1])[:, None]
    c[i < 0] = (190, 205, 222)
    im = Image.fromarray(np.clip(c.reshape(h, w, 3), 0, 255).astype('u1'))
    return im.resize(size, Image.BOX)


def pair(a, b, path, titles=('before', 'after')):
    side = a.size[0] <= a.size[1]
    w, h = a.size
    o = Image.new('RGB', (w*2+6, h+20) if side else (w, h*2+46))
    d = ImageDraw.Draw(o)
    for k, (im, t) in enumerate(((a, titles[0]), (b, titles[1]))):
        p = (k*(w+6), 20) if side else (0, k*(h+26)+20)
        o.paste(im, p); d.text((p[0]+4, p[1]-15), t, fill=(255, 255, 255))
    o.save(path, quality=88)


def worse(a, b, before, after, N):
    """what got worse in a place, in plain words, with the spot where it is worst"""
    def first(d, k):
        v = str(d.get(k, '0')).replace('%', ' ').split()
        return float(v[0]) if v and v[0] not in '-' else 0.
    out = []
    for w in ('1.5', '3'):
        k = f'  share of the floor over 20 mm at {w} m'
        if first(b, k) > max(.8*first(a, k), 5):
            out.append(f'floor hardly evener or more uneven at {w} m: {first(a, k):g} -> {first(b, k):g} %')
    new = after.cross & ~nd.binary_dilation(before.cross, iterations=2)
    if after.cross.sum() > before.cross.sum()+8 and new.any():
        lab, m = nd.label(nd.binary_dilation(new, iterations=3))
        size = np.bincount(lab[new], minlength=m+1); size[0] = 0
        spots = []
        for i in np.argsort(-size)[:3]:
            if size[i] > 1:
                q = new & (lab == i)
                spots.append(f'({N.X[q].mean():.0f}, {N.Z[q].mean():.0f}) {size[i]}')
        out.append(f'surfaces cross at more cells: {int(before.cross.sum())} -> {int(after.cross.sum())}, new at x, z: '+', '.join(spots))
    k = 'laid paving, m2: under the ground / hanging > 4 cm / all'
    if first(b, k) > first(a, k)+2:
        out.append(f'paving under the ground: {first(a, k):g} -> {first(b, k):g} m2')
    k = 'places one cannot step over (> 30 cm between cells)'
    if first(b, k) > first(a, k)+4:
        out.append(f'places one cannot step over: {first(a, k):g} -> {first(b, k):g}')
    return out


def write(n, before, after, entry, folder, line, doors, notes):
    folder = Path(folder)
    # road and walk are measured apart, a kerb is not a hump
    walk, road = nd.label(n.hard & ~n.road)[0], nd.label(n.hard & n.road)[0]
    lab = np.where(road > 0, road+walk.max(), np.where(walk > 0, walk, 0))-1
    N = n
    x0, z0, x1, z1 = entry['poly'].bounds
    area = sh.contains_xy(entry['poly'], N.X, N.Z)
    a, b = numbers(before, lab, area, line, doors), numbers(after, lab, area, line, doors)
    lines = [entry['name']]+['  '+q for q in notes]+['']
    width = max(map(len, {**a, **b}))
    for k in {**a, **b}:
        lines.append(f'{k:<{width}}  {str(a.get(k, "-")):>18}  ->  {b.get(k, "-")}')
    bad = worse(a, b, before, after, N)
    lines += ['']+[f'WORSE, look at the pictures: {q}' for q in bad] if bad else ['', 'nothing got worse in these numbers']
    cls = np.select([np.isin(N.k, ROAD), np.isin(N.k, HARD), np.isin(N.k, GRAVEL), np.isin(N.k, LAWN), np.isin(N.k, BED)], [1, 2, 3, 4, 5], 0)
    cls[N.cover >= 0] = 6; cls[N.stair | N.wall] = 7
    j0, i0 = N.R.cell(x0-8, z0-8); j1, i1 = N.R.cell(x1+8, z1+8)
    cut = np.s_[j0:j1+1, i0:i1+1]
    scale = max(1, min(5, 1300//max(i1-i0, 1)))
    ims = []
    for s in (before, after):
        im = from_above(s.top[cut], cls[cut], scale, s.cross[cut])
        d = ImageDraw.Draw(im)
        parts = getattr(entry['poly'], 'geoms', [entry['poly']])
        for g in parts:
            if g.geom_type == 'Polygon':
                q = [((x-N.R.x0-i0*STEP)/STEP*scale, (z-N.R.z0-j0*STEP)/STEP*scale) for x, z in g.exterior.coords]
                d.line(q, fill=(255, 60, 220), width=1)
        ims.append(im)
    name = ''.join(c if c.isalnum() or c in '-_' else '-' for c in entry['name'])
    pair(*ims, folder/f'{name}-top.jpg')
    looks = entry.get('look') or [guess(entry, N)]
    looks = looks if isinstance(looks[0], (list, tuple)) else [looks]
    for k, p in enumerate(looks):
        pair(eye(before, p), eye(after, p), folder/f'{name}-eye{k+1}.jpg')
    (folder/f'{name}.txt').write_text('\n'.join(lines)+'\n', encoding='utf8')
    print('\n'.join(lines))
    print('pictures:', (folder/f'{name}-*.jpg').as_posix())
    return a, b


def guess(entry, N):
    """a view along the longer side of the place, from a cell of the floor"""
    q = entry['poly'].minimum_rotated_rectangle.exterior.coords
    a, b, c = (np.array(q[k]) for k in range(3))
    if np.linalg.norm(b-a) < np.linalg.norm(c-b):
        a, b, c = b, c, np.array(q[3])
    p, d = (a+c)/2-(b-a)*.42, (b-a)
    J, I = np.nonzero(N.hard)
    if len(J):
        k = np.argmin((N.X[J, I]-p[0])**2+(N.Z[J, I]-p[1])**2)
        p = np.array([N.X[J[k], I[k]], N.Z[J[k], I[k]]])
    t = np.array(entry['poly'].centroid.coords[0])-p
    return [*p, float(np.degrees(np.arctan2(t[0], -t[1])))]


def report(n, relief, along, entry, folder, notes, doors):
    n.entry_poly = entry['poly']
    tv = n.T.v.copy(); tv[:, 1] += along.dy
    return write(n, State(n, n.G.v, n.T.v), State(n, along.v, tv), entry, folder, getattr(relief, 'line', None), doors, notes)
