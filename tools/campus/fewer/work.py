"""One square of 24 m after another: what is never seen goes, leaves are cut anew, stems and planters get lighter.
Writes for every square which triangles go and which come, in corners that are there already; pack.py puts that
into the files."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import time

from street import *           # noqa: F401,F403
from see import Now, Looks
from leaf import Pieces, fewer
from light import Light
from planter import Boards, board, rod, screw
import numpy as np
from scipy.spatial import cKDTree

MIXED = np.array([0x607e3200, 0x81261608, 0x9b373008, 0xa5412f08, 0x71654500], 'u4')      # src/round-crowns.js
CROWN = np.array([0x425e280a, 0x3a552808, 0x54693608], 'u4')                              # src/hedges.js
LOCAL = np.array([0x334c2600, 0x4e683200, 0x425a2608, 0x57673408, 0x717c3a08, 0x85864a08], 'u4')
LARGE = .02                                                                               # m2
_kept = {}


class Rules:
    """plants.json: numbers for all, and for single models or groups of them; between the two levels.json: how freely the
    leaves of each model may be cut, as levels.py measured it"""

    def __init__(self, file):
        r = json.loads(Path(file).read_text(encoding='utf8'))
        f = HERE/r['levels'] if r.get('levels') else None
        self.level = {}
        for q in json.loads(f.read_text(encoding='utf8')) if f and f.exists() else []:
            for m in q['models']:
                self.level.setdefault(m, {}).update({k: v for k, v in q.items() if k != 'models'})
        self.all, self.own = r['all'], [(re.compile(k), v) for k, v in r['models'].items()]

    def of(self, name):
        out = dict(self.all, **self.level.get(name, {}))
        for k, v in self.own:
            if k.search(name):
                out.update(v)
        return out


def sides(P, t, s):
    """how wide the sides of each stem are, about half its thickness: the height of its triangles; a tenth of them are
    flatter. s: triangles to look at"""
    q, l = t[s].astype('f8'), P.l[s]
    long = np.max([np.linalg.norm(q[:, i]-q[:, i-1], axis=1) for i in range(3)], 0)
    high = 2*P.area[s]/np.maximum(long, 1e-9)
    o = np.lexsort((high, l))
    k, at, n = np.unique(l[o], return_index=True, return_counts=True)
    out = np.zeros(P.n)
    out[k] = high[o][at+n//10]
    return out


class Simplifier:
    def __init__(self, folder, name):
        self.at = folder.resolve()/name
        self.job = subprocess.Popen(['node', str(HERE/'simplify.mjs')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=TOOLS.parent)

    def __call__(self, x, n, c, index, piece, error):
        """x, n, c: places, normals, colours of corners; index: triangles; piece: which piece each belongs to;
        error: how far the surface of each piece may move, in metres"""
        o = np.argsort(piece, kind='stable')
        index, piece = index[o], piece[o]
        k, first, count = np.unique(piece, return_index=True, return_counts=True)
        # corners of each piece one after another, from the middle of the piece
        nr = np.repeat(np.arange(len(k)), count)
        key = np.repeat(nr, 3)*len(x)+index.reshape(-1)
        u, at = np.unique(key, return_inverse=True)
        v, of = u % len(x), u//len(x)
        corners = np.bincount(of, minlength=len(k))
        start = np.r_[0, np.cumsum(corners)[:-1]]
        mid = np.add.reduceat(x[v], start)/corners[:, None]
        (x[v]-mid[of]).astype('<f4').tofile(f'{self.at}.p')
        np.c_[n[v], c[v]].astype('<f4').tofile(f'{self.at}.a')
        (at.reshape(-1, 3)-start[nr][:, None]).astype('<u4').tofile(f'{self.at}.i')
        np.c_[corners, count, error[k]].astype('<f8').tofile(f'{self.at}.s')
        self.job.stdin.write(f'{self.at}\n')
        self.job.stdin.flush()
        if self.job.stdout.readline() != 'done\n':
            raise RuntimeError('simplify.mjs stopped')
        return v[np.fromfile(f'{self.at}.o', '<u4').reshape(-1, 3).astype('i8')]

    def end(self):
        self.job.stdin.close()
        self.job.wait()
        for e in 'paiso':
            Path(f'{self.at}.{e}').unlink(missing_ok=True)


def start(work, light, rules):
    if not _kept:
        full_speed()
        import os
        import atexit
        now = Now(work)
        s = Simplifier(Path(work), f'job-{os.getpid()}')
        atexit.register(s.end)
        _kept.update(now=now, light=Light(light, *(json.loads((Path(work)/f).read_text()) if (Path(work)/f).exists() else None for f in ('thin.json', 'own.json'))), rules=Rules(rules), simple=s)
        L = json.loads((Path(work)/'swatches.json').read_text())
        _kept['hedge'] = np.array(sorted(L['hedge']), 'u4')
        _kept['boards'] = Boards(_kept['light'], now.tiles)
        _kept['ids'] = [t.rsplit('/', 1)[1][:-4] for t in now.tiles]


def square(k):
    now, rules, boards, light, ids = (_kept[q] for q in ('now', 'rules', 'boards', 'light', 'ids'))
    a, b = int(now.first[k]), int(now.first[k+1])
    P = Pieces(np.asarray(now.p[a:b]), np.asarray(now.n[a:b]), np.asarray(now.c[a:b]), now.piece[a:b].astype(int)-int(now.piece[a]))
    tile, v, ob = now.tile[a:b].astype(int), np.asarray(now.v[a:b]).astype('i8'), now.object[a:b][P.first[:-1]].astype(int)
    f0, t = P.first[:-1], (np.asarray(now.p[a:b])/8192).astype('f4')
    names, back = np.unique(ob, return_inverse=True)
    R = [rules.of(now.names[int(o)]) for o in names]
    per = lambda key: np.array([r[key] for r in R])[back]
    leave = per('leave').astype(bool)
    planter = np.array([now.names[int(o)].startswith('Planters | ') for o in names])[back] & ~leave
    x, z = now.corner(k)
    m = P.x.min(0), P.x.max(0)
    box = (min(x, m[0][0]) if m[0][0] > x-30 else x, min(z, m[0][2]) if m[0][2] > z-30 else z, max(x+24, m[1][0]) if m[1][0] < x+54 else x+24, max(z+24, m[1][2]) if m[1][2] < z+54 else z+24)
    other = now.around(box[0]-14, box[1]-14, box[2]+14, box[3]+14, but=(k,))
    # kinds. The page itself makes hedges out of large triangles, and round balls out of twenty in their old order
    key = np.asarray(now.c[a:b])
    sw = key[:, 0] & np.uint32(0xffffff0f)
    same = ((key & np.uint32(0xffffff0f)) == sw[:, None]).all(1)
    hedge = same & np.isin(sw, np.concatenate([_kept['hedge'], LOCAL]))
    hedged = np.bincount(P.l, hedge, P.n) > 0
    mass = np.bincount(P.l, (hedge & (P.area > .0075)) | (same & np.isin(sw, CROWN)), P.n) > 0
    ball = (P.cnt == 20) & (P.places == 12) & (P.open == 0)
    paged = ball & (hedged | np.isin(key[f0, 0], MIXED)) | mass
    lit = np.zeros(b-a, bool)
    for q in np.unique(tile):
        L = light.tile(ids[q])
        if L:
            s = tile == q
            lit[s] = (L[0][v[s]][:, :, 0] >= 0).any(1)
    # ---- what is seen
    look = Looks(now, t, other, box, seed=k+1)
    side, seen = look.share(P.l, P.n, enough=.012, side=.05)
    # a few looks can miss the strip that shows of a large triangle, so those always stay
    large = np.bincount(P.l, P.area > LARGE, P.n) > 0
    never = ~seen & ~planter & ~leave & ~large
    strict = per('hidden')                                                   # 0: nothing of this model may go
    never &= strict > 0
    # many that one hardly sees are a lot together: no side of a model may lose more of what one sees of it than `hidden`
    part = side*P.whole[:, None]
    total = np.stack([np.bincount(back, part[:, s], len(names)) for s in range(8)], 1)
    part /= np.maximum(total, 1e-12)[back]
    q = np.flatnonzero(never)
    q = q[np.lexsort((part[q].max(1), back[q]))]
    for i in np.unique(back[q]):
        w = q[back[q] == i]
        never[w[(np.cumsum(part[w], 0) > strict[w][:, None]).any(1)]] = False
    sun = np.zeros(P.n)
    u = np.flatnonzero(never)
    if len(u):
        sun = look.sun(P.l, u, P.n)
    shade = never & (sun > .3)
    out = [never & ~shade]                                                   # pieces that go
    # ---- leaves
    flat = np.zeros(P.n, bool)
    lines = P.outlines(~leave & ~planter & ~paged)
    for num, _ in lines.values():
        flat[num] = True
    cut = flat & ~out[0]
    P.outlines = lambda on: {q: (n[on[n]], V[on[n]]) for q, (n, V) in lines.items()}
    I, C, rec, src, why = fewer(P, cut, edge=per('edge'), fold=per('fold'), area=per('area'), sink=per('sink'), bend=per('bend'), tilt=per('tilt'), big=hedged, coarse=shade)
    # ---- stems and masses
    solid = ~flat & ~planter & ~leave & ~paged & ~out[0]
    s = np.flatnonzero(solid[P.l] & np.isin(P.l, np.flatnonzero(P.cnt >= 6)))
    num2, rec2, src2 = np.zeros(0, int), np.zeros((0, 3), 'i8'), np.zeros(0, int)
    # 1.5 mm would make a thread of a twig of 3 mm: a stem may lose no more than a tenth of its thickness
    may = np.minimum(per('stem'), .2*sides(P, t, s))
    s = s[may[P.l[s]] > 1e-5]
    if len(s):
        rec2 = _kept['simple'](P.x[P.rg], P.rn, P.rc, P.r[s], P.l[s], may)
        rec2 = rec2[(P.rg[rec2[:, 0]] != P.rg[rec2[:, 1]]) & (P.rg[rec2[:, 1]] != P.rg[rec2[:, 2]]) & (P.rg[rec2[:, 2]] != P.rg[rec2[:, 0]])]
        of = P.l[P.rat//3]
        num2 = of[rec2[:, 0]]
        c2 = np.bincount(num2, minlength=P.n)
        less = (c2 > 0) & (c2 < P.cnt)
        rec2, num2 = rec2[less[num2]], num2[less[num2]]
        if len(rec2):
            # the old triangle nearest to a new one gives the file it goes to
            q = np.flatnonzero(less[P.l])
            sp = lambda l, y: np.c_[l*100., y-P.x[0]]
            src2 = q[cKDTree(sp(P.l[q], P.mid[q])).query(sp(num2, P.x[P.rg[rec2]].mean(1)))[1]]
    # ---- planters
    num3, tile3, v3, p3, src3 = [], [], [], [], []
    stay = np.zeros(P.n, bool)
    count = dict(boards=0, board_kept=0, screws=0, screw_kept=0, other_kept=0)
    shift = []
    if planter.any():
        # corners that only one board uses
        g = tile.repeat(3)*2**32+v.reshape(-1)
        _, at_, inv = np.unique(g, return_index=True, return_inverse=True)
        l3 = np.repeat(P.l, 3)
        lo, hi = np.full(len(at_), 2**31), np.full(len(at_), -1)
        np.minimum.at(lo, inv.ravel(), l3)
        np.maximum.at(hi, inv.ravel(), l3)
        alone = (lo == hi)[inv.ravel()].reshape(-1, 3)
    for j in np.flatnonzero(planter):
        q = np.arange(P.first[j], P.first[j+1])
        T, N = t[q].astype('f8'), P.nn[q]/127.
        N = N/np.maximum(np.linalg.norm(N, axis=2), 1e-9)[:, :, None]
        ext = np.sort(np.ptp(T.reshape(-1, 3), axis=0))
        new = []
        if ext[2] < .03 and len(q) > 60:
            count['screws'] += 1
            for w, n, c, x_ in screw(T, N):
                i = look.rays.hit((c+x_*.0015)[None], x_[None])
                if i[0] < 0 or look.rays.far((c+x_*.0015)[None], x_[None], i)[0] > .03:
                    new.append((w, n, np.where(np.abs(n@x_).min(1) > .8, 0, -1)))
            if not new:
                continue                                                     # both ends in the wood
        elif len(q) > 44:
            count['boards'] += 1
            r = board(T, N)
            if r is None:
                r = rod(T, N)
            if r is not None and len(r[0]) < len(q):
                new.append(r)
        if not new:
            stay[j] = True
            count['other_kept'] += len(q) > 44
            continue
        w, n = np.concatenate([y[0] for y in new]), np.concatenate([y[1] for y in new])
        flat_ = np.concatenate([y[2] for y in new]) >= 0
        r = boards.corners(w, n, flat_, T, N, tile[q], v[q], alone[q])
        if r is None:
            stay[j] = True
            count['screw_kept' if ext[2] < .03 else 'board_kept'] += 1
            continue
        at, c, near, moved = r
        for (x_, y_), (p_, n_) in moved.items():
            shift.append((x_, y_, *np.rint(p_*8192).astype(int), *np.rint(n_/max(np.linalg.norm(n_), 1e-9)*127).astype(int)))
        num3.append(np.full(len(w), j))
        tile3.append(at)
        v3.append(c)
        p3.append(w)
        src3.append(q[near])
    if num3:
        num3, tile3, v3, p3, src3 = (np.concatenate(y) for y in (num3, tile3, v3, p3, src3))
    else:
        num3, tile3, v3, p3, src3 = np.zeros(0, int), np.zeros(0, int), np.zeros((0, 3), 'i8'), np.zeros((0, 3, 3)), np.zeros(0, int)
    # ---- corners of leaves and stems in their files
    num1, r1, s1 = np.concatenate([np.repeat(I, C), num2]), np.concatenate([rec, rec2]), np.concatenate([src, src2]).astype(int)
    changed = np.zeros(P.n, bool)
    changed[I] = True
    changed[num2] = True
    ro, w = np.unique(P.r.reshape(-1)*8192+np.repeat(tile, 3), return_index=True)
    vv = v.reshape(-1)[w]
    want = r1*8192+tile[s1][:, None]
    i = np.minimum(np.searchsorted(ro, want), len(ro)-1)
    corner = np.where(ro[i] == want, vv[i], -1)
    home = tile[s1]
    bad = (corner < 0).any(1)
    if bad.any() and lit.any():
        # leaves in the baked light: a corner cannot move to another file, so the triangle goes where all three are
        glow = np.bincount(P.l, lit, P.n) > 0
        y = np.flatnonzero(bad & glow[num1])
        for q in np.unique(tile):
            y = y[(corner[y] < 0).any(1)]
            if not len(y):
                break
            g = r1[y]*8192+q
            i = np.minimum(np.searchsorted(ro, g), len(ro)-1)
            z = (ro[i] == g).all(1)
            corner[y[z]], home[y[z]] = vv[i[z]], q
        lose = np.zeros(P.n, bool)
        lose[num1[y[(corner[y] < 0).any(1)]]] = True
        changed &= ~lose
        g = ~lose[num1]
        num1, r1, s1, corner, home = num1[g], r1[g], s1[g], corner[g], home[g]
    # ---- single triangles of stems and planters that nobody sees
    single = ~flat & ~leave & ~paged & ~out[0] & (strict > 0)
    old = np.flatnonzero(~out[0][P.l] & ~changed[P.l] & ~(planter & ~stay)[P.l])      # old ones that are still there
    p1 = P.x[P.rg[r1]] if len(r1) else np.zeros((0, 3, 3))
    all_ = np.concatenate([t[old], p1, p3]).astype('f4')
    owner = np.concatenate([P.l[old], num1, num3]).astype(int)
    ask = single[owner] & (np.linalg.norm(np.cross(all_[:, 1]-all_[:, 0], all_[:, 2]-all_[:, 0]), axis=1)/2 <= LARGE)
    drop = np.zeros(len(all_), bool)
    if ask.any():
        s = np.r_[np.flatnonzero(ask), np.flatnonzero(~ask)]
        n = int(ask.sum())
        look2 = Looks(now, all_[s], other, box, seed=k+7)
        unit = np.r_[np.arange(n), np.full(len(s)-n, n)]
        _, see = look2.share(unit, n+1, rounds=(4, 8, 16, 32), enough=1e-9, side=0)
        see = see[:n]
        u = np.flatnonzero(~see)
        if len(u):
            see[u[look2.sun(unit, u, n+1)[u] > .3]] = True                    # still throws a shadow
        drop[s[:n][~see]] = True
    k0, k1 = len(old), len(old)+len(num1)
    gone = np.ones(b-a, bool)
    gone[old[~drop[:k0]]] = False
    g1, g3 = ~drop[k0:k1], ~drop[k1:]
    corner, home, s1, r1, num1 = corner[g1], home[g1], s1[g1], r1[g1], num1[g1]
    T = np.concatenate([home, tile3[g3]]).astype('u2')
    V = np.concatenate([corner, v3[g3]]).astype('i4')
    S = (np.concatenate([s1, src3[g3]])+a).astype('u4')
    y = np.flatnonzero((corner < 0).any(1))
    miss = corner[y] < 0
    rr = P.rat[r1[y][miss]]                                                  # an old corner that is the same
    move = np.zeros(int(miss.sum()), [('row', 'u4'), ('c', 'u1')])
    move['row'], move['c'] = rr//3+a, rr % 3
    # ---- table: per model the triangles before and after, leaves, hidden leaves
    n_after = np.bincount(P.l, ~gone, P.n)+np.bincount(np.concatenate([num1, num3[g3]]).astype(int), minlength=P.n)
    rows = np.zeros((len(names), 9))
    for c, val in enumerate((P.cnt, n_after, np.ones(P.n), out[0], P.cnt*out[0], flat, changed & flat, P.cnt*(flat & ~changed & ~out[0]), P.cnt*(~flat))):
        rows[:, c] = np.bincount(back, val, len(names))
    shift = np.array(shift, 'i4').reshape(-1, 8)
    return dict(gone=np.flatnonzero(gone).astype('u4')+a, tile=T, corner=V, row=S, move=move, shift=shift, names=names, table=rows), count, why


def _run(q):
    k, folder, work, light, rules = q
    start(work, light, rules)
    t = time.time()
    try:
        r, count, _ = square(k)
    except Exception as e:
        import traceback
        return k, None, None, traceback.format_exc(), 0
    np.savez(Path(folder)/f'{k}.npz', **r)
    return k, r['names'], r['table'], count, time.time()-t


def run(work, light, rules, squares=None, jobs=4, folder=None):
    work = Path(work)
    folder = Path(folder or work/'squares')
    folder.mkdir(exist_ok=True)
    first = np.load(work/'blocks.npz')['first']
    ks = np.arange(len(first)-1) if squares is None else np.array(squares)
    ks = ks[np.argsort(-np.diff(first)[ks], kind='stable')]
    T, C, bad, t0 = {}, {}, [], time.time()
    jobs_ = [(int(k), str(folder), str(work), light, rules) for k in ks]
    for k in ks:
        (folder/f'{k}.npz').unlink(missing_ok=True)

    def results():
        again = []
        with ProcessPoolExecutor(jobs) as e:
            for q, r in zip(jobs_, e.map(_run, jobs_)):
                if r[1] is None:
                    again.append(q)                                          # mostly short of memory: once more, alone
                else:
                    yield r
        if again:
            with ProcessPoolExecutor(1) as e:
                yield from e.map(_run, again)

    for i, (k, names, rows, count, sec) in enumerate(results()):
        if names is None:
            bad.append(int(k))
            print('square', k, count, flush=True)
            continue
        for n, r in zip(names, rows):
            T[int(n)] = T.get(int(n), 0)+r
        for n, c in count.items():
            C[n] = C.get(n, 0)+c
        if i % 100 == 99:
            s = sum(T.values())
            print(i+1, 'squares', round(time.time()-t0), 's', int(s[0]), '->', int(s[1]), flush=True)
    return T, C, bad


if __name__ == '__main__':
    import argparse
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('work')
    a.add_argument('light', help='folder of the baked light, ubc-lightmaps/v2')
    a.add_argument('--rules', default=str(HERE/'plants.json'))
    a.add_argument('--squares', default='', help='only these, 65,166')
    a.add_argument('--folder', default=None)
    a.add_argument('--jobs', type=int, default=4)
    a = a.parse_args()
    t = time.time()
    T, C, bad = run(a.work, a.light, a.rules, [int(q) for q in a.squares.split(',')] if a.squares else None, a.jobs, a.folder)
    names = json.loads((Path(a.work)/'names.json').read_text(encoding='utf8'))
    s = sum(T.values())
    print(int(s[0]), '->', int(s[1]), C, 'not done', bad, round(time.time()-t), 's')
    if a.squares:
        for k, r in sorted(T.items(), key=lambda q: -q[1][0])[:30]:
            print('  %-46s %7d -> %7d %.2f  pieces %d hidden %.2f, leaves %d cut %d, whole leaves %d other %d' % (names[str(k)][:46], r[0], r[1], r[1]/r[0], r[2], r[3]/r[2], r[5], r[6], r[7], r[8]))
    if bad:
        raise SystemExit(1)
