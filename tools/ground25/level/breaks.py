"""Steps, retaining walls and ramps the model lacks, laid over the site BEFORE level.py. breaks/README.md tells how.

    python breaks.py build <site> <overlay> [--places FOLDER] [--only NAME ..] [--jobs 3]      overlay/public, /src, /walk
    python breaks.py keep                                      after a change of the entries: places/steps.json for level.py
<site>: public folder, or several, best first ("a;b"); only read. FOLDER with the entries: breaks/ beside this file.

The plan of a place is cut into zones with a level each, flights, and strips below walls. What lies in one zone moves to its
level. A triangle of the ground or of the paving that runs over an edge between two levels cannot follow: its corners go down
below everything and it is laid again in pieces, those of the ground through ground/cells/laid.bin with their own surface and
baked light, those of the paving as new objects."""
import argparse
import os
import pickle
import shutil
import tempfile
import time
import types
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not os.environ.get('GROUND25_LOCAL'):                   # the modules of steps/ want a settings file, but nothing in it
    _p = Path(tempfile.gettempdir())/'ground25-breaks-local.json'
    if not _p.exists():
        _p.write_text('{"data": "."}')
    os.environ['GROUND25_LOCAL'] = str(_p)
from level import *
from shapely.ops import split
sys.path.append(str(HERE.parent/'steps'))
from stairs import LOOKS, RAIL, Mould, Stair, spread as spread_lines
from scipy.spatial import cKDTree
import walls as W_
import rails as R_
sys.path.append(str(TOOLS/'campus/fewer/paving'))
import tiles as tile_file_

EASE, APRON, DEEP, STRIP, CLIFF = 5., .3, .05, .04, .8
FLIGHTS, WALLS, PAVED = 907, 907, 947                      # columns of the new files (level.py knows them as steps, and as laid paving)
KEYS_ = {'name', 'zones', 'flights', 'walls', 'gone', 'ease', 'reason', 'estimated by eye', 'look', 'off', 'level', 'only ground'}

BENT = lambda z: 'line' in z or z.get('y') == 'mend'         # its surface is no plane


def places(folder, only=None):
    out = []
    for f in sorted(Path(folder).glob('*.json')):
        for e in json.loads(f.read_text(encoding='utf8')):
            if set(e)-KEYS_:
                raise SystemExit(f'{f.name}: {e.get("name")}: unknown keys {set(e)-KEYS_}')
            if not e.get('off') and (not only or e['name'] in only):
                out.append(e)
    miss = set(only or ())-{e['name'] for e in out}
    if miss:
        raise SystemExit(f'no place with the name {", ".join(miss)}')
    return out


def surface_of(z, N):
    """level of a zone as a function of x, z"""
    if 'plane' in z:
        p = np.array(z['plane'], 'f8')
        k = np.linalg.lstsq(np.c_[p[:, 0], p[:, 1], np.ones(len(p))], p[:, 2], rcond=None)[0]
        return lambda x, y: k[0]*np.asarray(x, 'f8')+k[1]*np.asarray(y, 'f8')+k[2]
    if 'line' in z:                                        # heights along a line, level across
        p = np.array(z['line'], 'f8')
        L = sh.LineString(p[:, :2])
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        if z.get('on'):                                    # runs on at both ends
            d0, d1 = (p[0]-p[1])/at[1]*50, (p[-1]-p[-2])/(at[-1]-at[-2])*50
            p = np.r_[[p[0]+d0], p, [p[-1]+d1]]
            L = sh.LineString(p[:, :2])
            at = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
        if z.get('rise'):                                  # metres: from the line evenly to the present ground, as behind a wall
            far, now = z['rise'], np.nan_to_num(N.top, nan=float(np.nanmedian(N.top)))

            def bank(x, y):
                q = sh.points(x, y)
                h = np.interp(sh.line_locate_point(L, q), at, p[:, 2])
                return h+(N.R.at(now, x, y)-h)*np.clip(sh.distance(L, q)/far, 0, 1)
            return bank
        return lambda x, y: np.interp(sh.line_locate_point(L, sh.points(x, y)), at, p[:, 2])
    if z['y'] == 'mend':                                   # evenly between the heights around: takes out a step or hole that is not real
        q = polygon(z['polygon'])
        soil = np.isfinite(N.top) & ~N.stair & ~N.wall
        m = sh.contains_xy(q, N.X, N.Z)
        c = np.where(N.cover >= 0, .02, 0)                 # the zone is the floor below the paving
        a, b = m & ~N.stair, ~m & soil            # also below walls and edges, or their old height would stay as a crack
        n = np.full(m.shape, -1); n[a] = np.arange(a.sum())
        I, J, V, rhs, own, held = [], [], [], np.zeros(a.sum()), np.full(a.sum(), 1e-9), np.zeros(a.sum())
        for u, w in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            for g, h in ((u, w), (w, u)):
                k = a[g] & a[h]; I.append(n[g][k]); J.append(n[h][k]); V.append(np.full(k.sum(), -1.)); np.add.at(own, n[g][k], 1)
                k = a[g] & b[h] & ~(np.abs(N.top[g]-N.top[h]) > CLIFF)      # the top of a wall or roof beside it says nothing
                np.add.at(own, n[g][k], 1); np.add.at(rhs, n[g][k], (N.top-c)[h][k]); np.add.at(held, n[g][k], 1)
        A = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(a.sum(),)*2).tocsr()+diags(own)
        full = np.where(soil, N.top-c, np.nan); S = splu(A.tocsc()); full[a] = np.where(S.solve(held) > .5, S.solve(rhs), np.nan)      # a scrap with nothing around it has no height
        full = filled(full)
        return lambda x, y: N.R.at(full, x, y)
    if z['y'] == 'fit' or z['y'] == 'level':
        q = polygon(z['polygon'])
        m = sh.contains_xy(q, N.X, N.Z) & N.hard
        x, y, h = N.X[m], N.Z[m], N.top[m]
        A = np.c_[x, y, np.ones(len(x))] if z['y'] == 'fit' else np.c_[np.zeros((len(x), 2)), np.ones(len(x))]
        w = np.ones(len(x))
        for _ in range(12):
            k = np.linalg.lstsq(A*w[:, None], h*w, rcond=None)[0]
            w = 1/np.sqrt(1+((A@k-h)/.05)**2)
        z['found'] = [round(float(v), 5) for v in k]
        return lambda x, y: k[0]*np.asarray(x, 'f8')+k[1]*np.asarray(y, 'f8')+k[2]
    return lambda x, y: np.full(np.shape(x), float(z['y']))


def make_stair(f, rng):
    """riser lines between the first and the last one"""
    a, b, n = np.array(f['foot'], 'f8'), np.array(f['top'], 'f8'), int(f['steps'])
    y0, y1 = f['y']
    land = f.get('landings') or []                         # [(after riser k, metres)]
    go = np.r_[0., np.cumsum([1.+sum(q[1] for q in land if q[0] == k+1) for k in range(n-1)])] if n > 1 else np.zeros(1)
    t = go/max(go[-1], 1e-9)
    raw = [a+(b-a)*v for v in t] if n > 1 else [a]
    parts, k0 = [], 0
    for q in sorted(land):
        parts.append(q[0]-k0); k0 = q[0]
    parts.append(n-k0)
    L, u = spread_lines(raw)
    rise = (y1-y0)/n
    low = np.repeat((y0+rise*np.arange(n))[:, None], len(u), 1)
    d = L[-1]-L[-2] if n > 1 else np.array([f['climb']]*len(u), 'f8')
    # square to the line, on its upper side
    e = np.gradient(L[-1], axis=0)
    e = np.c_[e[:, 1], -e[:, 0]]
    e *= np.sign((e*d).sum(1))[:, None]
    e /= np.linalg.norm(e, axis=1)[:, None]
    k = np.r_[np.zeros(1), [(np.linalg.norm(L[-1][i+1]-L[-1][i]) > .01) for i in range(len(u)-1)]]
    end = L[-1]+e*f.get('apron', APRON)
    if len(a) > 2:                                         # corners: the line behind the last riser is parallel to it
        w = (L[-1]-L[0])/max(np.median(np.abs(((L[-1]-L[0])*e).sum(1))), 1e-6)
        end = L[-1]+w*f.get('apron', APRON)
    return Stair(L, u, parts, low, low+rise, end, np.full(len(u), y1+.004), f.get('look', 'concrete'), rng)


class Region:
    def __init__(self, kind, poly, at, zone=None):
        self.kind, self.poly, self.at, self.zone = kind, poly, at, zone or {}


