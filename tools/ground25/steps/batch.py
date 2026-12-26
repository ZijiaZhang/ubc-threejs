"""Which of the missing flights and walls of the lists can be built in one go. Every one is
built in memory on the ground with the change the map asks for (change_wanted) and checked:
fit to the survey, size of the steps, paving below, joins at foot and top, ground looking
through, objects and buildings in the way. Writes steps/build-order.json, w/batch/ with the
geometry per cell of 96 m, and prints the counts.  python batch.py [ids]
Not done here: moving old objects, plants, the walk with the page's own code (build.py and
walk.mjs do that, place by place)."""
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from scipy import ndimage as nd
import shapely as sh
from lib import *
from build import HARD, Ground, flight, lay, write
from fit import climb
from solid import Solid, offset, wall

warnings.filterwarnings('ignore', category=RuntimeWarning)
SQUARE = 96
OK = ('yes', 'maybe')


class Piece(Ground):
    """ground around one place out of the triangles of the whole campus, with the change"""

    def __init__(self, tri, kind):
        kind, tri = kind[kind != 20], tri[kind != 20]
        q, i = np.unique(tri.reshape(-1, 3), axis=0, return_inverse=True)
        self.x, self.i, self.k = q.astype('f8'), i.reshape(-1, 3), kind
        self.kind = np.zeros(len(q), 'u1')
        self.kind[self.i.ravel()] = np.repeat(kind, 3)
        self.now = self.x[:, 1].copy()
        self.y = self.now+field('change_wanted', self.x[:, 0], self.x[:, 2], 0.)
        self.moved = np.zeros(len(q), bool)


def blocked(M, who, first, x, z, up=2.):
    """share of the points with an object more than .15 m above today's ground, and its files"""
    g = first.hit(x, z)[1]
    if M is None:
        return 0., Counter()
    t, h = M.hit(x, z, np.nan_to_num(g)+up)
    on = (t >= 0) & (h-g > .15)
    return float(on.mean()), Counter(who[t[on], 0].tolist())


