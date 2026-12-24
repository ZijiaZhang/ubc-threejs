"""Light for the tiles of the outer map: sky access and bounce light by day, evening and night.

    PY=D:/UBC/ubc-web-source/.venv/Scripts/python.exe
    python tools/outer/load/pack.py --points S/outer/a/points.npz        which points need light
    $PY tools/outer/load/trace.py S/outer/a/points.npz S/outer/a/light.npz [--samples 96]
    python tools/outer/load/pack.py --light S/outer/a/light.npz          the tiles with that light
    $PY tools/outer/load/trace.py --shade public/outer/ground/shade.bin  sky seen by the ground, with / without the new things
    $PY tools/outer/load/trace.py --height S/outer/a/height.npz          page ground on a 1 m grid: h f4 (rows z, columns x), x0, z0

points.npz: p, n f4 (n,3), leaf u1 (n) (optional). light.npz: light u1 (n,10) = sky, day rgb, evening rgb, night rgb, coded for `bakedLight`:
the page reads sky as .08+.92*b and bounce as .25*b*b (b = byte/255).

Scene: the page's ground, buildings and props within 125 m of the new objects, stand-ins of its tree crowns, the new objects
themselves (near meshes of S/outer/parts, lit panes glow at night), and S/outer/occ/*.npz and S/shore/occ/e.npz (xyz f4, tri i4, rgb u1).
New lamps: S/outer/parts/<name>/lamps.json, [[x, y, z, height above ground, strength], ...]. The 543 lamps of the campus and
the street lanterns of parts/edges shine live on every lit material (lamps.py) and are left out here. Four workers. Takes
S/shore/heavy.lock by itself. light.py does all of this in one go: it builds the scene once.
"""
import os, sys, time, argparse, glob, json
for q in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ.setdefault(q, '2')
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; OUTER = Path(os.environ.get('OUTER', HERE.parents[3])); SHORE = Path(os.environ.get('SHORE', OUTER.parent/'shore'))
P = Path('D:/UBC/ubc-threejs')
os.environ.setdefault('CAMPUS_RAW', str(P/'test-results/modular/raw')); sys.path[:0] = [str(P/'tools/campus'), str(HERE)]; sys.dont_write_bytecode = True
FAR, GRID = 125., 16
# The lists of the campus give every lawn one fresh green, (102, 125, 64). Out here the page draws them drier, green and red
# nearly alike, and with that green white walls in the shade turned mint. When the lawns are repainted, put their colour here.
LISTED, LAWN = (102, 125, 64), (105, 114, 69)      # six kept lawns in ten, the others dry
T0 = time.perf_counter()
def log(*a): print(f'{time.perf_counter()-T0:6.1f}s', *a, flush=True)


class Heavy:
    """S/shore/heavy.lock: traces and Blender renders take turns."""
    def __init__(s, on=True): s.d = SHORE/'heavy.lock'; s.on = on
    def __enter__(s):
        told = False
        while s.on:
            try: s.d.mkdir(); return s
            except FileExistsError:
                try:
                    if time.time()-s.d.stat().st_mtime > 2400: s.d.rmdir(); continue
                except OSError: pass
                if not told: log('waiting for heavy.lock'); told = True
                time.sleep(2)
        return s
    def __exit__(s, *e):
        if s.on:
            try: s.d.rmdir()
            except OSError: pass


def parts(packages=('homes', 'village', 'edges', 'ground')):
    import outer_codec as oc
    for name in packages:
        for path in sorted(glob.glob(str(OUTER/'parts'/name/'*.npz'))):
            if path.endswith('.part.npz'): continue
            near, far = oc.read_object(path)
            o = near if len(near['tri']) else far
            if len(o['tri']): yield Path(path).stem, o