class Place:
    def __init__(self, site, e):
        self.site, self.e, self.log = site, e, dict(name=e['name'], notes=[])
        self.rng = np.random.default_rng(zlib.crc32(e['name'].encode()))
        pts = [p[:2] for z in e.get('zones', []) for p in z['polygon']]+[p[:2] for f in e.get('flights', []) for p in f['foot']+f['top']]+[p[:2] for w in e.get('walls', []) for p in w['line']]
        p = np.array(pts, 'f8')
        self.ease = float(e.get('ease', EASE))
        m = self.ease+9
        self.box = (*(p.min(0)-m), *(p.max(0)+m))
        N = self.N = Whole(site, self.box)
        gone = [q if isinstance(q, dict) else dict(polygon=q) for q in e.get('gone', [])]      # old things there go; keep: "paving"
        self.gone = [sh.make_valid(sh.Polygon(q['polygon'])) for q in gone]
        self.gone_floor = [g for g, q in zip(self.gone, gone) if q.get('keep') != 'paving']
        self.regions()
        self.change()
        self.ground()
        if e.get('only ground'):                           # it goes down below a floor, on which everything stays
            if e['only ground'] != 'plants':
                self.D[:] = 0
                for d in self.Dr.values():
                    d[:] = 0
            self.dy, self.relaid, self.parts = np.zeros(len(N.T.v)), [], {}
        else:
            self.objects()
        self.build()

    # ---- the plan
    def regions(self):
        N, e = self.N, self.e
        self.R = [Region('out', None, None)]
        taken = []
        self.stairs = [(f, make_stair(f, self.rng)) for f in e.get('flights', [])]
        for f, st in self.stairs:
            P = st.polygon(.002)
            r = Rays(st.under(DEEP))
            c = cKDTree(st.under(DEEP).reshape(-1, 3)[:, [0, 2]])
            yy = st.under(DEEP).reshape(-1, 3)[:, 1]
            inner = sh.union_all(sh.make_valid(sh.polygons(st.under(DEEP)[:, :, [0, 2]])).tolist()).buffer(-.004)

            def at(x, z, r=r, c=c, yy=yy, inner=inner):
                x, z = np.array(x, 'f8').ravel(), np.array(z, 'f8').ravel()
                m = ~sh.contains_xy(inner, x, z)
                if m.any():                                # the nearest place on the slope
                    q = sh.get_coordinates(sh.get_point(sh.shortest_line(inner, sh.points(x[m], z[m])), 0))
                    x[m], z[m] = q.T
                h = r.down(x, z)[1]
                m = ~np.isfinite(h)
                if m.any():
                    h[m] = yy[c.query(np.c_[x[m], z[m]])[1]]
                return h
            taken.append(P)
            parts = [P]                                    # at a corner the slope below the steps has a fold
            for a, b in list(zip(np.array(f['foot'], 'f8'), np.array(f['top'], 'f8')))[1:-1]:
                d = (b-a)/np.linalg.norm(b-a)
                cut = sh.LineString([a-d, b+d*2])
                parts = [q for p in parts for q in sh.get_parts(split(p, cut)) if q.geom_type == 'Polygon']
            self.R += [Region('flight', q, at) for q in parts]
        zones = [Region('zone', polygon(z['polygon']), surface_of(z, N), z) for z in e.get('zones', [])]
        self.walls = []
        for w in e.get('walls', []):
            line, th = np.array(w['line'], 'f8'), w.get('thick', .25)
            F = W_.Frame(line, 1)                          # line: the face; high: a place on the side of the earth
            if (F.back(F.length/2)[[0, 2]]*(np.array(w['high'])-F.plan(F.length/2, 0))).sum() < 0:
                F = W_.Frame(line, -1)
            v = F.v

            def level(key, off, F=F, w=w, zones=zones):
                q = w.get(key)
                if q is None:                              # what the zones say there
                    s = np.unique(np.r_[np.arange(0, F.length, .5), F.length])
                    p = np.array([F.plan(min(max(a, .05), F.length-.05), off) for a in s])
                    y = np.full(len(s), np.nan)
                    for z in zones:
                        m = np.isnan(y) & sh.intersects_xy(z.poly, p[:, 0], p[:, 1])
                        y[m] = z.at(p[m, 0], p[m, 1])
                    m = np.isnan(y)
                    if m.any():
                        y[m] = N.R.at(nd.median_filter(filled(N.top), 5), p[m, 0], p[m, 1])
                    return lambda a: float(np.interp(a, s, y))
                q = np.broadcast_to(np.array(q, 'f8'), len(F.v))
                return lambda a: float(np.interp(a, F.v, q))
            foot, rear = level('foot', -.2), level('rear', th+.2)
            top = np.array(w['top'], 'f8') if 'top' in w else np.array([rear(a) for a in v])+w.get('up', .1)
            top = np.broadcast_to(top, len(v)).copy()
            self.walls.append((w, F, th, foot, rear, top))
            P = sh.make_valid(sh.Polygon(np.r_[[F.plan(a, 0) for a in v], [F.plan(a, th) for a in v][::-1]]))
            q = sh.union_all(taken) if taken else sh.Polygon()
            P = P.difference(q)
            self.R.append(Region('strip', P, lambda x, z, F=F, foot=foot: np.array([foot(a) for a in np.atleast_1d(sh.line_locate_point(F.g, sh.points(np.ravel(x), np.ravel(z))))])-STRIP))
            taken.append(P)
        for z in zones:
            if 'clear' in z.zone:                          # metres to keep off steps and walls that stand there
                m = (N.stair | N.wall) & sh.dwithin(z.poly, sh.points(N.X, N.Z), 1.)
                if m.any():
                    k = STEP/2+z.zone['clear']
                    z.poly = z.poly.difference(sh.union_all(sh.box(N.X[m]-k, N.Z[m]-k, N.X[m]+k, N.Z[m]+k))).buffer(-.04).buffer(.04)
            z.poly = z.poly.difference(sh.union_all(taken)) if taken else z.poly
            taken.append(z.poly)
            self.R.append(z)
        self.all = sh.union_all(taken)
        X, Z = N.X, N.Z
        self.id = np.zeros(X.shape, 'i4')
        for i, r in enumerate(self.R[1:], 1):
            if r.kind == 'strip':
                self.id[sh.dwithin(r.poly, sh.points(X, Z), .13)] = i
        for i, r in enumerate(self.R[1:], 1):
            if r.kind != 'strip' and not r.poly.is_empty:
                m = sh.contains_xy(r.poly, X, Z)
                self.id[m & ((self.id == 0) | (r.kind == 'flight'))] = i

    def where(self, x, z):
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        out = np.zeros(x.shape, 'i4')
        for i, r in enumerate(self.R[1:], 1):
            if not r.poly.is_empty:
                out[(out == 0) & sh.intersects_xy(r.poly, x, z)] = i
        return out

    def rules(self, r, kind, covered=False):
        """does the level of the zone count for this surface?"""
        if r.kind != 'zone' or r.zone.get('y') == 'now':
            return False
        o = r.zone.get('only')
        covered = np.asarray(covered, bool)
        road, walk = np.isin(kind, ROAD) & ~covered, np.isin(kind, HARD+GRAVEL) | covered
        return road if o == 'road' else walk if o == 'walk' else road | walk if not r.zone.get('all') else np.ones(np.shape(kind), bool)

    # ---- how much the floor moves: given in zones and far away, between them evenly
    def change(self):
        N, P = self.N, self.N.P
        X, Z = N.X, N.Z
        self.thick = np.where(np.isfinite(P.p50), np.clip(P.p50, .008, np.where(P.made | P.over | (P.p95-P.p5 > .045), .015, .3)), .01)
        c = np.where(N.cover >= 0, np.append(self.thick, 0)[N.cover], 0)
        top = N.top-c
        D, know = np.zeros(X.shape), np.zeros(X.shape, bool)
        gone = np.zeros(X.shape, bool)
        for q in self.gone:
            gone |= sh.contains_xy(q, X, Z)
        for i, r in enumerate(self.R[1:], 1):
            if r.kind == 'zone':
                m = (self.id == i) & self.rules(r, N.k, N.cover >= 0) & np.isfinite(top)
                if self.e.get('only ground') is not True:         # below a floor the earth goes down everywhere, also below shelves and walls
                    m &= ~N.wall & (~N.hidden | N.slab)
                D[m] = r.at(X[m], Z[m])-top[m]; know |= m
        zones = sh.union_all([r.poly for r in self.R if r.kind == 'zone']) if any(r.kind == 'zone' for r in self.R) else self.all
        far = sh.distance(zones, sh.points(X, Z)) > self.ease
        fast = (N.stair | N.slab | N.inside) & ~gone & (self.id == 0)
        m = (self.id == 0) & (far | fast)
        D[m], know[m] = 0, True
        # single humps of today's floor are no edges
        h, w = X.shape
        n = np.arange(h*w).reshape(h, w)
        diag = np.full((h, w), (STEP/7.)**2)
        I, J, V = [], [], []
        want = np.full(X.shape, np.nan)
        for i, r in enumerate(self.R[1:], 1):
            if r.kind == 'zone':
                m = self.id == i
                want[m] = r.at(X[m], Z[m])
        stiff = np.array([r.kind in ('flight', 'strip') for r in self.R])
        for a, b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:-1], np.s_[1:])):
            p, q = self.id[a], self.id[b]
            ok = (p == q) | (~stiff[p] & ~stiff[q] & ((p == 0) | (q == 0) | (np.abs(want[a]-want[b]) < .1)))
            i, j = n[a][ok], n[b][ok]
            I += [i, j]; J += [j, i]; V += [np.full(len(i), -1.)]*2
            diag[a] += ok; diag[b] += ok
        A = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(h*w, h*w)).tocsr()+diags(diag.ravel())
        free, have = np.flatnonzero(~know.ravel()), np.flatnonzero(know.ravel())
        out = D.ravel().copy()
        out[free] = splu(A[free][:, free].tocsc(), permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True)).solve(-A[free][:, have]@out[have])
        self.D = out.reshape(h, w)
        self.top = top
        self.Dr = {}
        for i in range(len(self.R)):
            m = self.id == i
            if m.any():
                k = nd.distance_transform_edt(~m, return_distances=False, return_indices=True)
                self.Dr[i] = self.D[tuple(k)]

    def d(self, i, x, z):
        """change in region i at places"""
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        return self.N.R.at(self.Dr[i], x, z) if i in self.Dr else np.zeros(x.shape)

    def move(self, x, z):
        """change at places, each in its region"""
        k, out = self.where(x, z), np.zeros(np.shape(x))
        for i in np.unique(k):
            m = k == i
            out[m] = self.d(i, np.asarray(x)[m], np.asarray(z)[m])
        return out

    # ---- the ground
    def ground(self):
        N, G = self.N, self.N.G
        v, t = G.v, G.t
        G.cell_of = np.concatenate([np.full(len(c['cell'].index), i) for i, c in enumerate(G.cells) if 'cell' in c]+[np.full((G.of >= 0).sum(), -1)])
        reach = self.all.buffer(self.ease+1.)
        b = reach.bounds
        lo, hi = v[t].min(1), v[t].max(1)
        near = (hi[:, 0] > b[0]) & (lo[:, 0] < b[2]) & (hi[:, 2] > b[1]) & (lo[:, 2] < b[3])
        nrm = N.nrm[:, 1]
        flat = np.abs(nrm) > .15
        plain = near & flat & (G.kind != KERB) & ~G.paint
        F = np.flatnonzero(plain)
        poly = sh.polygons(v[t[F]][:, :, [0, 2]])
        hit = sh.intersects(reach, poly)
        F, poly = self.ring(F, poly, hit, flat & (G.kind != KERB) & ~G.paint, v, t)
        hit = np.ones(len(F), bool)
        F, poly = F[hit], poly[hit]
        poly = sh.make_valid(poly)
        own = np.full(len(t), -1, 'i8'); own[F] = np.arange(len(F))
        laid = G.of >= 0                                    # pieces of laid.bin, numbers of their rows
        # what a triangle of the files still shows beside the pieces that lie on it
        see = poly.copy()
        on = {}
        for k in F[laid[F]]:
            p = G.parent[G.of[k]]
            on.setdefault(int(p), []).append(own[k])
        for p, q in on.items():
            if own[p] >= 0:
                see[own[p]] = poly[own[p]].difference(sh.union_all(poly[q]).buffer(.0005))
        area = np.maximum(sh.area(poly), 1e-9)
        # covered by paving?
        M = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4), (6, 6, 1), (1, 6, 6), (6, 1, 6)], 'f8'); M /= M.sum(1, keepdims=True)
        p = np.einsum('kc,tcd->tkd', M, v[t[F]])
        cover = (N.cover[N.R.cell(p[..., 0], p[..., 2])] >= 0).mean(1) > .5
        kind = G.kind[F]
        # cut by regions
        parts = [[] for _ in F]                             # (region, polygon)
        rest = see.copy()
        for i, r in enumerate(self.R[1:], 1):
            if r.poly.is_empty:
                continue
            sh.prepare(r.poly)
            for f in np.flatnonzero(sh.intersects(r.poly, rest)):
                q = r.poly.intersection(rest[f])
                if q.area > min(max(.0015, .0004*area[f]), .5*area[f]):
                    parts[f].append((i, q))
                    rest[f] = rest[f].difference(r.poly)
        for f in range(len(F)):
            if rest[f].area > (max(.0015, .0004*area[f]) if parts[f] else 1e-6) and (see[f].area > .002*area[f]):
                parts[f].append((0, rest[f]))
        A = np.stack([v[t[F]][:, :, 0], v[t[F]][:, :, 2], np.ones((len(F), 3))], 2)
        inv = np.linalg.inv(A)
        plane0 = np.einsum('fij,fj->fi', inv, v[t[F]][:, :, 1])

        def want(f, i, x, z):
            r = self.R[i]
            if r.kind in ('flight', 'strip') or self.rules(r, kind[f], cover[f]):
                return r.at(x, z)
            return plane0[f, 0]*x+plane0[f, 1]*z+plane0[f, 2]+self.d(i, x, z)
        force = np.zeros(len(F), bool)
        # corners: every face says what it wants, the lowest wish counts
        q = np.rint(v*[500, 500, 500]).astype('i8')
        weld = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)[1].ravel()
        wish = np.full(weld.max()+1, np.inf)
        most = np.full(weld.max()+1, -np.inf)
        samples = []
        for f in range(len(F)):
            S = []
            for i, g in parts[f]:
                c = sh.get_coordinates(g)
                c = np.r_[c, [[*g.representative_point().coords[0]]]]
                if self.R[i].kind == 'out' or not self.rules(self.R[i], kind[f], cover[f]):
                    c = np.r_[c, sh.get_coordinates(sh.segmentize(g, 1.))]
                S.append((i, c, want(f, i, c[:, 0], c[:, 1])))
            samples.append(S)
            if laid[F[f]] or not parts[f]:
                continue
            c = v[t[F[f]]]
            P3 = sh.points(c[:, 0], c[:, 2])
            near_ = np.array([sh.distance(g, P3) for _, g in parts[f]])
            for k in range(3):
                j = int(np.argmin(near_[:, k]))
                if near_[j, k] > .05:
                    continue
                y = float(want(f, parts[f][j][0], c[k:k+1, 0], c[k:k+1, 2])[0])
                w = weld[t[F[f], k]]
                wish[w], most[w] = min(wish[w], y), max(most[w], y)
        Y = np.where(np.isfinite(wish[weld]), wish[weld], v[:, 1]+0.)
        loose = ~np.isfinite(wish[weld])
        k = np.flatnonzero(loose & (v[:, 0] > self.box[0]) & (v[:, 0] < self.box[2]) & (v[:, 2] > self.box[1]) & (v[:, 2] < self.box[3]))
        Y[k] = v[k, 1]+self.move(v[k, 0], v[k, 2])
        w = self.where(v[k, 0], v[k, 2])                   # an old kerb inside a zone has no height any more
        for i, r in enumerate(self.R):
            if r.kind == 'zone' and r.zone.get('y') != 'now' and 'only' not in r.zone and (w == i).any():
                q = k[w == i]
                Y[q] = np.minimum(Y[q], r.at(v[q, 0], v[q, 2])-.002)
        self.seams(F[~laid[F]], Y)
        # faces that show something wrong are laid again, and their own triangle goes below what is laid
        own_ = ~laid[F]
        again = np.zeros(len(F), bool)
        for f in range(len(F)):
            if any(self.R[i].zone.get('surface') is not None and not laid[F[f]] for i, _ in parts[f]):
                force[f] = again[f] = True
        users = {}
        for f in np.flatnonzero(own_):
            for w in weld[t[F[f]]]:
                users.setdefault(int(w), []).append(f)
        members = {}
        for a in np.unique(t[F[own_]]):
            members.setdefault(int(weld[a]), []).append(a)
        todo = set(np.flatnonzero(own_).tolist())
        tops = {}                                          # what will lie on a triangle: old pieces of laid.bin
        for p, qs in on.items():
            if own[p] >= 0:
                tops[int(own[p])] = np.concatenate([np.c_[c, h] for q_ in qs for _, c, h in samples[q_]]) if any(samples[q_] for q_ in qs) else np.zeros((0, 3))
        for turn in range(60):
            if not todo:
                break
            new = set()
            for f in sorted(todo):
                a = t[F[f]]
                pl = inv[f]@Y[a]
                S = samples[f]
                over = []
                for i, c, h in S:
                    e_ = c[:, 0]*pl[0]+c[:, 1]*pl[1]+pl[2]-h
                    r = self.R[i]
                    if r.kind in ('flight', 'strip'):
                        bad = e_.max() > .001 or e_.min() < -.25
                    else:
                        soft = not self.rules(r, kind[f], cover[f])
                        tol = .008 if not soft else .05 if np.isin(kind[f], LAWN+BED) else .015
                        bad = np.abs(e_).max() > tol
                    if bad:
                        again[f] = True
                    over.append((c, e_, i))
                if f in tops and len(tops[f]):
                    c = tops[f]
                    over.append((c[:, :2], c[:, 0]*pl[0]+c[:, 1]*pl[1]+pl[2]-c[:, 2]+.012, -1))
                if not again[f] and f not in tops:
                    continue
                gap = .03 if force[f] else 0.
                c = np.concatenate([o[0] for o in over]); e_ = np.concatenate([o[1] for o in over])+gap
                ids = np.concatenate([np.full(len(o[0]), o[2]) for o in over])
                k = int(np.argmax(e_))
                if e_[k] < .0012:
                    continue
                w = np.clip(np.array([*c[k], 1.])@inv[f], 0, 1)
                home = self.where(v[a, 0], v[a, 2])
                u = w*(home != ids[k])
                if u.max() < .04 or force[f] or ids[k] < 0:
                    u = w
                down = e_[k]*u/(u@u)
                down = np.minimum(down, 8.)
                for j in range(3):
                    if down[j] > 1e-4:
                        for m in members[int(weld[a[j]])]:
                            Y[m] -= down[j]
                        new.update(users[int(weld[a[j]])])
                new.add(f)
            todo = new
        self.log['turns'] = turn
        # uprights go with the corners at their places
        self.Y = Y
        self.changed = np.flatnonzero(np.abs(Y-v[:, 1]) > 2e-4)
        self.changed = self.changed[self.changed < G.own_corners]
        # pieces
        k = np.flatnonzero((G.kind == KERB) & near & (np.abs(nrm) < .15) & ~laid)
        e = np.concatenate([t[k][:, [i, (i+1) % 3]] for i in range(3)])
        lip = {tuple(sorted(map(tuple, np.rint(v[q][:, [0, 2]]*200).astype(int).tolist()))) for q in e}
        rows = {}
        count = m2 = 0
        below = N.stair | N.wall
        self.sheet = []
        touched = set()
        for f in range(len(F)):
            if laid[F[f]]:
                touched.add(int(G.of[F[f]]))
            elif not again[f]:
                continue
            a = t[F[f]]
            pl = inv[f]@Y[a]
            # beside a kerb the edge stays straight: the narrow kerb face has no corners between
            at, c = self.where(v[a, 0], v[a, 2]), v[a][:, [0, 2]]
            hem = []
            for j in range(3):
                k = [j, (j+1) % 3]
                if not laid[F[f]] and (at[k] == 0).all() and tuple(sorted(map(tuple, np.rint(c[k]*200).astype(int).tolist()))) in lip:
                    hem.append((c[k[0]], c[k[1]]-c[k[0]], want(f, 0, c[k, 0], c[k, 1])))
            for i, g in parts[f]:
                r = self.R[i]
                rule = r.kind in ('flight', 'strip') or self.rules(r, kind[f], cover[f])
                even = rule and (r.kind != 'zone' or not BENT(r.zone))
                for q in triangles_of(g, None if even else .9):
                    h = want(f, i, q[:, 0], q[:, 1])
                    for o, d, hh in hem if i == 0 else ():
                        l = np.hypot(*d)
                        m = np.abs((q[:, 0]-o[0])*d[1]-(q[:, 1]-o[1])*d[0])/l < .003
                        g_ = ((q[m]-o)@d)/l**2
                        h[m] = hh[0]*(1-g_)+hh[1]*g_
                    if not laid[F[f]] and np.abs(q[:, 0]*pl[0]+q[:, 1]*pl[1]+pl[2]-h).max() < .0012 and not force[f]:
                        continue
                    n = np.cross([q[1, 0]-q[0, 0], h[1]-h[0], q[1, 1]-q[0, 1]], [q[2, 0]-q[0, 0], h[2]-h[0], q[2, 1]-q[0, 1]])
                    p = np.c_[q[:, 0], h, q[:, 1]]
                    p = p if n[1] > 0 else p[::-1]
                    if laid[F[f]]:
                        key = G.rows[G.of[F[f]]][:5]
                    else:
                        c = G.cells[G.cell_of[F[f]]]
                        key = (c['name'], int(c['source'][F[f]-c['face']]), *(int(k) for k in a-c['first']))
                    s = r.zone.get('surface')
                    s = (KERB if r.kind in ('flight', 'strip') or r.kind == 'out' and below[N.R.cell(*q.mean(0))] else int(kind[f]) if kind[f] in ROAD+HARD+GRAVEL else 255 if not laid[F[f]] else G.rows[G.of[F[f]]][5]) if s is None or r.kind != 'zone' or not self.rules_or_all(r, kind[f], cover[f]) else s
                    if s == 255 and N.cover[N.R.cell(*q.mean(0))] >= 0:      # below paving nobody sees what it is, and level.py reads only hard pieces
                        s = 17
                    rows.setdefault((*key, s), []).append(p)
                    self.sheet.append(p)
                    count += 1; m2 += float(abs(n[1])/2)
        # every old piece near by is replaced, also when nothing of it is left
        # but the pieces of such a row that lie outside stay as they are
        from scene import laid_rows
        all_, first, xyz = laid_rows(self.site)
        done = {}
        for f in np.flatnonzero(laid[F]):
            done.setdefault(int(G.of[F[f]]), []).append(v[t[F[f]]])
        back = 0
        for k in touched:
            old = xyz[first[k]:first[k+1]].astype('f8')
            was = np.array(done[k])
            stay = np.abs(old[:, None].mean(2)-was[None].mean(2)).max(2).min(1) > 1e-4
            stay &= ~sh.intersects(reach, sh.polygons(old[:, :, [0, 2]]))
            if stay.any():
                rows.setdefault(tuple(all_[k][:6]), []).extend(list(old[stay])); back += int(stay.sum())
        self.log['kept outside'] = back
        self.rows, self.old_rows = rows, sorted(touched)
        self.log.update(pieces=count, laid_m2=round(m2, 1), triangles_again=int(again.sum()), corners=len(self.changed))
        self.new_ground = Rays(np.concatenate([np.c_[v[t[N.stand]].reshape(-1, 3)[:, 0], Y[t[N.stand]].ravel(), v[t[N.stand]].reshape(-1, 3)[:, 2]].reshape(-1, 3, 3)[~laid[N.stand] | (own[N.stand] < 0)], *([np.array(self.sheet)] if self.sheet else [])]))

    def ring(self, F, poly, hit, may, v, t):
        """also the neighbours outside that share a corner: it may sink, and they would sag with it"""
        q = np.rint(v*500).astype('i8')
        weld = np.unique((q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (q[:, 2]*83492791), return_inverse=True)[1].ravel()
        own = self.N.G.of < 0
        mine = np.zeros(weld.max()+1, bool); mine[weld[t[F[hit & own[F]]]]] = True
        more = np.flatnonzero(may & own & mine[weld[t]].any(1))
        # with the pieces that lie on them, or the old and the new ones would lie over one another
        row = np.isin(self.N.G.parent, more)
        more = np.r_[more, np.flatnonzero(may & ~own & row[np.maximum(self.N.G.of, 0)])]
        F = np.union1d(F[hit], more)
        return F, sh.polygons(v[t[F]][:, :, [0, 2]])

    def seams(self, f, Y):
        """a corner on an edge of its neighbour stays on it, or the ground gapes there"""
        v, t = self.N.G.v, self.N.G.t[f]
        e = np.unique(np.sort(np.concatenate([t[:, [i, (i+1) % 3]] for i in range(3)]), 1), axis=0)
        c = np.unique(t)
        i, j = sh.STRtree(sh.linestrings(np.stack([v[e[:, 0]][:, [0, 2]], v[e[:, 1]][:, [0, 2]]], 1))).query(sh.points(v[c, 0], v[c, 2]), predicate='dwithin', distance=.006)
        c, a, b = c[i], e[j, 0], e[j, 1]
        d = v[b][:, [0, 2]]-v[a][:, [0, 2]]
        l = np.linalg.norm(d, axis=1)
        g = ((v[c][:, [0, 2]]-v[a][:, [0, 2]])*d).sum(1)/np.maximum(l*l, 1e-12)
        off = v[c, 1]-v[a, 1]*(1-g)-v[b, 1]*g
        k = (g*l > .01) & ((1-g)*l > .01) & (np.abs(off) < .06)
        c, a, b, g, off = c[k], a[k], b[k], g[k], off[k]
        home = self.where(v[c, 0], v[c, 2])
        k = (home == self.where(v[a, 0], v[a, 2])) & (home == self.where(v[b, 0], v[b, 2]))
        c, a, b, g, off = c[k], a[k], b[k], g[k], off[k]
        for _ in range(3):
            to = Y[a]*(1-g)+Y[b]*g+off
            m = np.abs(to-Y[c]) < .015                      # where more is missing both sides are laid again
            Y[c[m]] = to[m]
        # the narrow kerb faces between two surfaces go with the corners they hang on
        G = self.N.G
        k = np.unique(G.t[(G.kind == KERB) & (G.of < 0)])
        k = k[(v[k, 0] > self.box[0]) & (v[k, 0] < self.box[2]) & (v[k, 2] > self.box[1]) & (v[k, 2] < self.box[3])]
        own = np.unique(t)
        k = np.setdiff1d(k, own)
        if len(k):
            d, j = cKDTree(v[own]).query(v[k], distance_upper_bound=.004)
            m = np.isfinite(d)
            Y[k[m]] = v[k[m], 1]+Y[own[j[m]]]-v[own[j[m]], 1]

    def rules_or_all(self, r, kind, covered):
        return True if r.zone.get('surface') is not None else self.rules(r, kind, covered)

    # ---- what lies and stands on it
    def objects(self):
        N, T, P = self.N, self.N.T, self.N.P
        v = T.v
        dy = np.zeros(len(v))
        of = P.of
        mine = np.flatnonzero(of >= 0)
        reach = self.all.buffer(self.ease+.5)
        b = reach.bounds
        mine = mine[(v[mine, 0] > b[0]) & (v[mine, 0] < b[2]) & (v[mine, 2] > b[1]) & (v[mine, 2] < b[3])]
        use = np.zeros(P.n, bool); use[np.unique(of[mine])] = True
        c = np.flatnonzero((of >= 0) & use[np.maximum(of, 0)])
        reg = np.full(len(v), -1, 'i4'); reg[c] = self.where(v[c, 0], v[c, 2])
        # taken away
        self.away = np.zeros(P.n, bool)
        if self.gone:
            G_ = sh.union_all(self.gone)
            q = v[T.t[P.tri]].mean(1)
            a = np.linalg.norm(np.cross(v[T.t[P.tri]][:, 1]-v[T.t[P.tri]][:, 0], v[T.t[P.tri]][:, 2]-v[T.t[P.tri]][:, 0]), axis=1)+1e-9
            inn, floor = (sh.contains_xy(k, q[:, 0], q[:, 2]) for k in (G_, sh.union_all(self.gone_floor) if self.gone_floor else sh.Polygon()))
            self.away, floor = (np.bincount(P.piece, a*k, P.n) > .5*np.bincount(P.piece, a, P.n) for k in (inn, floor))
            self.away = np.where(P.kind == LOOSE, floor, self.away)
        stiff = np.array([r.kind in ('flight', 'strip') for r in self.R])
        flat = P.kind == LOOSE
        tri = np.flatnonzero(use[P.piece] & ~self.away[P.piece])
        tt = T.t[P.tri[tri]]
        # loose paving
        m = flat[P.piece[tri]] & P.up[tri]
        f, ft = tri[m], tt[m]
        self.relaid, down = [], None
        if len(f):
            poly = sh.polygons(v[ft][:, :, [0, 2]])
            r3 = reg[ft]
            cross = np.zeros(len(f), bool)
            cut = [None]*len(f)
            for i, r in enumerate(self.R[1:], 1):
                if r.poly.is_empty:
                    continue
                edge = r.poly.boundary
                for k in np.flatnonzero(sh.intersects(edge, poly)):
                    g = r.poly.intersection(poly[k]).area
                    if g > .0015 and g < poly[k].area-.0015:
                        # between two zones of one level, or out of a zone, the face may bend
                        q = v[ft[k]].mean(0)
                        o = np.unique(r3[k])
                        ys = [self.floor(j, q[0], q[2]) for j in {i, *o.tolist()} if not stiff[j]]
                        if r.kind != 'zone' or len(ys) > 1 and max(ys)-min(ys) > .03:
                            cross[k] = True
            mid = v[ft].mean(1)
            home = self.where(mid[:, 0], mid[:, 2])
            cross |= stiff[home] | stiff[r3].any(1)
            # two layers of paving over one another would come to one height: only the upper one is kept
            hidden, over = np.zeros(len(f), bool), {}
            here = np.flatnonzero(home > 0)
            tree, keep = sh.STRtree(poly[here]), np.zeros(len(here), bool)
            for a in np.argsort(-mid[here, 1], kind='stable'):
                k = here[a]
                j = [b for b in tree.query(poly[k], predicate='intersects') if keep[b] and P.piece[f[here[b]]] != P.piece[f[k]]]
                g = sh.union_all(poly[here[j]]) if j else None
                m2 = g.intersection(poly[k]).area if j else 0
                hidden[k] = m2 > .97*poly[k].area
                keep[a] = not hidden[k]
                if m2 > .002 and not hidden[k]:
                    over[k] = g
            cross |= hidden
            cross[list(over)] = True
            self.log['hidden paving'] = int(hidden.sum())
            # corners that go down take all faces at them along
            low = np.zeros(len(v), bool); low[ft[cross]] = True
            both = tt[flat[P.piece[tri]]]
            for _ in range(40):                            # also the sides of such stones, and what hangs on them
                n = low.sum(); low[both[low[both].any(1)]] = True
                if low.sum() == n:
                    break
            again = low[ft].any(1)
            for k in np.flatnonzero(again):
                if hidden[k]:
                    continue
                g, src = sh.make_valid(poly[k]), ft[k]
                if k in over:
                    g = g.difference(over[k])
                left = g
                for i in range(1, len(self.R)+1):
                    if i == len(self.R):
                        q, i = left, 0
                    else:
                        if self.R[i].poly.is_empty or not self.R[i].poly.intersects(left):
                            continue
                        q = left.intersection(self.R[i].poly); left = left.difference(self.R[i].poly)
                    if stiff[i] or q.area < .0004:
                        continue
                    self.relaid.append((src, i, q, P.piece[f[k]]))
            dy[low] = -6
            down = sh.STRtree(poly[again])
            # the others follow their zone
            k = c[flat[of[c]] & ~low[c] & ~self.away[of[c]]]
            base = self.upper(P, T, k)
            for i in np.unique(reg[k]):
                q = k[reg[k] == i]
                r = self.R[i]
                if r.kind == 'zone' and r.zone.get('y') != 'now':
                    on = self.rules(r, np.zeros(len(q)), True) & np.ones(len(q), bool)
                    dy[q] = np.where(on, r.at(v[q, 0], v[q, 2])+self.thick[of[q]]-base[reg[k] == i], self.d(i, v[q, 0], v[q, 2]))
                else:
                    dy[q] = self.d(i, v[q, 0], v[q, 2])
        # kerbs, hedges, rails and the layer below paving bend with the floor
        k = c[P.kind[of[c]] == STAY]                       # joints and thin edges that lie on the floor all along are no wall
        on = np.abs(v[k, 1]-N.R.at(filled(N.g), v[k, 0], v[k, 2])-.03) < .14
        lies = np.bincount(of[k], on, P.n) > .95*np.maximum(np.bincount(of[k], minlength=P.n), 1)
        k = c[(np.isin(P.kind[of[c]], (KERBS, LONG, SHEET)) | lies[of[c]]) & ~self.away[of[c]]]
        dy[k] = self.move(v[k, 0], v[k, 2])

        def waits(k, low):                                 # what stands higher than the ground, as on a wall, waits for the ground
            free = low-N.R.at(np.nan_to_num(N.g), v[k, 0], v[k, 2])
            d = self.move(v[k, 0], v[k, 2])
            wall = nd.binary_dilation(N.wall, iterations=2)[N.R.cell(v[k, 0], v[k, 2])]      # and what stands on a wall stays there
            return np.where(free > .3, np.where(wall, 0, np.where(d > 0, np.maximum(d-free, 0), d)), d)
        dy[k] = waits(k, P.lo[of[k], 1])
        k = c[(P.kind[of[c]] == SHEET) & ~self.away[of[c]]]
        q = k[reg[k] == 0]                                 # where it hangs over a hole it waits for the ground
        over = v[q, 1]-N.R.at(np.nan_to_num(N.g), v[q, 0], v[q, 2])
        dy[q] = np.where((over > .12) & (dy[q] > 0), np.maximum(dy[q]-over+.004, 0), dy[q])
        for i, r in enumerate(self.R):
            if r.kind == 'zone' and r.zone.get('y') != 'now' and 'only' not in r.zone:
                q = k[reg[k] == i]
                dy[q] = np.minimum(dy[q], r.at(v[q, 0], v[q, 2])+.004-v[q, 1])
        q = tt[P.kind[P.piece[tri]] == SHEET]              # the dark layer does not climb over an edge
        q = q[(stiff[reg[q]].any(1) | (np.ptp(reg[q], axis=1) > 0) & (np.ptp(dy[q], axis=1) > .1))] if len(q) else q
        dy[q] = -6
        q = tt[np.isin(P.kind[P.piece[tri]], (KERBS, LONG, STAY))]      # nor do the thin edges of the paving
        if len(q):
            up = np.abs(v[q, 1]-N.R.at(filled(N.g), v[q, 0], v[q, 2])-.03).max(1) < .14
            dy[q[up & (np.ptp(reg[q], axis=1) > 0) & (np.ptp(dy[q], axis=1) > .1)]] = -6
        in_ = np.zeros(P.n)
        np.add.at(in_, of[c], stiff[reg[c]])
        size = np.bincount(of[c], minlength=P.n)
        way = np.flatnonzero((in_ > .4*np.maximum(size, 1)) & use & ~self.away & (P.kind != LOOSE) & (size > 0))
        for q in way:
            if P.kind[q] == KERBS:
                dy[of == q] = -6
        # the sides of paving stones go with the stone
        rim = np.zeros(P.n, bool)
        k, q = c[(P.kind[of[c]] == RIGID) & ~self.away[of[c]]], c[flat[of[c]]]
        if len(k) and len(q):
            a, j = cKDTree(v[q]*[1, .02, 1]).query(v[k]*[1, .02, 1])
            on = (a < .008) & (np.abs(v[k, 1]-v[q[j], 1]) < .13)
            rim = (np.bincount(of[k], on, P.n) == np.bincount(of[k], minlength=P.n)) & (np.bincount(of[k], minlength=P.n) > 0)
            m = rim[of[k]]
            dy[k[m]] = dy[q[j[m]]]
        # everything else moves as one with what it touches
        g = np.flatnonzero(use & (P.kind == RIGID) & ~self.away & ~rim)
        if len(g):
            k = c[np.isin(of[c], g)]
            tree = cKDTree(v[k])
            pr = tree.query_pairs(.03, output_type='ndarray')
            A, B = of[k][pr[:, 0]], of[k][pr[:, 1]]
            lab = number(A[A != B], B[A != B], P.n)
            low = np.full(P.n, np.inf); np.minimum.at(low, lab[of[k]], v[k, 1])
            foot = v[k, 1] < low[lab[of[k]]]+.25
            o = lab[of[k]]
            d = waits(k, low[o])
            for j in np.unique(o):
                m = o == j
                dy[k[m]] = np.median(d[m & foot])
        # sides of stones that were laid again or went down, in other files or at another height than their tops, or a rim stands about
        if down is not None:
            low3 = np.ptp(v[tt][:, :, 1], axis=1) < .5
            n = np.cross(v[tt[:, 1]]-v[tt[:, 0]], v[tt[:, 2]]-v[tt[:, 0]])
            n = np.abs(n[:, 1]) < .5*np.linalg.norm(n, axis=1)
            q = P.piece[tri]
            all_ = np.bincount(q, minlength=P.n)
            side = (np.bincount(q, n & low3, P.n) == all_) & (all_ > 0) & np.isin(P.tag, (0, 9, 11)) & (P.hi[:, 1]-P.lo[:, 1] < .5) & ~flat
            k = np.flatnonzero(side[q])
            if len(k):
                w = v[tt[k]].reshape(-1, 3)
                on = np.zeros(len(w), bool)
                on[down.query(sh.points(w[:, 0], w[:, 2]), predicate='dwithin', distance=.015)[0]] = True
                g = np.bincount(q[k], on.reshape(-1, 3).all(1), P.n) > .8*np.maximum(all_, 1)
                self.log['sides without a stone'] = int(g.sum())
                dy[(of >= 0) & g[np.maximum(of, 0)]] = -6
                q = c[side[of[c]]]                          # the others end below the paving
                for i, r in enumerate(self.R):
                    if r.kind == 'zone' and r.zone.get('y') != 'now' and 'only' not in r.zone:
                        w = q[reg[q] == i]
                        dy[w] = np.minimum(dy[w], r.at(v[w, 0], v[w, 2])-v[w, 1])
        dy[(of >= 0) & self.away[np.maximum(of, 0)]] = -6
        self.dy = dy
        self.houses()
        stay = np.unique(of[c][(P.kind[of[c]] == STAY) & ~lies[of[c]] & (np.abs(self.move(v[c, 0], v[c, 2])) > .08)])
        say = lambda q: f'{NAMES[int(P.kind[q])]} {T.files[P.file[q]]["id"]} at {(P.lo[q, 0]+P.hi[q, 0])/2:.1f} {(P.lo[q, 2]+P.hi[q, 2])/2:.1f}, {np.ptp([P.lo[q], P.hi[q]], axis=0).round(1).tolist()} m'
        self.log['stays on ground that moves'] = [say(q) for q in stay if not self.away[q]][:12]
        self.log['in the way'] = [say(q) for q in way if P.kind[q] != KERBS][:12]
        self.log['taken away'] = int(self.away.sum())

    def houses(self):
        """rails and edges of old steps that belong to the file of a building go down below it"""
        self.parts = {}
        if not self.gone:
            return
        G_ = sh.union_all(self.gone).buffer(.1)
        for b in self.site.json('buildings/index.json'):
            o, q = np.array(b['origin']), b['bounds']
            if meet(G_.bounds, (o[0]+q[0], o[2]+q[2], o[0]+q[3], o[2]+q[5])):
                t = codec.Tile(self.site.raw(f"buildings/{b['uid']}.bin"))
                v = t.xyz+o
                near = np.zeros(t.n, bool)
                near[t.index] = True
                c = np.rint(v*2000).astype('i8')
                w = np.unique((c[:, 0]*73856093) ^ (c[:, 1]*19349663) ^ (c[:, 2]*83492791), return_inverse=True)[1].ravel()
                lab = number(np.r_[w[t.index[:, 0]], w[t.index[:, 0]]], np.r_[w[t.index[:, 1]], w[t.index[:, 2]]], w.max()+1)[w]
                g = self.N.R.at(filled(self.N.g), v[:, 0], v[:, 2])
                ok = sh.contains_xy(G_, v[:, 0], v[:, 2]) & (v[:, 1] > g-1.2) & (v[:, 1] < g+2.2)
                whole = np.bincount(lab, ~ok & near) == 0
                i = np.flatnonzero(whole[lab] & near)
                if len(i):
                    low = np.full(lab.max()+1, np.inf); np.minimum.at(low, lab[i], v[i, 1])
                    self.parts[b['uid']] = i, np.minimum(o[1]+q[1]+.02-low[lab[i]], 0)
        self.log['parts of buildings taken away'] = {k: len(i) for k, (i, _) in self.parts.items()}

    def floor(self, i, x, z):
        r = self.R[i]
        if r.kind == 'zone' and r.zone.get('y') != 'now':
            return float(r.at(np.array([x]), np.array([z]))[0])
        j, k = self.N.R.cell(x, z)
        return float(self.top[j, k]+self.d(i, np.array([x]), np.array([z]))[0])

    def upper(self, P, T, k):
        """height of the upper face at the place of every corner of a paving piece"""
        if not len(k):
            return np.zeros(0)
        q = np.rint(T.v[k][:, [0, 2]]*500).astype('i8')
        key = (q[:, 0]*73856093) ^ (q[:, 1]*19349663) ^ (P.of[k]*83492791)
        _, i = np.unique(key, return_inverse=True)
        i = i.ravel()
        y = np.full(i.max()+1, -np.inf)
        np.maximum.at(y, i, T.v[k, 1])
        return y[i]

    # ---- new objects
    def build(self):
        S, R, T = Mould(), Mould(), Heap()
        self.ways, self.pushes = [], []
        for n, (f, st) in enumerate(self.stairs):
            st.build(S)
            y0, y1 = f['y']
            lowest = lambda x, z: np.nan_to_num(self.new_ground.down(np.ravel(x), np.ravel(z))[1], nan=y0-.3)
            sides = f.get('sides', ['cheek', 'cheek'])
            for s in (0, 1):
                st.skirt(S, s, lambda x, z: np.minimum(lowest(x, z), y0)-.05)
                k = sides[s] if isinstance(sides[s], dict) else dict(kind=sides[s])
                if k['kind'] == 'cheek':
                    st.cheek(S, s, k.get('thick', .25), k.get('over', .08), lambda x, z: np.minimum(lowest(x, z), y0)-.05)
            width = float(np.linalg.norm(np.diff(st.L[0], axis=0), axis=1).sum())
            for t in f.get('rails', []):
                s = 0 if t < .5 else 1
                k = sides[s] if isinstance(sides[s], dict) else dict(kind=sides[s])
                th = k.get('thick', .25) if k['kind'] == 'cheek' and t in (0, 1) else 0.
                st.rail(R, float(t), RAIL[f.get('rail', 'dark')], base=k.get('over', .08) if th else 0., out=(th/2 if th else -.08) if t in (0, 1) else 0., height=.9)
            m = len(st.L)
            free = [t for t in np.linspace(.35/width, 1-.35/width, 41) if all(abs(r-t)*width > .4 for r in f.get('rails', []))] or [.5]
            for t, name in {min(free, key=lambda t: abs(t-w)): name for w, name in ((.1, 'left'), (.9, 'right'), (.5, 'middle'))}.items():
                p = [st.at(i, t) for i in range(m)]
                a, b = p[min(1, m-1)]-p[0], p[-1]-p[-2] if m > 1 else np.array(f['climb'])
                a, b = (q/max(np.linalg.norm(q), 1e-9) for q in (a if m > 1 else b, b))
                self.ways.append(dict(name=f"{self.e['name']}-{f.get('id', n+1)} {name}", pts=np.round([p[0]-a*1.3, *p, p[-1]+b*1.3], 3).tolist(), y0=y0, y1=y1))
        for n, (w, F, th, foot, rear, top) in enumerate(self.walls):
            mat = w.get('m', 'concrete')
            v = F.v
            gaps = w.get('open', [])                       # lengths along the line without wall
            for k in range(len(v)-1):
                W_.body(T, F, (v[k], v[k+1], float(top[k]), float(top[k+1])), foot, rear, th, mat, self.rng, bool(w.get('cap')))
            y = lambda a: float(np.interp(a, v, top))
            if w.get('rail'):
                # posts every 1.6 m and at real corners, not at every corner of a round wall
                turn_ = [a for a in v[1:-1] if (F.back(a-.01)*F.back(a+.01)).sum() < .9]
                ends = np.r_[.12, turn_, F.length-.12]
                s = np.unique(np.concatenate([np.linspace(a, b, max(int(round((b-a)/1.6)), 1)+1) for a, b in zip(ends[:-1], ends[1:])]))
                run = np.array([F.at(a, th/2, y(a)) for a in s])
                on = np.array([y(a)-foot(a) > .5 or bool(w.get('rail_all')) for a in s])
                lab, m = nd.label(on)
                for i in range(1, m+1):
                    if (lab == i).sum() > 1:
                        up = max(1.07-max(float(np.median([y(a)-rear(a) for a in s[lab == i]])), 0), .45)
                        R_.rail(T.get(1, None), run[lab == i], up, w['rail'])
            a = F.length/2
            if y(a)-foot(a) > .45 and F.length > 1.2:
                p, q = F.plan(a, 0.), F.back(a)[[0, 2]]
                name = f"{self.e['name']}-{w.get('id', 'w%d' % (n+1))}"
                self.pushes.append(dict(name=name+' from below', **{'from': np.round(p-q*1.2, 3).tolist()}, to=np.round(p+q*.2, 3).tolist(), y=foot(a), half=F.length/2, line=1.2, top=[float(top.min()), float(top.max())]))
                if w.get('rail') or y(a)-rear(a) > .45:
                    self.pushes.append(dict(name=name+' from above', **{'from': np.round(p+q*(th+1.3), 3).tolist()}, to=np.round(p, 3).tolist(), y=rear(a), half=F.length/2, line=th+1.3, top=[float(top.min()), float(top.max())]))
        self.new = []
        for tier, Q in ((0, [S, T.t.get(0)]), (1, [R, T.t.get(1)]), (2, [T.t.get(2)])):
            Q = [q.arrays() for q in Q if q is not None and q.m]
            if Q:
                p, c, n_, i = Q[0]
                for p2, c2, n2, i2 in Q[1:]:
                    i = np.r_[i, i2+len(p)]; p, c, n_ = np.r_[p, p2], np.r_[c, c2], np.r_[n_, n2]
                self.new.append((tier, FLIGHTS, p, c, n_, i, None))
        self.pave()
        self.through()

    def through(self):
        """what still comes up through the new steps"""
        T, P = self.N.T, self.N.P
        for f, st in self.stairs:
            own = np.concatenate([np.asarray(q[2])[np.asarray(q[5]).reshape(-1, 3)] for q in self.new if q[1] == FLIGHTS])
            b = st.polygon(-.03).bounds
            X, Z = np.meshgrid(np.arange(b[0], b[2], .08), np.arange(b[1], b[3], .08))
            m = sh.contains_xy(st.polygon(-.03), X, Z)
            x, z = X[m], Z[m]
            h = Rays(own).down(x, z)[1]
            use = np.isin(P.kind[P.piece], (LOOSE, KERBS, STAY, SHEET, RIGID, LONG)) & (T.tag[P.tri] >> 4 == 0) & (np.abs(P.T_n[:, 1]) > .5)
            t = T.v[T.t[P.tri[use]]].copy()
            t[..., 1] += self.dy[T.t[P.tri[use]]]
            for name, R in (('ground', self.new_ground), ('things', Rays(t))):
                y = R.down(x, z, h+1.)[1]
                k = np.flatnonzero(y > h+.002)
                if len(k) > 3:
                    self.log.setdefault('through the steps', []).append(f"{f.get('id', '')} {name}: {len(k)*.0064:.2f} m2 at {x[k].mean():.1f} {z[k].mean():.1f} ({np.ptp(x[k]):.1f} x {np.ptp(z[k]):.1f} m), {float((y-h)[k].max()):.3f} m")

    def pave(self):
        """paving laid again: with its own colours, joints and height above the floor"""
        T = self.N.T
        if not self.relaid:
            return
        ink, extra = {}, {}
        P, C, E, I, n = [], [], [], [], 0
        for src, i, g, piece in self.relaid:
            q3 = T.v[src]
            A = np.linalg.inv(np.c_[q3[:, [0, 2]], np.ones(3)])
            f = int(T.file[np.flatnonzero(T.t[:, 0] == src[0])[0]]) if False else int(np.searchsorted([x['first'] for x in T.files], src[0], 'right')-1)
            if f not in extra:
                extra[f] = self.joints(T.files[f])
            first, edges = extra[f]
            k = src-T.files[f]['first']-first if edges is not None else None
            have = edges is not None and (k >= 0).all() and (k < len(edges)).all()
            r = self.R[i]
            rule = r.kind == 'zone' and r.zone.get('y') != 'now' and bool(np.all(self.rules(r, np.zeros(1), True)))
            fine = None if rule and not BENT(r.zone) else .9
            if fine and not rule:                          # a stone that moves as a plane stays one: many small pieces would bend at the kerb
                c = np.r_[sh.get_coordinates(sh.segmentize(g, .7)), sh.get_coordinates(g.representative_point())]
                if np.abs(self.d(i, c[:, 0], c[:, 1])-np.c_[c, np.ones(len(c))]@A@self.d(i, q3[:, 0], q3[:, 2])).max() < .012:
                    fine = None
            for q in triangles_of(g, fine):
                w = np.c_[q, np.ones(3)]@A
                y = r.at(q[:, 0], q[:, 1])+self.thick[piece] if rule else w@q3[:, 1]+self.d(i, q[:, 0], q[:, 1])
                p = np.c_[q[:, 0], y, q[:, 1]]
                c = np.repeat(T.rgba[src[:1]], 3, 0)
                e = np.zeros((3, 4), 'u2')
                if have:
                    m = edges[k]
                    e = (np.rint(np.clip(w@(m & 32767).astype('f8'), 0, 32767)).astype('u2') | (m[:1] & 32768))
                if np.cross(p[1]-p[0], p[2]-p[0])[1] < 0:
                    p, e = p[::-1], e[::-1]
                P.append(p); C.append(c); E.append(e); I.append((np.arange(3)+n, have)); n += 3
        o = np.argsort([not h for _, h in I], kind='stable')           # corners with joints first
        p = np.concatenate([P[k] for k in o]); c = np.concatenate([C[k] for k in o])
        m = 3*sum(h for _, h in I)
        e = np.concatenate([E[k] for k in o])
        # a piece of a modelled stone (tags 9, 11): far from every edge, or the page takes its triangles for stones and draws joints round them
        cut = np.isin(c[:, 3], (9, 11)) & (np.arange(len(p)) >= m)
        e[cut] = 32767
        m = len(p) if cut.any() else m
        e = e[:m]
        t = np.arange(len(p)).reshape(-1, 3)
        u = np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]); u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-12)
        self.new.append((0, PAVED, p, c, np.repeat(np.rint(127*u).astype('i1'), 3, 0), t, e if m else None))
        self.log['paving_again'] = len(self.relaid)

    def joints(self, f):
        q = tile_file_.Tile(self.site.file(f['path']).read_bytes())
        return (q.first, q.edges) if len(q.edges) else (0, None)

    # ---- for the files
    def result(self):
        N, G, T = self.N, self.N.G, self.N.T
        out = dict(name=self.e['name'], log=self.log, cells={}, tiles={}, plants={}, beds={}, new=self.new, parts=self.parts, ways=self.ways, pushes=self.pushes, laid=(self.old_rows, self.rows))
        ch = np.zeros(len(G.v), bool); ch[self.changed] = True
        for c in G.cells:
            s = np.s_[c['first']:c['first']+c['n']]
            i = np.flatnonzero(ch[s])
            if len(i):
                out['cells'][c['path']] = i, self.Y[s][i]-G.v[s][i, 1]
        for f in T.files:
            s = np.s_[f['first']:f['first']+f['n']]
            i = np.flatnonzero(np.abs(self.dy[s]) > 1e-4)
            if len(i):
                out['tiles'][f['path']] = i, self.dy[s][i]
        b = N.box
        inner = lambda x, z: np.flatnonzero((x > b[0]+1) & (x < b[2]-1) & (z > b[1]+1) & (z < b[3]-1))
        stiff = [r.poly for r in self.R if r.kind in ('flight', 'strip')]
        under = sh.union_all(stiff+self.gone) if stiff or self.gone else sh.Polygon()

        def ask(x, z, soft=True):
            i = inner(x, z)
            d = self.move(x[i], z[i])
            if soft and not under.is_empty:
                d[sh.contains_xy(under, x[i], z[i])] = -6
            return i, d, np.ones(len(i))
        for c in self.site.json('trees/cells/index.json')['cells']+[dict(name='trunks', x0=-1e5, z0=-1e5, x1=1e5, z1=1e5)]:
            if meet(b, (c['x0'], c['z0'], c['x1'], c['z1'])):
                q = codec.Plants(self.site.raw(f"trees/cells/{c['name']}.bin")).xyz.astype('f8')
                out['plants'][f"trees/cells/{c['name']}.bin"] = ask(q[:, 0], q[:, 2])
        for name, x, z in self.site.json('beds/index.json')['cells']:
            if meet(b, (x, z, x+64, z+64)):
                q = codec.Beds(self.site.raw(f'beds/{name}.bin'), x, z).xyz
                out['beds'][f'beds/{name}.bin', x, z] = ask(q[:, 0], q[:, 2])
        q = small_read(self.site)
        if q is not None:
            out['small'] = ask(q[:, 0], q[:, 2])
        lamps = np.array([r[:3] for r in self.site.json('finishes/street-lamps.json')], 'f8')
        out['lamps'] = ask(lamps[:, 0], lamps[:, 2], False)
        g = self.new_ground.down(N.X.ravel(), N.Z.ravel())[1].reshape(N.X.shape)
        g = np.where(np.isfinite(g), g, N.g)
        # the change of the floor one stands on, also on the steps
        d = self.D.copy()
        for r in self.R:
            if r.kind in ('flight', 'strip'):
                m = self.id == self.R.index(r)
                d[m] = np.where(np.isfinite(g-N.top)[m], (g-N.top)[m], 0)
        w = np.where(np.abs(d) > 1e-4, 1., .001)
        out['field'] = N.R.x0, N.R.z0, N.R.shape, d.astype('f4'), w.astype('f4'), N.g.astype('f4'), g.astype('f4')
        return out


