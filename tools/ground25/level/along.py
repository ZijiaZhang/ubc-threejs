"""Phase 2: everything that lies or stands on the ground goes along with it. Gives every corner of the object files its change."""
from relief import *

LOW, HIGH = -.45, .16                                     # m: a foot of a thing against the floor


def near_hit(rays, x, z, reach):
    """height of the nearest face of `rays` within reach, NaN if there is none"""
    y = rays.down(x, z)[1]
    for r in (.03, .08, .15, .25, .4):
        if r > reach+1e-9:
            break
        m = np.flatnonzero(np.isnan(y))
        if not len(m):
            break
        a = np.arange(8)*np.pi/4
        q = np.stack([rays.down(x[m]+r*np.cos(t), z[m]+r*np.sin(t))[1] for t in a])
        with np.errstate(all='ignore'):
            y[m] = np.where(np.isfinite(q).any(0), np.nanmean(q, 0), np.nan)
    return y


class Along:
    def __init__(self, now, relief, new, entry, say=print):
        """new: heights of all ground corners after phase 1 of every place"""
        self.now, self.relief, self.entry, self.say, self.notes = now, relief, entry, say, []
        N, G, P, T = now, now.G, now.P, now.T
        self.N, self.skin, self.seat = relief.N.copy(), relief.skin, relief.seat
        v = G.v.copy(); v[:, 1] = new
        self.v = v
        st = N.stand
        tri, kind = v[G.t[st]], G.kind[st]
        road = np.isin(kind, ROAD)
        self.all, self.on_road, self.off_road, self.hard = Rays(tri), Rays(tri[road]), Rays(tri[~road]), Rays(tri[np.isin(kind, HARD+GRAVEL)])
        self.dy, self.w = np.zeros(len(T.v)), np.zeros(len(T.v))
        self.done = np.zeros(P.n, bool)
        self.trust, self.high = np.full(len(T.v), np.inf), np.ones(P.n, bool)      # how far a corner lay from its usual height
        if P.n:
            self.stacks()
            self.loose()
            self.kerbs()
            self.skins()
            self.together()
            self.beneath()
            self.sides()
        self.lines()
        self.floors()
        if P.n:
            self.afar()
            self.things()

    def lines(self):
        """paint that belongs to the ground (kind 21) stays as high above the road as it was"""
        N, G = self.now, self.now.G
        t = G.t[np.flatnonzero(N.near & G.paint)]
        self.paint = np.unique(t)
        if not len(t):
            return
        v, c = G.v, t.ravel()
        d = (np.repeat(v[t].mean(1), 3, 0)-v[c])[:, [0, 2]]
        q = v[c][:, [0, 2]]+d*np.minimum(.02/np.maximum(np.hypot(*d.T), 1e-9), .5)[:, None]
        old, new = (r.down(q[:, 0], q[:, 1], h)[1] for r, h in ((N.ground, v[c, 1]+.05), (self.all, 400.)))
        gap = v[c, 1]-old
        ok = np.isfinite(gap) & np.isfinite(new) & (gap > -.03) & (gap < .05)
        near = ok & (np.abs(new-v[c, 1]) < 1.5)
        u, k = np.unique(c[near], return_inverse=True)
        self.v[u, 1] = np.bincount(k, (new+np.clip(gap, .006, .012))[near])/np.bincount(k)
        # not below the road between its corners, nor below the flat paving it lay on
        P, T = N.P, N.T
        m = P.up & (P.kind[P.piece] == LOOSE) if P.n else np.zeros(0, bool)
        q = T.t[P.tri[m]] if P.n else np.zeros((0, 3), 'i8')
        lid = T.v.copy(); lid[:, 1] += self.dy
        was, now = Rays(T.v[q]), Rays(lid[q])
        W = np.array([(4, 1, 1), (1, 4, 1), (1, 1, 4), (1, 1, 1), (6, 6, 1), (1, 6, 6), (6, 1, 6)], 'f8')
        W /= W.sum(1, keepdims=True)
        p = np.einsum('kc,tcd->tkd', W, v[t])
        x, z = p[..., 0].ravel(), p[..., 2].ravel()
        h = was.down(x, z, p[..., 1].ravel())[1]
        on = h > p[..., 1].ravel()-.03
        for _ in range(3):
            p = np.einsum('kc,tcd->tkd', W, self.v[t])
            g = self.all.down(x, z, p[..., 1].ravel()+.15)[1]
            b = now.down(x[on], z[on], p[..., 1].ravel()[on]+.06)[1]
            g[on] = np.fmax(g[on], b)
            g = g.reshape(p.shape[:2])
            lack = np.nan_to_num(g+.004-p[..., 1], nan=0.).max(1)
            up = np.zeros(len(v))
            np.maximum.at(up, t.ravel(), np.repeat(np.where(lack > .0005, np.minimum(lack, .06), 0), 3))
            if not up.any():
                break
            m = np.isin(np.arange(len(v)), u)
            self.v[m, 1] += up[m]

    # ---- paving
    def stacks(self):
        """a piece on another piece keeps its height above that one"""
        N, P = self.now, self.now.P
        m = P.up & (P.kind[P.piece] == LOOSE)
        t = P.T.v[P.T.t[P.tri[m]]]
        if not len(t):
            return
        c, own = t.mean(1), P.piece[m]
        area = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2
        r = P.rays((LOOSE,))
        y, below, gap = c[:, 1]-.0004, np.full(len(c), -1), np.full(len(c), np.nan)
        for _ in range(3):
            q = np.flatnonzero(below < 0)
            j, h = r.down(c[q, 0], c[q, 2], y[q])
            ok = (j >= 0) & (c[q, 1]-h < .06)
            other = np.where(ok, r.own[j], -1)
            same = other == own[q]
            y[q[same]] = h[same]-.0004
            k = ok & ~same
            below[q[k]], gap[q[k]] = other[k], c[q[k], 1]-h[k]
        g = N.ground.down(c[:, 0], c[:, 2])[1]
        k = (below >= 0) & (c[:, 1]-gap > g-.001)               # what lies below the ground carries nothing
        total = np.bincount(own, area, P.n)
        key = own[k]*P.n+below[k]
        u, i = np.unique(key, return_inverse=True)
        share = np.bincount(i, area[k])
        lift = np.bincount(i, gap[k]*area[k])/np.maximum(share, 1e-9)
        a, b = u//P.n, u % P.n
        ok = share > .4*total[a]
        a, b, lift = a[ok], b[ok], np.clip(lift[ok], .003, .05)
        for _ in range(3):
            self.N[a] = np.where(np.isin(a, b), self.N[a], self.N[b]+lift)
            self.N[a] = self.N[b]+lift
        self.notes.append(f'{len(np.unique(a))} pieces lie on other pieces')

    def inward(self, sel):
        """corners of upper faces of the chosen pieces: number, and a point 4 cm towards the middle of the face"""
        P = self.now.P
        t = P.T.t[P.tri[sel & P.up]]
        V = P.T.v
        c = t.ravel()
        m = np.repeat(V[t].mean(1), 3, 0)
        d = (m-V[c])[:, [0, 2]]
        l = np.maximum(np.hypot(*d.T), 1e-9)
        p = V[c][:, [0, 2]]+d*np.minimum(.04/l, .5)[:, None]
        u, first = np.unique(c, return_index=True)
        return u, p[first]

    def plane(self, rays, i, x, z):
        """height of the triangles i at x, z, also a little outside of them"""
        a, b, c = (rays.t[i, k] for k in range(3))
        det = (b[:, 0]-a[:, 0])*(c[:, 2]-a[:, 2])-(b[:, 2]-a[:, 2])*(c[:, 0]-a[:, 0])
        det = np.where(np.abs(det) < 1e-9, np.nan, det)
        v = ((x-a[:, 0])*(c[:, 2]-a[:, 2])-(z-a[:, 2])*(c[:, 0]-a[:, 0]))/det
        w = ((z-a[:, 2])*(b[:, 0]-a[:, 0])-(x-a[:, 0])*(b[:, 2]-a[:, 2]))/det
        return a[:, 1]+v*(b[:, 1]-a[:, 1])+w*(c[:, 1]-a[:, 1])

    def loose(self):
        N, P, V = self.now, self.now.P, self.now.T.v
        sel = (P.kind[P.piece] == LOOSE) & ~P.made[P.piece]
        c, p = self.inward(sel)
        if not len(c):
            return
        own = P.of[c]
        x, z = V[c, 0], V[c, 2]
        i, _ = self.all.down(p[:, 0], p[:, 1])
        kind = np.where(i >= 0, N.G.kind[N.stand[i]], 255)
        r = np.isin(kind, ROAD)
        most = np.bincount(own, np.where(r, 1., -1.), P.n) > 0      # the piece lies mostly on a road
        self.high = ~most
        y, side = np.full(len(c), np.nan), np.zeros(len(c), bool)
        for rays, m in ((self.on_road, most[own]), (self.off_road, ~most[own])):
            q = np.flatnonzero(m)
            j, h = rays.down(p[q, 0], p[q, 1])
            e = self.plane(rays, np.maximum(j, 0), x[q], z[q]) if len(rays.t) and len(q) else h
            h = np.where(np.abs(e-h) < .02, e, h)
            y[q] = np.where(j >= 0, h, np.nan)
            # a corner over the edge of a kerb belongs to the side on which its slab lies
            q = q[j < 0]
            if len(q) and len(rays.t):
                y[q] = near_hit(rays, p[q, 0], p[q, 1], .4)
                side[q] = np.isfinite(y[q])
        y = np.where(np.isnan(y), self.all.down(p[:, 0], p[:, 1])[1], y)
        old = N.ground.down(p[:, 0], p[:, 1])[1]
        # marks and covers on a road are as good as flush
        mark = most & (P.kind == LOOSE) & (self.N < .045) & ((P.wide < 8) | (P.tag != 4))
        self.N[mark] = np.minimum(self.N[mark], .014)
        ok = np.isfinite(y) & np.isfinite(old)
        w = weight(self.entry, x, z)
        moved = self.all.down(p[:, 0], p[:, 1])[1]-old
        # what bridges a hollow of the ground cells goes with the floor one sees, not with the hollow
        n = self.N[own]
        n = np.where((n > .06) & np.isfinite(old) & ~side, np.clip(V[c, 1]-old, np.minimum(.008, n), n), n)
        n, m = self.crest(c, own, n, V[c, 1]-old, side)
        if len(m):                                          # above the road before it, or level with the walk behind it
            R, W = near_hit(self.on_road, x[m], z[m], .4), near_hit(self.hard, x[m], z[m], .25)
            top = np.where(W-R > .03, W+.006, R+np.clip(n[m], .04, .16))
            y[m] = np.where(np.isfinite(top), top-n[m], y[m])
        gap = np.where(side, 0, V[c, 1]-old-n)
        full = y+n-V[c, 1]
        seat, was, part = (N.R.at(q, x, z) for q in (self.seat[0], N.top, self.seat[1]))
        m = ok & (gap > .05) & np.isfinite(seat) & (np.abs(was-V[c, 1]) < .15) & (np.abs(y+n-seat) > .05)
        full[m] = (part*(seat-V[c, 1]))[m]; moved[m] = 0
        # a corner of a single tile over a hole: with the other corners, not down into the hole
        q = ok & ~m & (gap > .05) & (P.wide[own] < 1.2)
        has = np.bincount(own[m], minlength=P.n)
        mean = np.bincount(own[m], full[m], P.n)/np.maximum(has, 1)
        full = np.where(q & (has[own] > 0), mean[own], np.where(q & (gap > .3) & (np.abs(moved) < np.abs(full)), moved, full))
        m |= q & (has[own] > 0)
        self.trust[c] = np.where(m, .02, np.where(np.abs(y+n-seat) < .03, .01, np.abs(gap)+.005))
        self.dy[c] = np.where(ok, w*full+(1-w)*moved, 0)
        self.w[c] = np.where(ok, w+.001, 0)
        top = np.zeros(len(V), bool); top[c] = True
        self.clear(sel & P.up)
        self.lower(sel, top)
        self.done[(P.kind == LOOSE) & ~P.made] = True

    def crest(self, c, own, n, high, side):
        """a kerb and the gutter before it in one piece: right above a lower corner of the paving lies the top of the kerb, it
        and the face behind it keep their height. n: usual height of every corner c, high: that of today. Returns the
        heights and which corners those are"""
        P, V, none = self.now.P, self.now.T.v, np.zeros(0, 'i8')
        up = (high-n > .05) & (high < .3)
        k = np.flatnonzero(up & ~side)
        if not len(k):
            return n, none
        low = np.flatnonzero(high < .04)
        if not len(low):
            return n, none
        near = cKDTree(V[c[low]][:, [0, 2]]).query_ball_point(V[c[k]][:, [0, 2]], .07)
        k = k[[(V[c[low[j]], 1] < V[c[i], 1]-.05).any() for i, j in zip(k, near)]]
        if not len(k):
            return n, none
        # faces that hang together
        t = P.T.t[P.tri[P.up & np.isin(P.piece, np.unique(own[k]))]]
        q = np.unique(t)
        r = np.rint(V[q]*2000).astype('i8')
        w = np.zeros(len(V), 'i8')
        w[q] = np.unique((r[:, 0]*73856093) ^ (r[:, 1]*19349663) ^ (r[:, 2]*83492791) ^ (P.of[q]*2654435761), return_inverse=True)[1]
        g = np.full(len(V), -1, 'i8')
        g[q] = number(np.r_[w[t[:, 0]], w[t[:, 0]]], np.r_[w[t[:, 1]], w[t[:, 2]]], w.max()+1)[w[q]]
        g = g[c]
        # an even crest, not a wide walk that hangs over a hollow
        q = np.unique(g[k])
        q = q[[r >= 0 and np.ptp(np.percentile(high[(g == r) & ~side], (10, 90))) < .06 and np.percentile(high[(g == r) & ~side], 10) > .05 for r in q]]
        m = up & np.isin(g, q)
        if not m.any():
            return n, none
        u, i = np.unique(g[m], return_inverse=True)
        n = n.copy()
        n[m] = np.array([np.median(high[m & ~side][g[m & ~side] == j]) for j in u])[i]
        return n, np.flatnonzero(m)

    def clear(self, m):
        """wide paving with few corners rises where the ground would come through between them"""
        N, P, V = self.now, self.now.P, self.now.T.v
        # what other paving hides carries nobody: beneath() puts it down again
        k = np.flatnonzero(m)
        t = P.T.t[P.tri[k]]
        k = k[~self.covered(t, P.piece[k])[0]]
        t = P.T.t[P.tri[k]]
        used = np.unique(t)
        if not len(used):
            return
        q = np.rint(V[used]*1000).astype('i8')
        same = np.zeros(len(V), 'i8')
        same[used] = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)[1]
        x, z = (np.concatenate([(a+d).ravel() for d in (0, .125)]) for a in (N.X, N.Z))
        g = self.all.down(x, z)[1]
        ok = np.isfinite(g) & (weight(self.entry, x, z) > 0)
        x, z, g = x[ok], z[ok], g[ok]
        v = V.copy(); v[:, 1] += self.dy
        now = v[:, 1].copy()
        for _ in range(8):
            r = Rays(v[t])
            i, h = r.down(x, z, g+.3)
            k = np.flatnonzero((i >= 0) & (h < g+.0035) & (h > g-.06))
            if not len(k):
                break
            c = t[i[k]]
            p = v[c]
            A = np.stack([p[..., 0], p[..., 2], np.ones(c.shape)], 1)
            good = np.abs(np.linalg.det(A)) > 1e-6
            c, k = c[good], k[good]
            b = np.clip(np.linalg.solve(A[good], np.stack([x[k], z[k], np.ones(len(k))], 1)[..., None])[..., 0], 0, 1)
            up = np.zeros(same.max()+1)
            np.maximum.at(up, same[c].ravel(), (b*((g[k]+.005-h[k])/(b**2).sum(1))[:, None]).ravel())
            v[used, 1] = np.minimum(v[used, 1]+up[same[used]], now[used]+.05)
        self.dy[used] = v[used, 1]-V[used, 1]

    def lower(self, sel, top):
        """the other corners of these pieces go with the nearest upper corner of the same piece; what reached into the ground
        still does"""
        N, P, V = self.now, self.now.P, self.now.T.v
        a = np.unique(P.T.t[P.tri[sel]])
        rest, c = a[~top[a]], a[top[a]]
        if not len(rest) or not len(c):
            return
        far = 1000.
        d, k = cKDTree(np.c_[V[c, 0], V[c, 2], P.of[c]*far]).query(np.c_[V[rest, 0], V[rest, 2], P.of[rest]*far])
        ok = d < 500
        self.dy[rest[ok]], self.w[rest[ok]] = self.dy[c[k[ok]]], self.w[c[k[ok]]]
        self.deeper(rest[ok])

    def deeper(self, c):
        """bottoms that stood in the ground reach 3 cm below the lowest ground beside them"""
        N, V = self.now, self.now.T.v
        x, z = V[c, 0], V[c, 2]
        old = near_hit(N.ground, x, z, .08)
        q = np.stack([self.all.down(x+a, z+b)[1] for a, b in ((0, 0), (.1, 0), (-.1, 0), (0, .1), (0, -.1), (.08, .08), (-.08, -.08), (.08, -.08), (-.08, .08))])
        with np.errstate(all='ignore'):
            low = np.nanmin(q, 0)
        m = np.isfinite(low) & (V[c, 1] < old+.012) & (V[c, 1]+self.dy[c] > low-.02)
        # not on top of something: only what lies clearly below the upper side
        self.dy[c[m]] = np.minimum(self.dy[c[m]], (low-.03-V[c, 1])[m]*self.w[c[m]]+self.dy[c[m]]*(1-self.w[c[m]]))

    def kerbs(self):
        """the top of a kerb: level with the walk behind it where that is raised, else at one height above the road"""
        N, P, V = self.now, self.now.P, self.now.T.v
        sel = P.kind[P.piece] == KERBS
        c, p = self.inward(sel)
        if not len(c):
            return
        x, z = V[c, 0], V[c, 2]
        road_old = Rays(N.G.v[N.G.t[N.stand[np.isin(N.G.kind[N.stand], ROAD)]]])
        own = P.of[c]
        was = V[c, 1]-near_hit(road_old, x, z, .4)
        # stones of one line have one height
        m = np.flatnonzero(P.kind == KERBS)
        with np.errstate(all='ignore'):
            h = np.full(P.n, np.nan)
            o = np.argsort(own, kind='stable')
            for q in np.split(o, np.flatnonzero(np.diff(own[o]))+1):
                h[own[q[0]]] = np.nanmedian(was[q])
        mid = ((P.lo+P.hi)/2)[m][:, [0, 2]]
        k = min(24, len(m))
        d, i = cKDTree(mid).query(mid, k=k)
        d, i = d.reshape(len(m), -1), i.reshape(len(m), -1)
        same = (d < 9) & (P.tag[m][i] == P.tag[m][:, None]) & (np.abs(np.nan_to_num(h[m][i], nan=9)-np.nan_to_num(h[m], nan=9)[:, None]) < .06)
        with np.errstate(all='ignore'):
            even = np.nanmedian(np.where(same, h[m][i], np.nan), 1)
        height = np.full(P.n, np.nan)
        height[m] = np.clip(even, .04, .16)
        R, W = near_hit(self.on_road, x, z, .4), near_hit(self.hard, x, z, .25)
        G = self.all.down(p[:, 0], p[:, 1])[1]
        a, b = R+height[own], W+.006
        target = np.fmax(a, np.where(W-R > .03, b, np.nan))
        # no road beside it: at its usual height above the ground
        target = np.where(np.isfinite(target), target, G+np.clip(self.N[own], .0, .16))
        moved = G-N.ground.down(p[:, 0], p[:, 1])[1]
        w = weight(self.entry, x, z)
        self.dy[c] = np.nan_to_num(w*(target-V[c, 1])+(1-w)*moved)
        self.w[c] = np.where(np.isfinite(target) & np.isfinite(moved), w+.001, 0)
        top = np.zeros(len(V), bool); top[c] = True
        self.lower(sel, top)
        self.trust[c] = .03
        self.done[P.kind == KERBS] = True

    def together(self):
        """corners of paving that were in one place stay in one place, unless a kerb now stands between them"""
        P, V = self.now.P, self.now.T.v
        m = P.up & np.isin(P.kind[P.piece], (LOOSE, KERBS))
        c = np.unique(P.T.t[P.tri[m]])
        c = c[np.isfinite(self.trust[c])]
        if not len(c):
            return
        pr = cKDTree(V[c]*[1, 1.25, 1]).query_pairs(.025, output_type='ndarray')
        a, b = c[pr[:, 0]], c[pr[:, 1]]
        kerb = P.kind[P.of] == KERBS
        d = np.abs(self.dy[a]-self.dy[b])
        ok = (P.of[a] != P.of[b]) & ((kerb[a] == kerb[b]) | (d < .04)) & ((self.high[P.of[a]] == self.high[P.of[b]]) | (d < .04))
        # only where they part
        was = V[a, 1]-V[b, 1]
        ok &= np.abs(was+self.dy[a]-self.dy[b]) > np.abs(was)+.004
        a, b = a[ok], b[ok]
        if not len(a):
            return
        u = np.unique(np.r_[a, b])
        was, t = self.dy.copy(), np.zeros(len(V))
        t[u] = self.trust[u]**-2
        A, B = np.r_[a, b, u], np.r_[b, a, u]
        dn = np.bincount(A, t[B], len(V))
        for _ in range(10):
            self.dy[u] = (np.bincount(A, t[B]*self.dy[B], len(V))/np.maximum(dn, 1e-12))[u]
        # the under side of the same piece goes along
        more = self.dy-was
        own = np.unique(P.of[u[np.abs(more[u]) > 5e-4]])
        top = np.zeros(len(V), bool); top[c] = True
        w = np.unique(P.T.t[P.tri[np.isin(P.piece, own)]])
        rest, c = w[~top[w]], w[top[w]]
        if len(rest) and len(c):
            d, k = cKDTree(np.c_[V[c, 0], V[c, 2], P.of[c]*1000.]).query(np.c_[V[rest, 0], V[rest, 2], P.of[rest]*1000.])
            ok = d < 500
            self.dy[rest[ok]] += more[c[k[ok]]]

    def covered(self, t, own):
        """which of these upper triangles lie below another piece among them, and their area"""
        V = self.now.T.v
        if not len(t):
            return np.zeros(0, bool), np.zeros(0)
        c = V[t].mean(1)
        i, h = Rays(V[t]).down(c[:, 0], c[:, 2])
        area = np.linalg.norm(np.cross(V[t][:, 1]-V[t][:, 0], V[t][:, 2]-V[t][:, 0]), axis=1)/2
        return (i >= 0) & (own[i] != own) & (h > c[:, 1]+.002) & (h < c[:, 1]+.6), area

    def beneath(self):
        """paving that was hidden by other paving stays hidden, the bed below the slabs as well"""
        P, V = self.now.P, self.now.T.v
        sel = np.isin(P.kind[P.piece], (LOOSE, SHEET))
        k = np.flatnonzero(P.up & sel)
        t = P.T.t[P.tri[k]]
        if not len(t):
            return
        own = P.piece[k]
        under, area = self.covered(t, own)
        hidden = np.bincount(own, area*under, P.n) > .6*np.maximum(np.bincount(own, area, P.n), 1e-9)
        a, b = t[~hidden[own]], t[hidden[own]]
        if not len(a) or not len(b):
            return
        c, p = self.inward(sel & hidden[P.piece])
        # at the corners
        v = V.copy(); v[:, 1] += self.dy
        first = v[:, 1].copy()
        lid, old = Rays(v[a]), Rays(V[a])
        i, h = old.down(p[:, 0], p[:, 1])
        now, gap = near_hit(lid, p[:, 0], p[:, 1], .1), h-V[c, 1]
        ok = (i >= 0) & (gap > 0) & np.isfinite(now)
        # no deeper than needed: parts of it may be in sight
        c, want = c[ok], now[ok]-.004
        v[c, 1] = np.minimum(v[c, 1], want)
        # and between them, where the hidden piece comes through
        lo, hi = V[b].min((0, 1)), V[b].max((0, 1))
        x, z = (q.ravel() for q in np.meshgrid(np.arange(lo[0], hi[0], .12), np.arange(lo[2], hi[2], .12)))
        i, h = old.down(x, z)
        m = i >= 0
        x, z, h = x[m], z[m], h[m]
        j, g = Rays(V[b]).down(x, z, h+.001)
        m = (j >= 0) & (g < h-.002)
        x, z, top = x[m], z[m], lid.down(x[m], z[m])[1]
        used = np.unique(b)
        q = np.rint(V[used]*1000).astype('i8')
        same = np.zeros(len(V), 'i8')
        same[used] = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)[1]
        for _ in range(8):
            i, h = Rays(v[b]).down(x, z, top+.3)
            k = np.flatnonzero((i >= 0) & (h > top-.004))
            if not len(k):
                break
            c = b[i[k]]
            q = v[c]
            A = np.stack([q[..., 0], q[..., 2], np.ones(c.shape)], 1)
            good = np.abs(np.linalg.det(A)) > 1e-6
            c, k = c[good], k[good]
            w = np.clip(np.linalg.solve(A[good], np.stack([x[k], z[k], np.ones(len(k))], 1)[..., None])[..., 0], 0, 1)
            down = np.zeros(same.max()+1)
            np.maximum.at(down, same[c].ravel(), (w*((h[k]-top[k]+.006)/(w**2).sum(1))[:, None]).ravel())
            v[used, 1] = np.minimum(v[used, 1], np.maximum(v[used, 1]-down[same[used]], first[used]-.25))
        c = np.flatnonzero(first-v[:, 1] > 1e-5)
        if not len(c):
            return
        self.dy[c] = v[c, 1]-V[c, 1]
        up = np.zeros(len(V), bool); up[c] = True
        m = np.zeros(P.n, bool); m[P.of[c]] = True
        self.lower(sel & m[P.piece] & (P.kind[P.piece] == LOOSE), up)
        self.notes.append(f'{int(m.sum())} pieces stay hidden below other paving')

    def sides(self):
        """upright faces, rims and joints that are pieces of their own (ends of kerbs, edges of slabs, thin things in the paving)
        go with the edge of the paving they touch"""
        N, P, V = self.now, self.now.P, self.now.T.v
        may = np.isin(P.kind, (RIGID, LONG)) & (P.tag >> 4 & 3 == 0) & (P.tag < 64) & ~self.done
        m = may & (P.rim | (P.flat < .1*P.total) & (P.low < .06) & (P.hi[:, 1]-P.lo[:, 1] < .5))
        has = np.flatnonzero(P.of >= 0)
        # what nowhere stands up from the paving
        c = has[(may & ~m & (P.hi[:, 1]-P.lo[:, 1] < 1.5))[P.of[has]]]
        up = P.up & np.isin(P.kind[P.piece], (LOOSE, KERBS))
        t = P.T.t[P.tri[up]]
        if not len(t):
            return
        if len(c):
            r, x, z = Rays(V[t]), V[c, 0], V[c, 2]
            h = np.stack([r.down(x+a, z+b, V[c, 1]+.3)[1] for a, b in ((0, 0), (.02, .01), (-.02, -.01), (.01, -.02), (-.01, .02))])
            with np.errstate(all='ignore'):
                over = V[c, 1]-np.nanmax(h, 0)
            own = P.of[c]
            most = np.full(P.n, -1.); np.fmax.at(most, own, over)
            m |= (np.bincount(own, over < .025, P.n) > .7*np.bincount(own, minlength=P.n)) & (most < .06)
        c = has[m[P.of[has]]]
        if not len(c):
            return
        # points every 10 cm along the edges of the paving, with their change
        e = np.unique(np.sort(np.concatenate([t[:, [i, (i+1) % 3]] for i in range(3)]), 1), axis=0)
        n = np.clip(np.ceil(np.linalg.norm(V[e[:, 1]]-V[e[:, 0]], axis=1)/.1), 1, 300).astype(int)
        i = np.repeat(np.arange(len(e)), n+1)
        f = (np.arange(len(i))-np.repeat(np.cumsum(n+1)-n-1, n+1))/n[i]
        p = V[e[i, 0]]+(V[e[i, 1]]-V[e[i, 0]])*f[:, None]
        dy, w = (q[e[i, 0]]*(1-f)+q[e[i, 1]]*f for q in (self.dy, self.w))
        rgb = P.T.rgba[:, :3].astype('i8')@np.array([1 << 16, 1 << 8, 1])
        _, ink = np.unique(rgb, return_inverse=True)
        d, k = cKDTree(np.c_[p, ink[e[i, 0]]*50.]).query(np.c_[V[c], ink[c]*50.], distance_upper_bound=.12)
        ok = np.isfinite(d)
        if not ok.all():
            q = np.flatnonzero(~ok)
            d, l = cKDTree(p).query(V[c[q]], distance_upper_bound=.12)
            k[q], ok[q] = l, np.isfinite(d)
        # the underside of a slab goes with the paving above it
        q = np.flatnonzero(~ok & P.rim[P.of[c]])
        if len(q):
            d, l = cKDTree(p*[1, .5, 1]).query(V[c[q]]*[1, .5, 1], distance_upper_bound=.4)
            k[q], ok[q] = np.where(np.isfinite(d), l, 0), np.isfinite(d)
        good = np.bincount(P.of[c], ok, P.n) >= .5*np.maximum(np.bincount(P.of[c], minlength=P.n), 1)
        good &= m
        ok &= good[P.of[c]]
        self.dy[c[ok]], self.w[c[ok]] = dy[k[ok]], w[k[ok]]
        lost = c[~ok & good[P.of[c]]]
        if len(lost):
            own = c[ok]
            d, k = cKDTree(np.c_[V[own], P.of[own]*50.]).query(np.c_[V[lost], P.of[lost]*50.])
            self.dy[lost], self.w[lost] = self.dy[own[k]], self.w[own[k]]
        self.deeper(c[good[P.of[c]]])
        self.done |= good
        self.notes.append(f'{int(good.sum())} edges and ends of kerbs and slabs')

    def skins(self):
        """paving laid by the tools for steps and walls, and the dark layer below it: the change of the floor at its place,
        looked up in space, because it may lie over the edge of a drop"""
        P, V = self.now.P, self.now.T.v
        kind = P.skin & (P.kind != STAY)
        self.done |= kind
        has = np.flatnonzero(P.of >= 0)
        c = has[kind[P.of[has]]]
        at, d = self.skin
        if not len(c) or not len(at):
            return
        k = min(6, len(at))
        r, i = cKDTree(at*[1, 2, 1]).query(V[c]*[1, 2, 1], k=k)
        r, i = r.reshape(len(c), -1), i.reshape(len(c), -1)
        w = 1/(r+.03)**2
        d = (w*d[i]).sum(1)/w.sum(1)*(1-smooth((r[:, 0]-1)/1.))
        # upper sides that are no fold: straight onto the new height
        N, y = self.now, V[c, 1]
        top, part = np.zeros(len(V), bool), self.now.R.at(self.seat[1], V[c, 0], V[c, 2])
        top[P.T.t[P.tri[P.up & P.skin[P.piece]]]] = True
        sheet = P.kind[P.of[c]] == SHEET
        new, was = (self.now.R.at(q, V[c, 0], V[c, 2]) for q in (self.seat[0], N.top))
        m = top[c] & np.isfinite(new) & (np.abs(was-y) < .15)
        # an edge over the lawn: the plane through the corners beside it, which know their height
        a, b = np.flatnonzero(m & ~sheet), np.flatnonzero(top[c] & ~np.isfinite(new) & ~sheet)
        if len(a) > 8 and len(b):
            xz = V[c][:, [0, 2]]
            _, u = np.unique(np.rint(xz[a]*50).astype('i8'), axis=0, return_index=True)
            a = a[u]
            k = min(12, len(a))
            r, i = cKDTree(np.c_[xz[a], y[a]*2]).query(np.c_[xz[b], y[b]*2], k=k)
            i = a[i]
            w = np.exp(-(r/.5)**2)*(r < 1.2)
            A = np.concatenate([np.ones((*i.shape, 1)), xz[i]-xz[b][:, None]], 2)
            h = part[i]*(new[i]-y[i])+y[i]
            W = w[..., None]*A
            M = A.transpose(0, 2, 1) @ W+np.diag([1e-9, .02, .02])
            z = np.linalg.solve(M, (W*h[..., None]).sum(1)[..., None])[:, 0, 0]
            ok = (w.sum(1) > .5) & (np.abs(z-y[b]-d[b]) < .06)
            d[b[ok]] = (z-y[b])[ok]
        d = np.where(m, part*(new-.008*sheet-y), d)
        s = weight(self.entry, V[c, 0], V[c, 2])
        self.dy[c], self.w[c] = d*s, .001+s
        self.trust[c[m]] = .01
        # and the other corners of the same piece with the nearest of these
        a, b = c[m & ~sheet], c[~top[c] & ~sheet]
        if len(a) and len(b):
            r, i = cKDTree(np.c_[V[a]*[1, .3, 1], P.of[a]*50.]).query(np.c_[V[b]*[1, .3, 1], P.of[b]*50.])
            q = r < 1
            self.dy[b[q]] = self.dy[a[i[q]]]

    # ---- things
    def floors(self):
        """the floor one sees, before and after: ground and loose pieces"""
        N, P, T = self.now, self.now.P, self.now.T
        new = T.v.copy(); new[:, 1] += self.dy
        self.t2 = new
        m = P.up & np.isin(P.kind[P.piece], (LOOSE, KERBS)) if P.n else np.zeros(0, bool)
        t = T.t[P.tri[m]] if P.n else np.zeros((0, 3), 'i8')
        g = N.G.t[N.stand]
        self.floor0 = Rays(np.concatenate([N.G.v[g], T.v[t]]))
        self.floor1 = Rays(np.concatenate([self.v[g], new[t]]))
        x, z = N.X.ravel(), N.Z.ravel()
        # laid paving beside steps lies high above the ground cells: from right above it, there and at its new height
        lid = np.where(N.cover >= 0, N.top, np.nan)
        new = lid+self.seat[1]*np.nan_to_num(self.seat[0]-lid)
        a, b = (r.down(x, z, np.fmax(np.nan_to_num(g, nan=300.)+.4, h.ravel()+.15))[1] for r, g, h in ((self.floor0, N.g.ravel(), lid), (self.floor1, self.all.down(x, z)[1], new)))
        self.top0, self.top1 = a.reshape(N.X.shape), b.reshape(N.X.shape)
        d = (b-a).reshape(N.X.shape)
        d[N.stair | N.wall] = 0
        on = np.isfinite(d).astype('f8')
        s = 1.2/STEP
        self.soft = nd.gaussian_filter(np.nan_to_num(d), s)/np.maximum(nd.gaussian_filter(on, s), 1e-3)

    def change(self, x, y, z):
        """change of the floor below points"""
        a, b = self.floor0.down(x, z, y+.3)[1], None
        # the same face after the change: from as high above the new floor
        b = self.floor1.down(x, z, np.where(np.isfinite(a), a, y)+self.now.R.at(self.soft, x, z)+.12)[1]
        d = b-a
        s = self.now.R.at(self.soft, x, z)
        return a, np.where(np.isfinite(d) & (np.abs(d-s) < .2), d, s)

    def afar(self):
        """what is drawn only from afar takes the change of the floor below it, and wide paving clears the ground"""
        N, P, V = self.now, self.now.P, self.now.T.v
        c = np.flatnonzero(P.of >= 0)
        c = c[P.kind[P.of[c]] == FAR]
        self.done |= P.kind == FAR
        if not len(c):
            return
        x, y, z = V[c].T
        w = weight(self.entry, x, z)
        self.dy[c], self.w[c] = np.nan_to_num(self.change(x, y, z)[1]), .001+w
        self.clear(P.up & (P.kind[P.piece] == FAR) & (P.tag[P.piece] < 16))

    def things(self):
        N, P, T, V = self.now, self.now.P, self.now.T, self.now.T.v
        has = np.flatnonzero(P.of >= 0)
        pl = (P.tag >> 4 & 3) > 0
        soft = lambda c: N.R.at(self.soft, V[c, 0], V[c, 2])
        go = ~self.done & (P.kind != STAY)
        c = has[(go & pl)[P.of[has]]]                           # leaves of hedges
        self.dy[c], self.w[c] = soft(c), .001+weight(self.entry, V[c, 0], V[c, 2])
        go &= ~pl
        # which pieces touch? points every 12 cm along their edges
        t = T.t[P.tri]; m = (go | (P.kind == STAY))[P.piece]
        t, own = t[m], P.piece[m]
        if not len(t):
            return
        A, B, O = [], [], []
        for i in range(3):
            A.append(V[t[:, i]]); B.append(V[t[:, (i+1) % 3]]); O.append(own)
        A, B, O = np.concatenate(A), np.concatenate(B), np.concatenate(O)
        n = np.clip(np.ceil(np.linalg.norm(B-A, axis=1)/.12), 1, 400).astype(int)
        i = np.repeat(np.arange(len(A)), n)
        f = (np.arange(len(i))-np.repeat(np.cumsum(n)-n, n))/n[i]
        q, o = A[i]+(B-A)[i]*f[:, None], O[i]
        k = np.floor(q/.04).astype('i8')
        key = (k[:, 0]*73856093) ^ (k[:, 1]*19349663) ^ (k[:, 2]*83492791) ^ (o.astype('i8')*2654435761)
        _, one = np.unique(key, return_index=True)
        q, o = q[one], o[one]
        pr = cKDTree(q).query_pairs(.07, output_type='ndarray')
        a, b = o[pr[:, 0]], o[pr[:, 1]]
        # what lies for a good part on something that stays, stays with it, and so does what lies on that
        stays = P.kind == STAY
        for turn in range(3):
            held = stays[o].copy()
            held[pr[:, 0][stays[b]]] = True; held[pr[:, 1][stays[a]]] = True
            m = stays[P.piece]
            on = Rays(T.v[T.t[P.tri[m]]])
            if len(on.t):
                h = on.down(q[:, 0], q[:, 2], q[:, 1]+.05)[1]
                held |= np.isfinite(h) & (h > q[:, 1]-.05)
            share = np.bincount(o, held, P.n)/np.maximum(np.bincount(o, minlength=P.n), 1)
            more = go & ~stays & (share > .4) & (P.wide > .3)
            if not more.any():
                break
            stays |= more
        go &= ~stays
        both = (a != b) & ~stays[a] & ~stays[b]
        g = number(a[both], b[both], P.n)
        on_wall = np.zeros(P.n, bool)
        touch = (a != b) & (stays[a] != stays[b])
        on_wall[np.where(stays[a[touch]], b[touch], a[touch])] = True
        self.group = g
        held = np.bincount(g[o], held & ~stays[o], P.n)/np.maximum(np.bincount(g[o], minlength=P.n), 1) > .25
        # feet
        x, y, z = q.T
        floor, d = self.change(x, y, z)
        foot = np.isfinite(floor) & (y-floor > LOW) & (y-floor < HIGH) & go[o]
        # a foot is what is lowest within the piece
        low = np.full(P.n, np.inf); np.minimum.at(low, g[o[foot]], (y-floor)[foot])
        foot &= y-floor < np.minimum(low[g[o]]+.12, HIGH)
        c = has[go[P.of[has]]]
        gc = g[P.of[c]]
        order = np.argsort(gc, kind='stable'); c, gc = c[order], gc[order]
        cut = np.flatnonzero(np.r_[True, gc[1:] != gc[:-1]]) if len(c) else np.zeros(0, int)
        fo = np.flatnonzero(foot); fo = fo[np.argsort(g[o[fo]], kind='stable')]
        fg = g[o[fo]]
        wall = np.zeros(P.n, bool); wall[g[np.flatnonzero(on_wall)]] = True
        count = dict(one=0, even=0, bent=0, wall=0, loose=0)
        self.moved = []
        lost = []
        for s, e in zip(cut, np.r_[cut[1:], len(c)]):
            id, cc = gc[s], c[s:e]
            f = fo[np.searchsorted(fg, id):np.searchsorted(fg, id, 'right')]
            lo, hi = V[cc].min(0), V[cc].max(0)
            size = np.hypot(hi[0]-lo[0], hi[2]-lo[2])
            if not len(f) or held[id]:
                if wall[id]:
                    count['wall'] += 1                          # stands on a wall that stays
                else:
                    lost.append((id, cc))
                continue
            v = d[f]
            if size < 4:
                dy = np.full(len(cc), np.median(v)); count['one'] += 1
            else:
                M = np.c_[np.ones(len(f)), x[f]-lo[0], z[f]-lo[2]]
                r = np.ones(len(f))
                for _ in range(4):
                    k = np.linalg.lstsq(M*r[:, None]+0, v*r, rcond=1e-3)[0]
                    r = 1/np.sqrt(1+((v-M@k)/.01)**2)
                if np.percentile(np.abs(v-M@k), 90) < .025 and np.hypot(*np.ptp(M[:, 1:], axis=0)) > .5*size:
                    dy = k[0]+k[1]*(V[cc, 0]-lo[0])+k[2]*(V[cc, 2]-lo[2]); count['even'] += 1
                else:
                    dy = soft(cc); count['bent'] += 1
            m = (lo+hi)/2
            self.dy[cc], self.w[cc] = dy, .001+weight(self.entry, m[:1], m[2:])[0]
            self.moved.append((lo, hi, float(np.median(dy))))
        # what hangs in the air belongs to the nearest thing with feet, if there is one within half a metre
        if lost:
            has2 = c[self.w[c] > 0]
            tree = cKDTree(V[has2]) if len(has2) else None
            for id, cc in lost:
                k = cc[::max(1, len(cc)//40)]
                if tree is not None:
                    r, i = tree.query(V[k], distance_upper_bound=.5)
                    if np.isfinite(r).any():
                        i = has2[i[np.argmin(r)]]
                        self.dy[cc], self.w[cc] = self.dy[i], self.w[i]
                        continue
                count['loose'] += 1
        # the last word for walls that stay: do they still reach into the ground?
        self.notes.append('things: '+', '.join(f'{v} {k}' for k, v in {'as one': count['one'], 'long, evenly': count['even'], 'long, with the ground': count['bent'], 'on walls that stay': count['wall'], 'without a foot, stay': count['loose']}.items() if v))

    # ---- what is only a point: plants, lamps, small things of the page
    def points(self, x, y, z, ring=0.):
        """change for things that stand at these points: with the bench or planter that holds them, else with the floor"""
        x, y, z = (np.asarray(q, 'f8') for q in (x, y, z))
        if not len(x):
            return np.zeros(0)
        floor, d = self.change(x, y+.3, z)
        if ring:
            a = np.arange(6)*np.pi/3
            q = np.stack([d]+[self.change(x+ring*np.cos(t), y+.3, z+ring*np.sin(t))[1] for t in a])
            d = np.median(q, 0)
        high = np.flatnonzero(y-np.nan_to_num(floor, nan=-1e9) > .12)
        boxes = getattr(self, 'moved', [])
        if len(high) and boxes:
            lo, hi, v = (np.array(q) for q in zip(*boxes))
            for k in high:
                m = np.flatnonzero((lo[:, 0] < x[k]+.05) & (hi[:, 0] > x[k]-.05) & (lo[:, 2] < z[k]+.05) & (hi[:, 2] > z[k]-.05) & (hi[:, 1] > y[k]-.4) & (lo[:, 1] < y[k]+.4))
                if len(m):
                    d[k] = v[m[np.argmin(np.prod((hi-lo)[m][:, [0, 2]], 1))]]
        return d
