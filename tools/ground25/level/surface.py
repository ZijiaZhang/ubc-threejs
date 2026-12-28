"""The new height of the ground of one place, on cells of 0.25 m.

The hard ground (roads, walks, plazas, and lawn below laid paving) falls into areas that hang together. Each area gets one
surface v: as stiff as its mode says (nothing bends within `stiff` metres), as near to the present surface as that allows,
where single humps count little, and fastened at doors, floors of buildings and steps, at given levels and to the ground
around the place. Beside a kerb the walk lies higher than the road: walk = v+s, road = v. s is the height of the kerb and goes
down to 0 with 8.5 % towards a ramp, where walk and road meet. Lawn and beds between follow what the hard ground does and
stay as they are a few metres on."""
import shapely as sh
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, csc_matrix, diags
from scipy.sparse.linalg import splu
from pieces import *

STEP, COARSE = .25, .5
STIFF = {'plane': 40., 'slope': 4.5, 'smooth': 2.5}       # metres; waves shorter than about 5 times this go away
CONTEXT, FADE, CLEAR = 14., 6., .008                      # m of ground read around a place; m over which a change ends; paving above the ground
RAMP, GENTLE, NOT_HARD = .085, .02, -1


class Raster:
    def __init__(self, box, step=STEP, shape=None):
        self.x0, self.z0, self.step = np.floor(box[0]), np.floor(box[1]), step
        if shape is not None:
            self.x0, self.z0 = box[:2]
        self.h, self.w = self.shape = shape or (int(np.ceil((box[3]-self.z0)/step)), int(np.ceil((box[2]-self.x0)/step)))

    def centres(self):
        return np.meshgrid(self.x0+(np.arange(self.w)+.5)*self.step, self.z0+(np.arange(self.h)+.5)*self.step)

    def cell(self, x, z):
        return (np.clip(((np.asarray(z)-self.z0)/self.step).astype(int), 0, self.h-1), np.clip(((np.asarray(x)-self.x0)/self.step).astype(int), 0, self.w-1))

    def at(self, a, x, z):
        """bilinear"""
        u = np.clip((np.asarray(x, 'f8')-self.x0)/self.step-.5, 0, self.w-1.000001)
        v = np.clip((np.asarray(z, 'f8')-self.z0)/self.step-.5, 0, self.h-1.000001)
        i, j = u.astype(int), v.astype(int)
        s, t = u-i, v-j
        return (a[j, i]*(1-s)+a[j, i+1]*s)*(1-t)+(a[j+1, i]*(1-s)+a[j+1, i+1]*s)*t


def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


