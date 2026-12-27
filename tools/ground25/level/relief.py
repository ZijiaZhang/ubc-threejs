"""Phase 1: the ground of one place. entry -> the new height of every ground corner around it, with a weight."""
from surface import *

CORNERS = 4                                               # points of a triangle asked for its area


def polygon(p):
    q = sh.make_valid(sh.Polygon(p))
    return q


def grids(entries, X, Z):
    """stiffness, weight of the present surface, and how much the place counts, for all cells. Several entries: the stiffer
    one wins, whatever their order"""
    ell, keep = np.full(X.shape, 1.), np.full(X.shape, 30.)
    pts = sh.points(X, Z)
    for e in entries:
        q = e['poly']
        d = np.where(sh.contains_xy(q, X, Z), 0, sh.distance(q, pts))
        t = 1-smooth(d/FADE)
        ell = np.maximum(ell, e['stiff']**t)
        keep = np.minimum(keep, 30.**(1-t))
    return ell, keep


def weight(entry, x, z):
    """1 in the place, 0 from FADE metres on"""
    q = entry['poly']
    d = np.where(sh.contains_xy(q, x, z), 0, sh.distance(q, sh.points(x, z)))
    return 1-smooth((d-.5)/(FADE-1))


def spread_nodes(a, b, step=.25):
    """points along edges"""
    n = np.maximum(np.ceil(np.hypot(*(b-a).T)/step), 1).astype(int)
    i = np.repeat(np.arange(len(a)), n)
    f = (np.arange(len(i))-np.repeat(np.cumsum(n)-n, n)+.5)/n[i]
    return a[i]+(b-a)[i]*f[:, None], i


