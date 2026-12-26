"""What lay on the ground follows what flights.py and walls.py made of it (area.sh calls this after them).
    python paving.py <A..H> <OUT>

Both builders move corners of the ground and lay pieces of its own kind where its triangles cannot follow. Old paving
(objects of their own: bricks, concrete walks, slabs, covers of drains) lay a centimetre above that ground and was the
surface one saw. It follows here by one rule, the one of run.py: every corner of a loose thing on the ground moves by
the change of what is on top below it, ground and laid pieces, before and after the builders. So it lies on the rebuilt
ground as it lay on the old one, and the pieces of the ground's own kind stay hidden below it as the ground was.

A face of paving cannot follow with its three corners where the outline of steps, of a cheek or of a wall runs through
it, or where the ground under a face longer than SPAN has changed since the live site by more than FIT off the plane
through its corners (the run does that to large faces as well); that is asked only within ZONE m of what the builders
did (of the shapes of what they moved, laid and stood there, not of their boxes), further along a long piece (a road)
the faces stay as the run left them. Such a face goes down and is laid again
with its own colour and finish, in pieces that lie as high above what is on top now as the face lay above the ground, cut along that
outline. Where the live site showed the face although its corners lay in the ground, the pieces lie above what is on
top (FLOOR). A unit up to UNIT m2 (a paver, a slab, a cover) is never torn: it follows whole, or goes whole and all of it is
laid again. Of a larger one only the faces that cannot follow go, with those that share a corner with them; a corner
goes down only where every face that uses it is laid again, so a face that stays (the top of a kerb above the paving, a
piece too steep to lay) keeps its corners and does not hang by one. A thing that
is no paving (kerb, bar of a drain, stone) stays whole; it goes whole if the outline cuts it and a builder had moved it.

steps/whole.sh builds the areas one after the other on one result. Corners that the pass of an area before put down do
not make a thing one that lies deep in the ground: a walk that runs from one area into the next follows in both. A
file that cannot be worked out stays as the builders left it, and the last line printed says PAVING FAILED with its name.

Read: OUT/steps (ground before and after, laid-*.f32, laid.f32 and stands-*.json of the builders, new.json), the ground of the
live site, the old object files as they were before the builders (OUT/run/public, else the live site) and as they
left them (OUT/built). Written: old object files into OUT/built (heights only), the pieces laid again as files
[0, 940 + 0..7, n] with their rows in OUT/steps/new.json, OUT/steps/paving.json (numbers)."""
import gzip
import shapely as sh
from scipy import ndimage as nd
from lib import *
sys.path.insert(1, str(HERE.parent))
import codec
os.environ.setdefault('GROUND25_THINGS', str(DATA/'inventory'))
from solid import Solid

FIT, FLAT, UNIT = .008, .1, 1.     # m: a face follows with its corners; top of paving above the ground; m2: a unit
DOWN, DEEP, UP = 6., .6, .002      # m: taken out; corners of faces that are laid again; laid pieces above their level
ON, FLOOR = .35, .006              # m: a thing lies on the ground if its lowest corner is no deeper in it; a piece laid
                                   # again lies at least so high over what is on top where the live site showed its face
PIECE, SPAN, ZONE = .45, .3, 3     # m: largest piece of a face laid again; a longer face is asked whether it can
                                   # follow; cells of 1 m around what the builders did


class Top:
    """what is on top: in the live site, before the builders, now"""

    def __init__(self, live, was, now, laid):
        self.live, self.was, self.now = Mesh(live), Mesh(was), Mesh(np.concatenate([now, *laid]))

    def change(self, x, z):
        """by the builders below each point, and the ground before them"""
        a = self.was.hit(x, z)[1]
        return np.nan_to_num(self.now.hit(x, z)[1]-a), a

    def since(self, x, z):
        """change since the live site; nan where there is no ground"""
        return self.now.hit(x, z)[1]-self.live.hit(x, z)[1]