class Now:
    """What is there today: ground, floor one sees, classes"""
    everything = False                                       # breaks.py: also the lawn of laid.bin

    def __init__(self, site, box, stay=(), follow=(), outdoors=()):
        self.box, self.R = box, Raster(box)
        self.G, self.T, self.house = Ground(site, box, self.everything), Things(site, box), houses(site, box)
        G = self.G
        self.nrm, self.area = faces(G.v, G.t)
        near = (G.v[G.t].max(1)[:, 0] > box[0]-1) & (G.v[G.t].min(1)[:, 0] < box[2]+1) & (G.v[G.t].max(1)[:, 2] > box[1]-1) & (G.v[G.t].min(1)[:, 2] < box[3]+1)
        self.near = near
        self.stand = np.flatnonzero(near & ~G.paint & (np.abs(self.nrm[:, 1]) > .15) & (G.kind != KERB))
        self.ground = Rays(G.v[G.t[self.stand]])
        self.P = P = Pieces(self.T, G, self.ground, box)
        mid = (P.lo+P.hi)/2
        for polys, kind in ((stay, STAY), (follow, LOOSE)):
            for q in polys:
                P.kind[sh.contains_xy(q, mid[:, 0], mid[:, 2]) & (P.flat > .3*P.total if kind == LOOSE else np.isfinite(P.low) & (P.low < .4))] = kind
        X, Z = self.R.centres()
        self.X, self.Z = X, Z
        x, z, shp = X.ravel(), Z.ravel(), X.shape
        i, y = self.ground.down(x, z)
        self.g, self.k = y.reshape(shp), np.where(i >= 0, G.kind[self.stand[i]], 255).reshape(shp)
        flat = np.nan_to_num(y, nan=-99.)
        r = P.rays((LOOSE,))
        j, h = r.down(x, z, flat+2.)
        on = (j >= 0) & (h > flat-.004)
        self.top = np.where(on, h, y).reshape(shp)
        self.cover = np.where(on, r.own[j], -1).reshape(shp)
        r = P.rays((STAY,), up=False)
        j, h = r.down(x, z, flat+3.)
        self.wall = ((j >= 0) & (h > flat+.02)).reshape(shp)
        self.foot = np.where(j >= 0, np.append(P.lo[:, 1], np.nan)[r.own[j]], np.nan).reshape(shp)      # how deep it stands
        # paving that stays, at the height of the floor
        q = (j >= 0) & P.up[np.flatnonzero(np.isin(P.kind[P.piece], (STAY,)))][np.maximum(j, 0)] if len(r.t) else j >= 0
        self.held = np.where(q & (h < flat+.5), h, np.nan).reshape(shp)
        r = Rays(self.house[faces(self.house.reshape(-1, 3), np.arange(3*len(self.house)).reshape(-1, 3))[0][:, 1] > .5]) if len(self.house) else Rays(np.zeros((0, 3, 3)))
        top = np.nan_to_num(self.top, nan=-99.).ravel()
        j, h = r.down(x, z, top+.35)
        self.floor = np.where((j >= 0) & (h > top-.05), h, np.nan).reshape(shp)      # floor of a building at the height of the ground
        self.inside = np.zeros(shp, bool)
        for b in site.json('places.json')['buildings']:
            if meet(box, (min(p[0] for r in b['polygons'] for p in r), min(p[1] for r in b['polygons'] for p in r), max(p[0] for r in b['polygons'] for p in r), max(p[1] for r in b['polygons'] for p in r))):
                q = np.zeros(shp, bool)
                for ring in b['polygons']:
                    if len(ring) >= 3:
                        q ^= sh.contains_xy(sh.make_valid(sh.Polygon(ring)), X, Z)
                self.inside |= q
        for q in outdoors:                                  # a coarse outline that covers a yard as well
            self.inside &= ~sh.contains_xy(q, X, Z)
        self.stairs()
        # the lowest face above the ground of what never moves: buildings, steps, walls (looked at from below)
        t = np.concatenate([self.house, P.T.v[P.T.t[P.tri[P.kind[P.piece] == STAY]]]])
        t = t[faces(t.reshape(-1, 3), np.arange(3*len(t)).reshape(-1, 3))[0][:, 1]**2 > .1] if len(t) else t
        g = np.nan_to_num(self.g.ravel(), nan=300.)
        _, h = Rays(t*[1, -1, 1]).down(x, z, -(g+.001))
        self.lid = np.where(-h < g+2., -h, np.nan).reshape(shp)
        self.slab = (self.floor > self.top-.03) & (self.floor < self.top+.06) & ~self.inside       # part of a building on the ground
        self.hidden = self.inside | (self.floor > self.top+.06)
        hard = np.isin(self.k, ROAD+HARD+GRAVEL) | (self.cover >= 0)
        self.road = np.isin(self.k, ROAD)
        # paving that hangs over the edge of a drop is no floor
        t = np.nan_to_num(self.top, nan=-99.)
        steep = np.hypot(nd.sobel(t, 0), nd.sobel(t, 1))/8/STEP > .45
        steep &= nd.maximum_filter(t, 9)-nd.minimum_filter(np.where(t > -90, t, 1e4), 9) > .9
        hard &= ~(steep & (self.cover >= 0) & np.append(P.made, False)[self.cover])
        self.hard = hard & ~self.wall & ~self.stair & ~self.hidden & np.isfinite(self.top)

    def stairs(self):
        """cells on steps: two rises of 7 to 24 cm with a flat tread of 24 to 55 cm between"""
        P, st = self.P, .1
        R = Raster(self.box, st)
        X, Z = R.centres()
        r = Rays(np.concatenate([self.ground.t, self.T.v[self.T.t[P.tri[np.isin(P.kind[P.piece], (LOOSE, KERBS, STAY, RIGID, LONG, SHEET)) & P.up & (P.T.tag[P.tri] >> 4 == 0)]]]]))
        base = np.nan_to_num(self.ground.down(X.ravel(), Z.ravel())[1], nan=-99.)
        h = r.down(X.ravel(), Z.ravel(), base+1.5)[1]
        # flights made by the tool for steps may stand high above the ground cells below them
        r = Rays(self.T.v[self.T.t[P.tri[np.isin(P.T.cell[P.file[P.piece]], FLIGHT) & P.up]]])
        h = np.fmax(h, r.down(X.ravel(), Z.ravel(), base+5.)[1]).reshape(X.shape)
        out = np.zeros(X.shape, bool)
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            f = 1 if 0 in (dy, dx) else 1.414
            n = round(.55/st/f)+2
            d = np.stack([np.roll(h, (-(k+1)*dy, -(k+1)*dx), (0, 1))-np.roll(h, (-k*dy, -k*dx), (0, 1)) for k in range(n)])
            for sign in (1, -1):
                j = (sign*d > .07) & (sign*d < .24)
                for m in range(max(2, round(.24/st/f)), n):       # a rise, a tread that is flat, a rise
                    ok = j[0] & j[m] & (np.abs(d[1:m]) < .025).all(0)
                    for k in range(m+2):
                        out |= np.roll(ok, (k*dy, k*dx), (0, 1))
        out = nd.binary_opening(out, np.ones((3, 3)), iterations=2)
        lab, n = nd.label(out)
        big = np.bincount(lab.ravel())*st*st > .8
        big[0] = False
        self.fine = R, big[lab]
        j, i = R.cell(self.X, self.Z)
        self.stair = big[lab][j, i]
        # the pieces that make them stay
        t = P.T.v[P.T.t[P.tri]].mean(1)
        j, i = R.cell(t[:, 0], t[:, 2])
        a = np.linalg.norm(np.cross(P.T.v[P.T.t[P.tri]][:, 1]-P.T.v[P.T.t[P.tri]][:, 0], P.T.v[P.T.t[P.tri]][:, 2]-P.T.v[P.T.t[P.tri]][:, 0]), axis=1)*P.up
        share = np.bincount(P.piece, a*big[lab][j, i], P.n)/np.maximum(np.bincount(P.piece, a, P.n), 1e-9)
        P.kind[(share > .5) & np.isin(P.kind, (LOOSE, KERBS, RIGID, LONG)) & (P.low < 1.) & ~np.isin(P.T.cell[P.file], LAID)] = STAY
        self.off_steps = R, nd.distance_transform_edt(~big[lab])*st if big.any() else np.full(X.shape, 99.)