class Relief:
    def __init__(self, now, entry, entries, doors=(), say=print):
        """entries: all that touch the box, entry among them"""
        self.now, self.entry, self.say, self.notes = now, entry, say, []
        N, R = now, now.R
        X, Z = N.X, N.Z
        ell, keep = grids(entries, X, Z)
        self.inside = np.zeros(X.shape, bool)
        for e in entries:
            self.inside |= sh.contains_xy(e['poly'], X, Z)
        cut = np.zeros(X.shape, bool)
        for e in entries:
            for line in e.get('cut', []):
                cut |= sh.distance(sh.LineString(line), sh.points(X, Z)) < .2
        hard = N.hard & ~cut
        # connected areas; a real drop of the ground parts them
        num = np.full(X.shape, -1, 'i8'); num[hard] = np.arange(hard.sum())
        A, B = [], []
        for a, b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            ok = hard[a] & hard[b] & (np.abs(N.top[a]-N.top[b]) < .22)
            A.append(num[a][ok]); B.append(num[b][ok])
        lab = np.full(X.shape, -1, 'i8')
        if hard.any():
            lab[hard] = number(np.concatenate(A), np.concatenate(B), int(hard.sum()))
        size = np.bincount(lab[lab >= 0], minlength=1)
        want = np.unique(lab[(keep < 29) & hard])
        want = want[size[want] >= 24]
        self.lab = lab
        # what the floor one sees has above the ground: thin covers count with their usual height
        P = N.P
        self.nominal()
        c = self.cover_height()
        self.kerbs(entries)
        s = self.step_at(X.ravel(), Z.ravel()).reshape(X.shape)
        s = np.where(N.road, 0, s)
        data = N.top-c-s
        fix, fixw = self.fasten(entries, doors, s)
        self.lids(fixw == 400)
        self.v, self.reach = {}, {}
        for r in want:
            m = lab == r
            cm = coarse(m, how='sum')
            cw = cm >= 2
            q = coarse(np.where(m, data, np.nan))
            f = np.where(m & (fixw > 0), fix, np.nan)
            fw = coarse(np.where(m, fixw, 0), how='sum')/4
            jj, ii = np.nonzero(cw)
            a, b = np.s_[max(jj.min()-18, 0):jj.max()+19, max(ii.min()-18, 0):ii.max()+19], (max(jj.min()-18, 0), max(ii.min()-18, 0))
            v = solve(cw[a], coarse(ell)[a], q[a], (cm/4*coarse(keep))[a]*(np.isfinite(q[a])), coarse(f)[a], fw[a], COARSE)
            Q = Raster((R.x0+b[1]*COARSE, R.z0+b[0]*COARSE), COARSE, v.shape)
            self.v[int(r)] = Q, carried_on(v, COARSE), self.levels_of(Q, v, coarse(np.where(m, N.top, np.nan))[a])
            self.reach[int(r)] = m
        # paving laid by the tools for steps and walls is a skin of its own, finer than the ground below and often above it:
        # it takes the change of the floor at its place; at the steps it stays
        self.aim = np.full(X.shape, np.nan)
        for r in self.v:
            q = lab == r
            self.aim[q] = self.value(r, X[q], Z[q], N.top[q])
        self.aim += s
        J, I = np.nonzero(np.append(P.made, False)[N.cover] & np.isfinite(N.top))
        x, y, z = X[J, I], N.top[J, I], Z[J, I]
        q, d_ = N.off_steps
        d = smooth((d_[q.cell(x, z)]-.15)/.9)*np.nan_to_num((self.aim+c)[J, I]-y)
        # what the paving there shall have: its height and how much of the change (less towards the steps)
        self.seat = np.full(X.shape, np.nan), smooth((d_[q.cell(X, Z)]-.15)/.9)
        m = (N.cover >= 0) & np.isfinite(N.top)
        self.seat[0][m] = (self.aim+c)[m]
        ok = np.isfinite(self.aim[J, I]) | (q.at(d_, x, z) < .3)
        self.skin = np.c_[x, y, z][ok], d[ok]
        # the bare floor beside it counts too, so that no edge stands up
        q = np.zeros(X.shape, bool); q[J, I] = True
        if q.any():
            q = (nd.distance_transform_edt(~q)*STEP < 1.5) & ~q & np.isfinite(self.aim) & (N.cover < 0)
            self.skin = np.r_[self.skin[0], np.c_[X[q], N.top[q], Z[q]]], np.r_[self.skin[1], (self.aim-N.top)[q]]
            self.seat[0][q] = self.aim[q]+.02
        self.lift = np.full(X.shape, np.nan)                 # change of what one sees there
        self.lift[J, I] = d
        self.corners()
        self.under(J, I, y+d-.012, .15, .3)
        J, I = np.nonzero(self.lid)
        y = np.maximum(N.lid[J, I]-.01, N.g[J, I])
        self.under(J, I, y, .8, .3)
        self.under(J, I, y, .1, 1.)
        self.under(J, I, y, .03, 9.)

    def lids(self, given):
        """the lids that count: floors and undersides of what never moves. A sheet of a building on the walk (slab) gives way
        where the entry names a level for it. A corner under a real floor goes down as far as need be, but below the foot of a
        wall or beside ground one walks on it goes by 3 cm at most, or there would be a pit in front of the wall"""
        N, G = self.now, self.now.G
        lab, n = nd.label(N.slab)
        free = np.isin(lab, np.setdiff1d(np.unique(lab[given]), 0)) | given
        self.lid = np.isfinite(N.lid) & ~free
        self.floor = nd.binary_opening(self.lid | N.inside, np.ones((3, 3))) & self.lid & ~(N.slab & ~N.inside)
        seen = N.hard & ~self.floor & ~N.stair & ~np.append(N.P.made, False)[N.cover]
        i, _ = N.ground.down(N.X[seen], N.Z[seen])
        c = np.bincount(i[i >= 0], minlength=len(N.stand))
        self.shown = np.zeros(len(G.v), bool)
        self.shown[np.unique(G.t[N.stand[c >= 3]])] = True

    def under(self, J, I, y, most, reach):
        """the ground stays below what lies on it: corners within `reach` of these cells go down, at most by `most`"""
        N, G = self.now, self.now.G
        x, z = N.X[J, I], N.Z[J, I]
        i, _ = N.ground.down(x, z)
        ok = i >= 0
        if not ok.any():
            return
        t = G.t[N.stand]
        i, x, z, y = i[ok], x[ok], z[ok], y[ok]
        c = t[i]
        k = np.unique(c)
        near = np.zeros(len(G.v), bool)
        near[k] = cKDTree(np.c_[x, z]).query(G.v[k][:, [0, 2]], distance_upper_bound=reach)[0] < reach
        # a corner nobody sees need not have risen at all
        most = np.full(len(G.v), most)
        q = N.R.cell(G.v[k, 0], G.v[k, 2])
        made = np.append(N.P.made, False)[N.cover][q]
        unseen = k[self.floor[q] | made]
        near[unseen] = True
        most[unseen] = np.maximum(most[unseen], self.y[unseen]-G.v[unseen, 1])
        least = k[self.shown[k] & ~(self.floor & N.inside | N.stair)[q] & ~made]
        most[least] = np.minimum(most[least], .03)
        A = np.stack([G.v[c, 0], G.v[c, 2], np.ones(c.shape)], 1)
        det = np.linalg.det(A)
        q = np.abs(det) > 1e-5
        # nothing over the edge of a drop
        n = np.cross(G.v[c[:, 1]]*[1, 0, 1]+self.y[c[:, 1]][:, None]*[0, 1, 0]-G.v[c[:, 0]]*[1, 0, 1]-self.y[c[:, 0]][:, None]*[0, 1, 0],
                     G.v[c[:, 2]]*[1, 0, 1]+self.y[c[:, 2]][:, None]*[0, 1, 0]-G.v[c[:, 0]]*[1, 0, 1]-self.y[c[:, 0]][:, None]*[0, 1, 0])
        q &= np.abs(n[:, 1]) > .75*np.linalg.norm(n, axis=1)
        if not q.any():
            return
        A, c, x, z, y = A[q], c[q], x[q], z[q], y[q]
        whole = np.clip(np.linalg.solve(A, np.stack([x, z, np.ones(len(x))], 1)[..., None])[..., 0], 0, 1)
        b = whole*near[c]
        start = self.y.copy()
        for _ in range(15):
            over = (self.y[c]*whole).sum(1)-y
            m = (over > 0) & (b.sum(1) > .05)
            if not m.any():
                break
            need = over[m]/(b[m]**2).sum(1)
            down = np.zeros(len(self.y))
            np.maximum.at(down, c[m].ravel(), (b[m]*need[:, None]).ravel())
            self.y = np.maximum(self.y-down, start-most)
        # corners of others at the same place go along
        same = np.zeros(self.weld.max()+1)
        np.maximum.at(same, self.weld, start-self.y)
        d = same[self.weld]
        m = (d > 0) & (np.abs(self.y-start) < 1e-9) & self.near
        self.y[m] -= d[m]

    @staticmethod
    def levels_of(Q, v, top):
        """near a drop the surface has two heights at almost the same place: which cells lie there, and all cells in space"""
        m = np.isfinite(v) & np.isfinite(top)
        lo, hi = nd.minimum_filter(np.where(m, top, 1e4), 7), nd.maximum_filter(np.where(m, top, -1e4), 7)
        J, I = np.nonzero(m)
        X, Z = Q.centres()
        p = np.c_[X[J, I], top[J, I], Z[J, I]]
        return hi-lo > .6, cKDTree(p*[1, 2, 1]) if len(p) else None, p, v[J, I]

    def value(self, r, x, z, y=None):
        """the new surface of area r. y: today's height there, tells the levels apart at a drop"""
        R, v, (drop, tree, p, new) = self.v[int(r)]
        out = R.at(v, x, z)
        if y is None or tree is None:
            return out
        x, z, y = np.asarray(x), np.asarray(z), np.asarray(y)
        k = np.flatnonzero(drop[R.cell(x, z)] & np.isfinite(y))
        if len(k):
            n = min(12, len(p))
            d, i = tree.query(np.c_[x[k], 2*y[k], z[k]], k=n)
            d, i = d.reshape(len(k), -1), i.reshape(len(k), -1)
            same = np.abs(p[i, 1]-p[i[:, :1], 1]) < .3
            w = same/(d+.1)**2
            A = np.stack([np.ones(d.shape), p[i, 0]-x[k][:, None], p[i, 2]-z[k][:, None]], -1)
            M = np.einsum('nk,nki,nkj->nij', w, A, A)+np.diag([1e-9, 1., 1.])*.2
            out[k] = np.linalg.solve(M, np.einsum('nk,nki,nk->ni', w, A, new[i])[..., None])[:, 0, 0]
        return out

    def nominal(self):
        """the height of every loose piece above what it lies on: pieces of one paving that touch have one"""
        P = self.now.P
        self.N = N = np.where(np.isfinite(P.p50), P.p50, 0.)
        m = np.flatnonzero(P.kind == LOOSE)
        # a raised slab that comes down to the road at one end is no wavy one
        steady = (N[m] > .06) & ((P.p95-P.p50)[m] < .025)
        wild = ((P.p95-P.p5)[m] > .045) & ~steady
        thick = (N[m] > .06) & ~wild
        thick &= ~P.made[m] & ~P.over[m]
        base = np.where(thick, np.minimum(N[m], .3), np.where(wild | (N[m] < CLEAR), np.clip(P.p5[m], CLEAR, .02), np.clip(N[m], CLEAR, np.where(P.made[m] | P.over[m], .02, .035))))
        N[m] = base
        # neighbours with nearly the same height and the same kind get one height
        if len(m):
            pts, own = [], []
            Q = P.T.v[P.T.t[P.tri]]
            of = np.isin(P.kind[P.piece], (LOOSE,)) & P.up
            c = Q[of].reshape(-1, 3)[:, [0, 2]]
            o = np.repeat(P.piece[of], 3)
            tree = cKDTree(c)
            pairs = tree.query_pairs(.03, output_type='ndarray')
            a, b = o[pairs[:, 0]], o[pairs[:, 1]]
            ok = (a != b) & ((P.tag[a] & 15) == (P.tag[b] & 15)) & (np.abs(N[a]-N[b]) < .02)
            g = number(a[ok], b[ok], P.n)
            u, i = np.unique(g[m], return_inverse=True)
            w = P.flat[m]+1e-6
            # the middle by area
            order = np.lexsort((N[m], i))
            cw = np.cumsum(w[order])
            ends = np.flatnonzero(np.r_[np.diff(i[order]) != 0, True])
            begin = np.r_[0, ends[:-1]+1]
            half = (cw[ends]+np.r_[0, cw[ends[:-1]]])/2
            pick = np.minimum(np.searchsorted(cw, half), ends)
            N[m] = N[m][order][np.maximum(pick, begin)][i]
            self.group = g

    def cover_height(self):
        """of every cell: how high the paving there lies above the ground; a raised slab may come down at its end"""
        N = self.now
        c = np.append(self.N, 0)[N.cover]
        return np.where((c > .06) & np.isfinite(N.top-N.g), np.clip(N.top-N.g, np.minimum(CLEAR, c), c), c)

    def kerbs(self, entries):
        """the line between road and walk: where a kerb stands on it, how high the walk lies, and where both meet"""
        N, G, P = self.now, self.now.G, self.now.P
        t = np.flatnonzero(N.near & ~G.paint & ~G.buried & (G.kind != KERB) & (np.abs(N.nrm[:, 1]) > .15))
        q = np.rint(G.v*500).astype('i8')
        _, w = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)
        self.weld = w
        self.kerb_tree = self.flush_tree = self.level_tree = self.height = self.raised = None
        # the rim of the road triangles, and what lies 6 cm outside of it
        t = t[np.isin(G.kind[t], ROAD)]
        if not len(t):
            return
        e = np.concatenate([G.t[t][:, [i, (i+1) % 3, (i+2) % 3]] for i in range(3)])
        a, b = w[e[:, 0]], w[e[:, 1]]
        key = np.minimum(a, b)*(w.max()+1)+np.maximum(a, b)
        _, first, count = np.unique(key, return_index=True, return_counts=True)
        e = e[first[count == 1]]
        p0, p1, p2 = (G.v[e[:, k]][:, [0, 2]] for k in range(3))
        n, own = spread_nodes(p0, p1)
        d = p1-p0
        out = np.c_[d[:, 1], -d[:, 0]]/np.maximum(np.hypot(*d.T), 1e-9)[:, None]
        out *= np.where(((p2-p0)*out).sum(1) > 0, -1, 1)[:, None]
        beside = n+out[own]*.06
        i, _ = N.ground.down(beside[:, 0], beside[:, 1])
        kind = np.where(i >= 0, G.kind[N.stand[i]], 255)
        j, k = N.R.cell(n[:, 0]+out[own][:, 0]*.3, n[:, 1]+out[own][:, 1]*.3)
        keep = np.isin(kind, HARD+GRAVEL) | (N.cover[j, k] >= 0) & ~np.isin(kind, ROAD+(255,))
        keep &= (n[:, 0] > N.box[0]) & (n[:, 0] < N.box[2]) & (n[:, 1] > N.box[1]) & (n[:, 1] < N.box[3])
        n = n[keep]
        if not len(n):
            return
        # does something with upright sides stand there?
        m = (np.isin(P.kind[P.piece], (LOOSE, KERBS)) | (np.isin(P.kind[P.piece], (RIGID, LONG)) & (P.hi[P.piece, 1]-P.lo[P.piece, 1] < .5) & (P.low[P.piece] < .02))) & (np.abs(P.T_n[:, 1]) < .5)
        tri = P.T.v[P.T.t[P.tri[m]]]
        ends = np.concatenate([np.stack([tri[:, i], tri[:, (i+1) % 3]], 1) for i in range(3)]) if len(tri) else np.zeros((0, 2, 3))
        if len(ends):
            pts, _ = spread_nodes(ends[:, 0][:, [0, 2]], ends[:, 1][:, [0, 2]], .15)
            stone = cKDTree(pts).query(n, distance_upper_bound=.2)[0] < .2
        else:
            stone = np.zeros(len(n), bool)
        # the floor one sees on both sides
        high = np.append(self.N, 0)[N.cover]
        J, I = np.nonzero((high > .06) & (N.k != 255))
        self.raised = (cKDTree(np.c_[N.X[J, I], N.Z[J, I]]), high[J, I]) if len(J) else None
        J, I = np.nonzero(N.hard & ~N.road | (high > .06))
        W = cKDTree(np.c_[N.X[J, I], N.Z[J, I]]); wy = N.top[J, I]
        J, I = np.nonzero(N.hard & N.road & (N.cover < 0))
        if not len(J) or not len(wy):
            return
        S = cKDTree(np.c_[N.X[J, I], N.Z[J, I]]); sy = N.top[J, I]

        def side(tree, y, near, far):
            k = min(40, len(y))
            d, i = tree.query(n, k=k, distance_upper_bound=far)
            d, i = d.reshape(len(n), -1), i.reshape(len(n), -1)
            v = np.where((d > near) & np.isfinite(d), np.r_[y, np.nan][np.minimum(i, len(y))], np.nan)
            with np.errstate(all='ignore'):
                return np.nanmedian(v, 1)
        jump = side(W, wy, .1, 1.)-side(S, sy, .4, 1.6)
        # a running middle along the line: noise of single spots does not make a ramp
        tree = cKDTree(n)
        near = tree.query_ball_point(n, 1.6)
        jump = np.array([np.nanmedian(jump[q]) if np.isfinite(jump[q]).any() else 0. for q in near])
        there = np.array([stone[q].mean() for q in tree.query_ball_point(n, .5)])
        want = np.array([next((e['kerb'] for e in entries if e.get('kerb') is not None and e['poly'].distance(sh.Point(*p)) < 2), .13) for p in n])
        self.height = float(np.median(want))
        force = np.array([any(e.get('kerb') and e['poly'].distance(sh.Point(*p)) < 2 for e in entries) for p in n])
        kerb = (there > .5) & ((jump > .05) | force) & (want > 0)
        flush = ~kerb
        # short gaps between kerbs are ramps, long ones an even transition
        k = np.flatnonzero(flush)
        long = np.zeros(len(n), bool)
        if len(k):
            pr = cKDTree(n[k]).query_pairs(.6, output_type='ndarray')
            g = number(pr[:, 0], pr[:, 1], len(k)) if len(pr) else np.arange(len(k))
            long[k] = np.bincount(g)[g]*.25 > 9
        steep = flush & (~long | (jump > .05))
        self.kerb_tree = cKDTree(n[kerb]) if kerb.any() else None
        self.flush_tree = cKDTree(n[steep]) if steep.any() else None
        self.level_tree = cKDTree(n[flush & ~steep]) if (flush & ~steep).any() else None
        self.line = dict(n=n, kerb=kerb, steep=steep, jump=jump)
        self.notes.append(f'line between road and walk {len(n)*.25:.0f} m: kerb {kerb.sum()*.25:.0f} m, ramps {steep.sum()*.25:.0f} m, even {(flush & ~steep).sum()*.25:.0f} m')

    def step_at(self, x, z):
        """how much the walk lies above the road at these places"""
        if self.kerb_tree is None:
            return np.zeros(len(x))
        p, s = np.c_[x, z], np.full(len(x), self.height)
        for tree, slope in ((self.flush_tree, RAMP), (self.level_tree, GENTLE)):
            if tree is not None:
                s = np.minimum(s, slope*np.maximum(tree.query(p)[0]-.13, 0))
        # a raised slab is the step itself, the ground below it need not rise as well
        if self.raised is not None:
            d, i = self.raised[0].query(p, distance_upper_bound=.35)
            m = np.isfinite(d)
            s[m] = np.maximum(s[m]-self.raised[1][i[m]], 0)
        # far from any kerb the difference does not matter
        return s

    def fasten(self, entries, doors, s):
        """cells whose height is given: floors of buildings, doors, foot and top of steps, levels of the entry"""
        N = self.now
        X, Z = N.X, N.Z
        fix, w = np.full(X.shape, np.nan), np.zeros(X.shape)

        def put(m, y, how):
            m = m & np.isfinite(y)
            fix[m], w[m] = y[m], how
        base = N.g-s                                        # today's ground as v
        c = self.cover_height()
        seen = N.top-c-s
        near = lambda m, r: nd.distance_transform_edt(~m)*STEP < r if m.any() else m
        put(near(N.stair, .8) & ~N.stair, seen, 60.)
        # paving that goes down beside a flight stays as steep as it is
        if N.stair.any():
            t = np.where(np.isfinite(N.top), N.top, N.g)
            on = np.isfinite(t)
            t = nd.gaussian_filter(np.where(on, t, 0), 2)/np.maximum(nd.gaussian_filter(on.astype('f8'), 2), 1e-3)
            flank = (np.hypot(*np.gradient(t, STEP)) > .22) & near(N.stair, 4.) & ~N.stair & ~N.road
            flank = nd.binary_opening(flank, np.ones((3, 3)), iterations=2)
            put(nd.binary_dilation(flank, iterations=2) & ~N.stair, seen, 60.)
        h = np.isfinite(N.held)                             # paving that stays
        if h.any():
            d, i = nd.distance_transform_edt(~h, return_indices=True)
            put((d*STEP < .8) & (np.abs(N.held[tuple(i)]-N.top) < .1), seen, 60.)
        # floors of buildings outdoors: meet them where they meet the ground today
        f = N.floor
        on = np.isfinite(f) & (np.abs(f-N.top) < .06)
        if on.any():
            d, i = nd.distance_transform_edt(~on, return_indices=True)
            level = f[tuple(i)]
            m = (d*STEP < .6) & ~on & (np.abs(level-N.top) < .08)
            put(m, np.minimum(seen, level-.004-c-s), 20.)
        put(N.slab & np.isfinite(f), np.minimum(seen, f-.006-c-s), 60.)
        for x, z, ox, oz, sill in doors:
            u, v = (X-x)*ox+(Z-z)*oz, -(X-x)*oz+(Z-z)*ox
            m = (u > .1) & (u < 1.3) & (np.abs(v) < .9)
            if not m.any():
                continue
            y = np.nanmedian(np.where(m & N.hard, N.top, np.nan)) if (m & N.hard).any() else np.nan
            if not np.isfinite(y) or abs(sill-y) > .6:
                continue
            y = np.clip(y, sill-.03, sill) if abs(sill-y) < .12 else y
            put(m, np.full(X.shape, y)-c-s, 60.)
        for e in entries:
            for q in e.get('keep', []):
                put(sh.contains_xy(polygon(q), X, Z), seen, 200.)
            for q in e.get('levels', []):
                r = q.get('reach', .5)
                line = q.get('line') or [q['at'], q['at']]
                L = sh.LineString([p[:2] for p in line])
                pts = sh.points(X, Z)
                d = sh.distance(L, pts)
                m = d < r
                if len(line[0]) == 3 or 'y' in q and isinstance(q['y'], list):
                    ys = q['y'] if isinstance(q.get('y'), list) else [p[2] for p in line]
                    at = [L.project(sh.Point(p[:2])) for p in line]
                    y = np.interp(sh.line_locate_point(L, pts), at, ys)
                elif q.get('y') in (None, 'now'):
                    y = N.top
                else:
                    y = np.full(X.shape, float(q['y']))
                put(m, y-c-s, 400.)
        return fix, w

    def corners(self):
        """the new height of every corner of the ground around the place"""
        N, G, R = self.now, self.now.G, self.now.R
        t = np.flatnonzero(N.near & ~G.paint)
        v = G.v
        road, soft = np.isin(G.kind, ROAD), ~np.isin(G.kind, ROAD+HARD+GRAVEL)
        # which area does a triangle belong to? asked at some points of it
        Q = v[G.t[t]]
        W = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4), (10, 1, 1), (1, 10, 1), (1, 1, 10), (6, 6, 1), (1, 6, 6), (6, 1, 6)], 'f8')
        W /= W.sum(1, keepdims=True)
        p = np.einsum('kc,tcd->tkd', W, Q)
        j, i = R.cell(p[..., 0], p[..., 2])
        L = self.lab[j, i]
        L = np.where(np.isin(L, list(self.v)), L, -1)
        inside = (p[..., 0] > R.x0) & (p[..., 0] < R.x0+R.w*STEP) & (p[..., 2] > R.z0) & (p[..., 2] < R.z0+R.h*STEP)
        L = np.where(inside, L, -1)
        up = np.abs(N.nrm[t, 1]) > .15
        ok = (L >= 0) & (up & ~G.buried[t])[:, None]
        # lawn counts as hard only where paving lies on most of it (thin lawn triangles reach into cells of the road)
        ok &= ~np.isin(G.kind[t], LAWN+BED)[:, None] | (((L >= 0) & (N.cover[j, i] >= 0)).mean(1)[:, None] > .6)
        # votes: corner, area, by surface
        c = np.repeat(G.t[t], len(W), 0).reshape(len(t), len(W), 3)
        w = np.broadcast_to((N.area[t, None, None]/len(W)).clip(1e-6), c.shape)
        lab = np.broadcast_to(L[..., None], c.shape)
        m = np.broadcast_to(ok[..., None], c.shape)
        c, lab, w = c[m], lab[m], w[m]
        y, best = v[:, 1].copy(), np.zeros(len(v))
        area = np.full(len(v), -1, 'i8')
        near = np.zeros(len(v), bool)
        near[np.unique(G.t[t])] = True
        if len(c):
            key = c*(self.lab.max()+2)+lab
            u, k = np.unique(key, return_inverse=True)
            s = np.bincount(k, w)
            cc, ll = u//(self.lab.max()+2), u % (self.lab.max()+2)
            step = self.step_at(v[cc, 0], v[cc, 2])
            new = np.zeros(len(cc))
            for r in np.unique(ll):
                q = ll == r
                new[q] = self.value(r, v[cc[q], 0], v[cc[q], 2], v[cc[q], 1])
            new += np.where(road[self.kind_of(cc)], 0, step)
            # a corner at a drop belongs to the area that lies nearer to it today
            off = np.abs(new-v[cc, 1])
            score = np.log(s+1e-9)-off/.15
            o = np.lexsort((score, cc))
            last = np.flatnonzero(np.r_[cc[o][1:] != cc[o][:-1], True])
            q = o[last]
            y[cc[q]], area[cc[q]] = new[q], ll[q]
        self.area = area
        # corners of lawn at a place that hard ground shares: they go with it (the walk's height, else the road's)
        kind = self.corner_kind
        sf, hd = np.flatnonzero(near & (area < 0)), np.flatnonzero(near & (area >= 0))
        if len(sf) and len(hd):
            d, k = cKDTree(v[hd]).query(v[sf], k=min(8, len(hd)), distance_upper_bound=.025)
            d, k = d.reshape(len(sf), -1), k.reshape(len(sf), -1)
            j = np.argmin(d+.001*np.isin(kind[hd[np.minimum(k, len(hd)-1)]], ROAD), 1)       # at the same height the walk first
            k, m = k[np.arange(len(k)), j], np.isfinite(d[np.arange(len(k)), j])
            q = hd[k[m]]
            y[sf[m]] += y[q]-v[q, 1]
            area[sf[m]] = area[q]
        # a corner of lawn on an edge of hard ground lies on that edge
        c, a, b, f = self.seams(t, near)
        soft_c, hard_e = soft[self.kind_of(c)], (area[a] >= 0) & (area[b] >= 0)
        m = soft_c & (area[c] < 0) & hard_e
        y[c[m]] = (y[a]*(1-f)+y[b]*f)[m]
        area[c[m]] = area[a[m]]
        self.follow(y, area, near)
        # the other corners on edges of others, unless a kerb stands between
        rc, re = np.isin(kind[c], ROAD), np.isin(kind[a], ROAD)
        stone = self.kerb_near(v[c, 0], v[c, 2])
        # a long edge of lawn beside a road that moved: its ends go along, together with all corners at their place
        m = (area[c] >= 0) & ((area[a] < 0) | (area[b] < 0)) & ~((rc != re) & stone)
        self.ends(y, area, c[m], a[m], b[m], f[m])
        for _ in range(3):
            e = y[a]*(1-f)+y[b]*f
            m = (np.abs(y[c]-e) < .05) & ~((rc != re) & stone)
            y[c[m]] = e[m]

    def ends(self, y, area, c, a, b, f):
        """moves the soft ends of edges until the edges meet the hard corners c that lie on them"""
        hard = np.zeros(self.weld.max()+1, bool)
        hard[self.weld[area >= 0]] = True
        wa, wb = (~hard[self.weld[q]] for q in (a, b))
        first, n = y.copy(), len(hard)
        for _ in range(30):
            off = y[c]-y[a]*(1-f)-y[b]*f
            m = np.abs(off) > .004
            if not m.any():
                break
            s = (1-f)**2*wa+f**2*wb
            q = np.where(m & (s > .02), off/np.maximum(s, .02), 0)
            i = np.r_[self.weld[a], self.weld[b]]
            d = np.r_[q*(1-f)*wa, q*f*wb]
            g = np.r_[(1-f)*wa, f*wb]*np.r_[m, m]
            move = np.bincount(i, d*g, n)/np.maximum(np.bincount(i, g, n), 1e-9)
            go = np.flatnonzero((area < 0) & self.near)
            y[go] += .8*move[self.weld[go]]
        # never by more than the hard ground itself moved there
        d = y-first
        big = np.flatnonzero(np.abs(d) > .6)
        y[big] = first[big]+np.sign(d[big])*.6

    def seams(self, t, near):
        """corners that lie on an edge of other triangles: corner, both ends of the edge, place between them"""
        G, w = self.now.G, self.weld
        v = G.v
        e = np.concatenate([G.t[t][:, [i, (i+1) % 3]] for i in range(3)])
        a, b = w[e[:, 0]], w[e[:, 1]]
        kind = np.isin(self.corner_kind[e[:, 0]], ROAD).astype('i8')
        key = np.minimum(a, b)*(w.max()+1)+np.maximum(a, b)
        _, first, count = np.unique(key, return_index=True, return_counts=True)
        e = e[first[count == 1]]                            # rims of what fits together
        c = np.unique(e)
        tree = sh.STRtree(sh.linestrings(np.stack([v[e[:, 0]][:, [0, 2]], v[e[:, 1]][:, [0, 2]]], 1)))
        i, j = tree.query(sh.points(v[c, 0], v[c, 2]), predicate='dwithin', distance=.006)
        c, e = c[i], e[j]
        p, a, b = (v[q][:, [0, 2]] for q in (c, e[:, 0], e[:, 1]))
        l = ((b-a)**2).sum(1)
        f = ((p-a)*(b-a)).sum(1)/np.maximum(l, 1e-12)
        d = np.sqrt(l)
        ok = (f*d > .008) & ((1-f)*d > .008) & (np.abs(v[c, 1]-v[e[:, 0], 1]*(1-f)-v[e[:, 1], 1]*f) < .06)
        ok &= near[c] & near[e[:, 0]] & near[e[:, 1]]
        self.table = c[ok], e[ok, 0], e[ok, 1], f[ok]
        return self.table

    def kerb_near(self, x, z, r=.3):
        """stands a kerb stone there?"""
        P = self.now.P
        if not hasattr(self, '_stones'):
            m = P.up & (np.isin(P.kind[P.piece], (KERBS,)) | (P.kind[P.piece] == LOOSE) & (self.N[P.piece] > .06))
            q = P.T.v[P.T.t[P.tri[m]]]
            n = np.concatenate([spread_nodes(q[:, i][:, [0, 2]], q[:, (i+1) % 3][:, [0, 2]], .2)[0] for i in range(3)]) if len(q) else np.zeros((0, 2))
            self._stones = cKDTree(n) if len(n) else None
        return np.zeros(len(x), bool) if self._stones is None else self._stones.query(np.c_[x, z], distance_upper_bound=r)[0] < r

    @property
    def corner_kind(self):
        if not hasattr(self, '_ck'):
            G = self.now.G
            self._ck = np.zeros(len(G.v), 'u1')
            self._ck[G.t[:, 0]] = G.kind; self._ck[G.t[:, 1]] = G.kind; self._ck[G.t[:, 2]] = G.kind
        return self._ck

    def kind_of(self, c):
        # index of a triangle with this corner, for tables that go by triangle
        if not hasattr(self, '_one'):
            G = self.now.G
            self._one = np.zeros(len(G.v), 'i8')
            for a in range(3):
                self._one[G.t[:, a]] = np.arange(len(G.t))
        return self._one[c]

    def follow(self, y, area, near):
        """lawn, beds and what lies under buildings: the change of the hard ground beside it, less with every metre"""
        N, G, R = self.now, self.now.G, self.now.R
        fixed = np.flatnonzero(near & (area >= 0))
        J, I = np.nonzero(self.lab >= 0)
        m = np.isin(self.lab[J, I], list(self.v))
        J, I = J[m], I[m]
        new = np.zeros(len(J))
        x, z = N.X[J, I], N.Z[J, I]
        for r in self.v:
            q = self.lab[J, I] == r
            new[q] = self.value(r, x[q], z[q], N.top[J, I][q])
        new += np.where(N.road[J, I], 0, self.step_at(x, z))
        D = np.full(N.X.shape, np.nan)
        D[J, I] = np.where(np.isfinite(self.lift[J, I]), self.lift[J, I], new-N.g[J, I])
        # cells with corners that were given a height count as well
        b = np.zeros(N.X.shape, bool); b[N.stair | N.wall | self.lid & (N.lid < N.g+.4)] = True
        cd, stay = coarse(D), coarse(b, how='any') & ~coarse(np.isfinite(D), how='any')
        val = np.where(np.isfinite(cd), cd, 0)
        # below a floor the ground may not rise, but go down with the ground beside it; below a wall as deep as the wall stands
        firm = coarse(N.stair | N.wall & ~(N.foot < N.g-.3), how='any')
        out = self.fade(np.isfinite(cd) | stay & firm, val)
        out = self.fade(np.isfinite(cd) | stay & (firm | (out > 0)), val)
        self.D = Raster((R.x0, R.z0), COARSE, cd.shape), out
        k = np.flatnonzero(near & (area < 0))
        y[k] += self.D[0].at(self.D[1], G.v[k, 0], G.v[k, 2])
        wgt = np.zeros(len(y))
        k = np.flatnonzero(near)
        wgt[k] = weight(self.entry, G.v[k, 0], G.v[k, 2])
        self.y, self.w, self.near = y, wgt, near

    @staticmethod
    def fade(know, val):
        """known cells keep their value, the others lie evenly between, less with every metre"""
        cd = val
        h, w = cd.shape
        n = np.arange(h*w).reshape(h, w)
        L2 = (COARSE/3.)**2                                 # fades with e per 3 m
        A = [np.full(h*w, 0.)]; rows = []
        I, Jn, V = [], [], []
        diag = np.full((h, w), L2)
        for a, c in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            I += [n[a].ravel(), n[c].ravel()]; Jn += [n[c].ravel(), n[a].ravel()]; V += [np.full(n[a].size, -1.)]*2
            diag[a] += 1; diag[c] += 1
        A = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(Jn))), shape=(h*w, h*w)).tocsr()+diags(diag.ravel())
        free = np.flatnonzero(~know.ravel()); have = np.flatnonzero(know.ravel())
        out = val.ravel().copy()
        if len(free) and len(have):
            out[free] = splu(A[free][:, free].tocsc(), permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True)).solve(-A[free][:, have]@out[have])
        return out.reshape(h, w)
