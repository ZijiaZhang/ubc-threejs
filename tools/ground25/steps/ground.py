"""The ground under new steps and walls:  python tools/ground25/steps/ground.py  ->  decisions/built.json

Reads the measured list (local.json, key "measured"), the map and the survey, and build/walls-ground.json of the
data folder when it is there. For everything in the list with use "build":
  release   the hold of the map there ends, with the way to it. Cells the map holds go to the nearest thing of the
            list: those of a thing that is not built stay (entry "hold"), those further than REACH from all things too
  sides     the ground on the low and the high side as a line with levels: at walls as walls.py asks for it
            (walls.py ground <data>/build/walls-ground.json), at flights the level of the list with the slope the survey
            shows in front of it. The jump lies under the flight or right behind the line of a wall
Things marked as planting, or as nothing at all, only release their hold: the ground follows the survey.
Every run reads the file like far.json, README.md describes the keys."""
import time
import shapely as sh
from scipy import ndimage as nd
from lib import *

REACH = 9.                                  # how far a held place may belong to a thing, m
STEEP = .06                                 # the way from a held place, as in the map
RAISED = ('C02', 'C03', 'D12', 'E13', 'E20', 'F51', 'G54', 'H57')      # terraces the grid of the bare ground leaves out
WAY = dict(north=(0, -1), south=(0, 1), east=(1, 0), west=(-1, 0))
BUILD, FREE = 'build with these values', ('planting', 'nothing')


def compass(name):
    v = np.sum([WAY[n] for n in name.split('-')], 0).astype('f8')
    return v/np.linalg.norm(v)


def pairs(q):
    return np.array([p[:2] for p in q], 'f8')


class Survey25:
    """2025 levels on the level of the model"""

    def __init__(self):
        self.g, self.s = (np.load(Path(LOCAL['survey'])/f'{n}25.npy', mmap_mode='r') for n in ('ground', 'surface'))

    def cells(self, area):
        """centres of the 1 m cells in a shape: x, z, ground, surface"""
        b = area.bounds
        x, z = np.meshgrid(np.arange(np.floor(b[0]), np.ceil(b[2]))+.5, np.arange(np.floor(b[1]), np.ceil(b[3]))+.5)
        m = sh.contains_xy(area, x, z)
        x, z = x[m], z[m]
        r, c = (z+927-.5).astype(int), (x+1564-.5).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < self.g.shape[0]) & (c < self.g.shape[1])
        x, z, r, c = x[ok], z[ok], r[ok], c[ok]
        lift = level(x, z) if len(x) else np.zeros(0)
        return x, z, self.g[r, c]+lift, self.s[r, c]+lift


def beside(line, high, a, b):
    """the strip between a and b metres off the line; high: towards the vector, below 0 the other side"""
    L = sh.LineString(line)
    d = line[-1]-line[0]
    left = 1. if -d[1]*high[0]+d[0]*high[1] > 0 else -1.
    def one(t):
        return L.buffer(left*t, single_sided=True, cap_style='flat', join_style='mitre') if abs(t) > 1e-6 else sh.Polygon()
    a, b = sorted((a, b))
    if a >= 0:
        return sh.make_valid(one(b).difference(one(a)))
    if b <= 0:
        return sh.make_valid(one(a).difference(one(b)))
    return sh.make_valid(sh.union_all([one(a), one(b), L.buffer(.02)]))


