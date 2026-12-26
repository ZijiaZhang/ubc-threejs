"""The measured flights of one area (places/<A..H>.json, made by measured.py) as new objects.
    python flights.py <A..H> <work> <public> <overlay public> [id ...]
<work>: xyz.f32, finish.u8, index.u32 of the ground (world.mjs out). <public>: complete public folder with
the ground run in it, only read. Written: into <work> y.f32, ns.i8, flat.u8, new.json, walk.json, log.json,
into <overlay public> the old object files that changed. New files: key [tier, 900 + 0..7, running number].

Foot and top take the level of the ground as built right before the first and behind the last riser. Where that
is more than BEND off the measured level (the ground is still held), the ground is bent to the measured level,
and log.json says so: right outside the line it lies at the level, and all around moves along with it, eased out
over a way that grows with the difference (STEEP), old paving with it. A building right before the line or close
beside it leaves no room for that: the flight is not built. The number of risers changes within its uncertainty if
the rise asks for it."""
import os
import shapely as sh
from lib import *
import old
from solid import Solid
from stairs import RAIL, UP, Mould, Stair, recount, spread
sys.path.insert(1, str(HERE.parent))
import codec
os.environ.setdefault('GROUND25_THINGS', str(DATA/'inventory'))

BEND, FAR = .06, float(os.environ.get('GROUND25_FAR', 1.3))               # m: ground as built against the measured level
STEEP, FOLD, WIDE = .12, .3, 8.    # a bent end moves the ground around no steeper than STEEP, as far as WIDE m; steeper than FOLD before a building: not built
LOW, HIGH = .10, .20               # rise
APRON = .3
# finish 3 is plain: 48 (bark in a planter) looks like a wooden deck on a wide face. Asphalt: lib.ASPHALT
COVER = {'walk': (0x86, 0x83, 0x7c, 0), 'road': ASPHALT, 'gravel': (0x86, 0x7e, 0x70, 3), 'lawn': (0x4f, 0x5d, 0x33, 16), 'bed': (0x43, 0x35, 0x29, 3)}
SHRUB = (22, 15, 30, 24, 18)
LAID, STANDS = [], []              # for paving.py: the ground pieces cover() laid, and where steps and cheeks stand


class Faces(Mesh):
    """Mesh that may be empty"""

    def _hit(self, x, z, top):
        return super()._hit(x, z, top) if len(self.keep) else np.full(len(x), -1)


Mesh = old.Mesh = Faces            # old objects without any face near a stair, in this program only


class Land(Sod):
    """Ground of the area. y0 = as it came, y1 = with foot and top at their levels, y = under the steps lowered"""

    def __init__(self, work):
        self.x = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
        kind = np.fromfile(work/'finish.u8', 'u1').reshape(-1, 2)[:, 0]
        i = np.fromfile(work/'index.u32', '<u4').reshape(-1, 3).astype(int)
        k = kind[i[:, 0]]
        self.i, self.k, self.face, self.laid = i[k != 20], k[k != 20], np.flatnonzero(k != 20), []
        self.y0 = self.x[:, 1].copy()
        self.y1, self.y = self.y0.copy(), self.y0.copy()
        q = self.x[self.i]
        self.box = np.stack([q[:, :, 0].min(1), q[:, :, 2].min(1), q[:, :, 0].max(1), q[:, :, 2].max(1)], 1)
        # corners at one place belong together (borders of cells, kerb faces)
        key = np.round(self.x[:, [0, 2]]*1000).astype('i8')
        self.place = np.unique((key[:, 0]+2**24)*2**26+key[:, 1]+2**24, return_inverse=True)[1].ravel()
        self.order = np.argsort(self.place, kind='stable')
        self.start = np.r_[0, np.cumsum(np.bincount(self.place))]

    def near(self, b, pad=.5):
        q = self.box
        return np.flatnonzero((q[:, 2] > b[0]-pad) & (q[:, 0] < b[2]+pad) & (q[:, 3] > b[1]-pad) & (q[:, 1] < b[3]+pad))

    def tri(self, ids, y):
        t = self.x[self.i[ids]].copy()
        t[:, :, 1] = y[self.i[ids]]
        return t

    def twins(self, v):
        """v and all corners at the same places"""
        p = np.unique(self.place[v])
        return np.concatenate([self.order[self.start[a]:self.start[a+1]] for a in p]) if len(p) else np.empty(0, int)


