"""What lies and stands on the ground, piece by piece. A piece is a set of triangles that share corners.

    loose    paving, slabs, bricks, road marks, covers, kerbs: they lie on the ground and take its new height, each at one
             height above it (nominal)
    stay     flights of steps, retaining walls, large walls: never move, the ground is fastened to them
    long     rails, hedges, fences and other things longer than 3 m: every corner takes the softened change at its place
    sheet    the dark layer that lies below laid paving: it goes with the paving on it
    far      stand-ins of paving, leaves and bars that are drawn only from afar, in place of the others: no floor, they follow it
    rigid    everything else: the pieces that touch each other are one thing and move as one by the change below their feet"""
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scene import *

LAID = (*range(920, 928), *range(940, 948))          # paving that the builders of steps and walls laid again
FLIGHT = tuple(range(900, 908))
STANDIN = tuple(range(980, 990))
LOOSE, KERBS, STAY, LONG, RIGID, SHEET, FAR = 1, 2, 3, 4, 5, 6, 7
NAMES = {1: 'loose', 2: 'kerb', 3: 'stay', 4: 'long', 5: 'rigid', 6: 'sheet', 7: 'far'}


def number(a, b, n):
    return connected_components(coo_matrix((np.ones(len(a), 'i1'), (a, b)), shape=(n, n)), directed=False)[1]