def away(T, tri):
    """how far the change since the live site leaves, inside each face, the plane through the change at its corners"""
    k = np.clip(np.ceil(np.ptp(tri, 1).max(1)/SPAN).astype(int), 2, 12)
    r = np.zeros(len(tri))
    for n in np.unique(k):
        w = np.array([(i, j, n-i-j) for i in range(n+1) for j in range(n+1-i)])/n
        ends = [int(np.flatnonzero(w[:, a] == 1)[0]) for a in range(3)]
        s = np.flatnonzero(k == n)
        c = np.einsum('wk,tkc->twc', w, tri[s])
        d = T.since(c[..., 0], c[..., 1])
        off = np.abs(d-np.einsum('wk,tk->tw', w, d[:, ends]))
        r[s] = np.where(np.isfinite(off).all(1), np.nan_to_num(off).max(1), 0.)
    return r


def pieces(tri, stands):
    """the part of a face outside what stands, in triangles of PIECE at most"""
    g = sh.Polygon(tri).difference(stands)
    if g.is_empty:
        return np.zeros((0, 3, 2))
    if np.ptp(tri, 0).max() > PIECE+.15:
        b = np.floor(np.array(g.bounds)/PIECE).astype(int)
        g = sh.intersection(g, sh.box(*np.array([(i, j, i+1, j+1) for i in range(b[0], b[2]+1) for j in range(b[1], b[3]+1)], 'f8').T*PIECE))
    out = [sh.get_coordinates(h)[:3] for a in sh.get_parts(sh.get_parts(g)) if a.geom_type == 'Polygon' and a.area > .0008
           for h in sh.get_parts(sh.constrained_delaunay_triangles(a))]
    return np.array(out).reshape(-1, 3, 2)


def drape(T, w, e, g=None):
    """heights of the pieces w, as high above what is on top as the plane e says. g: the plane of the face itself in the
    live site. Where it lay above the ground there, so that one saw it, the piece lies above what is on top now, by as
    much and by FLOOR at most: a flat face with its corners a centimetre in the ground, seen where the ground dips
    between them, would else be laid under the ground all over. Where the ground of the live site hid the face, the
    piece stays hidden. A piece that would leave what is on top by more than half of FIT between its corners is cut in
    four, twice at most"""
    def high(q, at):
        """at the places at, the ground asked at q"""
        x, z = q[..., 0], q[..., 1]
        h = np.clip(at@e[:2]+e[2], -.05, 3*FLAT)
        if g is not None:
            seen = at@g[:2]+g[2]-T.live.hit(x, z)[1]
            h = np.where(seen > 0, np.maximum(h, np.minimum(seen, FLOOR)), h)
        return T.now.hit(x, z)[1]+h+UP
    for turn in range(3):
        to = w.mean(1, keepdims=True)-w                           # asked a little inside the piece, not on the outline
        q = w+to*np.minimum(.015/np.maximum(np.linalg.norm(to, axis=2), 1e-6), .5)[..., None]
        h = high(q, w)
        m = (w+np.roll(w, -1, 1))/2
        off = high(m, m)-(h+np.roll(h, -1, 1))/2
        s = (np.abs(np.nan_to_num(off)).max(1) > FIT/2) & (np.ptp(w, 1).max(1) > .12)
        if turn == 2 or not s.any():
            return w, h
        a, b, c, ab, bc, ca = w[s, 0], w[s, 1], w[s, 2], m[s, 0], m[s, 1], m[s, 2]
        w = np.concatenate([w[~s], *[np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]])