class Objects(old.Old):
    """The old objects of the area: files are read when a stair needs them and keep their changes"""

    def __init__(self, public, box):
        self.public, self.f, self.placed, self.ground = Path(public), [], {}, None
        self.lists = codec.area([int(np.floor(v)) for v in box[:2]]+[int(np.ceil(v)) for v in box[2:]])
        self.all, self.houses, self.beds, self.plans = {}, {}, {}, None
        from things import Things
        try:
            self.things = Things()
        except (OSError, KeyError) as e:
            print('no inventory:', e)
            self.things = None

    def at(self, b, pad=1.5):
        self.f = []
        for r in self.lists['props']:
            q = r['box']
            if q[0] < b[2]+pad and q[2] > b[0]-pad and q[1] < b[3]+pad and q[3] > b[1]-pad:
                f = self.all.get(r['path'])
                if f is None:
                    file = codec.load(r['path'], self.public)
                    t = codec.Tile(file.raw)
                    p = t.xyz.astype('f8')
                    f = self.all[r['path']] = dict(path=r['path'], tier=r['tier'], file=file, t=t, p=p, y=p[:, 1].copy(), tag=t.rgba[:, 3], who=None)
                p = f['p']
                f['near'] = (p[:, 0] > b[0]-pad) & (p[:, 0] < b[2]+pad) & (p[:, 2] > b[1]-pad) & (p[:, 2] < b[3]+pad)
                if f['near'].any():
                    self.f.append(f)

    def buildings(self, g):
        """outlines of the buildings that reach into g, as one shape"""
        if self.plans is None:
            p = footprints()[0]
            p = p[~sh.is_empty(p)]
            self.plans = p, sh.STRtree(p)
        return sh.union_all(self.plans[0][self.plans[1].query(g, 'intersects')])

    def level_faces(self):
        """(file, triangles) of the faces that carry someone"""
        for f in self.f:
            if f['tier'] > 1:
                continue
            i = f['t'].index
            k = f['tag'][i[:, 0]]
            i = i[f['near'][i].any(1) & (((k & 15) < 7) | ((k & 15) == 11)) & ((k >> 4 & 3) == 0) & (k & 64 == 0)]
            q = f['p'][i]
            n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
            yield f, i[np.abs(n[:, 1]) > .7*np.linalg.norm(n, axis=1)+1e-9]

    def standing(self, P, tops):
        """pieces that stand in the free space of the steps: those that lie there wholly (or are loose) go, the
        others are named"""
        gone, stay = 0, {}
        inner = P.buffer(-.07)
        if self.things is None or inner.is_empty:
            return gone, stay
        for f in self.f:
            i = f['t'].index
            i = i[f['near'][i].any(1)]
            if not len(i):
                continue
            q = f['p'][i].copy()
            q[:, :, 1] = f['y'][i]
            m = np.clip(np.ceil(np.ptp(q, 1).max(1)/.15).astype(int), 1, 8)
            hit = np.zeros(len(i), bool)
            for n in np.unique(m):
                w = np.array([(a, b, n-a-b) for a in range(n+1) for b in range(n+1-a)])/n
                s = np.flatnonzero(m == n)
                p = np.einsum('wk,tkc->twc', w, q[s])
                ok = sh.contains_xy(inner, p[..., 0], p[..., 2])
                h = np.full(ok.shape, np.nan)
                h[ok] = p[..., 1][ok]-tops(p[..., 0][ok], p[..., 2][ok])
                hit[s] = ((h > .04) & (h < 2.)).any(1)
            if not hit.any():
                continue
            if f['who'] is None:
                f['who'] = self.things.of(f['path'])
            g, piece, _ = f['who']
            for a in np.unique(piece[i[hit, 0]]):
                c = np.flatnonzero(piece == a)
                k = int(g[c[0]])
                box = np.ptp(f['p'][c], 0)
                share = sh.contains_xy(P.buffer(.25), f['p'][c, 0], f['p'][c, 2]).mean()
                if share > .6 or k < 2 and (max(box[0], box[2]) < 1.2 or max(box[0], box[2]) < 3 and box[1] < .7):
                    f['y'][c] = f['p'][c, 1]-6
                    gone += 1
                elif k > 1 or box[1] > .5:
                    name = self.things.groups[k]
                    name = name.get('group') or ', '.join(map(str, (name.get('objects') or ['?'])[:2])) if k > 1 else 'loose piece'
                    stay[name] = stay.get(name, 0)+1
        return gone, stay

    def leftover(self, zone, ground):
        """old paving that stands above the new ground of the zone: small pieces go, large ones bend down there
        and, where they are loose paving, come up again around the zone no steeper than STEEP"""
        n = 0
        if self.things is None:
            return n
        for f in self.f:
            i = np.flatnonzero(f['near'] & (f['tag'] >> 4 & 3 == 0) & ((f['tag'] & 15) != 2) & ((f['tag'] & 15) != 1))
            i = i[sh.contains_xy(zone, f['p'][i, 0], f['p'][i, 2])]
            if not len(i):
                continue
            h = f['y'][i]-ground(f['p'][i, 0], f['p'][i, 2])
            i = i[(h > .05) & (h < 1.6)]
            if not len(i):
                continue
            if f['who'] is None:
                f['who'] = self.things.of(f['path'])
            piece = f['who'][1]
            for a in np.unique(piece[i]):
                c = np.flatnonzero(piece == a)
                box = np.ptp(f['p'][c], 0)
                if max(box[0], box[2]) < 4.5:
                    if box[1] > .7:
                        continue
                    f['y'][c] = f['p'][c, 1]-6
                else:
                    j = i[piece[i] == a]
                    f['y'][j] = np.minimum(f['y'][j], ground(f['p'][j, 0], f['p'][j, 2])-.02)
                    # what follows the ground corner by corner comes up again around the zone no steeper than STEEP: no cut face
                    j = c[f['near'][c] & (f['who'][0][c] <= 1) & (f['tag'][c] >> 4 & 3 == 0)]
                    d = sh.distance(zone, sh.points(f['p'][j, 0], f['p'][j, 2]))
                    j, d = j[(d > 0) & (d < 3.5)], d[(d > 0) & (d < 3.5)]
                    g = ground(f['p'][j, 0], f['p'][j, 2])+STEEP*d
                    j, g = (q[(f['y'][j]-g > .05) & (f['y'][j]-g < 1.6)] for q in (j, g))
                    f['y'][j] = g-.02
                n += 1
        return n

    def shells(self, P, tops):
        """m2 of building faces in the free space of the steps, by building"""
        out, b, inner = {}, P.bounds, P.buffer(-.12)
        for r in self.lists['buildings']:
            q = r['box']
            if inner.is_empty or not (q[0] < b[2] and q[2] > b[0] and q[1] < b[3] and q[3] > b[1]):
                continue
            t = self.houses.get(r['path'])
            if t is None:
                c = codec.Tile(codec.load(r['path'], self.public).raw)
                t = self.houses[r['path']] = c.xyz[c.index]+np.array(r['origin'])
            s = near(t, b)
            if not len(s):
                continue
            n = np.cross(t[s, 1]-t[s, 0], t[s, 2]-t[s, 0])
            area = np.linalg.norm(n, axis=1)/2
            m = np.clip(np.ceil(np.ptp(t[s], 1).max(1)/.25).astype(int), 1, 40)
            much = 0.
            for k in np.unique(m):
                w = np.array([(a, e, k-a-e) for a in range(k+1) for e in range(k+1-a)])/k
                z = np.flatnonzero(m == k)
                p = np.einsum('wk,tkc->twc', w, t[s[z]])
                ok = sh.contains_xy(inner, p[..., 0], p[..., 2])
                h = np.full(ok.shape, np.nan)
                h[ok] = p[..., 1][ok]-tops(p[..., 0][ok], p[..., 2][ok])
                much += float((((h > .05) & (h < 1.95)).mean(1)*area[z]).sum())
            if much > .15:
                out[r['code'] or r['name']] = round(much, 1)
        return out

    def rooted(self, P, dy=None):
        """placed plants of all kinds in the polygon go 6 m down, or move by dy(x, z, their height) with the ground they
        stand on (what went down before stays down); trees are only counted"""
        n = trees = 0
        new = lambda a, i: -6. if dy is None else np.where(a['d'][i] < -5, a['d'][i], a['d'][i]+dy(a['t'].xyz[i, 0], a['t'].xyz[i, 2], a['t'].xyz[i, 1]+a['d'][i]))
        b = P.bounds
        for r in self.lists['plants']:
            if r['name'] == 'trunks':
                continue
            q = r.get('box')
            if q and not (q[0] < b[2] and q[2] > b[0] and q[1] < b[3] and q[3] > b[1]):
                continue
            a = self.placed.get(r['path'])
            if a is None:
                f = codec.load(r['path'], self.public)
                t = codec.Plants(f.raw)
                a = self.placed[r['path']] = dict(file=f, t=t, d=np.zeros(t.n))
            i = np.flatnonzero(sh.contains_xy(P, a['t'].xyz[:, 0], a['t'].xyz[:, 2]))
            if r['kind'] == 'tree':
                trees += len(i)
            else:
                a['d'][i] = new(a, i)
                n += len(i)
        for r in self.lists['beds']:
            q = r['box']
            if not (q[0] < b[2] and q[2] > b[0] and q[1] < b[3] and q[3] > b[1]):
                continue
            a = self.beds.get(r['path'])
            if a is None:
                f = codec.load(r['path'], self.public)
                t = codec.Beds(f.raw, r['x0'], r['z0'])
                a = self.beds[r['path']] = dict(file=f, t=t, d=np.zeros(len(t.rows)))
            i = np.flatnonzero(sh.contains_xy(P, a['t'].xyz[:, 0], a['t'].xyz[:, 2]))
            a['d'][i] = new(a, i)
            n += len(i)
        return n, trees

    def save(self, target):
        self.f = list(self.all.values())
        n = super().save(target)
        for path, a in self.beds.items():
            if a['d'].any():
                (Path(target)/path).parent.mkdir(parents=True, exist_ok=True)
                codec.store(a['file'], a['t'].raised(a['d']), Path(target)/path)
                n += 1
        return n


