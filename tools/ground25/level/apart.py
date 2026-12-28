"""Lays the surfaces of one square apart (rules in README.md, section "Crossings"). Only heights; every piece that is laid anew
takes its edges, joints and bevels along, whatever file they lie in."""
from functools import cached_property
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import splu
from layers import *

GAP, LEAST, NEAR = .004, .0025, .06                       # m above what carries a slab; least; how far a carrier may be
PATCH_INK = 62, 62, 63                                    # repair patches on the roads
FAR = .16                                                  # m, last rounds, for what still crosses
DEEP, OUT = .05, .04                                      # m the ground may go down below a piece, and beside it
PLANE = .007, .010                                        # a slab stays even if 95 % and all of it lift no higher than this
LAWNS, ASPHALT = (0, 2, 4, 5, 6, 7, 8, 1), (11, 13, 14, 15)


def green(c):
    r, g, b = c >> 16, c >> 8 & 255, c & 255
    return (c >= 0) & (g > 1.2*r) & (g > 1.5*b)


def lean(A, t, stay, at=None, under=80., most=25):
    """least squares that hardly goes below the target t. stay: weight that holds each unknown at `at`"""
    n = A.shape[1]
    at = np.zeros(n) if at is None else at
    w, x = np.ones(len(t)), at
    for _ in range(most):
        W = diags(w)
        x = splu((A.T@W@A+diags(stay)).tocsc()).solve(A.T@(w*t)+stay*at)
        new = np.where(A@x-t < -.001, under, 1.)
        if (new == w).all():
            break
        w = new
    return x