def follow(f, was, now, T, zone, reach, stands, parts, things, pavers, laid, count, before=None):
    """one file of old objects; returns the change of its heights, or None. before: gives the heights of the file in the
    live site, if was is another file"""
    t = codec.Tile(now.raw)
    p, tag, index = t.xyz, t.rgba[:, 3], t.index
    y1 = p[:, 1]
    y0 = y1 if was is now else codec.Tile(was.raw).xyz[:, 1]
    try:
        g, piece, carrier = things.of(f['path'])
    except KeyError:                                              # a file of new things
        return None
    loose = (g < 2) & (carrier == 0)
    m = loose & (zone(p[:, 0], p[:, 2]) | (np.abs(y1-y0) > 1e-3))
    i = index[loose[index].all(1)]
    for a in i[np.ptp(p[i][:, :, [0, 2]], 1).max(1) > ZONE]:      # a large face reaches further than its corners
        if not m[a].any() and reach(p[a][:, [0, 2]]):
            m[a] = True
    if not m.any():
        return None
    units = np.unique(piece[m])
    v = np.flatnonzero(loose & np.isin(piece, units))            # every corner of the units near what was built
    u, n = np.searchsorted(units, piece[v]), len(units)
    x, z, y0, y1 = p[v, 0], p[v, 2], y0[v], y1[v]
    d, ground = T.change(x, z)
    over = np.nan_to_num(y0-ground, nan=9.)
    live, rests = y0, over                                        # the heights in the live site
    b = before() if before is not None else ()
    if len(b) == len(p):
        # whole.sh builds the areas one after the other on one result. A corner that an area before took out or put
        # under the paving it laid again lies deep now and did not in the live site: it does not count, the rest of
        # a long piece (a walk from one area into the next) lies on the ground as before
        live = b[v]
        on = live-T.live.hit(x, z)[1]
        rests = np.where((over < -ON) & (on > -ON) & (over < on-DEEP/2), np.inf, over)
    low, most = np.full(n, np.inf), np.full(n, -np.inf)
    np.minimum.at(low, u, rests), np.maximum.at(most, u, y1-y0)
    lies, taken = (low > -ON) & (low < .3), most < -3             # lies on the ground; a builder took all of it out
    touched = np.bincount(u, np.abs(y1-y0) > 1e-3, n) > 0
    # ---- the faces of these units: which are paving, which does the outline cut, which cannot follow
    local = np.full(len(p), -1)
    local[v] = np.arange(len(v))
    i = np.flatnonzero((local[index] >= 0).all(1))
    first, tri = index[i, 0], local[index[i]]
    uf = u[tri[:, 0]]
    plan = np.stack([x[tri], z[tri]], 2)
    q = np.stack([x[tri], over[tri], z[tri]], 2)                  # as it lies on the ground: the run tilts large faces
    c = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
    paver = np.zeros(len(p), bool)
    r = pavers.get(f['path'].split('/')[-1][:-4])
    if r and r[0] == len(p):
        a = np.cumsum(r[1:])
        for s, e in zip(a[::2], a[1::2]):
            paver[s:e] = True
    k = tag[first]
    carries = (((k & 15) < 7) | ((k & 15) == 11)) & ((k >> 4 & 3) == 0) & (k & 64 == 0)
    up = carries & (c[:, 1] > 1e-5) & (c[:, 1] > .7*np.linalg.norm(c, axis=1)) & lies[uf] & (f['tier'] < 2)
    top = up & (over[tri] > -.03).all(1) & (over[tri] < FLAT).all(1)
    area = np.bincount(uf[top], c[top, 1]/2, n)
    lo, hi = np.full((n, 2), np.inf), np.full((n, 2), -np.inf)
    np.minimum.at(lo, u, np.c_[x, z]), np.maximum.at(hi, u, np.c_[x, z])
    small = (area <= UNIT) & ((hi-lo).max(1) <= 2.5)
    top |= up & (area > 0)[uf] & (over[tri] > -.05).all(1) & (over[tri] < 3*FLAT).all(1)       # what the run tilted of it
    some = lambda faces: np.bincount(uf[faces], minlength=n) > 0
    cut = np.zeros(len(tri), bool)
    s = np.flatnonzero(lies[uf])
    if len(s) and len(parts.geometries):
        cut[s[np.unique(parts.query(sh.convex_hull(sh.multipoints(plan[s])), predicate='intersects')[0])]] = True
    bad = top & cut
    s = np.flatnonzero(top & ~cut & (np.ptp(plan, 1).max(1) > SPAN))
    s = s[np.array([reach(q) for q in plan[s]], bool)]            # far along a long piece (a road) nothing is laid again
    bad[s] = away(T, plan[s]) > FIT
    lies &= (np.bincount(u, np.abs(d) > .002, n) > 0) | touched | some(bad)     # the others stay as they are
    # ---- heights: what lies on the ground follows it; under what stands the builders' own heights stay
    inside = np.zeros(len(v), bool)
    s = np.flatnonzero((lies & some(cut))[u])
    inside[s] = sh.contains_xy(stands, x[s], z[s])
    y2 = np.where(lies[u] & ~inside, y0+d, y1)
    whole = lies & np.where(small, some(bad) | some(cut) & touched, some(cut) & taken)
    y2[whole[u]] = np.minimum(y1, y0-DOWN)[whole[u]]
    place = np.unique(np.c_[u, np.round(x*1000), np.round(z*1000)].astype('i8'), axis=0, return_inverse=True)[1].ravel()
    sunk = np.zeros(place.max()+1, bool)
    sunk[place[tri[bad & (lies & ~small & ~whole)[uf]]]] = True
    sunk = sunk[place] & ~whole[u]
    # ---- the faces laid again
    again = np.flatnonzero(top & lies[uf] & (whole[uf] | bad | sunk[tri].any(1)))
    # faces one goes on seeing from above: not laid again, or not all of it (sides and undersides hold nothing)
    stays = (c[:, 1] > 1e-5) & (c[:, 1] > .7*np.linalg.norm(c, axis=1))
    for j in again:
        w = pieces(plan[j], stands) if cut[j] or np.ptp(plan[j], 0).max() > PIECE+.15 else plan[j][None]
        if not len(w):
            stays[j] = False                                      # all of it under what stands there
            continue
        e = np.linalg.solve(np.c_[plan[j], np.ones(3)], np.c_[over[tri[j]], live[tri[j]]])
        w, h = drape(T, w, e[:, 0], e[:, 1])
        ok = np.isfinite(h).all(1) & (np.ptp(h, 1) < .7*np.ptp(w, 1).max(1)+.02)       # no paving down a bank
        stays[j] = not ok.all()
        if not ok.any():
            continue
        w, h = w[ok], h[ok]
        col = np.array([*t.rgba[first[j], :3], 11 if paver[first[j]] else k[j]], 'u1')
        laid.append((np.stack([w[..., 0], h, w[..., 1]], 2), np.full(len(w), count['units']+uf[j]), np.tile(col, (len(w), 1))))
        a, b = w[:, 1]-w[:, 0], w[:, 2]-w[:, 0]
        count['m2'] += float(np.abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]).sum()/2)
    # a corner goes down only where every face that uses it is laid again: a face that stays would hang by it, a hole
    held = np.zeros(place.max()+1, bool)
    held[place[tri[stays]]] = True
    sunk &= ~held[place]
    y2[sunk] = np.minimum(y1[sunk], y0[sunk]+d[sunk]-DEEP)
    count['units'] += n
    count['follow'] += int((lies & ~whole).sum())
    count['whole'] += int((whole & (area > 0)).sum())
    count['out'] += int((whole & (area == 0)).sum())
    count['faces'] += len(again)
    dy = np.zeros(len(p))
    dy[v] = np.where(np.abs(y2-y1) < 1e-4, 0., y2-y1)
    return dy if dy.any() else None