def straight(t, y, most):
    """y along a line without the bumps of the ground: level or slightly tilted; for long lines it follows slowly"""
    ok = np.isfinite(y)
    if not ok.any():
        return np.full(len(t), np.nan)
    t, v = np.asarray(t, 'f8'), y[ok]
    if t[-1] > 15:
        s = np.exp(-((t[:, None]-t[ok][None])/4.)**2/2)
        return (s*np.clip(v, np.median(v)-.4, np.median(v)+.4)[None]).sum(1)/s.sum(1)
    a, b = np.polyfit(t[ok], v, 1) if ok.sum() > 2 else (0., v.mean())
    a = np.clip(a, -most, most)
    return np.median(v-a*t[ok])+a*t


def split_rise(F, L, parts, drop, ramp):
    """share of the whole height below and above every riser"""
    n, k = len(L), np.cumsum(parts)[:-1]
    mid = L.mean(1)
    if ramp:
        r = min(.14, .6*drop/n)
        s = (drop-n*r)/max(n-1, 1)
        low = np.arange(n)*(r+s)
        return low/drop, (low+r)/drop
    lev = F.get('part_levels')
    if lev and len(lev) == len(parts):
        a, tot = np.array(lev, 'f8'), lev[-1][1]-lev[0][0]
        part = np.diff(a, axis=1).ravel()/tot*drop
        land = (a[1:, 0]-a[:-1, 1])/tot*drop
        if (part/np.array(parts) > HIGH).any() or (part/np.array(parts) < LOW-.01).any() or (land < -.03).any():
            lev = None
    if not lev or len(lev) != len(parts):
        land = np.array([min(.01*np.linalg.norm(mid[i]-mid[i-1]), .04) for i in k])
        part = (drop-land.sum())*np.array(parts)/n
    low, y = [], 0.
    for j, m in enumerate(parts):
        low += [y+i*part[j]/m for i in range(m)]
        y += part[j]+(land[j] if j < len(land) else 0.)
    low = np.array(low)
    return low/drop, (low+np.repeat(part/np.array(parts), parts))/drop