def bend(mask, ell, h, data):
    """bending energy over the cells of the mask as rows D (one second difference each), ell = stiffness of every cell.
    Nothing reaches over a drop of the present surface"""
    n = np.full(mask.shape, -1, 'i8')
    n[mask] = np.arange(mask.sum())
    I, J, V, k = [], [], [], 0
    e2 = ell**2/h                                            # sqrt(ell^4 / h^2)
    step = .6*h
    near = lambda a, b: ~(np.abs(data[a]-data[b]) > step)
    for a, b, c in ((np.s_[:, :-2], np.s_[:, 1:-1], np.s_[:, 2:]), (np.s_[:-2], np.s_[1:-1], np.s_[2:])):
        ok = mask[a] & mask[b] & mask[c] & near(a, b) & near(b, c)
        m = int(ok.sum())
        w, r = e2[b][ok], np.arange(k, k+m)
        for s, f in ((a, 1.), (b, -2.), (c, 1.)):
            I.append(r); J.append(n[s][ok]); V.append(f*w)
        k += m
    q = [np.s_[:-1, :-1], np.s_[:-1, 1:], np.s_[1:, :-1], np.s_[1:, 1:]]
    ok = mask[q[0]] & mask[q[1]] & mask[q[2]] & mask[q[3]] & near(q[0], q[1]) & near(q[2], q[3]) & near(q[0], q[2]) & near(q[1], q[3])
    m = int(ok.sum())
    r, w = np.arange(k, k+m), e2[q[0]][ok]*np.sqrt(2)
    for s, f in zip(q, (1., -1., -1., 1.)):
        I.append(r); J.append(n[s][ok]); V.append(f*w)
    k += m
    return n, coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(k, int(mask.sum()))).tocsc()