def weld(laid):
    """the pieces as one mesh: corners of one unit at one place are one corner, so that the page finds its outline"""
    S = Solid()
    if not laid:
        return S
    q, unit, col = (np.concatenate(a) for a in zip(*laid))
    key = np.c_[np.repeat(unit, 3), np.round(q.reshape(-1, 3)[:, [0, 2]]*8192)].astype('i8')
    _, one, corner = np.unique(key, axis=0, return_index=True, return_inverse=True)
    corner = corner.ravel()
    n = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0])
    tri = np.where((n[:, 1] > 0)[:, None], corner.reshape(-1, 3), corner.reshape(-1, 3)[:, ::-1])
    n *= np.sign(n[:, 1])[:, None]
    p = q.reshape(-1, 3)[one]
    p[:, 1] = np.bincount(corner, q.reshape(-1, 3)[:, 1])/np.bincount(corner)
    m = np.stack([np.bincount(corner, np.repeat(n[:, a], 3), len(one)) for a in range(3)], 1)
    m[np.linalg.norm(m, axis=1) < 1e-12] = (0, 1, 0)
    S.p, S.n, S.c, S.i, S.m = [p], [m/np.linalg.norm(m, axis=1)[:, None]], [np.repeat(col, 3, 0)[one]], [tri], len(p)
    return S