def one(F, G, O, S, R, log, ways, plants, rng, others=()):
    """one stair; writes its row into log and returns it. others: where no paving may be laid, see cover()"""
    row = dict(id=F['id'], built=False)
    if F.get('keep'):
        row.update(kept=True, why='the model has this flight already, with its walls and rails: it stays')
        return row
    raw = [np.array(l, 'f8') for l in F['lines']]
    parts, n0 = list(F['parts']), len(raw)
    L, u = spread(raw)
    allp = np.concatenate([L.reshape(-1, 2)])
    b = [*allp.min(0), *allp.max(0)]
    ids = G.near(b, 4.)
    O.at(b, 3.)
    before = Mesh(G.tri(ids, G.y1))
    F3 = [np.zeros((0, 3, 3))]
    for f, i in O.level_faces():
        q = f['p'][i].copy()
        q[:, :, 1] = f['y'][i]
        F3.append(q)
    F3 = np.concatenate(F3)
    slabs = Mesh(F3) if len(F3) else None

    def surface(x, z):
        """what one walks on: ground, or paving up to .15 above it"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        y = before.hit(x, z)[1]
        if slabs is not None:
            h = slabs.hit(x, z, np.nan_to_num(y)+.15)[1]
            y = np.where(np.isfinite(h) & (h > y), h, y)
        return y
    width = float(np.linalg.norm(np.diff(L, axis=1), axis=2).sum(1).mean())
    along_ = lambda l: np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
    # levels at foot and top: along the line, right outside
    out, off = [], []
    for l, m, t in ((L[0], L[1] if n0 > 1 else None, F['levels'][0]), (L[-1], L[-2] if n0 > 1 else None, F['levels'][1])):
        if m is None:
            d = np.array(F['climb'])*(-1 if t == F['levels'][0] else 1)
            d = np.repeat([d], len(l), 0)
        else:
            d = np.repeat([(l-m).mean(0)], len(l), 0) if len(raw[0]) == 2 else l-m
            e = np.gradient(l, axis=0)                 # square to the line itself
            e = np.c_[e[:, 1], -e[:, 0]]
            d = e*np.sign((e*d).sum(1))[:, None]
        d = d/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        far = np.array([.12, .3, .5, .75])
        p = l[:, None]+d[:, None]*far[None, :, None]
        y = surface(p[..., 0].ravel(), p[..., 1].ravel()).reshape(p.shape[:2])
        q = np.nanmedian(y, 1) if len(l) else y
        go = np.nanmedian(np.gradient(y, far, axis=1), 1)
        q = q-np.clip(np.nan_to_num(go), -.06, .06)*np.median(far)              # up to the line itself
        have = straight(along_(l), q, .01 if width < 4 else .035)
        want = t+level(l[:, 0], l[:, 1])
        if np.isfinite(q).mean() < .3:                 # nothing to stand on there: the measured level
            have = np.full(len(l), float(np.median(want)))
            row.setdefault('no_ground', []).append('foot' if not out else 'top')
        out.append((have, want, d, float(np.clip(np.nanmedian(go), -.05, .05)) if np.isfinite(go).any() else 0.))
        off.append(float(np.nanmedian(have-want)) if np.isfinite(have).any() else np.nan)
    row['ground_off'] = [round(v, 3) for v in off]
    yF, yT, bend = out[0][0], out[1][0], [0., 0.]
    if max(abs(off[0]), abs(off[1])) > BEND:
        if max(abs(off[0]), abs(off[1])) > FAR:
            row['why'] = f'the ground lies {off[0]:+.2f} m at the foot and {off[1]:+.2f} m at the top off the measured levels (held?)'
            return row
        yF, yT = (np.full(len(u), float(np.median(q[1]))) if abs(o) > BEND else q[0] for q, o in zip(out, off))
        bend = [o if abs(o) > BEND else 0. for o in off]
        # all around a bent end moves along, eased out over a way that grows with the difference
        wide = [min(max(2.5, 1.875*abs(o)/STEEP), WIDE) if o else 0. for o in bend]
    drop = float(np.median(yT-yF))
    # number of risers
    tier = 'seat' in F['look']
    if not tier and not F.get('ramp'):
        fit = lambda n: drop/n
        rows_ = [n for n in range(max(n0-F['spare'], len(parts)), n0+F['spare']+1) if LOW <= fit(n) <= HIGH]
        if LOW+.02 <= fit(n0) <= HIGH-.01:
            n = n0
        elif rows_:
            good = [n for n in rows_ if LOW+.02 <= fit(n) <= HIGH-.01] or rows_
            n = min(good, key=lambda n: (abs(n-n0), abs(fit(n)-.16)))
        else:
            row['why'] = f'height {drop:.2f} m does not fit {n0} risers (+-{F["spare"]}): {drop/n0:.3f} m each'
            return row
        if n != n0:
            new = list(parts)
            while sum(new) != n:
                k = np.array(new)
                j = int(np.argmax(k)) if n < sum(new) else int(np.argmax(-k if len(set(new)) > 1 else k))
                new[j] += int(np.sign(n-sum(new)))
            L = recount(L, parts, new)
            parts = new
            row['risers_changed'] = [n0, n]
    n = len(L)
    lo, hi = split_rise(F, L, parts, drop, F.get('ramp'))
    low, high = yF[None]+lo[:, None]*(yT-yF)[None], yF[None]+hi[:, None]*(yT-yF)[None]
    d1 = out[1][2]
    end = L[-1]+d1*APRON
    pe = surface(end[:, 0]+d1[:, 0]*.1, end[:, 1]+d1[:, 1]*.1)-bend[1]
    last = np.where(np.isfinite(pe) & (np.abs(pe-yT) < .05), pe, yT)+.004
    look = next((l for l in F['look'] if l not in RAIL), 'concrete')
    st = Stair(L, u, parts, low, high, end, last, look, rng)
    P, core = st.polygon(), st.polygon(0., False)
    cap, tops = Mesh(st.under()), Mesh(st.tops())
    top_of = lambda x, z: tops.hit(x, z)[1]
    row.update(risers=n, parts=parts, rise=round(float((high-low).mean()), 3), width=round(width, 2), drop=round(drop, 2), size=F['size'])
    # the model has a flight here already: it stays
    if slabs is not None:
        X, Z = (a.ravel() for a in np.meshgrid(np.arange(b[0], b[2], .15), np.arange(b[1], b[3], .15)))
        m = sh.contains_xy(core, X, Z)
        X, Z = X[m], Z[m]
        if len(X):
            H = top_of(X, Z)
            old_ = slabs.hit(X, Z, np.nan_to_num(H, nan=300.)+.45)[1]
            m = np.abs(old_-H) < .4
            v_ = np.sort(old_[m])                      # flat levels with a jump between them; a slope is one wide level
            k_ = np.split(v_, np.flatnonzero(np.diff(v_) > .07)+1)
            steps = sum(len(q) > .04*len(X) and np.quantile(q, .95)-np.quantile(q, .05) < .06 for q in k_)
            if m.mean() > .6 and steps >= max(3, n-1):
                row.update(kept=True, why=f'the model has a flight here already ({steps} levels, {m.mean():.0%} of the area): it stays')
                return row
    # a building stays: one right before a bent end or close beside it leaves no room, the ground would stand as a trough or
    # a mound before its wall. A wall that the steps run along is not in the way
    if bend != [0., 0.]:
        stay = O.buildings(sh.MultiPoint(allp).buffer(max(wide)+1.))
        for o, l, q, r, name in zip(bend, (L[0], L[-1]), out, wide, ('foot', 'top')):
            if o and not stay.is_empty:
                way = [(a, sh.LineString([a, a+e*r]).intersection(stay)) for a, e in zip(l, q[2]) if e@e > .5]
                room = float(np.median([r if g.is_empty else sh.distance(sh.Point(a), g) for a, g in way])) if way else r
                beside = sh.distance(stay, sh.points(l))
                if beside.min() > .6:
                    room = min(room, float(np.median(beside)))
                if 1.875*abs(o) > FOLD*max(room, .1):
                    row['why'] = f'the ground lies {o:+.2f} m off the measured level at the {name} and a building stands {room:.1f} m from it: no room to ease that out'
                    return row
        O.at(b, max(wide)+1.5)
    # what stands in the way
    row['in_building'] = O.shells(P, top_of)
    row['pieces_removed'], row['in_the_way'] = O.standing(P, top_of)
    row['plants_removed'], row['trees'] = O.rooted(P.buffer(.04))
    # ---- the ground: right outside foot and top it lies at their level, eased out over 2.5 m (.8 m where it nearly does);
    #      where it was off, all around moved along before
    v = np.unique(G.i[ids])
    v = G.twins(v)
    x, z = G.x[v, 0], G.x[v, 2]
    Q = sh.points(x, z)
    free = ~sh.contains_xy(core, x, z)
    was_y1 = G.y1.copy()
    if bend != [0., 0.]:
        long = max(float(np.linalg.norm(L[-1].mean(0)-L[0].mean(0))), .6)
        rest = sh.union_all(list(others))
        away = lambda g, a: np.full(len(a), 99.) if g.is_empty else sh.distance(g, a)

        def along(x, z, y):
            """where corners end that lie all around: each moves by what it is off itself, never by more than the line is.
            Not behind the line along the steps, not under them, not at a building, not where other steps stand"""
            y = np.array(y, 'f8')
            if not len(y):
                return y
            c, A = np.c_[x, z], sh.points(x, z)
            keep = smooth(away(stay, A)/2.5)*smooth(away(rest, A)/2.5)*~sh.contains_xy(core, x, z)
            for o, l, q, lev, r in zip(bend, (L[0], L[-1]), out, (yF, yT), wide):
                if o:
                    k = np.argmin(((c[:, None]-l[None])**2).sum(2), 1)
                    front = ((c-l[k])*q[2][k]).sum(1)
                    s = (1-smooth(sh.distance(sh.LineString(l), A)/r))*(1-smooth(-front/long))*keep
                    y -= np.clip(y-lev[k], min(o, 0.), max(o, 0.))*s
            return y
        a = G.twins(np.unique(G.i[G.near(b, max(wide))]))
        a = a[G.y[a] > G.y1[a]-.012]                   # other steps laid their pieces on the rest
        G.y1[a] = along(G.x[a, 0], G.x[a, 2], G.y1[a])
        a = np.setdiff1d(a, v)                         # corners farther out than the rest of this work looks
        G.y[a] = np.where(G.y[a] < was_y1[a]-1e-6, np.minimum(G.y[a], G.y1[a]), G.y1[a])
    for o, l, q, y in zip(bend, (L[0], L[-1]), out, (yF, yT)):
        reach = 2.5 if o else .8
        k = np.argmin(((np.c_[x, z][:, None]-l[None])**2).sum(2), 1)
        front = ((np.c_[x, z]-l[k])*q[2][k]).sum(1)
        far = sh.distance(sh.LineString(l), Q)
        m = (front > -.02) & (far < 2.6) & free
        beside = np.sqrt(np.maximum(far**2-np.maximum(front, 0)**2, 0))
        s = (1-smooth(front[m]/reach))*(1-smooth(beside[m]/1.2))
        G.y1[v[m]] += (y[k[m]]+(0. if o else q[3])*front[m]-G.y1[v[m]])*s
    strips(G, ids, core, [(L[0], out[0][2], yF), (end, out[1][2], last)], v)
    G.y[v] = np.where(G.y[v] < was_y1[v]-1e-6, np.minimum(G.y[v], G.y1[v]), G.y1[v])
    if bend != [0., 0.]:
        row['ground_bent'] = [round(-o, 2) for o in bend]
        row['eased_over'] = [round(r, 1) for r in wide]
        # old paving that lay on the ground and the plants move along like its corners, so nothing is cut beside the flight
        O.ground = G.tri(G.near(b, max(wide)+2.), G.y0)
        O.shift(sh.box(*b).buffer(max(wide)+1.), lambda x, z, y: along(x, z, y)-y, own=True)
        O.rooted(sh.box(*b).buffer(max(wide)+1.).difference(sh.union_all([P, rest]).buffer(.1)), lambda x, z, y: along(x, z, y)-y)
        zone = sh.union_all([sh.make_valid(sh.Polygon(np.r_[l+q[2]*.02, (l+q[2]*1.3)[::-1]])) for o, l, q in zip(bend, (L[0], end), out) if o])
        level_ = Mesh(G.tri(ids, G.y1))
        row['paving_removed'] = O.leftover(zone, lambda x, z: np.nan_to_num(level_.hit(x, z)[1], nan=1e3))
    # ---- under the steps
    inside = sh.dwithin(P, Q, .03)
    lim = cap.hit(x, z)[1]
    lim = np.where(np.isfinite(lim), lim, np.interp(sh.distance(sh.LineString(L[0]), Q), [0, .2], [yF.min()-.01, yF.min()-.01]))
    own = {a: j for j, a in enumerate(v)}
    m = inside & (G.y[v] > lim)
    G.y[v[m]] = lim[m]
    # ground that runs from before the foot under the steps stays flat, so that it does not cover the first riser
    T = G.i[ids]
    isin = np.zeros(len(G.y), bool)
    isin[v[inside]] = True
    cut = ids[sh.intersects(sh.polygons(G.x[T][:, :, [0, 2]]), sh.LineString(L[0]))]
    w = G.twins(np.unique(G.i[cut][isin[G.i[cut]]]))
    if len(w):
        k = np.argmin(((G.x[w][:, None, [0, 2]]-L[0][None])**2).sum(2), 1)
        G.y[w] = np.minimum(G.y[w], yF[k]-.012)
    # nothing may look through the treads
    bb = P.bounds
    step = max(.08, np.sqrt(P.area/12000))
    X, Z = (a.ravel() for a in np.meshgrid(np.arange(bb[0], bb[2], step), np.arange(bb[1], bb[3], step)))
    m = sh.contains_xy(P.buffer(-.012), X, Z)
    X, Z = X[m], Z[m]
    H = top_of(X, Z)
    m = np.isfinite(H)
    X, Z, H = X[m], Z[m], H[m]
    for turn in range(14):
        t, h = Mesh(G.tri(ids, G.y)).hit(X, Z)
        over = np.where(t >= 0, h-H+.004, -1)
        bad = np.flatnonzero(over > 0)
        if not len(bad):
            break
        tb = t[bad]
        W = weights(G.x[G.i[ids[tb]]][:, :, [0, 2]], X[bad], Z[bad])
        I = isin[G.i[ids[tb]]]
        s = (W*I).sum(1)
        alone = s < .04                                # no corner of it lies under the steps
        need = np.where(alone, over[bad], over[bad]/np.maximum(s, .04))+.006
        for f in np.unique(tb):
            j = tb == f
            c = G.i[ids[f]]
            if alone[j].all() or turn > 9:
                G.y[G.twins(c)] -= min(need[j].max(), 1.)
            else:
                G.y[G.twins(c[isin[c]])] -= min(need[j][~alone[j]].max(), 2.5)
    row['ground_through'] = [int((over > 0).sum()), len(X)]
    # ---- old paving goes below the steps, however high it lay
    row['paving_removed'] = row.get('paving_removed', 0)+O.leftover(P.buffer(-.03), lambda x, z: np.nan_to_num(cap.hit(x, z)[1], nan=1e3))
    down = lambda x, z: np.where(np.isfinite(q := cap.hit(x, z)[1]), q-.01, yF.min()-.02)
    O.cap(P.buffer(.02), down, moss=P.buffer(.05))
    row['paving_through'] = O.through(X, Z, H, P, 1.)
    # ---- what sank beside the steps gets a cover at its old level
    row['covered_m2'], row['taken'] = cover(G, ids, O, P, S, st, yF, yT, [q[2] for q in out], others)
    # ---- the steps
    st.build(S)
    now = Mesh(G.tri(ids, G.y))
    floor = lambda x, z: np.nan_to_num(np.fmin(now.hit(x, z)[1], before.hit(x, z)[1]), nan=float(yF.min())-.3)
    bases = [0., 0.]
    for s in (0, 1):
        a = F['sides'][s]
        st.skirt(S, s, floor)
        if a['kind'] == 'cheek':
            st.cheek(S, s, a['thick'], a['over'], floor, a.get('white'))
            bases[s] = a['over']
        elif a['kind'] == 'kerb':
            st.cheek(S, s, .13, .05, floor)
    cheeks = [(s, a['thick'] if a['kind'] == 'cheek' else .13) for s, a in enumerate(F['sides']) if a['kind'] in ('cheek', 'kerb')]
    STANDS.append(sh.union_all([P]+[sh.make_valid(sh.Polygon(np.r_[st.edge_line(s, -.015)[0], st.edge_line(s, t-.015)[0][::-1]])) for s, t in cheeks]))
    # ---- hand rails: as described, else beside a drop on 5 risers and more
    rails = [min(max(t, 0.), 1.) for t in F['rails']]
    if n >= 5 and not tier:
        for s in (0, 1):
            if float(s) in rails or F['sides'][s]['kind'] in ('building', 'wall') or bases[s] >= .4:
                continue
            o = st.edge_line(s, F['sides'][s].get('thick', 0.)+.4, 0.)
            g = Mesh(G.tri(ids, G.y1)).hit(o[0][:, 0], o[0][:, 1])[1]
            if np.nanmean((o[1]-g) > .5) > .4:
                rails.append(float(s))
                row.setdefault('rail_at_drop', []).append('left' if s == 0 else 'right')
    colour = RAIL[next((l for l in F['look'] if l in RAIL), '')]
    for t in rails:
        s = 0 if t < .5 else 1
        edge = t in (0., 1.)
        thick = F['sides'][s].get('thick', 0.) if edge else 0.
        st.rail(R, t, colour, base=bases[s] if edge else 0., out=(thick/2 if thick else -.08 if width > 1.5 else .05) if edge else 0., height=.9, two='drop' in F)
    row['rails'] = rails
    # ---- shrubs where earth was laid again beside a planted side
    row['id_box'] = [round(v, 1) for v in bb]
    mid = np.interp(.5, u, np.arange(len(u)))
    at = lambda l, y: [round(float(np.interp(mid, np.arange(len(u)), a)), 3) for a in (l[:, 0], l[:, 1], y)]
    row.update(built=True, foot=at(L[0], yF), top=at(L[-1], yT))
    # ---- the way of a walker, between the rails
    free_ = [t for t in np.linspace(.3/width, 1-.3/width, 41) if width > .6 and all(abs(r-t)*width > .36 for r in rails)] or [.5]
    lanes = {min(free_, key=lambda t: abs(t-w)): name for w, name in ((.5-.45/width, 'left'), (.5+.45/width, 'right'), (.5, 'middle'))}
    for t, name in lanes.items():
        p = [st.at(i, t) for i in range(n)]
        d0 = out[0][2][len(u)//2]
        q = [p[0]+d0*1.3, *p, p[-1]+d1[len(u)//2]*1.3]
        ways.append(dict(name=f"{F['id']}{' part %d' % F['part'] if 'part' in F else ''} {name}", pts=np.round(q, 3).tolist(), y0=float(np.median(yF)), y1=float(np.median(yT))))
    row['stair'] = st
    row['bases'] = (ids, X, Z)
    return row


def strips(G, ids, core, lines, v, reach=.45):
    """corners of the ground move until its triangles lie at the given height on a strip right outside each line.
    Corners under the steps do not count: cover() and the flat start of the ground see to their part"""
    box = G.x[v][:, [0, 2]]
    held = np.zeros(len(G.y1), bool)
    held[v] = sh.contains_xy(core.buffer(-.01), box[:, 0], box[:, 1])
    first = G.y1.copy()
    for l, d, y in lines:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
        t = np.linspace(0, s[-1], max(int(s[-1]/.35), 4)+1)
        q = np.stack([np.interp(t, s, l[:, k]) for k in (0, 1)], 1)
        e = np.stack([np.interp(t, s, d[:, k]) for k in (0, 1)], 1)
        want = np.interp(t, s, y)
        far = np.array([.03, .2, reach])
        x, z = (np.concatenate([q[:, k]+e[:, k]*f for f in far]) for k in (0, 1))
        want = np.tile(want, len(far))
        f = Mesh(G.tri(ids, G.y1)).hit(x, z)[0]
        ok = f >= 0
        x, z, want, c = x[ok], z[ok], want[ok], G.i[ids[f[ok]]]
        if not len(x):
            continue
        W = weights(G.x[c][:, :, [0, 2]], x, z)
        I = held[c]
        move = np.where(I, 0., W)
        size = (move**2).sum(1)
        place = G.place[c]
        for turn in range(40):
            r = want-(np.where(I, want[:, None], G.y1[c])*W).sum(1)
            if np.abs(r[size > .01]).max(initial=0) < .006:
                break
            g = np.where(size > .01, r/np.maximum(size, .05), 0.)[:, None]*move
            u, j = np.unique(place, return_inverse=True)
            a = np.bincount(j.ravel(), (g*(move > 1e-6)).ravel())/np.maximum(np.bincount(j.ravel(), (move > 1e-6).ravel()), 1)
            for n, h in zip(u, a):
                if abs(h) > 1e-4:
                    G.y1[G.order[G.start[n]:G.start[n+1]]] += h
        w = np.flatnonzero(np.abs(G.y1[v]-first[v]) > .25)
        G.y1[v[w]] = first[v[w]]+np.clip(G.y1[v[w]]-first[v[w]], -.25, .25)


def weights(q, x, z):
    a, b, c = q[:, 0], q[:, 1], q[:, 2]
    det = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    v = ((x-a[:, 0])*(c[:, 1]-a[:, 1])-(z-a[:, 1])*(c[:, 0]-a[:, 0]))/det
    w = ((z-a[:, 1])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 1]-a[:, 1]))/det
    return np.clip(np.stack([1-v-w, v, w], 1), 0, 1)


def cover(G, ids, O, P, S, st, yF, yT, ways_out, others=()):
    """triangles of the ground that sank outside the steps: the part outside is laid again at its old level. Old
    paving on it is not laid here: paving.py lets it follow what is laid, once flights and walls are done. A corner
    that lies under the steps counts with the level of the foot, of the top, or at the sides with that of the nosings.
    Where the ground does not meet foot or top although its corners were moved (few large triangles), it goes down
    there and the pieces laid on it run up to the line. others: footprints of the other stairs and what was laid
    before their foot and top; nothing is laid over them. Returns m2 by kind, and what the stairs after this one
    leave free"""
    out, mine = {}, [P.buffer(-.004)]
    hole = sh.union_all([*mine, *others])
    nose = Mesh(st.under(-.1))
    inner = P.buffer(.03)
    v = np.unique(G.i[ids])
    flat = G.x[v][:, [0, 2]]
    beneath = np.zeros(len(G.y), bool)
    beneath[v] = sh.contains_xy(inner, flat[:, 0], flat[:, 1])
    ends = []                                          # line, way out, level, what is missing to it
    for l, e, y in ((st.L[0], ways_out[0], np.asarray(yF)-.003), (st.end, ways_out[1], st.last-.004)):
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
        t = np.linspace(0, s[-1], max(int(s[-1]/.3), 3)+1)
        put = lambda a: np.stack([np.interp(t, s, a[:, k]) for k in (0, 1)], 1)
        ends.append([put(l), put(e), np.interp(t, s, y)])
    seen = G.y1.copy()                                 # corners under the steps at the level of the nearer end
    u = v[beneath[v]]
    if len(u):
        q = G.x[u][:, [0, 2]]
        g = [((q[:, None]-l[None])**2).sum(2) for l, _, _ in ends]
        k = [a.argmin(1) for a in g]
        seen[u] = np.where(g[0].min(1) < g[1].min(1), ends[0][2][k[0]], ends[1][2][k[1]])
    M = Mesh(G.tri(ids, seen))
    forced = np.zeros(len(ids), bool)
    corners = sh.polygons(G.x[G.i[ids]][:, :, [0, 2]])
    for q in ends:
        l, e, y = q
        off = np.zeros(len(l))
        for f in (.03, .25):
            h = M.hit(l[:, 0]+e[:, 0]*f, l[:, 1]+e[:, 1]*f)[1]
            r = np.nan_to_num(y-h)
            off = np.where(np.abs(r) > np.abs(off), r, off)
        off[np.abs(off) < .02] = 0
        q.append(np.clip(off, -1.5, 1.5))
        q.append(float(np.clip(8*np.abs(off).max(), .4, 3.)))          # over this way the pieces reach the ground
        if off.any():
            w = sh.multipoints(l+e*.1).buffer(q[4])
            m = sh.intersects(corners, w) & np.isin(G.k[ids], list(KIND))
            forced |= m
            c = G.twins(np.unique(G.i[ids[m]]))
            G.y[c] = np.minimum(G.y[c], G.y1[c]-np.maximum(-off.min(), 0)-.02)
    near_ = sh.MultiPoint(np.concatenate([q[0] for q in ends])).buffer(.6)
    fronts, aprons = [], []                            # an apron as wide as the steps: its corners get the level of the line
    for l, e, _, _, way in ends:
        aprons.append(sh.make_valid(sh.Polygon(np.r_[l, (l+e*way)[::-1]])))
        d0, d1 = (l[0]-l[-1])/max(np.linalg.norm(l[0]-l[-1]), 1e-6)*3, (l[-1]-l[0])/max(np.linalg.norm(l[-1]-l[0]), 1e-6)*3
        a = np.r_[[l[0]+d0], l, [l[-1]+d1]]
        fronts.append(sh.make_valid(sh.Polygon(np.r_[a, (a+np.r_[e[:1], e, e[-1:]]*6)[::-1]])))
    fronts[1] = fronts[1].difference(fronts[0])
    both = sh.union_all(fronts+aprons)
    aprons[1] = aprons[1].difference(aprons[0])
    fronts = [*aprons, *[z.difference(sh.union_all(aprons)) for z in fronts]]
    for z in (*fronts, both):
        sh.prepare(z)
    small = dict(bed=.10, lawn=.07, gravel=.05, walk=.025, road=.02)

    def rise(w, base):
        """what a piece at height base gains towards foot and top: right at the line it has the level of the line"""
        h = np.zeros(len(w))
        for l, e, y, off, way in ends:
            k = ((w[:, None]-l[None])**2).sum(2).argmin(1)
            front = ((w-l[k])*e[k]).sum(1)
            beside = np.sqrt(np.maximum(((w-l[k])**2).sum(1)-front**2, 0))
            if (front > -.05).any():
                h += np.where(front > -.05, np.clip(y[k]-base, -1.5, 1.5)*(1-smooth(np.maximum(front, 0)/way))*(1-smooth(beside/(.7*way))), 0)
        return h

    def slabs(g, e, up, size):
        """a flat piece in the slabs of the ground around it, joints between them"""
        for w, col, down in slab_pieces(g, size):
            y = np.c_[w, np.ones(len(w))]@e
            S.fan(np.c_[w[:, 0], y+rise(w, y)+up-down, w[:, 1]], col)

    def mottled(g, e, up, col, size=.55):
        """earth and lawn: light and dark patches, softly changing. Asphalt: the same pieces in its one colour"""
        b = np.floor(np.array(g.bounds)/size).astype(int)
        for i in range(b[0], b[2]+1):
            for j in range(b[1], b[3]+1):
                for a in sh.get_parts(g.intersection(sh.box(i*size, j*size, (i+1)*size, (j+1)*size))):
                    if a.geom_type != 'Polygon' or a.area < .0008:
                        continue
                    w = sh.get_coordinates(a.exterior)[:-1]
                    y = np.c_[w, np.ones(len(w))]@e
                    q = np.c_[w[:, 0], y+rise(w, y)+up, w[:, 1]]
                    if col[3] == ASPHALT[3]:
                        S.loose([q[[0, k, k+1]] for k in range(1, len(q)-1)], col)
                        continue
                    n = np.sin(2.1*w[:, 0]+1.7*np.sin(1.3*w[:, 1]))*np.sin(1.9*w[:, 1]+1.3*np.sin(1.7*w[:, 0]))+.6*np.sin(6.3*w[:, 0]+4.*w[:, 1])*np.sin(5.1*w[:, 1]-3.7*w[:, 0])
                    for k in range(1, len(q)-1):
                        S.face(q[[0, k, k+1]], UP, col, 1+.17*n[[0, k, k+1]])

    def sod(g, e):
        """a piece of lawn or earth for the ground itself, as triangles: small only where it rises to foot or top"""
        w = sh.get_coordinates(g.segmentize(.3))
        fine = np.abs(rise(w, np.c_[w, np.ones(len(w))]@e)).max() > .004
        b, out = np.floor(np.array(g.bounds)/.55).astype(int), []
        for a in [g] if not fine else [a for i in range(b[0], b[2]+1) for j in range(b[1], b[3]+1) for a in sh.get_parts(g.intersection(sh.box(i*.55, j*.55, (i+1)*.55, (j+1)*.55)))]:
            if a.geom_type == 'Polygon' and a.area > .0008:
                w = sh.get_coordinates(a.exterior)[:-1]
                y = np.c_[w, np.ones(len(w))]@e
                q = np.c_[w[:, 0], y+rise(w, y), w[:, 1]]
                out += [q[[0, k, k+1]] for k in range(1, len(q)-1)]
        return out

    def lay(tri, now, under, col, name, up, size=0, force=False):
        """tri: corners at the old level; now: their heights; under: corners below the steps"""
        g = sh.make_valid(sh.Polygon(tri[:, [0, 2]])).difference(hole)
        a = np.c_[tri[:, [0, 2]], np.ones(3)]
        if abs(np.linalg.det(a)) < 1e-6:
            return
        s = np.linalg.solve(a, now)
        # what lies before the foot or behind the top has another level than what lies beside the steps
        g = [g.intersection(z) for z in fronts]+[g.difference(both)] if g.intersects(both) else [g]
        for apron, p in [(len(g) > 1 and j < 2, p) for j, q in enumerate(g) for p in sh.get_parts(sh.make_valid(q))]:
            if p.geom_type != 'Polygon' or p.area < .003:
                continue
            old_ = tri[:, 1].copy()
            if under.any():
                c = np.array(p.representative_point().coords[0])
                front = [float((c-l[k])@e[k]) for l, e, *_ in ends for k in [int(((l-c)**2).sum(1).argmin())]]
                if max(front) <= 0:                    # beside the steps: up to the nosings at most
                    h = nose.hit(tri[under, 0], tri[under, 2])[1]
                    old_[under] = np.fmin(old_[under], np.where(np.isfinite(h), h, old_[under]))
                else:
                    old_[under] = under_level[under]
            e = np.linalg.solve(a, old_)
            if size:
                w = sh.get_coordinates(p.segmentize(.6))
                r = np.c_[w, np.ones(len(w))]
                if max(r@(e-s)+rise(w, r@e)) >= (.012 if near_.intersects(p) else small.get(name, .02)):
                    slabs(p, e, up, size)
                    mine.extend([p]*apron)
                    out[name] = round(out.get(name, 0.)+p.area, 2)
                continue
            if force:
                p = p.segmentize(.45)
            for h in sh.get_parts(sh.constrained_delaunay_triangles(p)) if len(p.exterior.coords) > 4 or len(p.interiors) else [p]:
                w = sh.get_coordinates(h.exterior)[:3]
                r = np.c_[w, np.ones(3)]
                more = rise(w, r@e)
                if max(r@(e-s)+more) < (.012 if near_.intersects(h) else small.get(name, .02)):
                    continue
                if name in ('lawn', 'bed'):            # grass and earth: the page lays them into the ground, see lib.Sod
                    G.sod(parent, sod(h, e))
                    mine.extend([h]*apron)
                    out[name] = round(out.get(name, 0.)+h.area, 2)
                    continue
                if name in ('road', 'gravel'):
                    mottled(h, e, up, col)
                elif not col[3] >> 4 & 3:
                    S.fan(np.c_[r[:, 0], r@e+more+up, r[:, 1]], col)
                else:                    # nobody can stand on a planting finish: earth right below carries
                    S.fan(np.c_[r[:, 0], r@e+more+up-.012, r[:, 1]], (*col[:3], 4))
                    mottled(h, e, up, col)
                mine.extend([h]*apron)
                out[name] = round(out.get(name, 0.)+h.area, 2)
    d = (G.y1-G.y)[G.i[ids]].max(1)
    touch = sh.intersects(corners, P)
    m = (d > .012) | touch | forced
    first = len(S.p)
    for t, f in zip(ids[m], forced[m]):
        name = KIND.get(int(G.k[t]))
        if name:
            under_level, parent = seen[G.i[t]], t
            lay(G.tri([t], G.y1)[0], G.y[G.i[t]], beneath[G.i[t]], COVER[name], name, .003, SLAB.get(int(G.k[t]), 0), f)
    if len(S.p) > first:
        LAID.append(triangles(S, first))
    return out, sh.union_all(mine)


def meet(st, G, ids, S_tri, row):
    """gap between the steps and what lies right before the foot and behind the top, all pieces laid"""
    M = Mesh(np.concatenate([G.tri(ids, G.y), S_tri]))
    out = []
    for l, d, y in ((st.L[0], -st.ahead[0], st.low[0]), (st.end, st.ahead[-1], st.last)):
        e = d/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        k = slice(1, -1) if len(l) > 3 else slice(None)
        q = (l+e*.06)[k]
        h = M.hit(q[:, 0], q[:, 1], y[k]+.25)[1]
        out.append([round(float(np.nanmedian(h-y[k])), 3), round(float(np.nanmax(np.abs(h-y[k]))), 3)] if np.isfinite(h).any() else None)
    row['meets'] = dict(foot=out[0], top=out[1])


def pack(S, tier, column, work, tiles, name):
    """one file per block of 128 m"""
    if not S.m:
        return
    p, c, n, i = S.arrays()
    m = p[i].mean(1)
    block = np.floor(m[:, 0]/128).astype(int)*1000+np.floor(m[:, 2]/128).astype(int)
    for a, q in enumerate(np.unique(block)):
        t = i[block == q]
        v, j = np.unique(t, return_inverse=True)
        f = f'{name}{a}'
        p[v].tofile(work/f'{f}.p.f32'), c[v].tofile(work/f'{f}.c.u8'), n[v].tofile(work/f'{f}.n.i8'), j.reshape(-1, 3).astype('<u4').tofile(work/f'{f}.i.u32')
        lo, hi = p[v].min(0), p[v].max(0)
        tiles.append(dict(name=f, key=[tier, column, a], box=[int(np.floor(lo[0])), int(np.floor(lo[2])), int(np.ceil(hi[0])), int(np.ceil(hi[2]))], span=float(hi[1]-lo[1]), corners=len(v), triangles=len(t)))


def apart(F):
    """groups with a long walk between them are stairs of their own"""
    if not F.get('apart'):
        return [F]
    k, out = np.r_[0, np.cumsum(F['parts'])], []
    for j, (a, b) in enumerate(zip(k[:-1], k[1:])):
        q = {**F, 'lines': F['lines'][a:b], 'parts': [int(b-a)], 'levels': F['part_levels'][j], 'part': j+1}
        q.pop('part_levels')
        out.append(q)
    return out


def footprint(lines):
    L = [np.array(l, 'f8')[:, :2] for l in lines]
    return sh.union_all([sh.make_valid(sh.Polygon(np.r_[a, b[::-1]])) for a, b in zip(L[:-1], L[1:])]).buffer(-.004)


def main():
    area, work, public, over, *only = sys.argv[1:]
    work, only = Path(work), only or LOCAL.get('only')
    spec = json.loads((HERE/'places'/f'{area}.json').read_text(encoding='utf8'))
    left = {q['id'] for q in measured() if q.get('left_out')}
    todo = [f for f in spec['flights'] if (not only or set(only) & {*f['ids'], f['id'], f['place']}) and not left & {*f['ids'], f['id']}]
    G = Land(work)
    pts = np.concatenate([np.array(l) for f in todo for l in f['lines']])
    O = Objects(public, [*(pts.min(0)-WIDE-4), *(pts.max(0)+WIDE+4)])
    S, R, log, ways, plants, tiles = Mould(), Mould(), [], [], [], []
    alone = [q for F in todo for q in apart(F)]
    taken = [sh.Point() if q.get('keep') else footprint(q['lines']) for q in alone]
    for F in todo:
        for q in apart(F):
            i = len(log)
            rng = np.random.default_rng(abs(int(1000*q['lines'][0][0][0]))+int(abs(1000*q['lines'][0][0][1])))
            a, b = len(S.p), len(G.sods())
            try:
                row = one(q, G, O, S, R, log, ways, plants, rng, taken[:i]+taken[i+1:])
            except Exception as e:                    # one bad record must not stop the area
                import traceback
                traceback.print_exc()
                row = dict(id=q['id'], built=False, why='error: '+repr(e)[:160])
            st, extra, taken[i] = row.pop('stair', None), row.pop('bases', None), row.pop('taken', sh.Point())
            if st is not None:
                new = np.concatenate([triangles(S, a), G.sods(b)])
                meet(st, G, extra[0], new, row)
            row['place'] = q['place']
            if 'part' in q:
                row['part'] = q['part']
            log.append(row)
    for F in todo:                                    # another id of the same stair has its walk too
        for i in F['ids']:
            if i != F['id']:
                ways += [{**w, 'name': i+w['name'][len(F['id']):]} for w in ways if w['name'].startswith(F['id']+' ') and w['name'].endswith('middle')]
    pack(S, 0, 900+'ABCDEFGH'.index(area), work, tiles, f'f{area}s')
    pack(R, 1, 900+'ABCDEFGH'.index(area), work, tiles, f'f{area}r')
    G.y.astype('<f4').tofile(work/'y.f32')
    G.save_sods(work)
    np.zeros(3*len(G.y), 'i1').tofile(work/'ns.i8')
    np.zeros(len(G.y), 'u1').tofile(work/'flat.u8')
    np.concatenate([np.zeros((0, 3, 3)), *LAID]).astype('<f4').tofile(work/'laid-flights.f32')
    (work/'stands-flights.json').write_text(json.dumps([g.wkb_hex for g in STANDS]))
    n = O.save(over)
    (work/'new.json').write_text(json.dumps(dict(tiles=tiles, plants=plants)))
    (work/'walk.json').write_text(json.dumps(dict(lines=ways, walls=[])))
    rows_ = []
    for r in log:                                     # one row per id
        F = next(f for f in todo if f['id'] == r['id'])
        rows_ += [{**r, 'id': i, **({'same_as': r['id']} if i != r['id'] else {})} for i in F['ids']]
    (work/'log.json').write_text(json.dumps(rows_, indent=1, default=lambda o: np.asarray(o).tolist()))
    for r in log:
        print(json.dumps({k: v for k, v in r.items() if v not in ({}, [], 0, None) and k not in ('foot', 'top', 'size', 'id_box')}, default=lambda o: np.asarray(o).tolist()))
    print(area, sum(r['built'] for r in log), 'of', len(log), 'stairs built;', n, 'old files changed;', sum(t['triangles'] for t in tiles), 'triangles in', len(tiles), 'files')


def triangles(S, a):
    """triangles of the faces made since number a"""
    base = sum(len(p) for p in S.p[:a])
    p = np.concatenate(S.p[a:])
    return p[np.concatenate([i for i in S.i[a:]])-base]


if __name__ == '__main__':
    main()