def solve(mask, ell, data, weight, fix, fixw, h, rounds=4, scale=.02):
    """v on the cells of the mask: data (weight per cell, errors beyond `scale` count little), fix (strong)"""
    n, D = bend(mask, ell, h, data)
    A0 = (D.T@D).tocsc()
    d, w, f, fw = np.nan_to_num(data[mask]), weight[mask]*h*h, np.nan_to_num(fix[mask]), fixw[mask]*h*h
    r, v = np.ones(len(d)), None
    mean = np.average(d, weights=w+1e-9)
    for k in range(rounds):
        a = w*r+fw+1e-7
        v = splu(A0+diags(a, format='csc'), permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True)).solve(w*r*(d-mean)+fw*(f-mean))+mean
        r = np.maximum(1/np.sqrt(1+((v-d)/scale)**2), .25)
    out = np.full(mask.shape, np.nan)
    out[mask] = v
    return out


def carried_on(v, h, reach=8.):
    """the surface goes on evenly around its cells, for corners that lie outside of them"""
    out, m = v.copy(), np.isfinite(v)
    # slope at the rim, over about 2 m
    d = nd.distance_transform_edt(m)*h
    J, I = np.nonzero(m & (d <= 1.2*h))
    all_ = np.argwhere(m)
    k = min(28, len(all_))
    _, n = cKDTree(all_).query(np.c_[J, I], k=k)
    n = n.reshape(len(J), -1)
    dj, di = all_[n][..., 0]-J[:, None], all_[n][..., 1]-I[:, None]
    q = v[all_[n][..., 0], all_[n][..., 1]]
    ok = np.abs(q-v[J, I][:, None]) < .5
    A = np.stack([np.ones(dj.shape), dj*h, di*h], -1)*ok[..., None]
    M = np.einsum('nki,nkj->nij', A, A)+np.diag([1e-6, .3, .3])
    g = np.linalg.solve(M, np.einsum('nki,nk->ni', A, np.where(ok, q-v[J, I][:, None], 0))[..., None])[..., 0]
    e = nd.distance_transform_edt(~m)*h
    P, Q = np.nonzero(~m & (e <= reach))
    if len(P):
        k = min(12, len(J))
        r, n = cKDTree(np.c_[J, I]).query(np.c_[P, Q], k=k)
        r, n = r.reshape(len(P), -1)*h, n.reshape(len(P), -1)
        w = np.exp(-(r-r[:, :1])/.4)
        far = np.minimum(1, 3/np.maximum(r, .1))                # the slope counts for 3 m
        t = v[J, I][n]+far*h*(g[n, 1]*(P[:, None]-J[n])+g[n, 2]*(Q[:, None]-I[n]))
        out[P, Q] = (t*w).sum(1)/w.sum(1)
    i = nd.distance_transform_edt(~np.isfinite(out), return_distances=False, return_indices=True)
    return out[tuple(i)]


def coarse(a, f=2, how='mean'):
    h, w = a.shape[0]//f*f, a.shape[1]//f*f
    q = a[:h, :w].reshape(h//f, f, w//f, f)
    if how == 'any':
        return q.any((1, 3))
    if how == 'sum':
        return q.sum((1, 3))
    if how == 'max':
        return q.max((1, 3))
    with np.errstate(all='ignore'):
        n = np.isfinite(q).sum((1, 3))
        return np.where(n > 0, np.nansum(q, (1, 3))/np.maximum(n, 1), np.nan)