def faces(v, t):
    n = np.cross(v[t[:, 1]]-v[t[:, 0]], v[t[:, 2]]-v[t[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n/np.maximum(a, 1e-12)[:, None], a/2


class Pieces:
    def __init__(self, T, G, ground, box):
        """T: Things, G: Ground, ground: Rays on its faces that can be stood on"""
        self.T = T
        v, t = T.v, T.t
        # corners at the same place in the same file are one
        file = np.repeat(np.arange(len(T.files)), [f['n'] for f in T.files])
        q = np.rint(v*8192).astype('i8')
        key = (q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791) ^ (file*1000003)
        _, w = np.unique(key, return_inverse=True)
        lab = number(np.r_[w[t[:, 0]], w[t[:, 0]]], np.r_[w[t[:, 1]], w[t[:, 2]]], w.max()+1)[w]
        # pieces without a triangle in the box are of no interest
        lo, hi = v[t].min(1), v[t].max(1)
        near = (hi[:, 0] > box[0]) & (lo[:, 0] < box[2]) & (hi[:, 2] > box[1]) & (lo[:, 2] < box[3])
        used = np.zeros(lab.max()+1, bool)
        used[lab[t[near, 0]]] = True
        new = np.full(len(used), -1, 'i8')
        new[used] = np.arange(used.sum())
        self.of = of = new[lab]                                 # piece of every corner, -1: not in the box
        self.n = n = int(used.sum())
        self.tri = np.flatnonzero(of[t[:, 0]] >= 0)
        tt = t[self.tri]
        p = of[tt[:, 0]]
        self.piece = p                                          # of the triangles self.tri
        c = np.flatnonzero(of >= 0)
        self.lo, self.hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
        np.minimum.at(self.lo, of[c], v[c]); np.maximum.at(self.hi, of[c], v[c])
        self.tag, self.file, self.first = np.zeros(n, 'u1'), np.zeros(n, 'i4'), np.zeros(n, 'i8')
        self.tag[p], self.file[p], self.first[p] = T.tag[self.tri], T.file[self.tri], tt[:, 0]
        self.ink = T.rgba[self.first]
        nrm, area = faces(v, tt)
        self.T_n = nrm
        self.up = nrm[:, 1] > .85
        total = np.bincount(p, area, n)
        self.flat = np.bincount(p, area*self.up, n)              # area that looks up
        # Height of the upper faces above the ground, at their corners and middles
        u = np.flatnonzero(self.up)
        c3 = np.concatenate([v[tt[u]], v[tt[u]].mean(1, keepdims=True)], 1)
        inner = c3.mean(1, keepdims=True)
        x, z = ((c3+(inner-c3)*.02)[..., k].ravel() for k in (0, 2))
        gi, gy = ground.down(x, z)
        off = (c3[..., 1].ravel()-gy)
        pp, ww = np.repeat(p[u], 4), np.repeat(area[u], 4)
        ok = np.isfinite(off)
        self.p5, self.p50, self.p95 = (np.full(n, np.nan) for _ in range(3))
        o = np.lexsort((off[ok], pp[ok]))
        a, b, w8 = pp[ok][o], off[ok][o], ww[ok][o]+1e-9
        s = np.flatnonzero(np.r_[True, a[1:] != a[:-1]]) if len(a) else np.zeros(0, int)
        cum = np.cumsum(w8)
        for i, j in zip(s, np.r_[s[1:], len(a)]):
            base = cum[i]-w8[i]
            f = (cum[i:j]-base)/(cum[j-1]-base)
            self.p5[a[i]], self.p50[a[i]], self.p95[a[i]] = (b[i+min(np.searchsorted(f, q), j-i-1)] for q in (.05, .5, .95))
        cx, cz = v[c, 0], v[c, 2]
        low = v[c, 1]-ground.down(cx, cz)[1]
        self.low = np.full(n, np.inf)
        np.fmin.at(self.low, of[c], low)                        # deepest corner below the ground
        size = self.hi-self.lo
        wide = np.maximum(size[:, 0], size[:, 2])
        cell = T.cell[self.file]
        laid, plant = np.isin(cell, LAID), self.tag >> 4 & 3
        walked = (plant == 0) & np.isin(self.tag & 15, (0, 1, 2, 3, 4, 5, 9, 11)) & (self.tag < 64)
        kind = np.full(n, RIGID)
        flat = walked & (self.flat > .3*total-1e-9) & (self.flat > .004)
        thin = flat & (self.p95 < .2) & (self.p50 > -.06) & (self.p95-self.p5 < .16)
        across = self.flat/np.maximum(np.hypot(size[:, 0], size[:, 2]), .01)
        kerb = walked & (self.p50 > .025) & (self.p50 < .24) & (self.p95 < .3) & (across < .4) & (np.hypot(size[:, 0], size[:, 2]) > .5) & (self.low < -.02) & (self.flat > .15*total)
        kind[wide > 3] = LONG
        kind[thin] = LOOSE
        kind[kerb] = KERBS
        kind[laid & flat & (self.p50 < 1.) & np.isin(self.tag, (0, 4, 9, 11)) & (self.hi[:, 1]-self.lo[:, 1] < .6+.12*wide) & ((self.tag == 9) | (self.tag == 11) | (self.flat > .45*total))] = LOOSE
        # what holds earth: a long solid thing with its foot deep in the ground
        kind[(kind == LONG) & (plant == 0) & np.isin(self.tag, (0, 4)) & ((self.low < -.35) | (size[:, 1] > .9)) & (total > 2)] = STAY
        kind[np.isin(cell, STANDIN)] = FAR
        # but the rims and undersides of slabs, which keep to the ground everywhere and share corners with the paving, go with it
        self.rim = np.zeros(n, bool)
        k = np.flatnonzero(kind == STAY)
        k = k[(self.low[k] > -.3) & (self.low[k] < -.1) & (size[k, 1] < .15+.2*wide[k])]
        l = np.unique(tt[self.up & np.isin(kind[p], (LOOSE, KERBS))])
        if len(k) and len(l):
            q = c[np.isin(of[c], k)]
            y = v[q, 1]-ground.down(v[q, 0], v[q, 2])[1]
            m = np.bincount(of[q], minlength=n).clip(1)
            low = np.bincount(of[q], np.nan_to_num(y, nan=1.) < .3, n)/m
            met = np.bincount(of[q], cKDTree(v[l]).query(v[q], distance_upper_bound=.02)[0] < .02, n)/m
            self.rim[k] = (low[k] > .98) & (met[k] > .05)
            kind[self.rim] = LONG
        # flights stay, but not the paving around them (surface.stairs() knows what belongs to the steps)
        flight = np.isin(cell, FLIGHT)
        kind[flight] = STAY
        kind[flight & flat & np.isin(self.tag, (9, 11)) & (self.p50 < 2.)] = LOOSE
        kind[(flight | laid) & (self.tag == 0) & (self.ink[:, :3] == (63, 59, 53)).all(1) & (self.flat > .3*total)] = SHEET
        self.made = flight | laid                                # by the tools for steps and walls
        # bricks of the paving around it that lie on what they laid belong to that
        k = np.flatnonzero(self.made[p] & self.up & np.isin(self.tag[p], (0, 4, 9, 11)) & np.isin(kind[p], (LOOSE, SHEET)))
        q = np.flatnonzero(self.up & (flat & ~self.made & (size[:, 1] < .1+.1*wide) & (self.p50 > .1) & np.isin(kind, (LOOSE, RIGID, LONG)))[p])
        if len(k) and len(q):
            m = v[tt[q]].mean(1)
            on = m[:, 1]-Rays(v[tt[k]]).down(m[:, 0], m[:, 2], m[:, 1]+.005)[1] < .04
            on = np.bincount(p[q], area[q]*on, n) > .5*np.maximum(self.flat, 1e-9)
            kind[on], self.made[on] = LOOSE, True
        # their paving is a skin that also hangs over the edges of drops
        self.skin = self.made & (np.isin(self.tag, (9, 11)) & np.isin(kind, (LOOSE, RIGID, LONG)) | (kind == LOOSE) | (kind == SHEET))
        # a slab that bridges a hollow of the ground cells belongs to the paving if it joins it at two corners or more
        self.over = np.zeros(n, bool)
        may = flat & np.isin(kind, (RIGID, LONG)) & (self.p50 > -.1) & (self.p50 < 2.5) & (size[:, 1] < .15+.5*wide)
        for _ in range(6):
            a, b = (np.unique(tt[self.up & m[p]]) for m in (may, kind == LOOSE))
            if not len(a) or not len(b):
                break
            d = cKDTree(v[b]).query(v[a], distance_upper_bound=.03)[0]
            # corners at one place count once
            q = np.unique(np.c_[of[a], np.rint(v[a]*20)][np.isfinite(d)], axis=0)
            new = may & (np.bincount(q[:, 0].astype('i8'), minlength=n) >= 2)
            if not new.any():
                break
            kind[new], self.over[new], may = LOOSE, True, may & ~new
        self.kind, self.wide, self.total = kind, wide, total

    def rays(self, kinds, up=True):
        """Rays on the faces of some kinds that look up; .own = piece of each"""
        m = np.isin(self.kind[self.piece], kinds)
        if up:
            m &= self.up
        r = Rays(self.T.v[self.T.t[self.tri[m]]])
        r.own = np.append(self.piece[m], -1)                    # -1 for "no triangle"
        return r
