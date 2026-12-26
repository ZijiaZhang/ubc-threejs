"""Step 6: groups of pieces that move together, how they follow the ground, and what carries them.

    0 mass   loose plants, every corner follows the ground below it (or its carrier)
    1 drape  paving, kerbs, fences, long low walls: bend with the ground
    stand    one value, the change below its feet
    set      water, stairs, terraces: levels that belong together; stay unless a decision moves them
    building steps at doors, lamps on walls: stay with the building
-> w/groups.npz: group of every piece, carrier of every piece; w/rows.json: one row per group"""
import collections
import re
from lib import *
import rules
from contact import KINDS, PLANT, VINE, WATER, STONE, THING, natures, flats

# Levels designed together, known by name. These move as one or not at all
SETS = [
    (r'^Sedgewick|^Terrace \||^Lower garden|^Stair C|^Well (5254|605|725|74)( |$)|^Main Mall \| tubular', 'Sedgewick'),
    (r'^Barber (bank|court)', 'Barber court'),
    (r'^Marsh', 'Pond'),
    (r'^Buck (Fountain|detail)|^Buck \|', 'Buck Fountain'),
    (r'^Lasserre \| (Echo|Coping|Bed margins|Plaza id)', 'Echo tiers'),
]
SETS = [(re.compile(r), n) for r, n in SETS]
# Names that say: one thing
ONE = re.compile(r'^(Well \d+|Seat \d+|Flight \d+)')
# no fence although the name says so: goals, a play tower, seats under a roof, a covered ramp
NOFENCE = re.compile(r'\bgoals?\b|tower and net|memorial seats|covered ramp|bleacher', re.I)
FENCE = re.compile(r'fence|railing|guard ?rail|handrail|\brails?\b|wire|cable|\bnets?\b|netting|mesh|rope|barrier|hoarding', re.I)
KERB = re.compile(r'kerb|curb|gutter|cast edges|edging|channel|paving|pavers?\b|paved|sidewalk|walk panels|apron|hardscape|pavement|slab walks|street returns|bands|promenade|\bwalk\b|\bpaths?\b|asphalt|surface$|courses$|approach joints|crossed walks|bed and soil|bed edge', re.I)
NOKERB = re.compile(r'stair|step|flight|tread|riser|nosing|terrace|\bwalls?\b|bench|light|seat|garden|joints and runoff', re.I)
WIRE = re.compile(r'cable|wires?\b|conductors|suspension|\bspans?\b|catenary|\bropes?\b|festoon|string', re.I)
CLOSE = .12                                                        # foot on the ground up to this height


def union(n, *edges):
    e = [x for x in edges if len(x)]
    return parts(np.concatenate(e) if e else np.empty((0, 2), int), n)[1]


def chain(label, m):
    """Edges that join all pieces with the same label (m: which pieces take part)"""
    i = np.flatnonzero(m)
    i = i[np.argsort(label[i], kind='stable')]
    same = label[i[1:]] == label[i[:-1]]
    return np.c_[i[:-1][same], i[1:][same]]


def quantiles(label, value, weight, n, lo=.05, hi=.95):
    """Weighted quantiles per label"""
    ok = np.isfinite(value)
    label, value, weight = label[ok], value[ok], weight[ok]
    o = np.lexsort((value, label))
    label, value, weight = label[o], value[o], weight[o]
    c = np.cumsum(weight)
    first = np.searchsorted(label, np.arange(n))
    last = np.searchsorted(label, np.arange(n), 'right')
    a, b = np.full(n, np.nan), np.full(n, np.nan)
    some = last > first
    f, l = first[some], last[some]-1
    base = c[f]-weight[f]
    total = c[l]-base
    a[some] = value[np.minimum(np.searchsorted(c, base+lo*total), l)]
    b[some] = value[np.minimum(np.searchsorted(c, base+hi*total), l)]
    return a, b


