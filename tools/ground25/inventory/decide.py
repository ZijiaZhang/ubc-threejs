"""Step 7: how each group follows the ground.

    stand     one value, the change below its feet; wherever the change is nearly the same under the whole group
    set       stays with the ground around it: water, stairs and decks over uneven change
    building  hangs on a building, stands on its floors, or leads to one of its doors
    drape     (group 1) long low walls, kerbs, rows of posts with wires over uneven change: bend with the ground
-> w/decide.npz, w/decide.json"""
import collections
import re
from lib import *
import rules
from groups import SETS, FENCE, CLOSE, quantiles

STAIRS = re.compile(r'\bstairs?\b|\bsteps?\b|flight|tread|riser|nosing|stairways|tiers', re.I)
DECK = re.compile(r'deck|platform|bridge|\bdock|stage|boardwalk|pavilion|crossing \|.*plank', re.I)

HOUSE = re.compile(r'^Entrance \| |^Retail \| |mullion|glazing|elevation|facade|storefront|shopfront|interior|room envelope|cladding|soffit|spandrel|pilotis|exterior shell|gridshell|greenhouse|lobby|casement|blockwork|curtain wall|awning|\bdoors?\b|window|vestibule|portico|colonnade|arcade joints|parapet|parkade \|.*deck', re.I)


class Change:
    """The change that is wanted, 0.5 m cells: map/change_wanted.npy, before that the 2025 survey minus the model"""

    def __init__(self, name='change_wanted'):
        from scipy import ndimage as nd
        m = Path(LOCAL['data'])/'map'
        g = json.loads((m/'grid.json').read_text(encoding='utf8')) if (m/'grid.json').exists() else dict(corner=[-704, -800], step=.5)
        self.x0, self.z0, self.step = *g['corner'], g['step']
        if (m/(name+'.npy')).exists():
            self.source = f'map/{name}.npy'
            a = np.load(m/(name+'.npy')).astype('f4')
        else:
            self.source = 'survey of 2025 with the level field, minus the model'
            a = (np.load(m/'w'/'g25.npy')+np.load(m/'w'/'lift.npy')-np.load(m/'w'/'mod.npy')).astype('f4')
        ok = np.isfinite(a)
        w = nd.gaussian_filter(ok.astype('f4'), 1.5, truncate=3)
        a = nd.gaussian_filter(np.where(ok, a, 0), 1.5, truncate=3)/np.maximum(w, 1e-3)
        a[w < .05] = np.nan
        self.a = a
        gz, gx = np.gradient(a, self.step)
        self.slope = np.hypot(gx, gz).astype('f4')

    def at(self, x, z, a=None):
        a = self.a if a is None else a
        i, j = np.floor((x-self.x0)/self.step).astype('i8'), np.floor((z-self.z0)/self.step).astype('i8')
        ok = (i >= 0) & (j >= 0) & (i < a.shape[1]) & (j < a.shape[0])
        out = np.full(np.shape(x), np.nan)
        out[ok] = a[j[ok], i[ok]]
        return out


def outlines():
    import shapely
    b = jsite('places.json')['buildings']
    p, own = [], []
    for k, q in enumerate(b):
        for r in q['polygons']:
            if len(r) > 3:
                p.append(shapely.Polygon(r).buffer(0)); own.append(k)
    return b, np.array(p), np.array(own)


