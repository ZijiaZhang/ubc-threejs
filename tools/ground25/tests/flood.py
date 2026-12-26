"""The reachable ground of an area, present state against a run.
    python flood.py present [A..H]     the present state, once, kept in TESTS/present
    python flood.py A <run folder>     the same for a run, and what differs"""
import collections
import time
import warnings

import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

from lib import *

B, KEEP = 12.8, TESTS/'present'


def squares(area):
    """Squares of an area and one row around it, in an order that loads each file once"""
    z = np.load(KEEP/'blocks.npz')
    x0, z0, x1, z1 = AREAS[area] if isinstance(area, str) else area
    out = []
    for fine, q in ((1, z['near']), (0, z['plain'])):
        c = (q+.5)*B
        m = (c[:, 0] > x0-B) & (c[:, 0] < x1+B) & (c[:, 1] > z0-B) & (c[:, 1] < z1+B)
        out += [[int(a), int(b), fine] for a, b in q[m]]
    return sorted(out, key=lambda q: (q[0]//5, q[1]*(1 if q[0]//5 % 2 else -1), q[0]))


def compute(state, todo, out, jobs=JOBS):
    """Runs flood.mjs on shares of equal work; the files out.0.gz ..."""
    work = np.cumsum([4096 if q[2] else 700 for q in todo])
    part = np.minimum(jobs-1, (work/max(1, work[-1])*jobs).astype(int)) if todo else []
    run = []
    for k in range(jobs):
        job = [q for q, p in zip(todo, part) if p == k]
        Path(f'{out}.{k}.json').write_text(json.dumps(job))
        run.append(subprocess.Popen(['node', str(HERE/'flood.mjs'), str(state), f'{out}.{k}.json', f'{out}.{k}.gz'], stdin=subprocess.DEVNULL))
    if any([r.wait() for r in run]):
        raise RuntimeError('flood.mjs failed')
    for k in range(jobs):
        Path(f'{out}.{k}.json').unlink()


def walk(state, todo, out, jobs=JOBS):
    """All squares, and again those that an upper floor enters from a square of another process.
    Returns the files; a later one replaces the squares of an earlier one."""
    compute(state, todo, f'{out}.r0', jobs)
    files, got, fine = [Path(f'{out}.r0.{k}.gz') for k in range(jobs)], {}, {(i, j): f for i, j, f in todo}
    given, fresh = collections.defaultdict(list), files
    for r in range(1, 12):
        new = read(fresh)
        got.update(new)
        ask = collections.defaultdict(list)
        for (i, j), (f, cell, y, flag, (node, way, to)) in got.items():
            if not f or not len(node):
                continue
            c = cell[node]
            a, b = (c % 64).astype(int)+np.array([1, -1, 0, 0])[way], (c//64).astype(int)+np.array([0, 0, 1, -1])[way]
            for k in np.flatnonzero((a < 0) | (a > 63) | (b < 0) | (b > 63)):
                q = i+int(a[k]//64), j+int(b[k]//64)
                if fine.get(q) and q in got:
                    ask[q].append((int(a[k] % 64), int(b[k] % 64), float(to[k])))
        again = []
        for q, starts in ask.items():
            _, cell, y, _, _ = got[q]
            level = collections.defaultdict(list)
            want = {b*64+a for a, b, _ in starts}
            for c, h in zip(cell, y):
                if int(c) in want:
                    level[int(c)].append(h)
            add = [s for s in dict.fromkeys(starts) if all(abs(h-s[2]) > .05 for h in level[s[1]*64+s[0]]) and all(s[:2] != g[:2] or abs(s[2]-g[2]) > .05 for g in given[q])]
            if add:
                given[q] += add
                again.append([*q, 1, given[q]])
        if not again:
            break
        n = min(jobs, 1+len(again)//12)
        compute(state, sorted(again), f'{out}.r{r}', n)
        fresh = [Path(f'{out}.r{r}.{k}.gz') for k in range(n)]
        files += fresh
    return files


def read(files):
    """{(i, j): (fine, cell, height, flags, (node, direction, height))}"""
    out = {}
    for f in files:
        b = gzip.decompress(Path(f).read_bytes())
        n = struct.unpack_from('<I', b)[0]
        head = np.frombuffer(b, np.dtype([('i', '<i4'), ('j', '<i4'), ('fine', '<i4'), ('nodes', '<i4'), ('more', '<i4'), ('base', '<f8')]), n, 4)
        N, M = int(head['nodes'].sum()), int(head['more'].sum())
        at = 4+28*n
        arrays = []
        for t, m in (('<u2', N), ('<i2', N), ('u1', N), ('<u4', M), ('u1', M), ('<i2', M)):
            arrays.append(np.frombuffer(b, t, m, at))
            at += arrays[-1].nbytes
        cell, y, flag, node, way, to = arrays
        a = c = 0
        for h in head:
            s, e = slice(a, a+h['nodes']), slice(c, c+h['more'])
            out[int(h['i']), int(h['j'])] = (int(h['fine']), cell[s], h['base']+y[s]/1000., flag[s], (node[e], way[e], h['base']+to[e]/1000.))
            a, c = s.stop, e.stop
    return out


class Graph:
    """All places of an area with their steps. Fine and coarse squares meet on a
    common grid of 0.2 m: a coarse place answers for its 16 cells."""

    def __init__(self, blocks):
        self.keys = sorted(blocks)
        ij = np.array(self.keys)
        self.o = ij.min(0)
        self.shape = tuple((ij.max(0)-self.o+1)*64)              # x, z
        start, X, Z, Y, F, fine, src, way, to = 0, [], [], [], [], [], [], [], []
        for k in self.keys:
            f, cell, y, flag, (n, d, t) = blocks[k]
            N, s = (64, 1) if f else (16, 4)
            X.append(((k[0]-self.o[0])*64+(cell % N)*s).astype('i4'))
            Z.append(((k[1]-self.o[1])*64+(cell//N)*s).astype('i4'))
            Y.append(y)
            F.append(flag)
            fine.append(np.full(len(y), f, 'u1'))
            src.append(n.astype('i8')+start)
            way.append(d)
            to.append(t)
            start += len(y)
        self.x, self.z, self.y, self.flag, self.fine = (np.concatenate(q) for q in (X, Z, Y, F, fine))
        self.size = np.where(self.fine == 1, 1, 4)
        self._edges(np.concatenate(src), np.concatenate(way), np.concatenate(to))

    def _column(self):
        """cell of the 0.2 m grid -> its nodes, sorted; coarse nodes are listed for all their cells"""
        c = np.flatnonzero(self.fine == 0)
        xs, zs, ids = [self.x[self.fine == 1]], [self.z[self.fine == 1]], [np.flatnonzero(self.fine == 1)]
        # only the rim cells of a coarse place are ever asked for from a fine square, all 16 are simplest
        for a in range(4):
            for b in range(4):
                xs.append(self.x[c]+a)
                zs.append(self.z[c]+b)
                ids.append(c)
        k, ids = np.concatenate(xs).astype('i8')*self.shape[1]+np.concatenate(zs), np.concatenate(ids)
        o = np.lexsort((self.flag[ids] & 16 == 0, k))           # the level found first comes first
        return k[o], ids[o]

    def _edges(self, more_src, more_way, more_to):
        K, ids = self._column()
        n = len(self.x)
        first = np.r_[True, K[1:] != K[:-1]]
        self.columns, self.first_id = K[first], ids[first]
        begin = np.flatnonzero(first)
        length = np.diff(np.r_[begin, len(K)])
        special = np.zeros((4, n), bool)
        special[more_way, more_src] = True
        S, T = [], []
        self.lost_steps = 0
        for d, (a, b) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            q = np.flatnonzero(self.flag & (1 << d))
            w = more_way == d
            height = np.full(n, np.nan)
            height[more_src[w]] = more_to[w]
            # the cell just beyond the place on that side; a fine place looks one cell on, a coarse one past its edge
            s = self.size[q]
            x = np.where(a > 0, self.x[q]+s, np.where(a < 0, self.x[q]-1, self.x[q]+s//2*(s > 1)))
            z = np.where(b > 0, self.z[q]+s, np.where(b < 0, self.z[q]-1, self.z[q]+s//2*(s > 1)))
            ok = (x >= 0) & (z >= 0) & (x < self.shape[0]) & (z < self.shape[1])
            q, x, z = q[ok], x[ok], z[ok]
            k = x.astype('i8')*self.shape[1]+z
            p = np.clip(np.searchsorted(self.columns, k), 0, len(self.columns)-1)
            hit = self.columns[p] == k
            q, p = q[hit], p[hit]
            want = height[q]
            plain = np.isnan(want)
            S.append(q[plain])
            T.append(self.first_id[p[plain]])
            # another level: the nearest one of that column, within 5 cm (between a fine and a coarse square 0.4 m)
            q, p, want = q[~plain], p[~plain], want[~plain]
            best, gap = np.full(len(q), -1), np.full(len(q), np.inf)
            for m in range(int(length[p].max(initial=0))):
                e = length[p] > m
                i = ids[np.where(e, begin[p]+np.minimum(m, length[p]-1), 0)]
                g = np.where(e, np.abs(self.y[i]-want), np.inf)
                better = g < gap
                best, gap = np.where(better, i, best), np.where(better, g, gap)
            near = gap < np.where(self.fine[q] == self.fine[np.maximum(best, 0)], .05, .4)
            self.lost_steps += int((~near).sum())
            S.append(q[near])
            T.append(best[near])
        S, T = np.concatenate(S), np.concatenate(T)
        self.src, self.dst = S, T
        G = sp.csr_matrix((np.ones(len(S), 'i1'), (S, T)), (n, n))
        self.count, self.part = connected_components(G, True, 'strong')
        area = np.bincount(self.part, weights=(self.size*.2)**2, minlength=self.count)
        self.area = area

    def grid(self, mask):
        """0.2 m picture (rows z): how many of the places in mask lie one above the other"""
        g = np.zeros((self.shape[1], self.shape[0]), 'u1')
        for s in (1, 4):
            q = np.flatnonzero(mask & (self.size == s))
            for a in range(s):
                for b in range(s):
                    np.add.at(g, (self.z[q]+b, self.x[q]+a), 1)
        return g


def compare(before, after, box, log=print):
    """What a visitor could reach before and not after. before, after: Graph on the same squares"""
    A, C = before, after
    big = np.flatnonzero(A.area >= 20)
    X0, Z0 = A.o[0]*B, A.o[1]*B
    # The place after that belongs to a place before: same cell, nearest level
    ka, kc = (g.x.astype('i8')*A.shape[1]+g.z for g in (A, C))
    o = np.argsort(kc, kind='stable')
    lo, hi = np.searchsorted(kc[o], ka), np.searchsorted(kc[o], ka, 'right')
    best, gap = np.full(len(ka), -1), np.full(len(ka), np.inf)
    for m in range(int((hi-lo).max(initial=0))):
        i = o[np.minimum(lo+m, len(o)-1)]
        g = np.where(lo+m < hi, np.abs(C.y[i]-A.y), np.inf)
        best, gap = np.where(g < gap, i, best), np.minimum(g, gap)
    # Each large connected part before has a partner after: the part that holds most of it
    joined, partner = np.zeros(A.count, bool), np.zeros(C.count, bool)
    joined[big] = True
    for c in big:
        m = (A.part == c) & (best >= 0)
        if m.any():
            partner[np.argmax(np.bincount(C.part[best[m]], weights=(A.size[m]*.2)**2))] = True
    in_a, in_b = A.grid(joined[A.part]), C.grid(partner[C.part])
    x = X0+(np.arange(A.shape[0])+.5)*.2
    z = Z0+(np.arange(A.shape[1])+.5)*.2
    inside = ((z >= box[1]) & (z < box[3]))[:, None] & ((x >= box[0]) & (x < box[2]))[None]
    lost, new = (in_a > in_b) & inside, (in_b > in_a) & inside
    stand_a, stand_b = A.grid(np.ones(len(A.x), bool)), C.grid(np.ones(len(C.x), bool))
    result = dict(reachable_before_m2=float((in_a*inside).sum()*.04), reachable_after_m2=float((in_b*inside).sum()*.04), lost_m2=float(lost.sum()*.04), new_m2=float(new.sum()*.04))
    rows = lambda m: [dict(m2=round(q[0], 2), x=round(q[1], 1), z=round(q[2], 1)) for q in patches(m, .2, X0, Z0, join=0) if q[0] > .2]
    # A strip of single cells along a kerb or a wall is less than the width of a visitor: listed apart
    from scipy import ndimage as nd
    lab, n = nd.label(lost, np.ones((3, 3)))
    broad = np.zeros(n+1, bool)
    broad[np.unique(lab[nd.binary_opening(lost, np.ones((2, 2)))])] = True
    broad[0] = False
    result['lost'], result['lost_strips'], result['new'] = rows(broad[lab]), rows(lost & ~broad[lab]), rows(new)
    for r in result['lost']:
        i, j = int((r['x']-X0)/.2), int((r['z']-Z0)/.2)
        s = np.s_[max(0, j-3):j+4, max(0, i-3):i+4]
        r['cause'] = 'cut off, one can still stand there' if stand_b[s].sum() > .6*stand_a[s].sum() else 'one cannot stand there any more'
    return result, A, C


def drops(g, box):
    """Steps down of 36 to 54 cm that one cannot climb back at the same place: 0.2 m picture of their depth"""
    d = g.y[g.dst]-g.y[g.src]
    m = d < -.36
    x, z = g.o[0]*B+(g.x[g.src[m]]+.5)*.2, g.o[1]*B+(g.z[g.src[m]]+.5)*.2
    inside = (x >= box[0]) & (x < box[2]) & (z >= box[1]) & (z < box[3])
    G = np.zeros((g.shape[1], g.shape[0]), 'f4')
    np.minimum.at(G, (g.z[g.src[m][inside]], g.x[g.src[m][inside]]), d[m][inside])
    return G


def present(area):
    """Files of the present state. A box of one's own takes its squares from the eight areas."""
    if area not in EIGHT:
        b = AREAS[area] if isinstance(area, str) else area
        return [f for a in EIGHT if AREAS[a][0] < b[2]+B and AREAS[a][2] > b[0]-B and AREAS[a][1] < b[3]+B and AREAS[a][3] > b[1]-B for f in present(a)]
    done = KEEP/f'flood.{area}.json'            # written last: the files that belong to it, later ones replace earlier ones
    old = json.loads(done.read_text()) if done.exists() else None
    if not isinstance(old, list):
        files = walk('before', squares(area), KEEP/f'flood.{area}.{os.getpid()}')
        done.write_text(json.dumps([f.name for f in files]))
        for k in range(old or 0):
            (KEEP/f'flood.{area}.{k}.gz').unlink(missing_ok=True)
    return [KEEP/f for f in json.loads(done.read_text())]


def across(lost, box, run, work, log=print):
    """Places cut off near the border of the area may be reached through the next one: looks at
    them again with 100 m of ground all around. What is reached there is not lost."""
    out, seen = [], []
    for r in lost:
        x, z = r['x'], r['z']
        b = [x-100, z-100, x+100, z+100]
        if r['cause'].startswith('cut') and (b[0] < box[0] or b[1] < box[1] or b[2] > box[2] or b[3] > box[3]):
            k = next((s for s in seen if abs(s[0]-x) < 40 and abs(s[1]-z) < 40), None)
            if not k:
                k = (x, z, compare(*both(b, run, Path(work)/'across', log), b)[0]['lost'])
                seen.append(k)
            if not any(np.hypot(q['x']-x, q['z']-z) < 3+max(np.sqrt(q['m2']), np.sqrt(r['m2'])) for q in k[2]):
                log(f"flood: x {x} z {z}, {r['m2']} m2, is reached through the ground beyond the border")
                continue
        out.append(r)
    return out


def fine(todo, run):
    """Squares in open ground that get steps or a wall have to be looked at in steps of 0.2 m"""
    N = built_files(run)
    if not N:
        return todo, []
    R = np.concatenate([np.stack([t.min(1), t.max(1)], 1) for t in (prop(Site(run).raw(f[0])) for f in N) for t in [t[0][t[3]]]])
    out, more = [], []
    for i, j, f in todo:
        if not f and ((R[:, 0, 0] < (i+1)*B) & (R[:, 1, 0] > i*B) & (R[:, 0, 2] < (j+1)*B) & (R[:, 1, 2] > j*B)).any():
            f = 1
            more.append([i, j, 1])
        out.append([i, j, f])
    return out, more


def both(area, run, out, log):
    """The graphs of the present state and of the run, area a name or a box"""
    t = time.time()
    todo, more = fine(squares(area), run)
    a = read(present(area))
    if more:
        files = walk('before', more, f'{out}.b', min(JOBS, 1+len(more)//20))
        a.update(read(files))
        for f in files:
            f.unlink()
    files = walk(run, todo, out)
    log(f'flood: run walked, {time.time()-t:.0f} s')
    b = read(files)
    for f in files:
        f.unlink()
    return Graph({(i, j): a[i, j] for i, j, _ in todo}), Graph(b)


def check(area, run, work, log=print):
    from scipy import ndimage as nd
    box, t = AREAS[area], time.time()
    r, A, C = compare(*both(area, run, Path(work)/'flood', log), box)
    da, dc = drops(A, box), drops(C, box)
    r['lost'] = across(r['lost'], box, run, work, log)
    m = (dc < 0) & ~nd.binary_dilation(da < 0, np.ones((5, 5)))
    r['ledges_before'], r['ledges_after'] = int((da < 0).sum()), int((dc < 0).sum())
    r['ledges_new'] = [dict(cells=round(q[0]/.04), x=round(q[1], 1), z=round(q[2], 1), drop=round(q[4], 2)) for q in patches(m, .2, A.o[0]*B, A.o[1]*B, dc, join=3)][:40]
    r['ledges_new_cells'] = int(m.sum())
    r['steps_that_lead_nowhere'] = [A.lost_steps, C.lost_steps]     # to a level that the next square does not know: the flood would be wrong there
    r['seconds'] = round(time.time()-t)
    return r


if __name__ == '__main__':
    if sys.argv[1] == 'present':
        for a in sys.argv[2:] or EIGHT:
            t = time.time()
            present(a)
            print(a, 'present state', round(time.time()-t), 's', flush=True)
    else:
        w = TESTS/'w'
        w.mkdir(exist_ok=True)
        print(json.dumps(check(sys.argv[1], sys.argv[2], w), indent=1))
