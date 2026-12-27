"""Step 4: which pieces make one thing.

Things are what touches (joins.py), but a bicycle touches its stand and a pennant its lamp. So a thing that stands alone
somewhere is looked for everywhere, also inside of larger heaps, small ones first; what is left over is joined again.
<work>/units.npz: unit of every piece (-1 none), how often its form occurs exactly; what does not take part is in OUT."""
import collections
import re
import time
from live import *
import numpy as np
from joins import parts
from gather import names

# Not small things: buildings and their fittings, fences and rails of one place, building sites, paving, lettering in the road
OUT = re.compile(r'''^(HORT|Somerset|Sedgewick|Nine\ court|Stair\ C|Site|Pipe\ court|Service\ court|Farm\ fields|Retail|UB\ walk|SHED|Return\ platform|Rink\ arrival|Memorial\ return|Arrival|Bus\ Island|Flag\ Board|Barber\ (bank|wrap|east)|Buchanan\ approach|Rose\ access|SRC\ gallery|Osborne|Cecil\ arrival|Tennis\ arrival|Wesbrook\ arrival|Pool\ court|LCR|CLCK|Alpine|Beaty\ wetland|BUTO|Market\ approach\ \|\ Three|McCrae\ walk\ \|\ Cedar|Chan\ west|Scarfe\ lane\ \|\ (Cov|East)|Ladha\ approach\ \|\ (Ret|Cast)|Nest\ plaza|Shrum|VIST\ \|\ Garden|UNA|Greenway\ crops|Knoll\ \|\ (Drip|Weathered)|Central\ patio|Village\ shops\ \|\ Webber|BIOC\ \|\ (Inset|Court\ greenhouse)|Angus\ South\ \|\ Office|BuchWalk\ \|\ (Four|Soffit|Cream)|STAD\ \|\ Bench)
|curb$|[Ll]ettering|mullions|[Ff]ence|Greenhouse|handrails?$|[Rr]ails\ and\ (fixings|supports)|Brushed\ tubes|Thresholds|parking\ stalls|[Rr]oof|soffit$|Mowing|Marker\ letters''', re.X)
CYCLE = re.compile(r'bicycles$|^CEBI|^Orchard \| (Baskets|Wheelsets)|Bicycle frames')
TOL2 = np.array([.02, .008, .006, .006, .016])


def load():
    z = dict(np.load(WORK/'pieces.npz'))
    z['pairs'] = np.searchsorted(z['id'], np.load(WORK/'pairs.npy'))
    N = names()+['2025']
    z['name'] = np.array(N, object)[z['object']]
    q = np.load(INV/'w/pieces.npz')
    old = z['id'] < 10_000_000
    z['foot'] = np.zeros(len(old))
    z['foot'][old] = q['foot'][z['id'][old]]
    # pieces of a group of the inventory that belongs to a building
    F = {g['id']: g['follow'] for g in json.loads((INV/'things.json').read_text(encoding='utf8'))['groups']}
    of = np.load(INV/'w/ids.npz')['of']
    z['house'] = np.zeros(len(old), bool)
    z['house'][old] = np.array([F.get(int(i)) == 'building' for i in of[z['id'][old]]])
    return z


class Pool:
    """pieces that are still free, found by number of triangles, measures and place"""

    def __init__(self, z, free):
        from scipy.spatial import cKDTree
        self.z, self.free = z, free
        self.at = np.flatnonzero(free)
        self.tree = cKDTree(z['mid'][self.at])
        self.by = collections.defaultdict(list)
        for i in self.at:
            self.by[int(z['count'][i])].append(i)
        self.by = {k: np.array(v) for k, v in self.by.items()}

    def like(self, i):
        q = self.by.get(int(self.z['count'][i]), np.zeros(0, int))
        q = q[self.free[q]]
        return q[(np.abs(self.z['f'][q]-self.z['f'][i]) <= TOL2).all(1)]

    def near(self, p, i, r=.02):
        """the free piece like i whose middle is nearest to p, or -1"""
        q = self.at[self.tree.query_ball_point(p, r)]
        if len(q):
            q = q[self.free[q] & (self.z['count'][q] == self.z['count'][i])]
        if len(q):
            q = q[(np.abs(self.z['f'][q]-self.z['f'][i]) <= TOL2).all(1)]
        return -1 if not len(q) else int(q[np.linalg.norm(self.z['mid'][q]-p, axis=1).argmin()])