class Heap:
    """walls go into one file a tier"""

    def __init__(self):
        self.t = {}

    def get(self, tier, p):
        return self.t.setdefault(tier, W_.Faces())


def filled(a):
    k = nd.distance_transform_edt(~np.isfinite(a), return_distances=False, return_indices=True)
    return a[tuple(k)]


def triangles_of(g, size=None):
    """a flat shape as triangles (x, z), in squares of `size` where its surface bends"""
    out = []
    for p in sh.get_parts(sh.make_valid(g)):
        if p.geom_type in ('MultiPolygon', 'GeometryCollection'):
            out += triangles_of(p, size)
            continue
        if p.geom_type != 'Polygon' or p.area < 2e-4:
            continue
        cut = [p]
        b = p.bounds
        if size and max(b[2]-b[0], b[3]-b[1]) > 1.2*size:
            i0, j0, i1, j1 = (int(np.floor(q/size)) for q in b)
            p = p.segmentize(size)
            boxes = sh.box(*(np.stack(np.meshgrid(np.arange(i0, i1+1), np.arange(j0, j1+1)), -1).reshape(-1, 2).T*size), *((np.stack(np.meshgrid(np.arange(i0, i1+1), np.arange(j0, j1+1)), -1).reshape(-1, 2).T+1)*size))
            cut = [a for q in sh.intersection(boxes, p) for a in sh.get_parts(q) if a.geom_type == 'Polygon' and a.area > 2e-4]
        for q in cut:
            q = q.simplify(.001) if len(q.exterior.coords) > 4 else q
            c = sh.get_coordinates(q.exterior)[:-1] if q.geom_type == 'Polygon' else []
            if len(c) == 3 and not len(q.interiors):
                out.append(c)
            elif len(c) > 3:
                out += [sh.get_coordinates(a.exterior)[:3] for a in sh.get_parts(sh.constrained_delaunay_triangles(q)) if a.area > 1e-5]
    return out