def main():
    from common import lists
    from things import Things
    from flights import pack
    area, out = sys.argv[1], Path(sys.argv[2])
    work, built, site, run, live = out/'steps', out/'built', out/'site', out/'run'/'public', Path(LOCAL['present'])
    X = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
    I = np.fromfile(work/'index.u32', '<u4').reshape(-1, 3).astype(int)
    I = I[np.fromfile(work/'finish.u8', 'u1').reshape(-1, 2)[I[:, 0], 0] != 20]
    now, old = X.copy(), X.copy()
    now[:, 1] = np.fromfile(work/'y.f32', '<f4')
    for q in json.loads((work/'files.json').read_text()):         # the same corners in the live site
        c = codec.Cell(codec.load(q['path'], live).raw).xyz
        assert len(c) == q['corners'] and np.abs(c[:, [0, 2]]-X[q['first']:q['first']+len(c)][:, [0, 2]]).max() < 1e-3, q['path']
        old[q['first']:q['first']+len(c), 1] = c[:, 1]
    # laid.f32: lawn and earth that the builders laid into the ground itself (lib.Sod), on top like their other pieces
    did = [np.fromfile(f, '<f4').reshape(-1, 3, 3).astype('f8') for f in [*sorted(work.glob('laid-*.f32')), work/'laid.f32'] if f.exists()]
    stands = sh.union_all([sh.from_wkb(bytes.fromhex(h)) for f in sorted(work.glob('stands-*.json')) for h in json.loads(f.read_text())])
    parts = sh.STRtree([g for g in sh.get_parts(stands) if not g.is_empty])
    sh.prepare(stands)
    T = Top(old[I], X[I], now[I], did)
    # where the builders did something, 1 m cells
    lo = np.floor(X[:, [0, 2]].min(0)).astype(int)-ZONE-1
    cells = np.zeros(np.ceil(X[:, [0, 2]].max(0)).astype(int)-lo+ZONE+2, bool)
    moved = (np.abs(now[:, 1]-X[:, 1]) > 1e-3)[I].any(1)
    tri = np.concatenate([X[I[moved]][:, :, [0, 2]], *[a[:, :, [0, 2]] for a in did]])
    boxes = np.r_[np.c_[tri.min(1), tri.max(1)], np.array([g.bounds for g in parts.geometries]).reshape(-1, 4)]
    for k, (a, b, c, d) in enumerate(np.floor(boxes).astype(int)-np.r_[lo, lo]):
        a, b, c, d = max(a, 0), max(b, 0), min(c, cells.shape[0]-1), min(d, cells.shape[1]-1)
        if c < a or d < b:
            continue
        if (c-a+1)*(d-b+1) <= 9:
            cells[a:c+1, b:d+1] = True
            continue
        # a large thing by its shape: the box of a wall that runs askew is many times the wall
        g = sh.convex_hull(sh.multipoints(tri[k])) if k < len(tri) else parts.geometries[k-len(tri)]
        i, j = np.meshgrid(np.arange(a, c+1)+lo[0], np.arange(b, d+1)+lo[1], indexing='ij')
        cells[a:c+1, b:d+1] |= sh.intersects(g, sh.box(i, j, i+1, j+1))
    cells = nd.binary_dilation(cells, iterations=ZONE)

    def zone(x, z):
        i, j = np.floor(x).astype(int)-lo[0], np.floor(z).astype(int)-lo[1]
        ok = (i >= 0) & (j >= 0) & (i < cells.shape[0]) & (j < cells.shape[1])
        return ok & cells[np.where(ok, i, 0), np.where(ok, j, 0)]

    def reach(q):
        a, b = np.maximum(np.floor(q.min(0)).astype(int)-lo, 0)
        c, d = np.maximum(np.floor(q.max(0)).astype(int)-lo, -1)
        return bool(cells[a:c+1, b:d+1].any())
    a, b = np.nonzero(cells)
    count, laid, files, failed = dict(units=0, follow=0, whole=0, out=0, faces=0, m2=0.), [], [], []
    if len(a):
        f = run/'props'/'paving.bin'
        pavers = json.loads(gzip.decompress((f if f.exists() else live/'props'/'paving.bin').read_bytes()))
        things = Things()
        for f in lists((float(a.min()+lo[0]), float(b.min()+lo[1]), float(a.max()+lo[0]+1), float(b.max()+lo[1]+1)))['props']:
            if not (site/f['path']).exists() or not reach(np.array(f['box'], 'f8').reshape(2, 2)):
                continue
            mine = built/f['path']
            first = codec.load(f['path'], run if (run/f['path']).exists() else live)
            last = codec.load(f['path'], built) if mine.exists() else first
            before = (lambda path=f['path']: codec.Tile(codec.load(path, live).raw).xyz[:, 1]) if (run/f['path']).exists() else None
            n, c = len(laid), dict(count)
            try:
                dy = follow(f, first, last, T, zone, reach, stands, parts, things, pavers, laid, count, before)
            except Exception:                                     # one bad file must not stop the area: it stays as the builders left it
                import traceback
                traceback.print_exc()
                del laid[n:]
                count.update(c)
                failed.append(f['path'])
                continue
            if dy is not None:
                files.append((f['path'], last, dy.astype('f4')))
    tiles = []
    pack(weld(laid), 0, 940+'ABCDEFGH'.index(area), work, tiles, f'p{area}s')
    for path, last, dy in files:                                  # nothing is written before all of it is worked out
        mine = built/path
        mine.parent.mkdir(parents=True, exist_ok=True)
        codec.store(last, codec.Tile(last.raw).raised(dy.astype('f8')), mine)
        if not (site/path).samefile(mine):                        # the site of the area is made of links: it gets this file
            (site/path).unlink()
            os.link(mine, site/path)
    new = json.loads((work/'new.json').read_text())
    new['tiles'] += tiles
    (work/'new.json').write_text(json.dumps(new))
    count = dict(count, m2=round(count['m2'], 1), files=len(files), triangles=sum(t['triangles'] for t in tiles), failed=failed)
    (work/'paving.json').write_text(json.dumps(count))
    print(f"{area} loose things on rebuilt ground: {count['follow']} follow it, {count['whole']} units and {count['faces']} faces of paving laid again "
          f"({count['m2']} m2, {count['triangles']} triangles in {len(tiles)} files), {count['out']} other things taken out; {len(files)} old files changed"
          + (f"; PAVING FAILED for {len(failed)} files, they stay as the builders left them: {', '.join(failed[:6])}" if failed else ''))


if __name__ == '__main__':
    main()