def steps(a):
    r, l, tri, kind, P, I, houses = a
    out = dict(id=r['id'], needs='steps', area=area_of(float(r['x']), float(r['z'])), x=float(r['x']), z=float(r['z']))
    try:
        G = Piece(tri, kind)
        first = Mesh(tri[kind != 20])
        st, info = flight(G, {'id': r['id'], 'half': 2.6}, {r['id']: r}, {r['id']: l})
        if st is None:
            return dict(out, ready='no', why=[info]), None
        side = np.linspace(-.6, .6, 5)
        thick = lambda q: field('paving_thickness', q[:, 0], q[:, 1], 0.)
        q0, q1 = st.path.at(st.s0-.1, side), st.path.at(st.end+.05, side)
        box = lambda q: [*q.min(0), *q.max(0)]
        f, t = (float(np.nanmedian(G.height(q[:, 0], q[:, 1], box(q))[1]+thick(q))) for q in (q0, q1))
        join = dict(foot=round(st.y0-f, 3), top=round(st.y1-t, 3))
        st.join(st.y1)
        low = lay(G, st, st.y0-f, st.y1-t)
        # what is left to climb on the way to the foot and behind the top, over one metre
        side = np.linspace(-.5, .5, 5)
        way = []
        for u in (np.arange(st.s0-2.6, st.s0-.04, .1), np.arange(st.end+.02, st.end+2.6, .1)):
            q = st.path.at(u[:, None], side[None]) if u[0] > 0 and u[-1] < st.path.length else st.path.at(np.clip(u, 0, st.path.length)[:, None], side[None])+0
            h = np.nanmedian(G.height(q[..., 0].ravel(), q[..., 1].ravel(), [q[..., 0].min(), q[..., 1].min(), q[..., 0].max(), q[..., 1].max()])[1].reshape(q.shape[:2]), 1)
            way.append(round(float(np.nanmax(np.abs(h[10:]-h[:-10]))), 2))
        S = Solid()
        st.build(S)
        X, Z, _ = st.cover
        share, by = blocked(Mesh(P) if len(P) else None, I, first, X, Z)
        poly = st.polygon()
        house = max((float(g.intersection(poly).area) for g in houses), default=0.)/poly.area
        rise, going = [v[4] for v in info['flights']], [v[2] for v in info['flights']]
        no, maybe = [], []
        (no if info['rms'] > .08 else maybe if info['rms'] > .04 else []).append(f"fit to the survey only {info['rms']:.2f} m")
        (no if max(rise) > .24 or min(rise) < .07 else maybe if max(rise) > .19 or min(rise) < .11 else []).append(f'rise {min(rise):.2f} to {max(rise):.2f} m: count of steps not certain')
        (maybe if min(going) < .25 or max(going) > .72 else []).append(f'tread {min(going):.2f} to {max(going):.2f} m')
        (no if house > .15 else maybe if house > .02 else []).append(f'{100*house:.0f} % below a building')
        (no if share > .5 else maybe if share > .04 else []).append(f'objects stand on {100*share:.0f} % of it')
        (no if max(map(abs, join.values())) > .8 else maybe if max(map(abs, join.values())) > .4 else []).append(f"ground moves {join['foot']:+.2f} m at the foot, {join['top']:+.2f} at the top")
        (maybe if max(way) > .25 else []).append(f'way to the foot climbs {way[0]:.2f}, behind the top {way[1]:.2f} per metre')
        (no if low['through'] > .02*low['points'] else maybe if low['through'] else []).append(f"ground looks through at {low['through']} of {low['points']} points")
        (maybe if info['width'][1] < 1.1 else []).append('narrower than 1.1 m')
        out.update(steps=info['steps'], flights=[int(v[1]) for v in info['flights']], rise=[round(v, 3) for v in rise], going=[round(v, 2) for v in going], width=info['width'][1], foot=info['foot'], top=info['top'],
                   rms=info['rms'], join=join, way=way, through=low['through'], blocked=round(share, 3), objects=[k for k, _ in by.most_common(3)], rail=[1, -1] if info['steps'] >= 4 else [],
                   ready='no' if no else 'maybe' if maybe else 'yes', why=no+maybe)
        return out, S.arrays()
    except Exception as e:                     # a place that cannot be built must not stop the others
        return dict(out, ready='no', why=[f'{type(e).__name__}: {e}']), None