class Whole(Now):
    """what is there, with the pieces of laid.bin as triangles of the ground"""
    everything = True


# ---- all places
def one(k):
    r = Place(SITE_, ALL_[k]).result()
    return r


def start(site, all_):
    global SITE_, ALL_
    full_speed()
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    SITE_, ALL_ = Site(site), all_


def read_laid(raw):
    """[(cell, source, a, b, c, surface), pieces (n, 3, 3)] in the order of the file, and the order of the cells"""
    rows, cells, i = [], [], 0
    while i < len(raw):
        name = 'SEC_%03d_%03d.%d' % (raw[i], raw[i+1], struct.unpack_from('<H', raw, i+2)[0])
        n, m = struct.unpack_from('<II', raw, i+4)
        r = np.frombuffer(raw, '<u4', 5*n, i+12).reshape(-1, 5)
        p = np.frombuffer(raw, '<f4', 9*m, i+12+20*n).reshape(-1, 3, 3)
        at = 0
        cells.append(name)
        for s, a, b, c, q in r.tolist():
            k = q & 0xffffff
            rows.append(((name, s, a, b, c, q >> 24), p[at:at+k])); at += k
        i += 12+20*n+36*m
    return rows, cells


def write_laid(rows):
    by = {}
    for key, p in rows:
        if len(p):
            by.setdefault(key[0], []).append((key, p))
    out = b''
    for name in sorted(by):
        q = by[name]
        x, y = name[4:].split('.')
        i, j = x.split('_')
        out += bytes([int(i), int(j)])+struct.pack('<HII', int(y), len(q), sum(len(p) for _, p in q))
        out += b''.join(struct.pack('<5I', *k[1:5], len(p) | k[5] << 24) for k, p in q)+b''.join(np.asarray(p, '<f4').tobytes() for _, p in q)
    return out