def main():
    t0 = time.time()
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items()}
    c = dict(np.load(TMP/'contact.npz'))
    n = len(z['object'])
    ob, lo, hi, foot, top = z['object'], z['lo'], z['hi'], z['foot'].copy(), z['top']
    used = z['corners'] > 0
    nat = natures()[ob]
    flat, size = flats(z)
    free = ~np.isfinite(foot)                                      # no ground below: a roof garden, an opening
    foot[free] = 9
    kerb = np.array([bool(KERB.search(x.split(' | ', 1)[-1])) and not NOKERB.search(x.split(' | ', 1)[-1]) for x in names])[ob]
    # Kerbs and thick slabs lie on the ground like paving; short pieces also where the ground drops beside them
    flat |= (nat == STONE) & kerb & (foot > -1.2) & ((top < .3) | (top < .65) & (hi[:, 1]-lo[:, 1] < .45) & (size < 3))
    pebble = (nat == STONE) & (size < .35) & (foot < .12) & (hi[:, 1]-lo[:, 1] < .35)
    table = lambda f: np.array([f(x) for x in names])[ob]
    set_ = table(lambda x: next((i+1 for i, (r, _) in enumerate(SETS) if r.search(x)), 0))
    fence = table(lambda x: bool(FENCE.search(x)) and not NOFENCE.search(x))
    wire = table(lambda x: bool(WIRE.search(x)))
    steps = table(lambda x: bool(rules.STEPS.search(x)))
    # An oak well with its earth, plants and litter is one thing, and so is the flare of its oak
    label = lambda x: (m := ONE.search(x)) and m.group(1) or (m := re.search(r'oak flare (\d+)', x)) and 'Well '+m.group(1) or None
    one = {}
    for x in names:
        if label(x):
            one.setdefault(label(x), len(one)+1)
    one = table(lambda x: one.get(label(x), 0))
    one[set_ > 0] = 0

    # What bends or lies loose
    whole = (set_ > 0) | (one > 0)                                 # all pieces of a named set, plants and thin parts too
    flat, pebble = flat & ~whole, pebble & ~whole
    loose = used & (np.isin(nat, (PLANT, VINE))) & ~whole
    hard = used & ~loose & ~flat & ~pebble | used & flat & (nat == THING) & (size < 1.5)
    thing, stone = hard & (nat == THING), hard & (nat != THING)
    pairs, cells = c['pairs'], c['cells']
    a, b = pairs.T
    ok = hard[a] & hard[b]
    a, b, cells = a[ok], b[ok], cells[ok]
    rows = lambda m: np.c_[a[m], b[m]]
    print('hard pieces', int(hard.sum()), 'things', int(thing.sum()), 'structures', int(stone.sum()), 'contacts', len(a), round(time.time()-t0), 's', flush=True)

    # Fences and rails: the runs, by contact among themselves
    rail = thing & fence & (one == 0)
    run = union(n, rows(rail[a] & rail[b]))
    k = run.max()+1
    x0, z0, x1, z1 = (np.full(k, s*1e9) for s in (1, 1, -1, -1))
    i = np.flatnonzero(rail)
    np.minimum.at(x0, run[i], lo[i, 0]); np.minimum.at(z0, run[i], lo[i, 2]); np.maximum.at(x1, run[i], hi[i, 0]); np.maximum.at(z1, run[i], hi[i, 2])
    long_ = np.hypot(x1-x0, z1-z0)
    posts, all_ = np.bincount(run[i], foot[i] < .35, k), np.bincount(run[i], minlength=k)
    wires = np.bincount(run[i], wire[i], k) > .5*all_
    bends = (long_ > 6) & (posts > 0) | wires & (posts == 0) & (long_ > 3)
    bend = rail & bends[run]
    print('runs of fences and rails that bend', int(bends.sum()), 'pieces', int(bend.sum()))
    thing &= ~bend

    # Things by contact; structures and water by contact
    S = [chain(set_, hard & (set_ > 0)), chain(one, hard & (one > 0) & ~bend)]
    T = union(n, rows(thing[a] & thing[b] & (set_[a] == set_[b])), *S)
    W = union(n, rows(stone[a] & stone[b] & (set_[a] == set_[b])), *S)
    # What has no foot of its own goes with the thing or structure it touches most
    L = np.where(thing, T, np.where(stone, n+W, -1))
    ids, L = np.unique(L, return_inverse=True)
    L = L.ravel()
    some = np.flatnonzero(ids >= 0)
    k = len(ids)
    i = np.flatnonzero(thing | stone)
    has = np.bincount(L[i], (foot[i] < CLOSE) & (top[i] > -.6), k) > 0
    any_ = np.full(k, -1)
    any_[L[i]] = i
    free_ = np.ones(k, bool)
    rides = []
    def ride(t, s, w):
        """Group t (without a foot) goes with group s: the partner with the largest w"""
        m = ~has[t] & free_[t] & (t != s) & (any_[t] >= 0) & (any_[s] >= 0)
        t, s, w = t[m].astype('i8'), s[m].astype('i8'), w[m]
        key, j = np.unique(t*k+s, return_inverse=True)
        w = np.bincount(j.ravel(), w, len(key))
        t, s = key//k, key % k
        # Better with something that has a foot or is large
        o = np.lexsort((-w, t))
        t, s = t[o], s[o]
        keep = np.r_[True, t[1:] != t[:-1]] if len(t) else np.empty(0, bool)
        free_[t[keep]] = False
        rides.append(np.c_[any_[t[keep]], any_[s[keep]]])
        return int(keep.sum())
    m = (thing[a] | stone[a]) & (thing[b] | stone[b])
    n1 = ride(np.r_[L[a[m]], L[b[m]]], np.r_[L[b[m]], L[a[m]]], np.r_[cells[m], cells[m]].astype('f8'))
    # ... or with what a ray from it finds below
    u, what = c['below'].T
    m = (thing[u] | stone[u]) & (what >= 0)
    m[m] &= (thing | stone)[what[m]]
    m[m] &= lo[u[m], 1]-hi[what[m], 1] < .4
    n2 = ride(L[u[m]], L[what[m]], np.ones(int(m.sum())))
    # ... or with the nearest within 0.35 m
    import shapely
    q = i[~has[L[i]] & free_[L[i]] & (foot[i] < 6)]
    boxes = shapely.box(lo[i, 0], lo[i, 2], hi[i, 0], hi[i, 2])
    e, j = shapely.STRtree(boxes).query(shapely.box(lo[q, 0], lo[q, 2], hi[q, 0], hi[q, 2]), predicate='dwithin', distance=.35)
    e, j = q[e], i[j]
    far = np.maximum(np.maximum(lo[e]-hi[j], lo[j]-hi[e]), 0)
    far = np.sqrt((far.astype('f8')**2).sum(1))
    m = (far < .35) & (L[e] != L[j])
    n3 = ride(L[e[m]], L[j[m]], 1/(.01+far[m]))
    print('carried by contact', n1, 'by what is below', n2, 'by the nearest', n3)
    rides = np.concatenate(rides)
    # Water, jets and drops of one pool
    q = np.flatnonzero(used & (nat == WATER) & stone)
    w = shapely.box(lo[q, 0], lo[q, 2], hi[q, 0], hi[q, 2])
    e, j = shapely.STRtree(w).query(w, predicate='dwithin', distance=1.5)
    m = e < j
    rides = np.concatenate([rides, np.c_[q[e[m]], q[j[m]]]])
    G = union(n, chain(T, thing), chain(W, stone), rides, *S)
    G[~(thing | stone)] = -1
    u_, inv = np.unique(G, return_inverse=True)
    G = inv.ravel()-1                                              # -1: loose, flat, bending
    K = G.max()+1
    print(K, 'groups by contact;', len(rides), 'things carried by structures', round(time.time()-t0), 's', flush=True)
    np.savez_compressed(TMP/'comps.npz', G=G.astype('i4'), hard=hard, thing=thing, stone=stone, bend=bend, loose=loose, flat=flat, pebble=pebble, nat=nat, set=set_.astype('i1'), one=one.astype('i4'), steps=steps)


if __name__ == '__main__':
    main()