def main():
    import shapely
    t0 = time.time()
    names = np.array(json.loads((OUT/'names.json').read_text(encoding='utf8')))
    d = dict(np.load(TMP/'comps.npz'))
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('object', 'lo', 'hi', 'foot', 'top', 'area', 'up', 'corners', 'tiers')}
    c = dict(np.load(TMP/'contact.npz'))
    G = d['G']
    K = int(G.max())+1
    p = np.flatnonzero(G >= 0)
    g = G[p]
    lo, hi, foot, top, area = z['lo'][p].astype('f8'), z['hi'][p].astype('f8'), z['foot'][p], z['top'][p], z['area'][p].astype('f8')
    ob = z['object'][p]
    box = np.full((K, 6), np.inf)
    for a in range(3):
        np.minimum.at(box[:, a], g, lo[:, a]); np.minimum.at(box[:, 3+a], g, -hi[:, a])
    box[:, 3:] *= -1
    size = np.hypot(box[:, 3]-box[:, 0], box[:, 5]-box[:, 2])
    f0, f1 = np.full(K, np.inf), np.full(K, -np.inf)
    ok = np.isfinite(foot)
    np.minimum.at(f0, g[ok], foot[ok]); np.maximum.at(f1, g[ok], top[ok])
    count = np.bincount(g, minlength=K)

    # Change below the feet
    C = Change()
    use = (foot < .35) & (top > -.6)
    q = np.flatnonzero(use)
    X = np.stack([lo[q, 0], hi[q, 0], lo[q, 0], hi[q, 0], (lo[q, 0]+hi[q, 0])/2], 1)
    Z = np.stack([lo[q, 2], lo[q, 2], hi[q, 2], hi[q, 2], (lo[q, 2]+hi[q, 2])/2], 1)
    v = C.at(X.ravel(), Z.ravel())
    sl = C.at(X.ravel(), Z.ravel(), C.slope)
    lab = np.repeat(g[q], 5)
    w = np.repeat(np.maximum(hi[q, 0]-lo[q, 0], .05)*np.maximum(hi[q, 2]-lo[q, 2], .05)+.01, 5)
    c_lo, c_hi = quantiles(lab, v, w, K)
    c_med, _ = quantiles(lab, v, w, K, .5, .5)
    s_hi, _ = quantiles(lab, sl, w, K, .9, .9)
    rng = c_hi-c_lo
    feet = np.bincount(g[q], minlength=K)

    # Buildings: outline, contact with the shell, what a ray finds below
    b, poly, own = outlines()
    codes = [r.get('code') or r['id'] for r in b]
    order = np.random.default_rng(0).permutation(len(p))
    order = order[np.argsort(g[order], kind='stable')]
    first = np.searchsorted(g[order], np.arange(K))
    rank = np.arange(len(order))-np.repeat(first, count)
    pick = order[rank < 16]
    x, y = (lo[pick, 0]+hi[pick, 0])/2, (lo[pick, 2]+hi[pick, 2])/2
    tree = shapely.STRtree(poly)
    inside = np.zeros(K)
    i, j = tree.query(shapely.points(x, y), predicate='within')
    i, k = np.unique(i, return_index=True)
    inside += np.bincount(g[pick[i]], minlength=K)
    house = np.full(K, -1)
    house[g[pick[i]]] = own[j[k]]
    inside /= np.maximum(np.bincount(g[pick], minlength=K), 1)
    near = np.full(K, np.inf)
    mid = shapely.box(box[:, 0], box[:, 2], box[:, 3], box[:, 5])
    i, j = tree.query(mid, predicate='dwithin', distance=1.6)
    dist = shapely.distance(poly[j], shapely.points((box[i, 0]+box[i, 3])/2, (box[i, 2]+box[i, 5])/2))
    np.minimum.at(near, i, shapely.distance(poly[j], mid[i]))
    o = np.argsort(-dist)
    m = house[i[o]] < 0
    house[i[o][m]] = own[j[o][m]]
    shell = c['shell']
    m = G[shell[:, 0].astype(int)] >= 0
    shell = shell[m]
    gs = G[shell[:, 0].astype(int)]
    on_shell = np.bincount(gs, shell[:, 2]*z['area'][shell[:, 0].astype(int)], K)/np.maximum(np.bincount(g, area, K), 1e-9)
    touch = np.bincount(gs, minlength=K)
    u, what = c['below'].T
    m = G[u] >= 0
    floor = np.bincount(G[u[m]], what[m] < -1, K)
    loose_foot = np.bincount(G[u[m]], minlength=K)
    floor = floor/np.maximum(count, 1)

    # What the group is, by its names and by the area under each
    share = lambda f: np.bincount(g, area*np.array([bool(f(n)) for n in names])[ob], K)/np.maximum(np.bincount(g, area, K), 1e-9)
    water = np.bincount(g, d['nat'][p] == 2, K) > 0
    stone = np.bincount(g, area*(d['nat'][p] == 3), K)/np.maximum(np.bincount(g, area, K), 1e-9)
    stairs, deck, fence = share(STAIRS.search), share(DECK.search), share(lambda n: FENCE.search(n) or re.search(r'posts|hoarding|\| (Exeter|Lower Mall|Gateway North|Emblem and Editions) (Works|Details)', n, re.I))
    home = share(HOUSE.search)
    named = np.zeros(K, 'i4'); np.maximum.at(named, g, d['set'][p])
    one = np.zeros(K, 'i4'); np.maximum.at(one, g, d['one'][p])

    # Levels: tops of stone pieces with a part to walk on, in steps of 8 to 22 cm one over the other
    m = (z['up'][p] > .02) & (d['nat'][p] == 3) & (hi[:, 1]-lo[:, 1] < .5)
    key = np.unique(np.c_[g[m], np.rint(hi[m, 1]/.04).astype('i8')], axis=0)
    gap = np.diff(key[:, 1])*.04
    rise = (np.diff(key[:, 0]) == 0) & (gap > .07) & (gap < .23)
    levels = np.bincount(key[1:][rise, 0], minlength=K)

    # Doors: a floor of the group ends at the sill
    D = json.loads((Path(LOCAL['data'])/'doors'/'doors.json').read_text(encoding='utf8'))
    D = [r for r in (D if isinstance(D, list) else D['doors']) if r.get('threshold') is not None]
    dx, dz, dy = (np.array([float(r[k]) for r in D]) for k in ('x', 'z', 'threshold'))
    ox, oz = (np.array([float(r[k]) for r in D]) for k in ('out_x', 'out_z'))
    dx, dz = dx+.5*ox, dz+.5*oz
    m = np.flatnonzero((d['nat'][p] == 3) & (z['up'][p] > .1))
    t = shapely.STRtree(shapely.points(dx, dz))
    i, j = t.query(shapely.box(lo[m, 0]-.3, lo[m, 2]-.3, hi[m, 0]+.3, hi[m, 2]+.3), predicate='intersects')
    ok = (hi[m[i], 1] > dy[j]-.25) & (hi[m[i], 1] < dy[j]+.08)
    doors = collections.defaultdict(set)
    for a, e in zip(g[m[i[ok]]].tolist(), j[ok].tolist()):
        doors[a].add(D[e]['door'])
    door = np.zeros(K, bool)
    door[list(doors)] = True

    # ---- The decision
    follow, why = np.full(K, 'stand', object), np.full(K, '', object)
    def put(m, f, reason):
        m = m & (why == '')
        follow[m], why[m] = f, reason
    grounded = f0 < CLOSE
    even = np.nan_to_num(rng, nan=0) <= .05
    put(named > 0, 'set', 'set by name')
    # The moving cloth of the flag on Crescent Road hangs at a height typed in the sources (typed.py)
    flag = np.zeros(K, bool)
    flag[g[(names[ob] == 'Crescent | Flag and plinth') & (np.abs(lo[:, 0]+172.8) < 6) & (np.abs(lo[:, 2]+230.3) < 6)]] = True
    put(flag, 'set', 'height typed in the sources')
    put(f1 < -.3, 'building', 'below the ground')
    put(~grounded & (feet == 0) & ((floor > .3) | (inside > .5)), 'building', 'on a floor or roof')
    put(~grounded & (on_shell > .02), 'building', 'hangs on a building')
    put(~grounded & (near < 1.6) & (touch > 0), 'building', 'hangs on a building')
    put(water, 'set', 'water')
    put((home > .4) & ((touch > 0) | (near < 1.6) | (size > 6)), 'building', 'front, porch or steps of a building')
    put(door & (stone > .3) & (size < 40), 'building', 'leads to a door')
    put(~grounded & (feet == 0) & (near < 1.0), 'building', 'over the ground beside a building')
    put(~grounded & (feet == 0), 'drape', 'over the ground, nothing found that carries it')
    rows = (stairs > .15) & (stone > .2) | (levels >= 3) & (stone > .3) | (deck > .3)
    put(even, 'stand', 'even change')
    # An oak well stands like a pot, as in the trial
    wells = np.zeros(K, bool)
    wells[g[np.array([n.startswith('Well ') for n in names])[ob]]] = True
    put(wells & (np.nan_to_num(rng) <= .25), 'stand', 'oak well')
    put(rows, 'set', 'levels over uneven change')
    put((size < 4) | (np.nan_to_num(rng) <= .10) & (stone < .5), 'stand', 'small')
    put((fence > .3) & (np.nan_to_num(s_hi, nan=0) < .3), 'drape', 'long and low, bends with the ground')
    gentle = np.nan_to_num(s_hi, nan=0) < .10
    put((stone > .5) & gentle, 'drape', 'long and low, bends with the ground')
    put(gentle, 'drape', 'row of things, bends with the ground')
    put(np.ones(K, bool), 'set', 'long over a step in the change')
    print('change from', C.source, round(time.time()-t0), 's')
    for f, r in sorted(set(zip(follow, why))):
        m = (follow == f) & (why == r)
        print('%-9s %-48s %6d groups %8d pieces, size %5.1f m, change %5.2f, range %.2f' % (f, r, m.sum(), count[m].sum(), np.median(size[m]), np.nanmedian(np.abs(c_med[m])) if np.isfinite(c_med[m]).any() else 0, np.nanmedian(rng[m]) if np.isfinite(rng[m]).any() else 0))
    np.savez(TMP/'decide.npz', follow=follow.astype('U8'), why=why.astype('U60'), box=box, size=size, foot=f0, top=f1, count=count, c_lo=c_lo, c_hi=c_hi, c_med=c_med, slope=s_hi, inside=inside, near=near, house=house,
             on_shell=on_shell, touch=touch, floor=floor, stone=stone, stairs=stairs, deck=deck, levels=levels, named=named, one=one, water=water, door=door, feet=feet)
    (TMP/'decide.json').write_text(json.dumps(dict(source=C.source, codes=codes, doors={str(k): sorted(v) for k, v in doors.items()})))


if __name__ == '__main__':
    main()