def new_tile(p, c, n, i, edges):
    t = object.__new__(tile_file_.Tile)
    t.pos, t.zero = np.rint(np.asarray(p, 'f8')*8192).astype('i4'), np.zeros((len(p), 3), bool)
    t.ink, t.normal, t.faces = np.asarray(c, 'u1'), np.asarray(n, 'i1'), np.asarray(i, 'i4').reshape(-1, 3)
    t.first, t.edges, t.light, t.files, t.been = 0, edges if edges is not None else np.zeros((0, 4), 'u2'), 0, 0, edges is not None
    return t.pack()


def build_all(a):
    t0 = time.time()
    all_ = places(a.places, a.only)
    target = Path(a.overlay)
    if target.exists() and any(target.iterdir()):
        if not (target/'breaks.json').is_file():
            raise SystemExit(f'{target} holds something else')
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    site = Site(a.site)
    say = lambda *q: print(f'{time.time()-t0:6.1f} s', *q, flush=True)
    if a.jobs > 1 and len(all_) > 1:
        with ProcessPoolExecutor(min(a.jobs, len(all_)), initializer=start, initargs=(a.site, all_)) as pool:
            got = list(pool.map(one, range(len(all_))))
    else:
        start(a.site, all_)
        got = [one(k) for k in range(len(all_))]
    say(len(got), 'places worked out')
    out, log = Out(target, site), dict(places=[r['log'] for r in got], moved={})
    size, crc, spans = {}, {}, {}
    where = {c['path']: c for c in cells(site)}
    sums = {}
    for r in got:
        for p, (i, d) in r['cells'].items():
            q = codec.Cell(site.raw(p))
            s = sums.setdefault(p, np.zeros(q.n))
            if (np.abs(s[i]) > 1e-3).any():
                print('TWO PLACES MOVE THE SAME CORNERS:', r['name'], p)
            s[i] += d
    for p, d in sums.items():
        old = codec.Cell(site.raw(p)).xyz[:, 1].astype('f8')
        n, k = cell_file(site, out, where[p], old+d, np.zeros(len(d)), np.zeros(len(d)))
        if n:
            size[p], crc[where[p]['name']] = n, k
    sums = {}
    for r in got:
        for p, (i, d) in r['tiles'].items():
            s = sums.setdefault(p, np.zeros(struct.unpack_from('<I', site.raw(p))[0]))
            s[i] += d
    for p, d in sums.items():
        n, k = tile_file(site, out, p, d, np.zeros(len(d)))
        if n:
            size[p], spans[p] = n, k
    text, index = site.raw('buildings/index.json').decode('utf8'), site.json('buildings/index.json')
    for uid in {u for r in got for u in r['parts']}:
        t = codec.Tile(site.raw(f'buildings/{uid}.bin'))
        d = np.zeros(t.n)
        for r in got:
            if uid in r['parts']:
                d[r['parts'][uid][0]] = r['parts'][uid][1]
        n = out.save(f'buildings/{uid}.bin', t.raised(d))
        k = [b['uid'] for b in index].index(uid)
        assert index[k]['sizes'][0] == len(site.file(f'buildings/{uid}.bin').read_bytes()), 'sizes of buildings'
        text = edit(text, {(k, 'sizes', 0): n})
        out.save('buildings/index.json', text.encode('utf8'))
    points(site, out, got, log)
    single(site, out, got, size, crc, spans, log)
    # ground laid again
    rows, _ = read_laid(site.raw('ground/cells/laid.bin'))
    dead = {k for r in got for k in r['laid'][0]}
    rows = [q for k, q in enumerate(rows) if k not in dead]+[(k, np.array(p)) for r in got for k, p in r['laid'][1].items()]
    F = Field([r['field'] for r in got])
    out.save('ground/cells/laid.bin', write_laid(rows))
    # new files
    index, high = out.raw('props/index.json').decode('utf8'), out.raw('props/cells/heights.json').decode('utf8')
    have = json.loads(index)
    last = {}
    for q in have:
        last[q[0], q[1]] = max(last.get((q[0], q[1]), -1), q[2])
    new, tall = [], []
    for r in got:
        for tier, col, p, c, n, i, e in r['new']:
            last[tier, col] = k = last.get((tier, col), -1)+1
            data = new_tile(p, c, n, i, e)
            f = target/'public/props'/f'{tier}_{col}_{k}.bin'
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
            lo, hi = np.floor(p.min(0)), np.ceil(p.max(0))
            new.append([tier, col, k, int(lo[0]), int(lo[2]), int(hi[0]), int(hi[2]), len(i), len(data)])
            if tier < 2:
                tall.append(int(np.ceil(np.ptp(p[:, 1]))))
            r['log'].setdefault('files', []).append(f'{tier}_{col}_{k}')
    more = lambda text, q: text.rstrip()[:-1].rstrip()+','+json.dumps(q, separators=(',', ':'))[1:]+text[len(text.rstrip()):] if q else text
    out.save('props/index.json', more(index, new).encode('utf8')); out.save('props/cells/heights.json', more(high, tall).encode('utf8'))
    (target/'walk').mkdir(exist_ok=True)
    (target/'walk/walk.json').write_text(json.dumps(dict(lines=[q for r in got for q in r['ways']], walls=[q for r in got for q in r['pushes']])))
    (target/'breaks.json').write_text(json.dumps(log, indent=1, ensure_ascii=False)+'\n', encoding='utf8')
    for r in got:
        print(json.dumps(r['log'], ensure_ascii=False))
    files = [p for p in target.rglob('*') if p.is_file()]
    say(len(files), 'files', round(sum(p.stat().st_size for p in files)/1e6, 1), 'MB')