def profile(line, x, z, y, most=.1):
    """level along the line and slope away from it, by a fit that does not follow outliers: nodes [x, z, y], slope"""
    L = sh.LineString(line)
    s0 = [L.project(sh.Point(p)) for p in line]
    s = np.unique(np.round(np.concatenate([np.linspace(a, b, max(int(np.ceil((b-a)/3)), 1)+1) for a, b in zip(s0[:-1], s0[1:]) if b > a]), 3))
    P = sh.points(x, z)
    t, off = sh.line_locate_point(L, P), sh.distance(L, P)
    k = np.clip(np.searchsorted(s, t, 'right')-1, 0, len(s)-2)
    f = (t-s[k])/(s[k+1]-s[k])
    n = len(s)
    A = np.zeros((len(x), n+1))
    A[np.arange(len(x)), k] = 1-f
    A[np.arange(len(x)), k+1] = f
    A[:, n] = off
    D = np.zeros((max(n-2, 0), n+1))
    for j in range(n-2):
        D[j, j:j+3] = 1, -2, 1
    E = np.zeros((n-1, n+1))
    for j in range(n-1):
        E[j, j], E[j, j+1] = -.3, .3
    G = np.zeros((1, n+1))
    G[0, n] = 3.
    m = np.median(y)
    v, w = None, np.ones(len(x))
    for _ in range(8):
        M = np.r_[A*w[:, None], D, E, G]
        v = np.linalg.lstsq(M, np.r_[(y-m)*w, np.zeros(len(D)+len(E)+1)], rcond=None)[0]
        r = np.abs(A@v-(y-m))
        w = np.minimum(1, .05/np.maximum(r, 1e-6))
    g = float(np.clip(v[n], -most, most))
    xy = sh.get_coordinates(sh.line_interpolate_point(L, s))
    return np.c_[xy, v[:n]+m+(v[n]-g)*1.5], g, float(np.median(r))


def shape(q):
    """outline of a flight on the plan"""
    out = [sh.MultiPoint(np.r_[pairs(f['foot']), pairs(f['top'])]).convex_hull for f in q.get('flights') or [q] if f.get('foot') and f.get('top')]
    whole = [pairs(q[k]) for k in ('whole_foot', 'foot', 'foot_arc') if q.get(k)]+[pairs(q[k]) for k in ('whole_top', 'top', 'top_arc') if q.get(k)]
    if q.get('path'):
        p = q['path']['line'] if isinstance(q['path'], dict) else q['path']
        return sh.union_all([sh.LineString(p).buffer((q.get('width') or 2)/2, cap_style='flat')]+out)
    if q.get('whole_foot'):                              # a flight round a corner
        return sh.make_valid(sh.Polygon(np.r_[pairs(q['whole_foot']), pairs(q['whole_top'])[::-1]]))
    return sh.union_all(out+[sh.MultiPoint(np.concatenate(whole)).convex_hull])


def lines_of(q):
    return [pairs(l) for l in q.get('lines') or [q['line']]+([q['line2']] if q.get('line2') else [])]