def walls(a):
    r, _, tri, kind, P, I, houses = a
    num = lambda k: float(r[k])
    out = dict(id=r['id'], needs='wall', area=area_of(num('x'), num('z')), x=num('x'), z=num('z'))
    try:
        A, B = np.array([num('x0'), num('z0')]), np.array([num('x1'), num('z1')])
        L = float(np.linalg.norm(B-A))
        if L < 2:
            return dict(out, ready='no', why=['shorter than 2 m']), None
        d = (B-A)/L
        n = np.array([d[1], -d[0]])                        # left of the line, as in solid.offset
        t, o = np.arange(.5, L, 1.), np.arange(-4., 4.01, .25)
        q = A+d*t[:, None, None]+n*o[None, :, None]
        y = survey(q[..., 0], q[..., 1])+level(q[..., 0], q[..., 1])
        side = 1 if np.nanmedian(y[:, o > 1.5]) > np.nanmedian(y[:, o < -1.5]) else -1
        if side < 0:
            y, n = y[:, ::-1], -n
        g = np.nan_to_num(y[:, 4:]-y[:, :-4])              # rise over one metre
        g[:, np.abs(o[2:-2]) > 2.6] = 0
        at = nd.median_filter(o[2:-2][g.argmax(1)], 5, mode='nearest')
        fine = np.arange(-4., 4.01, .05)
        top, foot, e, slope = [], [], [], []
        for i in range(len(t)):
            k = np.isfinite(y[i])
            hi, lo = np.nanmedian(y[i][k & (o > at[i]+.8) & (o < at[i]+2.3)]), np.nanmedian(y[i][k & (o < at[i]-.8) & (o > at[i]-2.3)])
            top.append(hi), foot.append(lo)
            near_ = k & (np.abs(o-at[i]) < 2.)
            for w, to in ((.05, e), (2.2, slope)):         # upright, or a bank 2.2 m wide, both blurred like the survey
                m = np.interp(fine, [at[i]-w/2, at[i]+w/2], [lo, hi])
                m = nd.uniform_filter1d(nd.uniform_filter1d(m, 21), 11)
                to.append(np.sqrt(np.mean((np.interp(o, fine, m)-y[i])[near_]**2)))
        top, foot = np.array(top), np.array(foot)
        ok = np.isfinite(top) & np.isfinite(foot) & (top-foot > .35)
        if ok.sum() < 2:
            return dict(out, ready='no', why=['no drop over .35 m found along the line']), None
        lab, m = nd.label(nd.binary_closing(np.pad(ok, 3), iterations=2)[3:-3])
        w = np.flatnonzero(lab == 1+int(np.argmax(nd.sum(ok, lab, np.arange(1, m+1)))))
        t, at, e, slope = t[w], at[w], float(np.nanmean(np.array(e)[w])), float(np.nanmean(np.array(slope)[w]))
        fill = lambda v: nd.gaussian_filter1d(nd.median_filter(np.interp(t, t[np.isfinite(v)], v[np.isfinite(v)]), 5, mode='nearest'), 1.5, mode='nearest')
        top, foot = fill(top[w]), fill(foot[w])
        pts = A+d*t[:, None]+n*nd.gaussian_filter1d(at, 2., mode='nearest')[:, None]
        pts[0], pts[-1] = pts[0]-d*.5, pts[-1]+d*.5
        keep = [0]                                         # corners only where line, top or foot bends
        while keep[-1] < len(t)-1:
            a0, b0 = keep[-1], len(t)-1
            while b0 > a0+1:
                f = np.linspace(0, 1, b0-a0+1)
                C = np.c_[pts, top, foot][a0:b0+1]
                if np.abs(C-(C[:1]*(1-f[:, None])+C[-1:]*f[:, None])).max() < .1:
                    break
                b0 -= 1
            keep.append(b0)
        pts, T, Fo = pts[keep], top[keep]+.08, foot[keep]
        if len(pts) < 2:
            return dict(out, ready='no', why=['shorter than 2 m']), None
        G = Piece(tri, kind)
        first = Mesh(tri[kind != 20])
        # ground before the face goes down to the foot, and what lies right behind it too, until no
        # triangle leans on the face; earth covers that until the ground has reached the level of the top
        s, line = side, sh.LineString(pts)
        c = np.flatnonzero(sh.dwithin(sh.points(G.x[:, 0], G.x[:, 2]), line, 3.5))
        al, across = (G.x[:, [0, 2]]-A)@d, (G.x[:, [0, 2]]-A)@n
        rel = lambda v: np.interp(al, (pts-A)@d, v)
        off, tf = across-rel((pts-A)@n), rel(Fo)
        low = np.zeros(len(G.y), bool)
        low[c[off[c] < .14]] = True
        mid = np.array([line.interpolate(v, normalized=True).coords[0] for v in np.linspace(0, 1, max(int(line.length/.25), 8))])
        f1, t1 = (np.interp((mid-A)@d, (pts-A)@d, v) for v in (Fo, T))
        for turn in range(8):
            G.y[low] = np.minimum(G.y[low], tf[low]+.02)
            k, h = Mesh(G.tri()).hit(*(mid-n*.08).T)
            lean = (k >= 0) & (h > f1+.12)
            v = np.unique(G.i[k[lean]])
            v = v[(off[v] < 2.6) & (al[v] > -1) & (al[v] < L+1)]
            if not lean.any() or low[v].all():
                break
            low[v] = True
        # behind that the ground stands on the survey, never above the wall
        k = c[(off[c] > .35) & (off[c] < 3.6) & ~low[c]]
        G.y[k] = np.maximum(G.y[k], np.minimum(np.nan_to_num(survey(G.x[k, 0], G.x[k, 2])+level(G.x[k, 0], G.x[k, 2]), nan=-99.), rel(T)[k])-.06)
        bare, over = float(np.nanmean(h < f1-.4)), float(np.nanmean(lean))
        M = Mesh(G.tri())
        u = np.arange(.2, 4.65, .1)
        deep = np.full(len(mid), np.nan)
        for k in range(len(mid)):
            up = np.flatnonzero(M.hit(*(mid[k][:, None]+n[:, None]*(u+.28)))[1] > t1[k]-.22)
            deep[k] = u[up[0]] if len(up) else np.nan
        open_ = float(np.isnan(deep).mean())
        near_ = [np.abs((mid-A)@d-(q-A)@d) < 1.6 for q in pts]
        soil = [float(np.nanmax(deep[m])) if np.isfinite(deep[m]).any() else 1.2 for m in near_]
        S = Solid()
        wall(S, pts, T, Fo, s, soil=soil)
        X = np.concatenate([mid+n*k for k in (0., .15, .3)])
        share, by = blocked(Mesh(P) if len(P) else None, I, first, X[:, 0], X[:, 1])
        house = max((float(line.intersection(g).length) for g in houses), default=0.)/line.length
        drop = float(np.median(T-Fo))
        no, maybe = [], []
        (no if e > .35*drop else maybe if e > .9*slope else []).append(f'an upright face fits the survey no better than a bank ({e:.2f} against {slope:.2f} m)')
        (maybe if open_ > .15 else []).append(f'ground behind it does not reach the top within 4.6 m at {100*open_:.0f} %')
        (no if house > .5 else maybe if house > .05 else []).append(f'{100*house:.0f} % along or in a building outline')
        (no if share > .6 else maybe if share > .08 else []).append(f'objects stand on {100*share:.0f} % of it')
        (maybe if bare > .05 else []).append('ground falls away below the foot')
        (maybe if over > .3 else []).append(f'ground still leans on {100*over:.0f} % of the face')
        (maybe if max(T-Fo) > 4 else []).append('higher than 4 m')
        out.update(length=round(line.length, 1), drop=round(drop, 2), face=np.round(pts, 2).tolist(), side=s, top=np.round(T, 2).tolist(), foot=np.round(Fo, 2).tolist(), soil=np.round(soil, 1).tolist(), rms=round(e, 3), rms_bank=round(slope, 3),
                   blocked=round(share, 3), objects=[k for k, _ in by.most_common(3)], rail_on_top=bool(drop > .6), ready='no' if no else 'maybe' if maybe else 'yes', why=no+maybe)
        return out, S.arrays()
    except Exception as x:
        return dict(out, ready='no', why=[f'{type(x).__name__}: {x}']), None