def keep(folder):
    """level.py leaves the ground of all zones and flights as it is: one entry for each place, its own polygon is only a mark in it"""
    rows = []
    for e in places(folder):
        q = [z['polygon'] for z in e.get('zones', [])]+[f['foot']+f['top'][::-1] for f in e.get('flights', [])]
        if not q:
            continue
        x, z = sh.make_valid(sh.Polygon([p[:2] for p in q[0]])).representative_point().coords[0]
        mark = [[round(x+a, 2), round(z+b, 2)] for a, b in ((-.2, -.2), (.2, -.2), (0, .2))]
        rows.append(json.dumps(dict(name=f'steps-{e["name"]}', polygon=mark, mode='smooth', keep=[[[round(float(v), 2) for v in p[:2]] for p in k] for k in q],
                                    reason='made by breaks.py keep: this ground has its height from breaks/')))
    (HERE/'places/steps.json').write_text('[\n  '+',\n  '.join(rows)+'\n]\n', encoding='utf8', newline='\n')
    print(len(rows), 'places')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('do', choices=['build', 'keep']); p.add_argument('site', nargs='?'); p.add_argument('overlay', nargs='?')
    p.add_argument('--places', default=str(HERE/'breaks')); p.add_argument('--only', nargs='*'); p.add_argument('--jobs', type=int, default=3)
    a = p.parse_args()
    if a.do == 'build' and not a.overlay:
        p.error('build <site> <overlay>')
    keep(a.places) if a.do == 'keep' else build_all(a)