def main():
    begin = time.time()
    want = measured()
    f = DATA/'build'/'walls-ground.json'
    wish = {}                           # (wall, side): strips along it with their levels, made by walls.py
    for q in json.loads(f.read_text(encoding='utf8')) if f.exists() else []:
        if q['side'] in ('low', 'high') and q.get('level') is not None and np.isfinite(q['level']):
            wish.setdefault(q['id'].split(' ')[0].split('.')[0], {}).setdefault((q['id'].split(' ')[0], q['side']), []).append(q)
    far = [sh.Polygon(e['polygon']) for e in json.loads((HERE.parent/'decisions'/'far.json').read_text(encoding='utf8'))['hold']]
    S25, notes = Survey25(), []
    things, seen = [], set()
    for q in want:
        built, free = q['use'] == BUILD, q['is'] in FREE
        if q['kind'] == 'steps' and q.get('foot') and q.get('top'):
            g = shape(q)
        elif q.get('line'):
            g = sh.MultiLineString([l.tolist() for l in lines_of(q)])
        elif q.get('parts'):
            g = sh.MultiLineString([p['line'] for p in q['parts']])
        else:
            continue
        if any(p.intersects(g) for p in far):
            notes.append((q['id'], 'lies in a far place, nothing changes there'))
            built = free = False
        k = sh.to_wkb(g)
        things.append(dict(q=q, g=g, built=built, free=free, twin=k in seen))
        seen.add(k)

    # ---- What the map holds: which cells may go
    meta = json.loads((DATA/'map'/'grid.json').read_text(encoding='utf8'))
    (X0, Z0), S = meta['corner'], meta['step']
    C, D, why = (np.load(DATA/'map'/f'{n}.npy') for n in ('change', 'change_wanted', 'reason'))
    D = D.astype('f4')
    near_, owner = np.full(C.shape, np.inf, 'f4'), np.full(C.shape, -1, 'i4')
    for i, t in enumerate(things):
        b = t['g'].buffer(REACH+1).bounds
        i0, j0, i1, j1 = (int(np.floor(v)) for v in ((b[0]-X0)/S, (b[1]-Z0)/S, (b[2]-X0)/S+1, (b[3]-Z0)/S+1))
        i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, C.shape[1]), min(j1, C.shape[0])
        if i1 <= i0 or j1 <= j0:
            continue
        x, z = np.meshgrid(X0+(np.arange(i0, i1)+.5)*S, Z0+(np.arange(j0, j1)+.5)*S)
        d = sh.distance(t['g'], sh.points(x, z))-(.01 if t['built'] else 0)
        s = slice(j0, j1), slice(i0, i1)
        m = d < near_[s]
        near_[s][m], owner[s][m] = d[m], i
    goes = np.array([t['built'] or t['free'] for t in things]+[False])
    held = why == 12
    lifted = held & (near_ < REACH) & goes[owner]
    # what is left over of a place, too small to stand for anything, goes along; so does what no longer touches a held place
    lab, n = nd.label(held & ~lifted, np.ones((3, 3)))
    m2 = np.bincount(lab.ravel())*S*S
    touch = np.zeros(n+1, bool)
    touch[np.unique(lab[nd.binary_dilation(lifted, iterations=2)])] = True
    lifted |= (lab > 0) & (touch & (m2 < 6))[lab]
    stay = held & ~lifted
    # The way from what still stays, as the map makes it
    other = ((C == 0) & (np.abs(D) > .005) & ~held) | np.isin(why, (10, 13, 14))
    way = STEEP*nd.distance_transform_edt(~(stay | other))*S
    C2 = np.sign(D)*np.minimum(np.abs(D), way)
    more = (np.abs(C2-C) > .012) & nd.binary_dilation(lifted, iterations=2) | (np.abs(C2-C) > .02)
    # only around the things: elsewhere the map differs because it smooths its way
    lab, n = nd.label(more, np.ones((3, 3)))
    ours = np.zeros(n+1, bool)
    ours[np.unique(lab[lifted])] = True
    ours[np.unique(lab[(near_ < 3) & goes[owner]])] = True
    ours[0] = False
    more = (ours[lab] | lifted) & (np.abs(D) > .005) & ~other & ~stay
    more = nd.binary_closing(more, np.ones((3, 3)), iterations=2) & ~other & ~stay
    print(f'held by the map {held.sum()*S*S/1e4:.2f} ha, released {lifted.sum()*S*S/1e4:.2f} ha, with the way to it {more.sum()*S*S/1e4:.2f} ha; {time.time()-begin:.0f} s')

    def shapes(mask, least, grow=0.):
        """cells of a mask as polygons with few corners"""
        out = []
        lab, n = nd.label(mask)
        for k, s in enumerate(nd.find_objects(lab), 1):
            j, i = np.nonzero(lab[s] == k)
            if len(j)*S*S < least:
                continue
            # runs of cells in a row, so that there are few boxes to join
            a = np.flatnonzero(np.r_[True, (np.diff(j) != 0) | (np.diff(i) != 1)])
            b = np.r_[a[1:], len(j)]-1
            x, x1, z = X0+(s[1].start+i[a])*S, X0+(s[1].start+i[b]+1)*S, Z0+(s[0].start+j[a])*S
            g = sh.union_all(sh.box(x, z, x1, z+S)).buffer(.3+grow, join_style='mitre').buffer(-.3, join_style='mitre').simplify(.45)
            for p in sh.get_parts(g):
                if p.geom_type == 'Polygon' and p.area >= least:
                    out.append(p)
        return out

    def ring(p):
        """a polygon without holes, cut into two through each hole"""
        if not len(p.interiors):
            return [p]
        b, (x, z) = p.bounds, sh.Polygon(p.interiors[0]).centroid.coords[0]
        cut = [sh.box(b[0]-1, b[1]-1, x, b[3]+1), sh.box(x, b[1]-1, b[2]+1, b[3]+1)]
        return [r for c in cut for q in sh.get_parts(p.intersection(c)) if q.geom_type == 'Polygon' and q.area > .3 for r in ring(q)]

    corners = lambda p: np.round(sh.get_coordinates(p.exterior)[:-1], 2).tolist()
    T = sh.STRtree([t['g'] for t in things])
    out = dict(about='Made by steps/ground.py from the measured list: the ground beside steps and walls that are built takes the 2025 levels. Do not edit, write other decisions into the area files.', release=[], hold=[], sides=[])
    for p in shapes(more, 1.):
        near = [things[i]['q']['id'] for i in T.query(p, 'dwithin', 3.) if goes[i]]
        for r in ring(p):
            j, i = np.clip(((np.array(r.representative_point().coords[0])[::-1]-(Z0, X0))/S).astype(int), 0, np.array(C.shape)-1)
            out['release'].append(dict(name='built '+' '.join(near[:4]), polygon=corners(r), reach=3., lists=True))
    R = sh.union_all([sh.Polygon(e['polygon']) for e in out['release']])
    # What is not built keeps the present ground, now by an entry of its own
    close = nd.binary_dilation(more, iterations=8)
    lab, n = nd.label(stay | (np.isin(why, (10, 13)) & (C == 0)), np.ones((3, 3)))
    keep = np.zeros(n+1, bool)
    keep[np.unique(lab[close])] = True
    keep[0] = False
    for p in shapes(keep[lab], 1.):
        for r in ring(p):
            near = [things[i]['q']['id'] for i in T.query(r, 'dwithin', 4.) if not goes[i]]
            out['hold'].append(dict(name='not built '+' '.join(near[:4]) if near else 'as the map', polygon=corners(r), reach=2.5))

    # ---- Levels beside the things
    W = [t for t in things if t['built'] and not t['twin']]
    solid = np.array([t['g'] if t['q']['kind'] == 'steps' else t['g'].buffer(.5) for t in W], object)
    SOLID = sh.STRtree(solid)
    houses = footprints()[0]
    houses = houses[~sh.is_empty(houses)]
    H = sh.STRtree(houses)

    def side(id, name, line, away, a, b, y=None, near=.8, far_=3.5, raised=False, own=None):
        """one side of a thing: away points from the line to that side; y: level known at the line"""
        strip = beside(line, away, near, far_)
        strip = strip.difference(sh.union_all(solid[SOLID.query(strip)])).difference(sh.union_all(houses[H.query(strip)]).buffer(.3))
        x, z, g, s = S25.cells(strip) if strip.area > .5 else [np.zeros(0)]*4
        if raised and y is not None and len(x):
            g = np.where(np.isfinite(s) & (np.abs(s-y) < .35), s, np.nan)
        ok = np.isfinite(g)
        if y is not None:
            ok &= np.abs(g-y) < (.35 if raised else .8)
        x, z, g = x[ok], z[ok], g[ok]
        slope, rest = 0., None
        if len(x) >= 4:
            nodes, slope, rest = profile(line, x, z, g)
            if own is not None:                       # flights: the record has the level of the foot and the top
                off = sh.distance(sh.LineString(line), sh.points(x, z))
                slope = float(np.clip(np.sum((g-own)*off)/np.sum(off*off), -.1, .1))
                nodes = np.c_[line, np.full(len(line), own)]
        elif y is not None:
            nodes = np.c_[line, np.full(len(line), y if own is None else own)]
        else:
            notes.append((id, f'{name}: no level in the survey'))
            return
        area = beside(line, away, a, b)
        parts = [p for p in sh.get_parts(area) if p.geom_type == 'Polygon' and p.area > .05]
        for p in parts:
            for r in ring(p):
                out['sides'].append(dict(name=f'{id} {name}', polygon=corners(r.simplify(.05)), line=np.round(nodes, 3).tolist(), across=round(slope, 3)))
        return nodes, slope, rest, len(x)

    for t in W:
        q, g = t['q'], t['g']
        id, raised = q['id'], q['place'] in RAISED or 'surface' in str(q.get('levels_from'))
        mid = np.array(g.centroid.coords[0])
        lift = float(level(*mid))
        if q['kind'] == 'steps':
            for name, y in (('foot', q['foot_y']), ('top', q['top_y'])):
                line = pairs(q.get('whole_'+name) or q.get(name+'_arc') or q[name])
                m = line.mean(0)
                fl = [e for e in q.get('flights') or [] if e.get('foot') and e.get('top')] or [q]
                k = fl[0] if name == 'foot' else fl[-1]
                away = pairs(k['foot']).mean(0)-pairs(k['top']).mean(0)
                away = (away if name == 'foot' else -away)/max(np.linalg.norm(away), 1e-6)
                d = (line[-1]-line[0])/max(np.linalg.norm(line[-1]-line[0]), 1e-6)
                if len(line) == 2:
                    away = away-d*(away@d)
                    line = np.array([line[0]-.25*d, line[1]+.25*d])
                side(id, name, line, away, -.3, 1.8, y+lift, .6, 3., raised, y+lift)
        else:
            if id in wish:
                for (piece, name), E in wish[id].items():
                    line = pairs(E[0]['line'])
                    L = sh.LineString(line)
                    P = [sh.make_valid(sh.Polygon(e['polygon'])) for e in E]
                    # the level of a strip counts in its middle, between them it runs on evenly
                    s = np.array([np.mean([min(t), max(t)]) for t in ([L.project(sh.Point(c)) for c in e['polygon']] for e in E)])
                    o = np.argsort(s, kind='stable')
                    y = np.array([e['level'] for e in E], 'f8')[o]
                    s = s[o]
                    n = np.r_[True, np.diff(s) > .3]
                    s, y = s[n], y[n]
                    # one level at least every metre is more than the field can show
                    t = np.unique(np.r_[0, [L.project(sh.Point(p)) for p in line], np.arange(0, L.length, 1.5), L.length])
                    nodes = np.c_[sh.get_coordinates(sh.line_interpolate_point(L, t)), np.interp(t, s, y)]
                    for p in sh.get_parts(sh.union_all(sh.buffer(P, .03, join_style='mitre')).buffer(-.03, join_style='mitre')):
                        if p.geom_type == 'Polygon' and p.area > .1:
                            for r in ring(p):
                                out['sides'].append(dict(name=f'{piece} {name}', polygon=corners(r.simplify(.05)), line=np.round(nodes, 3).tolist(), reach=1.5))
                continue
            if q.get('low_y') is None or q.get('high_side') is None:
                notes.append((id, 'no levels in the list, only released'))
                continue
            low, high = q['low_y']+lift, q['high_y']+lift
            if high-low < .25 or q['is'] == 'seat wall':
                continue                                      # stands on ground that is level on both sides
            up = compass(q['high_side'])
            back = max(q.get('thick') or .3, .2)
            for line in lines_of(q):
                d = line[-1]-line[0]
                if abs(d@up)/max(np.linalg.norm(d), 1e-6) > .95:
                    notes.append((id, 'the high side lies along the line'))
                    continue
                a = side(id, 'low', line, -up, -back/2, 2., low, raised=False, own=None)
                b = side(id, 'high', line, up, back+.2, 2.2, high, near=back+.5, far_=back+3.2, raised=raised)
                if a and b and np.median(b[0][:, 2])-np.median(a[0][:, 2]) < .15:
                    notes.append((id, f'the survey shows {np.median(b[0][:, 2])-np.median(a[0][:, 2]):.2f} m between the sides, the list {high-low:.2f}'))
    path = HERE.parent/'decisions'/'built.json'
    sys.path.insert(1, str(HERE.parent))
    from decisions import write
    write(path, out)
    print({k: len(v) for k, v in out.items() if k != 'about'}, f'{path.stat().st_size/1e3:.0f} kB, {time.time()-begin:.0f} s')
    for n in notes:
        print(' ', *n)
    (DATA/'build'/'ground').mkdir(parents=True, exist_ok=True)
    (DATA/'build'/'ground'/'notes.json').write_text(json.dumps(notes, indent=0))


if __name__ == '__main__':
    main()