def run(a):
    return (steps if a[1] is not None else walls)(a)


def main():
    F, WL, L, V = rows('flights.csv'), rows('walls.csv'), lines(), seen()
    only = set(sys.argv[1:])
    todo = [(r, L[r['id']]) for r in F if r['id'] in only or not only and r['build'] == 'script' and r['in_model'] == 'missing']
    todo += [(r, None) for r in WL if r['id'] in only or not only and r['build'] == 'script' and r['upright_in_model'] == 'no']
    G, K = ground()
    P, I = np.fromfile(W/'things.f32', '<f4').reshape(-1, 3, 3), np.fromfile(W/'things.i32', '<i4').reshape(-1, 3)
    sg, sp = Squares(G), Squares(P)
    H = footprints()[0]
    T = sh.STRtree(H)
    jobs = []
    for r, l in todo:
        q = np.array(l['pre']+l['line']+l['post'] if l else [[float(r['x0']), float(r['z0'])], [float(r['x1']), float(r['z1'])]] if r['x0'] else [[float(r['x']), float(r['z'])]]*2, 'f8')
        if l:                                              # long lines: only the climb itself
            c = np.array([[float(r[k+'_x']), float(r[k+'_z'])] for k in ('foot', 'top')])
            q = np.r_[c, np.array(l['line'], 'f8')]
        b = [*(q.min(0)-3), *(q.max(0)+3)]
        a, p = sg.box(b, 8), sp.box(b)
        jobs.append((r, l, G[a], K[a], P[p], I[p], list(H[T.query(sh.box(*b))])))
    with ProcessPoolExecutor(2) as ex:
        R = list(ex.map(run, jobs, chunksize=4))
    names = json.loads((W/'things.json').read_text())
    held = {}
    for h in json.loads((OUT/'holds.json').read_text(encoding='utf8')):
        for i in h['ids']:
            held.setdefault(i, []).append(h['name'])
    for h in json.loads((OUT/'held-by-map.json').read_text(encoding='utf8')):
        for i in h['ids']:
            held.setdefault(i, []).append('held by the map part')
    twice = {r['id'] for r in json.loads((OUT/'needs.json').read_text(encoding='utf8')) if 'risers of an object stand here' in r['evidence']}
    for r, _ in R:
        v = V.get(r['id'])
        r['objects'] = [names[k][1] for k in r.get('objects', [])]
        r['frees_held_ground'] = held.get(r['id'], [])
        if v:
            r['seen'] = v
        gone = v and (str(v['exists']).startswith('no') or v['ground'] == 'slope is right' or 'site' in v['real'])
        other = v and str(v['exists']).startswith('yes') and (r['needs'] == 'steps') != ('step' in v['real'])
        if v and r['needs'] == 'wall' and str(v['exists']).startswith('yes') and v['real'] in ('retaining wall', 'light well or loading bay', 'low wall or seat wall') and r['ready'] == 'maybe':
            r['note'] = [y for y in r['why'] if y.startswith('an upright')]            # seen there: the survey need not decide
            r['why'] = [y for y in r['why'] if not y.startswith('an upright')]
            r['ready'] = 'maybe' if r['why'] else 'yes'
        if gone or r['id'] in twice:
            r['ready'], r['why'] = 'no', ['seen: '+v['real'] if gone else 'an old object with steps stands there']+r['why']
        elif other and r['ready'] == 'yes':
            r['ready'], r['why'] = 'maybe', ['seen: '+v['real']]+r['why']
    # 1 frees held ground and was seen, 2 frees held ground, 3 seen, 4 the rest; then what needs a hand
    rank = lambda r: ({'yes': 0, 'maybe': 10, 'no': 20}[r['ready']]+(1 if r['frees_held_ground'] and str(r.get('seen', {}).get('exists', '')).startswith('yes') else 2 if r['frees_held_ground'] else 3 if r.get('seen') else 4))
    for r, _ in R:
        r['round'] = rank(r)
    B = W/'batch'
    B.mkdir(exist_ok=True)
    for f in B.glob('*'):
        f.unlink()
    cells, tiles = defaultdict(Solid), []
    for r, s in R:
        if s is None or r['ready'] == 'no':
            continue
        c = cells[(r['ready'], int(r['x']//SQUARE), int(r['z']//SQUARE))]
        c.p.append(s[0]), c.c.append(s[1]), c.n.append(s[2]/127.), c.i.append(s[3]+c.m)
        c.m += len(s[0])
        r['triangles'] = len(s[3])
    for (k, i, j), S in cells.items():
        write(S, [0, 900+i, j], f'{k}_{i}_{j}', B, tiles)
    (B/'new.json').write_text(json.dumps(dict(tiles=tiles, plants=[])))
    R = sorted((r for r, _ in R), key=lambda r: (r['round'], r['area'], -r.get('triangles', 0)))
    (OUT/'build-order.json').write_text('[\n'+',\n'.join(json.dumps(r, ensure_ascii=False, default=lambda o: np.asarray(o).tolist()) for r in R)+'\n]\n', encoding='utf8')
    for n in ('steps', 'wall'):
        q = [r for r in R if r['needs'] == n]
        print(n, len(q), Counter(r['ready'] for r in q), 'by area (yes)', dict(Counter(r['area'] for r in q if r['ready'] == 'yes')), 'triangles', sum(r.get('triangles', 0) for r in q))
        print('  reasons', Counter(' '.join(w for w in y.split() if not any(ch.isdigit() for ch in w))[:48] for r in q for y in r['why']).most_common(14))
    print('rounds', sorted(Counter(r['round'] for r in R).items()))


if __name__ == '__main__':
    main()