class Zone:
    """16 m cells round the new objects."""
    X0, Z0, W, H = -1024, -1600, 256, 320
    def __init__(s, points):
        from scipy import ndimage as nd
        g = np.zeros((s.H, s.W), bool); i = ((points[:, 0]-s.X0)//GRID).astype(int); j = ((points[:, 2]-s.Z0)//GRID).astype(int)
        g[j.clip(0, s.H-1), i.clip(0, s.W-1)] = True
        s.d = nd.distance_transform_edt(~g)*GRID; s.used = g
    def far(s, x, z):
        i = ((np.asarray(x, float)-s.X0)//GRID).astype(int).clip(0, s.W-1); j = ((np.asarray(z, float)-s.Z0)//GRID).astype(int).clip(0, s.H-1); return s.d[j, i]
    def box(s, x0, z0, x1, z1):
        i0, i1 = [int((v-s.X0)//GRID) for v in (x0, x1)]; j0, j1 = [int((v-s.Z0)//GRID) for v in (z0, z1)]
        if i1 < 0 or j1 < 0 or i0 >= s.W or j0 >= s.H: return 1e9
        return s.d[max(j0, 0):max(j1, 0)+1, max(i0, 0):max(i1, 0)+1].min()


def gone():
    """Trees of the page that the new woods replace: x, z."""
    if not (OUTER/'a/scene/hidden.npz').exists(): return np.zeros((0, 2))
    d = np.load(OUTER/'a/scene/hidden.npz'); return np.stack([d['x'], d['z']], 1).astype(float)


def base(zone, only_ground=False):
    """What the page has already."""
    import atlas_meshes as AM, bounce as B, oak_occluders as OK
    from scipy.spatial import ConvexHull
    count = {}
    for row in AM.list_meshes():
        if row['kind'] == 'museum' or only_ground and row['kind'] != 'ground' or zone.box(*row['box']) > FAR: continue
        if row['kind'] == 'prop' and '/2_' in row['id']: continue        # the smallest things
        v, f, c = AM.read_occluders(row)
        if not len(f): continue
        q = v[f].mean(1); near = zone.far(q[:, 0], q[:, 2]) <= FAR+GRID
        if near.any(): count[row['kind']] = count.get(row['kind'], 0)+int(near.sum()); yield v, f[near], c[near]
    log('page:', count)
    if only_ground: return
    sites, roots, prox = OK.planting(B.RAW/'trees'); prox = prox[zone.far(prox[:, 0], prox[:, 2]) <= FAR]
    if len(gone()): from scipy.spatial import cKDTree; prox = prox[cKDTree(gone()).query(prox[:, [0, 2]])[0] > .6]
    x, fl, z, h, w = prox.T
    c = np.stack([x, fl+h*.665, z], 1); r = np.stack([w*.405, h*.302, w*.405], 1); i = np.arange(30); a, u = 2.399963*i, (i+.5)/30*2-1
    unit = np.stack([np.cos(a)*np.sqrt(1-u*u), u, np.sin(a)*np.sqrt(1-u*u)], 1)
    f = ConvexHull(unit).simplices+np.arange(len(x))[:, None, None]*30; log('crowns of the page', len(x))
    if len(x): yield (c[:, None]+r[:, None]*unit).reshape(-1, 3).astype('f4'), f.reshape(-1, 3), np.full((f.size//3, 3), [83, 110, 47], 'u1')


LEAF = []
def ours():
    """The new objects. Glass is dark and lit panes glow, as in bounce.unpack."""
    V, F, C, n = [], [], [], 0; LEAF.clear()
    for _, o in parts():
        k = o['finish'][o['tri'][:, 0]]; c = np.zeros((len(k), 4), 'u1'); c[:, :3] = k[:, :3]; kind = k[:, 3]
        c[(kind == 1) | (kind > 15), :3] = (55, 69, 78); c[kind == 2, :3] = np.round(c[kind == 2, :3]*.69).astype('u1'); c[:, 3] = (kind > 15) & ((kind != 242) | (k[:, 2] & 8 > 0))      # 242: a shop or a sign, dark without this bit
        V.append(o['xyz']); F.append(o['tri']+n); C.append(c); LEAF.append(kind == 9); n += len(o['xyz'])
    log('new objects', len(V), 'with', sum(map(len, F)), 'triangles')
    if V: yield np.concatenate(V), np.concatenate(F), np.concatenate(C)


KEEP = .37                   # of the leaves of a crown: a ray that goes in and out comes through 4 times in 10
def airy(v, t, c):
    """Crowns come as closed bodies. Every triangle becomes four and most of them go, so that light falls through."""
    q = v[t]; m = (q+np.roll(q, -1, 1))/2; q = np.stack([np.stack([q[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], q[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], q[:, 2]], 1), m], 1).reshape(-1, 3, 3)
    k = np.random.default_rng(6).random(len(q)) < KEEP; q = q[k]; return q.reshape(-1, 3), np.arange(3*len(q)).reshape(-1, 3).astype('i4'), np.repeat(c, 4, 0)[k]


def blockers(zone, skip=(), beach=False, crowns=True):
    for f in ([] if beach else sorted(glob.glob(str(OUTER/'occ/*.npz'))))+[str(SHORE/'occ/e.npz')]*crowns:
        # Packages with object files are in the scene already, as they are.
        if not os.path.exists(f) or Path(f).stem in ('d', 'e', 'f') and 'outer' in f.split('scratchpad')[-1] or Path(f).stem in skip: continue
        d = np.load(f); v = np.asarray(d['xyz'], 'f4').reshape(-1, 3); t = np.asarray(d['tri'], 'i4').reshape(-1, 3); c = np.asarray(d['rgb'], 'u1')
        c = np.broadcast_to(c.reshape(-1, 3), (len(t), 3)).copy() if c.size == 3 else c.reshape(-1, 3)
        q = v[t].mean(1); k = zone.far(q[:, 0], q[:, 2]) <= FAR; log('blockers', f, int(k.sum()), 'of', len(t))
        if len(c) != len(t): c = c[t[:, 0]] if len(c) == len(v) else np.broadcast_to(c.reshape(-1, 3)[0], (len(t), 3))   # colours per corner, or one for all
        if k.any(): yield airy(v, t[k], c[k]) if Path(f).stem == 'b' else (v, t[k], c[k])


PAVED = dict(walks=(150, 146, 137), paths=(146, 141, 131), drives=(122, 119, 113))
def paving(zone, ground):
    """Walks, paths and drives of the ground package (a/scene/lines.json, its list of polygons) as thin plates over the lawns, half a metre a piece."""
    f = OUTER/'a/scene/lines.json'
    if not f.exists(): return
    import shapely
    with open(f, encoding='utf-8') as g: lists = json.load(g)
    P, C = [], []
    for name, rgb in PAVED.items():
        for ring in [r for e in lists[name] for r in (e['rings'] if isinstance(e, dict) else [e])]:
            s = shapely.Polygon(ring).buffer(0); s = s.difference(s.buffer(-2)) if s.area > 10*s.length else s       # a walk round a whole block comes without its hole
            x0, z0, x1, z1 = s.bounds
            if zone.box(x0, z0, x1, z1) > FAR: continue
            x, z = np.meshgrid(np.arange(np.floor(x0*2)/2, x1, .5)+.25, np.arange(np.floor(z0*2)/2, z1, .5)+.25); x, z = x.ravel(), z.ravel()
            k = shapely.contains_xy(s, x, z); P.append(np.stack([x[k], z[k]], 1)); C.append(np.tile(np.uint8(rgb), (k.sum(), 1)))
    q = np.concatenate(P); c = np.concatenate(C); d = np.array([[-.25, -.25], [-.25, .25], [.25, .25], [.25, -.25]]); e = (q[:, None]+d).reshape(-1, 2)
    v = np.stack([e[:, 0], ground(e[:, 0], e[:, 1])+.035, e[:, 1]], 1).astype('f4'); i = 4*np.arange(len(q))[:, None]
    f = np.concatenate([i+[0, 1, 2], i+[0, 2, 3]], 1).reshape(-1, 3).astype('i4'); k = (v[f, 1] > -50).all(1)
    log('walks, paths and drives', round(len(q)/4), 'm2'); yield v, f[k], np.repeat(c, 2, 0)[k]


class Ground:
    """Height of the page's ground on a 1 m grid."""
    FILE = OUTER/'a/scene/height.npz'
    def __init__(s, zone, fresh=False):
        s.zone = zone
        if s.FILE.exists() and not fresh:
            d = np.load(s.FILE); s.h, s.x0, s.z0 = d['h'], float(d['x0']), float(d['z0']); return
        import bounce as B
        from embreex.rtcore_scene import EmbreeScene
        j, i = np.nonzero(zone.d <= FAR); s.x0 = float(i.min()*GRID+zone.X0); s.z0 = float(j.min()*GRID+zone.Z0)
        W, H = int((i.max()-i.min()+1)*GRID)+1, int((j.max()-j.min()+1)*GRID)+1
        w = EmbreeScene(); keep = B.mesh(w, base(zone, True)); g = np.stack(np.meshgrid(np.arange(W)+s.x0+.01, np.arange(H)+s.z0+.013), -1).reshape(-1, 2)
        o = np.stack([g[:, 0], np.full(len(g), 300.), g[:, 1]], 1).astype('f4'); d = w.run(o, np.float32([[0, -1, 0]]), query='DISTANCE')
        s.h = np.where(d < 1000, 300-d, np.nan).reshape(H, W).astype('f4'); s.FILE.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(s.FILE, h=s.h, x0=s.x0, z0=s.z0); log('ground heights', s.h.shape, 'from', s.x0, s.z0); del keep
    def __call__(s, x, z):
        u = np.clip(np.asarray(x, float)-s.x0, 0, s.h.shape[1]-1.001); v = np.clip(np.asarray(z, float)-s.z0, 0, s.h.shape[0]-1.001); i, j = u.astype(int), v.astype(int); a, b = u-i, v-j
        y = s.h[j, i]*(1-a)*(1-b)+s.h[j, i+1]*a*(1-b)+s.h[j+1, i]*(1-a)*b+s.h[j+1, i+1]*a*b
        return np.where(np.isfinite(y), y, -99.)


LIVE = ('edges',)            # packages whose lamps shine live, see lamps.py
def lanterns(live=False):
    rows = []
    for f in sorted(glob.glob(str(OUTER/'parts/*/lamps.json'))):
        if (Path(f).parent.name in LIVE) != live: continue
        with open(f, encoding='utf-8') as g: rows += [list(map(float, r)) for r in json.load(g)]
    return np.asarray(rows, 'f4').reshape(-1, 5)

def spots():
    """The lamps under the awnings and porches of the village: parts/*/spots.json, numbers as in lamps.json. They shine live and only downwards."""
    rows = []
    for f in sorted(glob.glob(str(OUTER/'parts/*/spots.json'))):
        with open(f, encoding='utf-8') as g: rows += [list(map(float, r)) for r in json.load(g)]
    return np.asarray(rows, 'f4').reshape(-1, 5)

BOUNCE = np.float32([.38, .60, 1.])*.145*16/np.pi        # what the night plane is multiplied with in the page
LAMP = np.float32([1., .678, .37])
def add_lamps(world, p, n, out, lamps):
    """Direct light of the new lanterns on the night plane, formula of street-light.js for a globe."""
    from scipy.spatial import cKDTree
    if not len(lamps): return
    pairs = cKDTree(p).query_ball_point(lamps[:, :3], 24.); add = np.zeros((len(p), 1), 'f4')
    for (x, y, z, h, power), ids in zip(lamps, pairs):
        ids = np.asarray(ids, int)
        if not len(ids): continue
        reach = min(24., 3*h+3); d = np.float32([x, y, z])-p[ids]; dist = np.linalg.norm(d, axis=1); l = d/np.maximum(dist, .01)[:, None]; nl = (l*n[ids]).sum(1)
        k = (nl > 0) & (dist < reach) & (dist > .4); ids, d, dist, l, nl = ids[k], d[k], dist[k], l[k], nl[k]
        if not len(ids): continue
        # From the lamp to the point, stopping short of both.
        t = np.clip((dist-.4*reach)/(.6*reach), 0, 1); e = .55*h*h*power*(.41+.59*np.maximum(0, l[:, 1]))*(1-t*t*(3-2*t))/(dist*dist+.24)*nl
        start = p[ids]+n[ids]*.03; free = world.run(start.astype('f4'), l.astype('f4'), query='DISTANCE') > dist-.45
        add[ids[free], 0] += e[free]
    light = 4*add*LAMP/BOUNCE        # the page reads a quarter of a squared byte
    # The bytes end at 1. Bend the lamp down before red does, and all colours alike.
    top = light.max(1); light *= (1/(1+top/.8))[:, None]; out[:, 7:10] += light
    log(len(lamps), 'lanterns reach', int((top > .002).sum()), 'points, strongest', float(top.max()))


def scene(skip=(), fresh=False, workers=4, extra=()):
    """The tracer with everything in it, and what is needed to ask it: {t, zone, ground, page, leaf}. leaf (faces): the
    face belongs to a hedge or shrub of ours."""
    import atlas_trace as AT
    zone = Zone(np.concatenate([o['xyz'][::7] for _, o in parts()])); cache = OUTER/'a/scene/base.npz'; key = zone.used.tobytes()+gone().tobytes()
    if cache.exists() and not fresh and np.load(cache)['zone'].tobytes() == key: d = np.load(cache); page = [(d['xyz'], d['tri'], d['rgb'])]; log('page from the cache,', len(d['tri']), 'triangles')
    else:
        page = list(base(zone)); at = np.cumsum([0]+[len(v) for v, _, _ in page]); c = [np.c_[q, np.zeros(len(q), 'u1')] if q.shape[1] == 3 else q[:, :4] for _, _, q in page]
        page = [(np.concatenate([v for v, _, _ in page]).astype('f4'), np.concatenate([f.astype('i4')+o for (_, f, _), o in zip(page, at)]), np.concatenate(c).astype('u1'))]
        cache.parent.mkdir(parents=True, exist_ok=True); np.savez(cache, xyz=page[0][0], tri=page[0][1], rgb=page[0][2], zone=np.frombuffer(key, 'u1'))
    rgb = page[0][2]; dry = (rgb[:, :3] == LISTED).all(1); rgb[dry, :3] = LAWN; log('lawn', int(dry.sum()), 'triangles')
    ground = Ground(zone, fresh); new = list(ours()); more = list(blockers(zone, skip))+list(paving(zone, ground))
    leaf = np.concatenate([np.zeros(len(page[0][1]), bool)]+[np.asarray(k, bool) for k in LEAF]+[np.zeros(len(f), bool) for _, f, _ in more])
    t = AT.AtlasTracer(workers=workers, meshes=page+new+more); log('scene ready')
    return dict(t=t, zone=zone, ground=ground, page=page, leaf=leaf, AT=AT)


def cross(s, p, d):
    """First hit of rays: distance, and whether it is the inner side of a hedge or shrub."""
    hit = s['t'].world.run(p.astype('f4'), d.astype('f4'), output=1); f = hit['primID']; ok = f >= 0
    back = ok & s['leaf'][np.where(ok, f, 0)]; back &= np.einsum('ij,ij->i', hit['Ng'], d) > 0
    return hit['tfar'], back


def buried(s, p, n):
    """Points inside the body of another shrub or hedge: at least two of three ways out begin at its inner side."""
    up = np.zeros_like(n); up[:, 1] = 1; lean = n+up; lean /= np.maximum(np.linalg.norm(lean, axis=1, keepdims=True), 1e-6)
    return sum(cross(s, p, d)[1].astype(int) for d in (n, up, lean)) >= 2


def sample(s, p, n, samples, leaf=None, lamps=True):
    """Ten channels as AtlasTracer.sample, for points on surfaces. Leaves are no smooth face: half of the rays start from a
    normal that leans upwards, and a point inside a neighbouring shrub looks out from where it leaves it."""
    p, n = np.array(p, 'f4'), np.array(n, 'f4'); assert p.shape == n.shape and p.shape[1] == 3
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6); p += .02*n
    if leaf is not None and leaf.any():
        at = np.flatnonzero(leaf); moved = np.zeros(len(at), bool)
        for _ in range(3):
            dist, back = cross(s, p[at], n[at]); back &= dist < 3.
            if not back.any(): break
            p[at[back]] += n[at[back]]*(dist[back, None]+.04); moved |= back
        log('leaves', len(at), 'points,', int(moved.sum()), 'came out of a neighbour')
    p[:, 1] = np.maximum(p[:, 1], s['ground'](p[:, 0], p[:, 2])+.03)
    q = s['t'].sample(p, n, 1, samples)
    if leaf is not None and leaf.any():
        m = n[at].copy(); m[:, 1] += .9; bad = np.linalg.norm(m, axis=1) < .2; m[bad] = n[at][bad]; m /= np.linalg.norm(m, axis=1, keepdims=True)
        q[at] = .5*q[at]+.5*s['t'].sample(p[at], m, 2, samples)
    log(len(p), 'points traced')
    if lamps: add_lamps(s['t'].world, p, n, q, lanterns())
    return q

def encode(q):
    out = np.empty((len(q), 10), 'u1'); out[:, 0] = np.rint(255*np.clip((q[:, 0]-.08)/.92, 0, 1)); out[:, 1:] = np.rint(255*np.sqrt(np.clip(q[:, 1:], 0, 1))); return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('points', nargs='?'); a.add_argument('light', nargs='?')
    a.add_argument('--samples', type=int, default=96); a.add_argument('--shade', default=''); a.add_argument('--height', default=''); a.add_argument('--skip', default=''); a.add_argument('--nolock', action='store_true'); a.add_argument('--fresh', action='store_true', help='read the page again'); a = a.parse_args()
    with Heavy(not a.nolock):
        if a.height:
            z = Zone(np.stack(np.meshgrid(np.arange(140, 1700, 16.), [0.], np.arange(-1330, 560, 16.)), -1).reshape(-1, 3)); g = Ground(z, True); np.savez_compressed(a.height, h=g.h, x0=g.x0, z0=g.z0); return
        s = scene(a.skip.split(','), a.fresh)
        if a.shade: return shade(s, a.shade)
        d = np.load(a.points); out = encode(sample(s, d['p'], d['n'], a.samples, d['leaf'] > 0 if 'leaf' in d else None))
    np.savez_compressed(a.light, light=out); log('sky mean', float(out[:, 0].mean()/255), 'clipped night red', float((out[:, 7] == 255).mean()))


def shade(s, path):
    """u8 on a 4 m grid: sky with the new things divided by sky without. 255 = nothing changed."""
    import outer_codec as oc, struct
    t, zone, ground, AT = s['t'], s['zone'], s['ground'], s['AT']; page = s['page']+list(blockers(zone, beach=True))     # the woods above the beach were there before
    STEP = 4; j, i = np.nonzero(zone.d <= 48); x0, z0 = i.min()*GRID+zone.X0, j.min()*GRID+zone.Z0; W, H = int((i.max()-i.min()+1)*GRID//STEP), int((j.max()-j.min()+1)*GRID//STEP)
    x, z = np.meshgrid(x0+STEP*(np.arange(W)+.5), z0+STEP*(np.arange(H)+.5)); x, z = x.ravel(), z.ravel(); near = zone.far(x, z) <= 48; y = ground(x, z); near &= y > -50
    from embreex.rtcore_scene import EmbreeScene
    import bounce as B
    old = EmbreeScene(); keep = B.mesh(old, page); rng = np.random.default_rng(4); r = np.full(len(x), 1., 'f4'); rays = 256
    idx = np.flatnonzero(near)
    for k in range(0, len(idx), 4096):
        s = idx[k:k+4096]
        # A few places in the cell, or a trunk would black out four metres.
        q = np.stack([x[s], y[s], z[s]], 1); o = np.repeat(q, rays, 0).astype('f4'); o[:, [0, 2]] += rng.uniform(-1.6, 1.6, (len(o), 2)); o[:, 1] = np.maximum(ground(o[:, 0], o[:, 2]), -50)+.06
        d = AT._directions(np.tile(np.float32([[0, 1, 0]]), (len(s), 1)), rays, rng)
        a, b = [(w.run(o, d, query='DISTANCE') >= 115.).reshape(-1, rays).mean(1) for w in (t.world, old)]; r[s] = np.clip((a+.02)/(b+.02), 0, 1)
    img = np.rint(r*255).astype('u1').reshape(H, W); raw = struct.pack('<4sHHhhB3x', b'OSH1', W, H, int(x0), int(z0), STEP)+np.diff(img, axis=1, prepend=np.uint8(0)).astype('u1').tobytes()
    size = oc.save(path, raw); log('shade', W, H, 'from', x0, z0, size, 'bytes, mean', float(r[near].mean())); del keep
    from PIL import Image
    Image.fromarray(img).save(OUTER/'a/shade.png')


if __name__ == '__main__': main()