class Apart:
    def __init__(self, s, hand):
        self.s, self.hand, self.notes = s, hand, []
        P = s.P
        self.green = green(P['ink'])
        self.ring = np.isin(P['ink'], [INK(c) for c in RINGS])
        self.cell = np.array([s.src[k].get('cell', (0,))[0] if k >= 0 else 0 for k in P['src']])
        self.path = np.array([s.src[k]['path'] if k >= 0 else '' for k in P['src']])
        self.sheet = (P['kind'] == THING) & (P['ink'] == INK(SHEET_INK)) & (self.cell < 900)     # new asphalt beside flights has the same colour
        mid = (P['box'][:, :3]+P['box'][:, 3:])/2
        self.patch = (P['kind'] == THING) & (P['ink'] == INK(PATCH_INK))
        self.mid = mid
        # pieces that were covered when the light was baked and would be black on top: they stay as they are
        self.keep = np.zeros(len(P['kind']), bool)
        for path, x, z, *ink in hand['keep']:
            self.keep |= (self.path == path) & (P['ink'] == INK(ink)) & (np.abs(mid[:, 0]-x) < .06) & (np.abs(mid[:, 2]-z) < .06)
        self.sunk = np.zeros(len(s.v), bool)                    # corners of the old road sheet that went down
        self.boss = np.full(len(s.v), -1, 'i8')                  # the piece a corner goes with, -1: it went down by itself
        self.lips, self.gave, self.never = {}, {}, set()
        self.far = False                                        # last rounds: larger moves for what still crosses
        # faces of every piece
        self.order = np.argsort(s.piece, kind='stable')
        self.at = np.searchsorted(s.piece[self.order], np.arange(len(P['kind'])+1))
        self.whole = None

    @cached_property
    def cover(self):
        """share of every larger piece that lies hidden under the ground"""
        s, P = self.s, self.s.P
        out = np.zeros(len(P['kind']))
        U = np.flatnonzero((P['kind'] >= THING) & (self.at[1:] > self.at[:-1]) & (P['area'] > .5) & ~self.sheet)
        if len(U):
            _, _, x, z, y, O = self.points(U, .3)
            h = Cast(s.p[:s.ng]).first(x, z, y+BAND)[1]
            out[U] = np.bincount(O, h > y+.001, len(U))/np.maximum(np.bincount(O, minlength=len(U)), 1)
        return out

    @cached_property
    def held(self):
        """corners of the pieces to keep, and of the ground they lie on or in: these do not move"""
        s = self.s
        out = np.zeros(len(s.v), bool)
        U = np.flatnonzero(self.keep & (self.at[1:] > self.at[:-1]))
        if len(U):
            out[np.concatenate([s.c[self.faces(u)].ravel() for u in U])] = True
            _, _, x, z, y, _ = self.points(U, .15)
            g = self.stack(x, z, y, .3, .3)[0]
            c = s.c[g[(g >= 0) & (g < s.ng)]]
            c = c[c >= 0]
            one = self.ground_corners()
            at = np.zeros(one.max()+2, bool)
            at[one[c]] = True
            at[-1] = False
            out |= at[one]
        return out

    def faces(self, u):
        return self.order[self.at[u]:self.at[u+1]]

    # ---- points in pieces and what lies above and below them
    def points(self, U, step=.1):
        """points in the faces of the pieces U: face, weights of its corners, x, z, height as drawn, number in U"""
        F, B, O = [], [], []
        for k, u in enumerate(U):
            f = self.faces(u)
            h = step if self.s.P['area'][u] < 6 else step*1.6 if self.s.P['area'][u] < 40 else .25
            p = self.s.p[f]
            e = np.max([np.hypot(*(p[:, a]-p[:, b])[:, [0, 2]].T) for a, b in ((0, 1), (1, 2), (2, 0))], 0)
            n = np.clip(np.ceil(e/h), 1, 60).astype(int)
            for m in np.unique(n):
                g = f[n == m]
                i, j = np.meshgrid(np.arange(m+1), np.arange(m+1), indexing='ij')
                q = i+j <= m
                b = np.stack([i[q], j[q], m-i[q]-j[q]], 1)/m
                b = b*.98+.02/3
                F.append(np.repeat(g, len(b))); B.append(np.tile(b, (len(g), 1))); O.append(np.full(len(g)*len(b), k))
        F, B, O = np.concatenate(F), np.concatenate(B), np.concatenate(O)
        # a point needs not be asked twice
        x = np.einsum('nk,nkc->nc', B, self.s.p[F])
        q = np.unique(np.c_[O, np.rint(x[:, [0, 2]]*50).astype('i8')], axis=0, return_index=True)[1]
        F, B, O, x = F[q], B[q], O[q], x[q]
        o = np.argsort(O, kind='stable')
        return F[o], B[o], x[o, 0], x[o, 2], x[o, 1], O[o]

    def stack(self, x, z, y, up=.12, down=.12, most=9):
        """faces above and below the points, as drawn: number, height, weights"""
        s = self.s
        if self.whole is None:
            f = np.flatnonzero(~s.fine)
            self.whole = s_cast = Cast(s.p[f])
            s_cast.faces, s_cast.own = f, np.append(s.piece[f], -9)
        r = self.whole
        i, h = r.through(x, z, y+up, y-down, most, r.own)
        g = np.where(i >= 0, r.faces[i], -1)
        b = np.zeros(g.shape+(3,))
        k = g >= 0
        X, Z = np.broadcast_to(x[:, None], g.shape), np.broadcast_to(z[:, None], g.shape)
        b[k] = bary(s.p[g[k]], X[k], Z[k])
        return g, h, b

    def height(self, g, h, b):
        """present height of what stack() gave"""
        k = g >= 0
        out = np.full(g.shape, np.nan)
        out[k] = h[k]+(b[k]*self.s.lift(g[k])).sum(1)
        return out

    # ---- a slab onto what carries it
    def carriers(self, u, own, share):
        """pieces that may carry u"""
        s, P = self.s, self.s.P
        L = np.unique(own[own >= 0])
        a = P['area']
        ok = ((a[L] > a[u]) | ((a[L] == a[u]) & (L > u))) & (L != u) & ~np.isin(P['kind'][L], (*WATER, POND)) & ~self.sheet[L] & ~self.green[L] & ~self.ring[L]
        ok &= (L < THING) | (share(L) > .1)
        return L[ok]

    def raise_(self, U, gap=GAP, wide=NEAR, fall=False, most=None):
        """lifts every piece of U out of what carries it, large ones first; smaller ones lie on larger ones. A piece stays where it
        lies high enough, unless `fall`: then it comes down as well"""
        s, P = self.s, self.s.P
        U = np.array(sorted(U, key=lambda u: -P['area'][u]))
        F, B, x, z, y, O = self.points(U)
        g, h, b = self.stack(x, z, y)
        own = np.where(g >= 0, s.piece[g], -1)
        first = np.searchsorted(O, np.arange(len(U)+1))
        done = np.zeros(len(s.v), bool)
        change = np.zeros(len(s.v))
        for k, u in enumerate(U):
            m = np.s_[first[k]:first[k+1]]
            n = m.stop-m.start
            now = y[m]+(B[m]*s.lift(F[m])).sum(1)
            L = self.carriers(u, own[m], lambda q: np.array([(own[m] == v).any(1).mean() for v in q]))
            hh = self.height(g[m], h[m], b[m])
            q = np.where(np.isin(own[m], L) & (np.abs(hh-now[:, None]) < wide), hh, np.nan)
            up = np.nanmax(np.where(np.isfinite(q), q, -np.inf), 1)
            on = np.isfinite(up)
            if on.sum() < 3 or on.mean() < .5:
                self.lips[u] = dict(why='hangs', share=round(float(on.mean()), 2))
                continue
            f = self.faces(u)
            c = np.unique(s.c[f])
            cl = np.unique(together(s.v[c]*[1, .1, 1]), return_inverse=True)[1]        # corners at one place in plan are one
            N = cl.max()+1
            local = np.searchsorted(c, s.c[F[m]])
            A = csr_matrix((B[m].ravel(), (np.repeat(np.arange(n), 3), cl[local].ravel())), shape=(n, N))
            need = (up-now)[on]+gap
            t = need if fall else np.maximum(need, 0)
            A1 = A[on]
            xz = np.stack([np.bincount(cl, s.v[c, a], N)/np.bincount(cl) for a in (0, 2)], 1)
            mid = xz.mean(0)
            size = max(np.abs(xz-mid).max(), .1)
            R = np.c_[(xz-mid)/size, np.ones(N)]
            r = lean(csr_matrix(A1@R), t, np.array([.02, .02, 1e-6])*len(t))
            even = R@r
            least = need-gap+LEAST
            lack = max(0., float((least-A1@even).max()))
            even = even+lack
            over = A1@even-t                                    # higher than it must
            how, d = 'even', even
            if (np.percentile(over, 95) > PLANE[0] or over.max() > PLANE[1]) and N > 3:
                e = lean(A1, t, np.full(N, .004*len(t)/N), R@r)
                for _ in range(12):
                    v = least-A1@e
                    bad = np.flatnonzero(v > 1e-5)
                    if not len(bad):
                        break
                    W = A1[bad]
                    step = W.multiply((v[bad]/np.asarray(W.multiply(W).sum(1)).ravel())[:, None]).tocoo()
                    up_ = np.zeros(N)
                    np.maximum.at(up_, step.col, step.data)
                    e = e+up_
                q95 = lambda o: np.percentile(o, 95)
                o2 = A1@e-t
                if q95(o2) < .8*q95(over) or o2.max() < .7*over.max():
                    how, d, over = 'bent', e, o2
            was = now[on]-up[on]
            # better than it was?
            mm = lambda v: round(float(v)*1000, 1)
            self.lips[u] = dict(why=how, n=int(n), corners=int(N), over95=mm(np.percentile(over, 95)), over=mm(over.max()), lip=mm((was+A1@d).max()),
                                was=[mm(v) for v in np.percentile(was, (0, 5, 50, 95, 100))], moved=mm(np.abs(d).max()))
            if not fall and ((np.percentile(over, 95) > (.05 if self.far else .025) and not most) or np.abs(d).max() > (most or (FAR if self.far else .05 if P['kind'][u] == HOUSE else .07))):
                self.lips[u]['why'] = 'left'
                continue
            s.dy[c] += d[cl]
            change[c] = d[cl]
            self.boss[c] = u
            done[c] = True
        self.along(U[[self.lips[u]['why'] not in ('left', 'hangs') for u in U]], change, done)

    def along(self, U, change, done):
        """edges, joints and bevels follow the pieces U: change = what their corners did, done = these corners"""
        s = self.s
        if not len(U):
            return
        f = np.concatenate([self.faces(u) for u in U])
        lo, hi = s.p[f].min((0, 1))-.05, s.p[f].max((0, 1))+.05
        # 1. the sides of the same body: as the nearest corner of its upper faces
        for k in np.unique(s.P['src'][U]):
            src = s.src[k]
            q, n0 = src['file'], src['first']
            here = done[n0:n0+src['n']]
            bodies = np.unique(q.body[here])
            m = np.isin(q.body, bodies)
            top = np.zeros(src['n'], bool)
            top[q.t[q.up]] = True
            a, c = np.flatnonzero(m & top), np.flatnonzero(m & ~top)
            if len(c):
                far = 1000.
                d, i = cKDTree(np.c_[q.v[a][:, [0, 2]], q.v[a, 1]*.05, q.body[a]*far]).query(np.c_[q.v[c][:, [0, 2]], q.v[c, 1]*.05, q.body[c]*far])
                ok = d < (.05 if src['what'] == 'house' else .16)
                c, i = c[ok], a[i[ok]]
                # what was already laid anew in this round keeps its own height
                k2 = here[i]
                s.dy[n0+c[k2]] += change[n0+i[k2]]
                self.boss[n0+c[k2]] = self.boss[n0+i[k2]]
                done[n0+c[k2]] = True
        # 2. other small bodies that lie on them or hang at their edges
        r = Cast(s.p[f])
        cc = change[s.c[f]]
        R = 10.                                                 # cells of 10 cm that the pieces touch
        w, h = int((hi[0]-lo[0])*R)+3, int((hi[2]-lo[2])*R)+3
        grid = np.zeros((h, w), bool)
        F, B, x, z, y, O = self.points(U, .08)
        grid[((z-lo[2])*R).astype(int), ((x-lo[0])*R).astype(int)] = True
        from scipy import ndimage as nd
        grid = nd.binary_dilation(grid, np.ones((3, 3)))
        rank = s.P['area'][U].max()
        for src in s.src:
            if src['what'] == 'cell':
                continue
            q, n0 = src['file'], src['first']
            v = q.v
            m = (v[:, 0] > lo[0]) & (v[:, 0] < hi[0]) & (v[:, 2] > lo[2]) & (v[:, 2] < hi[2]) & (v[:, 1] > lo[1]-.3) & (v[:, 1] < hi[1]+.1)
            c = np.flatnonzero(m & ~done[n0:n0+src['n']])
            if not len(c):
                continue
            c = c[grid[((v[c, 2]-lo[2])*R).astype(int), ((v[c, 0]-lo[0])*R).astype(int)]]
            if not len(c):
                continue
            best, d, who = np.full(len(c), np.nan), np.zeros(len(c)), np.zeros(len(c), 'i8')
            for a, e in ((0, 0), (.03, 0), (-.03, 0), (0, .03), (0, -.03)):
                j, hy = r.first(v[c, 0]+a, v[c, 2]+e, v[c, 1]+.3)
                rel = v[c, 1]-hy
                ok = (j >= 0) & (rel < .035) & np.isnan(best)
                best[ok] = rel[ok]
                who[ok] = s.piece[f[j[ok]]]
                d[ok] = (np.clip(bary(s.p[f[j[ok]]], v[c[ok], 0]+a, v[c[ok], 2]+e), 0, 1)*cc[j[ok]]).sum(1)
            size = np.bincount(q.body)
            hit = np.bincount(q.body[c], np.isfinite(best), len(size))
            # most of the body is there, nothing of it stands up, and it is no carrier itself
            high = np.full(len(size), -9.)
            np.fmax.at(high, q.body[c], best)
            big = np.zeros(len(size), bool)
            for p in np.flatnonzero(s.P['src'] == s.number[src['path']]):
                if s.P['area'][p] > rank or self.keep[p]:
                    big[q.body[q.first[p-self.base(src)][0]]] = True
            good = (hit > .7*size) & (high < .03) & ~big
            m = good[q.body[c]] & np.isfinite(best)
            s.dy[n0+c[m]] += d[m]
            self.boss[n0+c[m]] = who[m]
            done[n0+c[m]] = True
            # the few corners of these bodies beyond the edge
            rest = np.flatnonzero(good[q.body] & ~done[n0:n0+src['n']])
            if len(rest) and m.any():
                a = c[m]
                i = cKDTree(np.c_[v[a], q.body[a]*1000.]).query(np.c_[v[rest], q.body[rest]*1000.])[1]
                s.dy[n0+rest] += d[m][i]
                self.boss[n0+rest] = who[m][i]
                done[n0+rest] = True

    def base(self, src):
        """number of the first piece of a file"""
        if not hasattr(self, '_base'):
            k = self.s.P['src']
            self._base = {int(a): int(b) for a, b in zip(*np.unique(k, return_index=True))}
        return self._base[self.s.number[src['path']]]

    # ---- what lies below goes down
    def ground_corners(self):
        """corners of the ground cells at one place are one: number of each, -1 for others"""
        if not hasattr(self, '_one'):
            s = self.s
            self._one = np.full(len(s.v), -1, 'i8')
            c = np.concatenate([np.arange(q['first'], q['first']+q['n']) for q in s.src if q['what'] == 'cell'])
            self._one[c] = np.unique(together(s.v[c]), return_inverse=True)[1]
        return self._one

    def sink(self, pairs, turns=40):
        """pairs: (upper piece, lower piece, gap, deepest). The corners of the lower one go down no more than needed, those beside
        the upper piece least"""
        s = self.s
        # sheets that lie hidden in the ground must not come out of it beside the pieces
        q = np.flatnonzero(((self.cover > .5) & (s.P['area'] > 3) | self.sheet) & (self.at[1:] > self.at[:-1]))
        q = q[~np.isin(q, [p[0] for p in pairs])]
        hidden = Cast(s.now(np.concatenate([self.faces(v) for v in q]))) if len(q) else None
        over = {l: Cast(s.p[np.concatenate([self.faces(u) for u in {p[0] for p in pairs if p[1] == l}])]) for l in {p[1] for p in pairs}}
        for u in sorted({p[0] for p in pairs}, key=lambda u: -s.P['area'][u]):
            low = {p[1]: p[2:] for p in pairs if p[0] == u}
            F, B, x, z, y, _ = self.points([u], .12)
            g, h, b = self.stack(x, z, y, .25, .15, 10)
            own = np.where(g >= 0, s.piece[g], -1)
            yu = y+(B*s.lift(F)).sum(1)
            for l, (gap, deep) in low.items():
                r, k = np.nonzero(own == l)
                if not len(r):
                    continue
                q, bb = g[r, k], b[r, k]
                if l < THING:
                    m = q < s.ng
                    q, bb, r, k = q[m], bb[m], r[m], k[m]
                    bb = np.einsum('nk,nkc->nc', bb, s.w[q])
                    one = self.ground_corners()
                else:
                    one = np.full(len(s.v), -1, 'i8')
                    c = np.unique(s.c[self.faces(l)])
                    one[c] = np.unique(together(s.v[c]), return_inverse=True)[1]
                c = s.c[q]
                good = (c >= 0).all(1) & (bb > -.05).all(1)
                q, bb, r, k, c = q[good], bb[good], r[good], k[good], c[good]
                if not len(q):
                    continue
                used, cl = np.unique(one[c], return_inverse=True)
                cl = cl.reshape(-1, 3)
                rep = np.zeros(len(used), 'i8')
                rep[cl.ravel()] = c.ravel()
                p = s.v[rep]
                inside = over[l].first(p[:, 0], p[:, 2], p[:, 1]+.3)
                free = np.where((inside[0] >= 0) & (p[:, 1]-inside[1] > -.4), 1., .12)
                deep = np.where(free < 1, deep if deep > .1 and not self.far else min(deep, .1 if self.far else OUT), deep) if l < THING else np.full(len(used), deep)
                if hidden and l < THING:
                    o = free < 1
                    j, y0 = hidden.first(p[o, 0], p[o, 2], p[o, 1]+.001)
                    deep[o] = np.where(j >= 0, np.clip(p[o, 1]-y0-.004, 0, deep[o]), deep[o])
                if l >= THING and deep.max() < .25:               # a slab does not go below the ground it lies on
                    h0 = Cast(s.now(np.arange(s.ng))).first(p[:, 0], p[:, 2], p[:, 1]+.05)[1]
                    deep = np.where(np.isfinite(h0) & (p[:, 1]-h0 < .3), np.clip(p[:, 1]-h0-.004, 0, deep), deep)
                deep = np.where(self.held[rep], 0, np.maximum(deep+s.dy[rep], 0))      # all rounds together
                d = np.zeros(len(used))
                base = h[r, k]+(b[r, k]*s.lift(g[r, k])).sum(1)-yu[r]+gap       # how much too high
                for _ in range(turns):
                    v = base+(bb*d[cl]).sum(1)
                    bad = np.flatnonzero(v > 2e-4)
                    if not len(bad):
                        break
                    w = bb[bad]*free[cl[bad]]
                    st = -w*(v[bad]/np.maximum((bb[bad]*w).sum(1), 1e-3))[:, None]
                    dn = np.zeros(len(used))
                    np.minimum.at(dn, cl[bad].ravel(), st.ravel())
                    d = np.maximum(d+dn, -deep)
                full = np.zeros(one.max()+2)
                full[used] = d
                c = np.flatnonzero(one >= 0)
                c = c[full[one[c]] < 0]
                s.dy[c] += full[one[c]]
                self.gave.setdefault(u, []).append((c, full[one[c]]))

    def water(self):
        """the ground's own water lies 5 cm below the drawn one"""
        s = self.s
        f = np.flatnonzero(s.kind == POND)
        if not len(f):
            return
        r = Cast(s.p[f])
        for q in s.src:
            if q['what'] != 'cell':
                continue
            c = np.flatnonzero(np.isin(q['kinds'], WATER))
            if not len(c):
                continue
            v = s.v[q['first']+c]
            low = np.full(len(c), np.inf)
            for a, e in ((0, 0), (.3, 0), (-.3, 0), (0, .3), (0, -.3), (.2, .2), (-.2, -.2), (.2, -.2), (-.2, .2)):
                j, h = r.first(v[:, 0]+a, v[:, 2]+e, v[:, 1]+.4)
                ok = (j >= 0) & (np.abs(h-v[:, 1]) < .4)
                low[ok] = np.minimum(low[ok], h[ok])
            d = np.minimum(low-.05-v[:, 1], 0)
            on = np.isfinite(d) & (d < 0)
            # corners of the bank at the same place stay: the water's edge ends in them
            s.dy[q['first']+c[on]] = d[on]

    def road(self):
        """the old road sheet, and repair patches that cross, go 26 cm down where there is asphalt below them; the paint on them
        comes onto the asphalt"""
        s, P = self.s, self.s.P
        self.sheet |= self.patch & (self.cover > .02)            # repair patches that come out of the asphalt
        S = np.flatnonzero(self.sheet)
        S = S[(self.at[S+1] > self.at[S])]
        self.sheets = S
        if not len(S):
            return []
        F, B, x, z, y, O = self.points(S, .25)
        g, h, b = self.stack(x, z, y, .2, .2)
        kind = np.where(g >= 0, s.kind[g], 255)
        ok = (np.isin(kind, ASPHALT) & (np.abs(h-y[:, None]) < .06)).any(1)
        has = np.zeros(len(s.p), bool)
        has[F[ok]] = True
        f = np.concatenate([self.faces(u) for u in S])
        stay = f[~has[f]]
        paint = self.lying(f, S, .6)
        # corners of the sheet, those of upright faces of the same colour too
        for k in np.unique(P['src'][S]):
            q = s.src[k]
            t, ink = q['file'], self.sheet[S[P['src'][S] == k]]
            c = np.unique(s.c[f[s.of[f] == k]])
            one = np.unique(together(t.v), return_inverse=True)[1]
            down = np.zeros(one.max()+1, bool)
            down[one[c-q['first']]] = True
            down[one[np.unique(s.c[stay[s.of[stay] == k]])-q['first']]] = False
            same = (t.rgba[:, :3] == SHEET_INK).all(1) | (t.rgba[:, :3] == PATCH_INK).all(1)
            m = down[one] & same
            s.dy[q['first']:q['first']+q['n']][m] = -.26       # deeper than FAR, or it comes out where the ground goes down
            self.sunk[q['first']:q['first']+q['n']] |= m
        self.notes.append(('sheet', len(f), 'kept', len(stay), 'paint', len(paint)))
        return paint

    def lying(self, f, own, share):
        """painted marks and other thin things that lie 0 to 2 cm above the faces f, with at least this share of their area"""
        s, P = self.s, self.s.P
        U = np.flatnonzero(np.isin(P['kind'], (100, 101, 102, 103)) & (P['area'] < 40) & ~self.sheet & ~self.ring & (self.at[1:] > self.at[:-1]))
        U = U[~np.isin(U, own)]
        q = s.p[f]
        lo, hi = q.min((0, 1)), q.max((0, 1))
        b = P['box'][U]
        U = U[(b[:, 0] < hi[0]) & (b[:, 3] > lo[0]) & (b[:, 2] < hi[2]) & (b[:, 5] > lo[2])] if len(U) else U
        if not len(U):
            return []
        _, _, x, z, y, O = self.points(U)
        j, h = Cast(q).first(x, z, y+.03)
        up = y-h
        on = (j >= 0) & (np.abs(up) < .03)
        n, m = np.bincount(O, minlength=len(U)), np.bincount(O, on, len(U))
        at = np.r_[0, np.cumsum(m).astype(int)]
        up = up[on]                                             # points are in the order of the pieces
        return [int(u) for k, u in enumerate(U) if m[k] > share*n[k] and -.004 < np.median(up[at[k]:at[k+1]]) < .02]

    def marks(self, paint):
        """what is painted on ground that went down goes down with it: lane lines of the cells, marks of the object files"""
        s = self.s
        f = np.flatnonzero((s.lift(np.arange(s.ng)) < -.001).any(1) & (s.kind[:s.ng] != PAINT))
        if not len(f):
            return
        g = np.arange(s.ng)
        r, r1 = Cast(s.p[g]), Cast(s.now(g))
        t = np.flatnonzero(np.isin(s.kind, (THING, THING+4)) & ~s.fine & (s.P['area'][s.piece] > 3))
        a, b = Cast(s.p[t]), Cast(s.now(t))
        for q in s.src:
            if q['what'] == 'cell' and len(q['paint']):
                c = np.unique(q['paint'])
                x, y, z = s.v[c].T
                j, h = r.first(x, z, y+.01)
                ok = (j >= 0) & (np.abs(y-h) < .05)
                h1 = r1.first(x, z, h+.02)[1]
                ok &= np.isfinite(h1)
                s.dy[c[ok]] = np.where(np.abs(h1-h) > 3e-4, h1-h, 0)[ok]
                # paint on new asphalt that the ground now lies below: it stays on top of that
                h, k = a.first(x, z, y+.05)[1], b.first(x, z, y+.05)[1]
                ok &= (h < y+.004) & (h > y-.12) & (k > y+s.dy[c]-.004)
                s.dy[c[ok]] = k[ok]+.005-y[ok]
        f = f[s.lift(f).mean(1) < -.003]
        U = [u for u in self.lying(f, [], .3) if u not in self.lips or u in paint] if len(f) else []
        if U:
            self.raise_(U, .005, .12, True)

    # ---- which of two pieces that cross goes where
    def rule(self, a, b):
        """('raise', piece) | ('sink', upper, lower, gap, deepest) | ('water',) | None"""
        P = self.s.P
        k, area = P['kind'], P['area']
        a, b = (a, b) if k[a] <= k[b] else (b, a)
        if k[b] < THING:
            return None
        if self.sheet[a] or self.sheet[b] or self.ring[a] or self.ring[b] or 3 in (k[a], k[b]):
            return None
        if k[a] == HOUSE:
            return None
        if POND in (k[a], k[b]) or k[a] in WATER:
            return ('water',) if k[a] in WATER and k[b] == POND else None
        if self.green[a] or self.green[b]:
            return None
        for u in (a, b):
            if 900 <= self.cell[u] < 908 and k[u] >= THING:      # flights never move; ground that comes through them goes down
                return ('sink', b, a, .02, .25) if self.far and k[a] < THING and P['slope'][b] < .2 and area[b] > .2 else None
        if k[a] < THING:
            new = self.cell[b] >= 900
            if self.keep[b]:
                return None
            hid = self.cover[b] > .5 and not new
            if k[b] == HOUSE and k[a] in LAWNS and area[b] >= 25:
                on = any(self.path[b] == f"buildings/{h['uid']}.bin" and INK(h['ink']) == P['ink'][b] and meet(P['box'][b][[0, 2, 3, 5]], h['box']) for h in self.hand['floors'])
                return ('sink', b, a, .05, .2) if on else None
            if area[b] >= 15:
                if hid or P['slope'][b] > ((.1 if self.far else .03) if k[b] == HOUSE else .35):
                    return None
                return 'sink', b, a, .010, FAR if self.far else .13 if new else DEEP
            if any(q[0] < self.mid[b][0] < q[2] and q[1] < self.mid[b][2] < q[3] for q in self.hand['under']):
                return 'sink', b, a, .012, .1
            if hid and k[a] in LAWNS:                            # it was meant to be covered
                return None
            return ('raise', b) if P['slope'][b] < .35 else ('sink', b, a, .006, FAR) if self.far and P['slope'][b] < .7 and area[b] > 1 else None
        s, l = (a, b) if (area[a], a) < (area[b], b) else (b, a)
        if self.keep[s] or self.keep[l]:
            return None
        if P['slope'][s] > .35:
            return None
        if area[s] >= 15 and k[l] != HOUSE:
            return 'sink', s, l, .006, FAR if self.far else .05
        return ('raise', s) if area[s] < 60 else None

    def pick(self, what, box):
        """pieces by hand: kind of the ground, or [file, colour, least area] with their middle in the box"""
        if isinstance(what, int):
            return [what] if self.at[what+1] > self.at[what] and meet(box, self.s.box) else []
        P, m = self.s.P, self.mid
        path = f'props/{what[0]}.bin'
        return np.flatnonzero((self.path == path) & (P['ink'] == INK(what[1])) & (P['area'] > what[2]) & (m[:, 0] > box[0]) & (m[:, 0] < box[2]) &
                              (m[:, 2] > box[1]) & (m[:, 2] < box[3]) & (self.at[1:] > self.at[:-1])).tolist()

    def run(self, x0, z0, nx, nz, turns=4):
        """x0, z0, nx, nz: the cells that are looked at"""
        s, P = self.s, self.s.P
        paint = self.road()
        if paint:
            self.raise_(paint, .005, .12, True)
        for h in self.hand['lift']:
            U = self.pick(h['piece'], h['box'])
            if U:
                self.raise_(U, .008, .3, most=.2)
        for h in self.hand['pairs']:
            a, b = (self.pick(h[k], h['box']) for k in ('upper', 'lower'))
            if a and b:
                self.sink([(u, l, .015, h['deep']) for u in a for l in b])
        was, last = {}, turns+3
        for turn in range(last+1):
            R = s.crossings(x0, z0, nx, nz)
            many = np.bincount(R[:, 3:5].ravel(), minlength=len(P['kind']))
            # where the ground went down for nothing it comes back
            bad = [u for u in was if u in self.gave and many[u] > .6*was[u]]
            for u in bad:
                for c, d in self.gave.pop(u):
                    s.dy[c] -= d
                self.never.add(u)
                self.notes.append(('stays', str(self.path[u]), *(round(float(v), 1) for v in self.mid[u][[0, 2]]), int(was[u])))
            if bad:
                R = s.crossings(x0, z0, nx, nz)
                many = np.bincount(R[:, 3:5].ravel(), minlength=len(P['kind']))
            if not len(R) or turn == last:
                break
            if turn >= turns and not self.far:                   # what still crosses may move further
                self.far = True
                self.never.clear()
                for u in [u for u, q in self.lips.items() if q.get('why') == 'left']:
                    del self.lips[u]                             # those that hang stay where they are, the ground below them goes
            pairs, n = np.unique(np.sort(R[:, 3:5], 1), axis=0, return_counts=True)
            up, down, water = set(), [], False
            for (a, b) in pairs.tolist():
                q = self.rule(a, b)
                if not q:
                    continue
                if q[0] == 'raise':
                    u, o, area = q[1], a+b-q[1], P['area']
                    why = self.lips.get(u, {}).get('why')
                    if why not in ('left', 'hangs'):
                        up.add(u)
                    elif o >= THING and P['kind'][o] == HOUSE:   # a floor of a building: it goes below that
                        if why == 'left' and P['kind'][u] != HOUSE:
                            down.append((o, u, .006, .3))
                    elif P['kind'][u] == HOUSE and area[u] < .3:  # a foot of a wall or a post, no floor
                        continue
                    elif why == 'hangs' and not (self.far and o < THING):
                        continue
                    elif o < THING or why == 'left':             # the ground below is too bent for it: that goes down
                        down.append((u, o, .006, FAR if self.far else DEEP))
                elif q[0] == 'sink':
                    down.append(q[1:])
                else:
                    water = True
            if turn == 0:
                self.before = R
            if water and turn == 0:
                self.water()
            down = [q for q in down if q[0] not in self.never]
            for q in down:
                was.setdefault(q[0], many[q[0]])
            if down:
                self.sink(down)
            if up:
                self.raise_(up)
            if not up and not down and not (water and turn == 0):
                if self.far:
                    break
                self.far = True
                self.never.clear()
                for u in [u for u, q in self.lips.items() if q.get('why') == 'left']:
                    del self.lips[u]                             # those that hang stay where they are, the ground below them goes
        self.marks(paint)
        return paint
