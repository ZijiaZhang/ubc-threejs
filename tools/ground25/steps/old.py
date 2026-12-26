"""Objects that stand where new steps or walls come: paving goes below the steps, plants and
stones on a bank rise with the earth behind a wall, replaced flights go under the ground.
Only heights change; number and order of corners and triangles stay."""
import gzip
import shapely as sh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from lib import *
sys.path.insert(1, str(HERE.parent))
import codec


class Old:
    def __init__(self, public, box, ground):
        self.public, self.f, self.placed, self.ground = Path(public), [], {}, ground
        x0, z0, x1, z1 = box
        for r in codec.area((int(x0)-1, int(z0)-1, int(x1)+2, int(z1)+2))['props']:
            file = codec.load(r['path'], self.public)
            t = codec.Tile(file.raw)
            p = t.xyz.astype('f8')
            near_ = (p[:, 0] > x0-3) & (p[:, 0] < x1+3) & (p[:, 2] > z0-3) & (p[:, 2] < z1+3)
            if near_.any():
                self.f.append(dict(path=r['path'], tier=r['tier'], file=file, t=t, p=p, y=p[:, 1].copy(), tag=t.rgba[:, 3], near=near_))

    def faces(self):
        """level faces that carry someone, tiers 0 and 1, and their colours"""
        out, ink = [], []
        for f in self.f:
            if f['tier'] > 1:
                continue
            i = f['t'].index
            k = (f['tag'][i[:, 0]] & 15 < 7) | (f['tag'][i[:, 0]] & 15 == 11)
            i = i[f['near'][i].all(1) & k & (f['tag'][i[:, 0]] >> 4 & 3 == 0)]
            q = f['p'][i]
            q[:, :, 1] = f['y'][i]
            n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
            k = np.abs(n[:, 1]) > .7*np.linalg.norm(n, axis=1)+1e-9
            out.append(q[k])
            ink.append(f['t'].rgba[i[k, 0]])
        return (np.concatenate(out), np.concatenate(ink)) if out else (np.zeros((0, 3, 3)), np.zeros((0, 4), 'u1'))

    def cap(self, polygon, limit, reach=.5, leaves=.2, moss=None):
        """nothing near the ground stays above limit(x, z) inside the polygon: paving up to
        reach above it goes down, low leaves up to leaves. moss: polygon for sheets of moss
        between stones (tag 8), taken by whole triangles"""
        n = 0
        for f in self.f:
            i = np.flatnonzero(f['near'])
            i = i[sh.intersects_xy(polygon, f['p'][i, 0], f['p'][i, 2])]
            t = f['t'].index
            t = t[(f['tag'][t[:, 0]] == 8) & f['near'][t].all(1)] if moss is not None else t[:0]
            if len(t):                                      # whole triangles of the sheet
                q = sh.polygons(f['p'][t][:, :, [0, 2]])
                i = np.union1d(i, t[sh.intersects(q, moss)])
            if len(i):
                m = limit(f['p'][i, 0], f['p'][i, 2])
                k = (f['y'][i] > m) & (f['y'][i] < m+np.where(f['tag'][i] >> 4 & 3 > 0, leaves, np.where(f['tag'][i] == 8, 2., reach)))
                f['y'][i[k]] = m[k]
                n += int(k.sum())
        return n

    def through(self, x, z, top, polygon, around=.6):
        """faces that still cross the steps because a corner lies outside: lowers corners up to
        around away; returns how many of the points (x, z) stay covered"""
        for turn in range(5):
            over = 0
            for f in self.f:
                if f['tier'] > 1:
                    continue
                i = f['t'].index
                q = f['p'][i][:, :, [0, 2]]
                b = polygon.bounds
                s = np.flatnonzero((q[:, :, 0].max(1) > b[0]) & (q[:, :, 0].min(1) < b[2]) & (q[:, :, 1].max(1) > b[1]) & (q[:, :, 1].min(1) < b[3]) & ((f['tag'][i[:, 0]] >> 4 & 3 == 0) | (np.ptp(q, 1).max(1) > .2)))
                if not len(s):
                    continue
                tri = f['p'][i[s]].copy()
                tri[:, :, 1] = f['y'][i[s]]
                t, h = Mesh(tri).hit(x, z, top+.45)
                bad = (t >= 0) & (h > top-.002)
                over += int(bad.sum())
                for k in np.unique(t[bad]):
                    v = i[s[k]]
                    d = (h-top)[(t == k) & bad].max()+.012
                    v = v[sh.dwithin(polygon, sh.points(f['p'][v, 0], f['p'][v, 2]), around)]
                    f['y'][v] -= d
            if not over:
                break
        return over

    def shift(self, polygon, dy, reach=.3, own=False):
        """paving near the ground follows dy(x, z), or dy(x, z, its own height)"""
        box = polygon.bounds
        T = Mesh(self.ground[near(self.ground, box, 1.)])
        for f in self.f:
            i = np.flatnonzero(f['near'] & (f['tag'] >> 4 & 3 == 0) & ~np.isin(f['tag'] & 15, (7, 8)))
            i = i[sh.intersects_xy(polygon, f['p'][i, 0], f['p'][i, 2])]
            if len(i):
                h = T.hit(f['p'][i, 0], f['p'][i, 2])[1]
                i = i[np.abs(f['p'][i, 1]-h) < reach]
                f['y'][i] += dy(f['p'][i, 0], f['p'][i, 2], f['y'][i]) if own else dy(f['p'][i, 0], f['p'][i, 2])

    def lift(self, polygon, rise, around=.02, second=None, rise2=None):
        """pieces with their middle in the polygon move by rise(x, z); leaves also from around
        it. A second polygon with its own rise is served in the same go."""
        n = np.zeros(2, int)
        first = polygon
        polygon = polygon if second is None else sh.union_all([polygon, second])
        wide = polygon.buffer(around)
        for f in self.f:
            i = np.flatnonzero(f['near'])
            i = i[sh.intersects_xy(wide.buffer(1.), f['p'][i, 0], f['p'][i, 2])]
            if not len(i):
                continue
            # corners at the same place belong together, so do the corners of a triangle
            local = np.full(len(f['p']), -1)
            local[i] = np.arange(len(i))
            _, same = np.unique(np.round(f['p'][i]*2048).astype('i8'), axis=0, return_inverse=True)
            tri = local[f['t'].index]
            tri = tri[(tri >= 0).all(1)]
            m = len(i)
            a = np.r_[tri[:, 0], tri[:, 1], np.arange(m)]
            b = np.r_[tri[:, 1], tri[:, 2], m+same.ravel()]
            _, piece = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (2*m, 2*m)), False)
            piece = np.unique(piece[:m], return_inverse=True)[1]
            c = np.bincount(piece)
            mid = np.stack([np.bincount(piece, f['p'][i, k])/c for k in range(3)], 1)
            lo = np.full(len(c), np.inf)
            np.minimum.at(lo, piece, f['p'][i, 1])
            leaf = np.bincount(piece, f['tag'][i] >> 4 & 3 > 0)/c > .5
            ext = np.stack([np.maximum.reduceat(f['p'][i[np.argsort(piece, kind='stable')], k], np.r_[0, np.cumsum(c)[:-1]])-np.minimum.reduceat(f['p'][i[np.argsort(piece, kind='stable')], k], np.r_[0, np.cumsum(c)[:-1]]) for k in (0, 2)], 1).max(1)
            inn = np.where(leaf, sh.intersects_xy(wide, mid[:, 0], mid[:, 2]), sh.intersects_xy(polygon, mid[:, 0], mid[:, 2]) & (ext < 2.5))
            d = np.where(inn, rise(mid[:, 0], mid[:, 2]), 0)
            one = inn
            if second is not None:
                one = inn & sh.intersects_xy(first.buffer(around), mid[:, 0], mid[:, 2])
                d = np.where(one, d, np.where(inn, rise2(mid[:, 0], mid[:, 2]), 0))
            f['y'][i] += d[piece]
            n += int(one.sum()), int((inn & ~one).sum())
        return n.tolist()

    def hide(self, groups, down):
        """old object groups in the numbering of the pilot"""
        P = Path(LOCAL['pilot'])/'inventory'
        T = {f['path']: f for f in json.loads((P/'things.json').read_text(encoding='utf8'))['files']}
        g = np.frombuffer(gzip.open(P/'corner-group.bin.gz').read(), '<u2')
        n = 0
        for f in self.f:
            q = T.get(f['path'])
            if q:
                i = np.isin(g[q['first']:q['first']+q['corners']], groups)
                f['y'][i] = f['p'][i, 1]-down
                n += int(i.sum())
        return n

    def plants(self, polygon, rise, around=0.):
        """placed plants (trees/cells) rooted in the polygon move by rise(x, z)"""
        n, wide = 0, polygon.buffer(around)
        for r in codec.area([int(v) for v in np.r_[np.floor(wide.bounds[:2]), np.ceil(wide.bounds[2:])]])['plants']:
            if r['name'] == 'trunks' or r['kind'] == 'tree':
                continue
            q = self.placed.get(r['path'])
            if q is None:
                f = codec.load(r['path'], self.public)
                t = codec.Plants(f.raw)
                q = self.placed[r['path']] = dict(file=f, t=t, d=np.zeros(t.n))
            p = q['t'].xyz
            i = np.flatnonzero(sh.intersects_xy(wide, p[:, 0], p[:, 2]))
            q['d'][i] = rise(p[i, 0], p[i, 2]) if len(i) else 0.
            n += len(i)
        return n

    def save(self, target):
        n = 0
        for f in self.f:
            d = f['y']-f['p'][:, 1]
            if np.abs(d).max() > 1e-5:
                (Path(target)/f['path']).parent.mkdir(parents=True, exist_ok=True)
                codec.store(f['file'], f['t'].raised(d), Path(target)/f['path'])
                n += 1
        for path, q in self.placed.items():
            if np.abs(q['d']).max() > 1e-5:
                (Path(target)/path).parent.mkdir(parents=True, exist_ok=True)
                codec.store(q['file'], q['t'].raised(q['d']), Path(target)/path)
                n += 1
        return n