def turn(a):
    """x, z turned by a (radians, counter-clockwise seen from above, x east, z south)"""
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def find(pool, E):
    """all places where pieces lie to each other as the pieces E do; every piece is used once"""
    z = pool.z
    mid = z['mid'][E]
    freq = [len(pool.like(i)) for i in E]
    if min(freq) < 1:
        return []
    order = sorted(range(len(E)), key=lambda k: (freq[k], -z['area'][E[k]]))
    a = order[0]
    d = mid-mid[a]
    far = np.hypot(d[:, 0], d[:, 2])
    b = int(np.argmax(far-1e-4*np.array(freq)))
    alone = far[b] < .05
    out = []
    for i in pool.like(E[a]):
        if not pool.free[i]:
            continue
        if alone:
            turns = [0.]
        else:
            q = pool.like(E[b])
            v = z['mid'][q]-z['mid'][i]
            q = q[(np.abs(np.hypot(v[:, 0], v[:, 2])-far[b]) < .02) & (np.abs(v[:, 1]-d[b, 1]) < .02) & (q != i)]
            v = z['mid'][q]-z['mid'][i]
            turns = np.arctan2(-v[:, 2], v[:, 0])-np.arctan2(-d[b, 2], d[b, 0])
        for t in turns:
            p = z['mid'][i]+d@turn(t).T
            got = []
            for k in order:
                j = pool.near(p[k], E[k])
                if j < 0 or j in got:
                    break
                got.append(j)
            else:
                pool.free[got] = False
                out.append((got, float(t)))
                break
    return out


def joined(z, free, cut):
    """heaps of free pieces that touch; cut: pairs with different numbers there are not joined"""
    e = z['pairs']
    e = e[free[e].all(1) & (cut[e[:, 0]] == cut[e[:, 1]])]
    c = parts(e, len(free))
    c[~free] = -1
    return np.unique(c, return_inverse=True)[1].ravel()-(0 if free.all() else 1)


def lists(c):
    o = np.argsort(c, kind='stable')
    o = o[np.searchsorted(c[o], 0):]
    return np.split(o, np.flatnonzero(np.diff(c[o]))+1) if len(o) else []


def main():
    t0 = time.time()
    z = load()
    n = len(z['id'])
    sunk = z['sunk'] > 4
    out = np.array([bool(OUT.search(x)) for x in z['name']])
    free = ~sunk & ~out
    cut = np.array([1 if CYCLE.search(x) else 0 for x in z['name']])
    # only heaps that stand on the ground and are no part of a house
    c = joined(z, free, np.zeros(n, int))
    K = c.max()+1
    m = c >= 0
    foot = np.full(K, 9.)
    np.minimum.at(foot, c[m], np.nan_to_num(z['foot'][m], nan=9.))
    house = np.bincount(c[m], z['count'][m]*z['house'][m], K)/np.bincount(c[m], z['count'][m], K)
    free[m] &= ((foot < .25) & (house < .5))[c[m]]
    print('free pieces', int(free.sum()), 'triangles', int(z['count'][free].sum()), flush=True)
    keep = free.copy()
    unit, form = np.full(n, -1), []
    done, U = set(), 0
    for round_ in range(6):
        heaps = lists(joined(z, free, cut))
        g = collections.defaultdict(list)
        for h in heaps:
            g[tuple(sorted(z['sig'][h]))].append(h)
        size = lambda h: (z['hi'][h].max(0)-z['lo'][h].min(0))
        E = []
        for k, v in g.items():
            s = size(v[0])
            if len(v) >= (3 if round_ < 2 else 2) and k not in done and (max(s) > .45 and s[1] > .2) and max(s[0], s[2]) < 9:
                E.append((sum(z['count'][v[0]]), k, v[0]))
        E.sort(key=lambda q: q[0])
        if not E:
            break
        found = 0
        for t, k, h in E:
            done.add(k)
            if found == 0:
                P = Pool(z, free)
            if not free[h].all():
                continue
            for got, a in find(P, h):
                unit[got] = U
                form.append((k, a))
                U += 1
                found += 1
        print('round', round_, len(heaps), 'heaps', len(E), 'forms', found, 'found', 'free triangles', int(z['count'][free].sum()), round(time.time()-t0), 's', flush=True)
        if not found:
            break
    # what is left: every heap is a thing of its own
    for h in lists(joined(z, free, cut)):
        unit[h] = U
        form.append((tuple(sorted(z['sig'][h])), 0.))
        U += 1
    ids = {k: i for i, k in enumerate(dict.fromkeys(k for k, _ in form))}
    np.savez(WORK/'units.npz', unit=unit, form=np.array([ids[k] for k, _ in form]), keep=keep)
    print(U, 'units', len(ids), 'forms', round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
