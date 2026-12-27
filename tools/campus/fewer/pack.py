"""Puts the squares of work.py into the street tiles. Only changed files are written.

The baked light knows a corner by its number, so no light picture and no list of the light changes: corners with
light keep their order, and props/thinned.bin tells the page which numbers are gone. Leaves have no baked light.
Their corners close up in the numbers without light, and a leaf that needs a corner in a file where it had none
gets a number that another one left."""
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path

from street import *           # noqa: F401,F403
from light import Light, spread, thinned
from site25 import packed
import numpy as np


def runs(flag):
    """[how many no, how many yes, no, yes ...] up to the last yes"""
    d = np.flatnonzero(np.diff(np.r_[0, flag.astype('i1'), 0]))
    return [int(x) for x in np.diff(np.r_[0, d])]


_kept = {}
REC = np.dtype([('p', 'i4', 3), ('n', 'i1', 3), ('c', 'u1', 4)])


def _need(q):
    """which triangles find no room in file T"""
    layers, light, work, job = q
    if not _kept:
        full_speed()
        _kept.update(site=Site(layers), light=Light(light), tl=json.loads((Path(work)/'tiles.json').read_text()))
    return [one(_kept['site'], _kept['light'], _kept['tl'], *j, write=None) for j in job]


def _write(q):
    layers, light, work, job, out = q
    if not _kept:
        full_speed()
        _kept.update(site=Site(layers), light=Light(light), tl=json.loads((Path(work)/'tiles.json').read_text()))
    return [one(_kept['site'], _kept['light'], _kept['tl'], *j, write=Path(out)) for j in job]


def one(site, light, tl, T, gone, corner, key, src, shift, write=None):
    """file T: gone faces, new triangles (corner (k,3), -1 for a corner from elsewhere: place, normal, colour in src),
    key: old face after which they come, shift: corners that move"""
    path = tl[T]
    p, c, n, i = site.tile(path)
    p, c, n = p.copy(), c.copy(), n.copy()
    dead = np.zeros(len(i), bool)
    dead[gone] = True
    if dead.all() and not len(corner):
        # nothing left. The numbers of the files beside it are the names of their light, so this one stays, without a size
        dead[0], i = False, i.copy()
        i[0] = i[0, 0]
    live = i[~dead]
    used = np.zeros(len(p), bool)
    used[live.ravel()] = True
    clash = 0
    if len(shift):
        clash = int(used[shift[:, 0]].sum())
        p[shift[:, 0]], n[shift[:, 0]] = shift[:, 1:4], shift[:, 4:7]
    miss = corner < 0
    used[corner[~miss]] = True
    id = path.rsplit('/', 1)[1][:-4]
    more = site.joints(path)
    light.of(id, more)
    L = light.tile(id)
    org = original(site, path, len(p))                                       # light may be older than another tool's work
    size = len(L[0]) if L else len(p)
    assert not L or org[-1] < size, id+': the baked light was made for another file'
    dark = np.ones(size, bool)
    if L:
        dark = L[0][:, 0] < 0
    lack = np.zeros(0, int)
    u, r = np.zeros(0, REC), np.zeros(0, int)
    if miss.any():
        u, r = np.unique(src.astype(REC), return_inverse=True)
        r = r.ravel()
        room = int(dark.sum())-int((used & dark[org]).sum())
        if L and room < len(u):
            lack = np.flatnonzero(fill(miss, r).max(1) >= max(room, 0))
    if write is None:
        return T, lack, clash, len(u)
    # new corners beside the others of their leaf
    old = np.flatnonzero(used)
    hint = np.full(len(u), 2**30)
    if len(u):
        near = np.where(miss, 2**30, corner).min(1)
        first = i[np.minimum(key, len(i)-1), 0]
        np.minimum.at(hint, r, np.repeat(np.where(near == 2**30, first, near)[:, None], 3, 1)[miss])
    P, N, C = np.concatenate([p[old], u['p']]), np.concatenate([n[old], u['n']]), np.concatenate([c[old], u['c']])
    d = np.r_[dark[org[old]], np.ones(len(u), bool)]                         # without light
    place = np.r_[old*2, hint*2+1]
    num = np.empty(len(P), int)                                              # number in the light
    num[:len(old)][~d[:len(old)]] = org[old][~d[:len(old)]]
    w = np.flatnonzero(d)
    w = w[np.argsort(place[w], kind='stable')]
    num[w] = np.flatnonzero(dark)[:len(w)] if L else size+np.arange(len(w))
    o = np.argsort(num, kind='stable')
    if not L:
        o = np.argsort(place, kind='stable')
    back = np.empty(len(o), int)
    back[o] = np.arange(len(o))
    where = np.full(len(p), -1)
    where[old] = back[:len(old)]
    corner = where[np.maximum(corner, 0)]
    corner[miss] = back[len(old)+r]
    # triangles in their old order, new ones where their leaf was
    order = np.argsort(np.r_[np.flatnonzero(~dead)*2, key*2+1], kind='stable')
    tri = np.concatenate([where[live], corner])[order]
    assert tri.min() >= 0
    data = packed(P[o]/8192, C[o], N[o], tri)
    was = np.r_[old, np.full(len(u), -1)][o]                                 # which old corner each one is
    if more:
        # the distances to the joints go with their corners
        first, edges, *own = more
        far = np.zeros((len(p)+1, 4), 'u2')
        far[first:first+len(edges)] = edges
        w = np.flatnonzero((was >= first) & (was < first+len(edges)))
        a, b = (int(w[0]), int(w[-1])+1) if len(w) else (len(P), len(P))
        data = gzip.compress(with_joints(gzip.decompress(data), a, far[was[a:b]], *own), 9, mtime=0)
    f = write/'public'/path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    y = P/8192
    lo, hi = y.min(0), y.max(0)
    # every changed file has a row, the page asks for those under a new address
    if L:
        off = np.ones(size, bool)
        off[num] = False
    else:
        off = np.arange(max(size, len(P))) >= len(P)
    thin = [len(off), *(runs(off) if off.any() else [])]
    # for the lists that go by numbers and for the next tool
    t = write/'trace'/(id+'.npy')
    t.parent.mkdir(exist_ok=True)
    np.save(t, was.astype('i4'))
    return dict(tile=T, bytes=len(data), triangles=len(tri), before=len(i), empty=bool(len(tri) == 1 and (tri[0] == tri[0, 0]).all()), corners=len(P), had=len(p), thin=thin, was=was, light=L is not None,
                box=[float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2])], span=float(hi[1]-lo[1]), sha=hashlib.sha1(data).hexdigest(), fresh=len(u))


def record(now, r, c):
    """place, normal and colour of corners c of the triangles r"""
    m = np.zeros(np.shape(r), REC)
    m['p'], m['n'] = now.p[r, c], now.n[r, c]
    w = now.c[r, c]
    m['c'] = np.stack([w >> 24, w >> 16 & 255, w >> 8 & 255, w & 255], -1).astype('u1')
    return m


def elsewhere(now, lack, tile, row, corner, miss, m, at, tried):
    """a file without room (nearly all its corners have light): the triangle goes to another file of its leaf, the one
    that has most of its corners. Changes tile and corner; gives the new lists and what found no other file"""
    new, left = {}, []
    for j in lack:
        T = int(tile[j])
        tried.setdefault(int(j), set()).add(T)
        a, b = np.searchsorted(now.piece, now.piece[row[j]]+np.arange(2))
        rows = np.arange(a, b)
        files, vs = np.asarray(now.tile[a:b]).astype(int), np.asarray(now.v[a:b]).astype('i8')
        rec = record(now, rows.repeat(3), np.tile(np.arange(3), len(rows))).reshape(-1, 3)
        want = np.zeros(3, REC)
        want[miss[j]] = m[at[j]:at[j+1]]
        for c in np.flatnonzero(~miss[j]):
            want[c] = rec[(files == T)[:, None] & (vs == corner[j, c])][0]
        same = rec[:, :, None] == want
        best = None
        for F in np.unique(files):
            if F not in tried[int(j)]:
                h = same & (files == F)[:, None, None]
                n = int((~h.any((0, 1))).sum())
                if best is None or n < best[0]:
                    best = n, int(F), h
        if best is None:
            left.append(j)
            continue
        _, F, h = best
        tile[j] = F
        corner[j] = [vs[h[:, :, c]][0] if h[:, :, c].any() else -1 for c in range(3)]
        new[int(j)] = want
    if not new:
        return None
    miss2 = corner < 0
    m2 = np.zeros(int(miss2.sum()), REC)
    ch = np.zeros(len(tile), bool)
    ch[list(new)] = True
    m2[~np.repeat(ch, miss2.sum(1))] = m[~np.repeat(ch, miss.sum(1))]
    at2 = np.cumsum(np.r_[0, miss2.sum(1)])
    for j, want in new.items():
        m2[at2[j]:at2[j+1]] = want[miss2[j]]
    return miss2, m2, at2, np.array(left, int)


def fill(miss, v):
    out = np.zeros(miss.shape, int)
    out[miss] = v
    return out


def original(site, path, n):
    """numbers that the corners of a file have in the light"""
    if not hasattr(site, 'thin'):
        site.thin = thinned(site)
    t = site.thin.get(path.rsplit('/', 1)[1][:-4])
    return np.flatnonzero(~spread(t[1:], t[0])) if t else np.arange(n)


def gather(work, folder):
    from see import Now
    now = Now(work)
    G, A = [], []
    M, H = [], []
    for k in range(len(now.block)):
        f = Path(folder)/f'{k}.npz'
        if not f.exists():
            continue
        r = np.load(f)
        G.append(r['gone'])
        A.append((r['tile'], r['corner'], r['row']))
        M.append(r['move'])
        H.append(r['shift'])
    return now, np.concatenate(G), [np.concatenate(x) for x in zip(*A)], np.concatenate(M), np.concatenate(H)


def make(layers, light, work, folder, out, jobs=4):
    work, out, S = Path(work), Path(out), Site(layers)
    now, gone, (tile, corner, row), move, shift = gather(work, folder)
    tl = S.tiles()
    assert [f['path'] for f in tl] == now.tiles, 'gather.py was run on another state of the tiles'
    miss = corner < 0
    assert miss.sum() == len(move)
    m = record(now, move['row'].astype(int), move['c'].astype(int))
    piece = now.piece
    gflag = np.zeros(len(piece), bool)
    gflag[gone] = True
    keep = np.ones(len(tile), bool)
    of_miss = np.cumsum(np.r_[0, miss.sum(1)])
    tried = {}

    def jobs_of():
        g = np.flatnonzero(gflag)
        gt = now.tile[g]
        o = np.argsort(gt, kind='stable')
        g, gt = g[o], gt[o]
        k = np.flatnonzero(keep)
        k = k[np.argsort(tile[k], kind='stable')]
        kt = tile[k]
        ht = shift[:, 0]
        q = []
        for T in np.unique(np.r_[gt, kt]):
            a = g[np.searchsorted(gt, T):np.searchsorted(gt, T, 'right')]
            b = k[np.searchsorted(kt, T):np.searchsorted(kt, T, 'right')]
            z = np.concatenate([np.arange(of_miss[x], of_miss[x+1]) for x in b[miss[b].any(1)]]) if miss[b].any() else np.zeros(0, int)
            key = now.face[row[b]].astype(int)
            other = now.tile[row[b]] != T
            if other.any():
                key[other] = 2**29
            q.append((int(T), now.face[a].astype(int), corner[b], key, m[z], shift[ht == T][:, 1:] if len(shift) else shift[:0, 1:], b))
        return q
    with ProcessPoolExecutor(jobs) as e:
        for turn in range(20):
            q = jobs_of()
            need = [x for x in q if (x[2] < 0).any() or len(x[5])]
            lack, clash, fresh = [], 0, 0
            pack_ = [need[a:a+20] for a in range(0, len(need), 20)]
            for job, res in zip(pack_, e.map(_need, [(layers, light, str(work), [x[:6] for x in j]) for j in pack_])):
                for x, (T, l, cl, fr) in zip(job, res):
                    lack.append(x[6][l])
                    clash += cl
                    fresh += fr
            lack = np.concatenate(lack) if lack else np.zeros(0, int)
            print('corners in another file', fresh, 'no room for', len(lack), 'triangles; moved corners still in use', clash, flush=True)
            assert not clash
            if not len(lack):
                break
            moved = elsewhere(now, lack, tile, row, corner, miss, m, of_miss, tried)
            if moved is not None:
                miss, m, of_miss, lack = moved
            # these leaves stay as they were
            back = np.zeros(int(piece[-1])+1, bool)
            back[piece[row[lack]]] = True
            keep &= ~back[piece[row]]
            gflag &= ~back[piece]
        q.sort(key=lambda x: -len(x[2])-len(x[1]))
        thin, info = thinned(S), {}
        pack_ = [q[a:a+12] for a in range(0, len(q), 12)]
        for res in e.map(_write, [(layers, light, str(work), [x[:6] for x in j], str(out)) for j in pack_]):
            for x in res:
                info[x['tile']] = x
    np.savez(work/'packed.npz', gone=np.flatnonzero(gflag), keep=np.flatnonzero(keep))
    # ---- lists
    paving = S.json('props/paving.bin')
    for T, x in info.items():
        f = tl[T]
        id, was = f['id'], x['was']
        if id in paving:
            size, *pairs = paving[id]
            assert size == x['had'], id
            flag = spread(pairs, size)[was] & (was >= 0)
            if flag.any():
                paving[id] = [x['corners'], *runs(flag)]
            else:
                del paving[id]
        thin[id] = x['thin']
    rows, cells, heights = S.json('props/index.json'), S.json('props/cells/index.json'), S.json('props/cells/heights.json')
    less = {}
    for T, x in info.items():
        f, b = tl[T], x['box']
        less[f['row']] = less.get(f['row'], 0)+x['before']-x['triangles']
        part = cells[f['key']][f['part']] if f['part'] is not None else None
        old = part if part else rows[f['row']][3:7]
        new = [min(old[0], int(np.floor(b[0]))), min(old[1], int(np.floor(b[1]))), max(old[2], int(np.ceil(b[2]))), max(old[3], int(np.ceil(b[3])))]
        if part:
            part[:4] = new
            part[4] = x['bytes']
        rw = rows[f['row']]
        rw[3:7] = [min(rw[3], new[0]), min(rw[4], new[1]), max(rw[5], new[2]), max(rw[6], new[3])]
        if not part:
            rw[8] = x['bytes']
        if f['span'] >= 0:
            heights[f['span']] = int(np.ceil(x['span']-1e-6))
    for r, d in less.items():
        rows[r][7] -= d
    js = lambda v: json.dumps(v, separators=(',', ':')).encode()
    text = js(thin)
    h = hashlib.sha1(text)
    for T in sorted(info):
        h.update(info[T]['sha'].encode())
    put = lambda path, b: ((out/'public'/path).parent.mkdir(parents=True, exist_ok=True), (out/'public'/path).write_bytes(b))
    put('props/index.json', js(rows))
    put('props/cells/index.json', js(cells))
    put('props/cells/heights.json', js(heights))
    put('props/paving.bin', gzip.compress(js(paving), 9, mtime=0))
    put('props/thinned.bin', gzip.compress(b'{"version":"'+h.hexdigest()[:8].encode()+b'","gaps":true,"tiles":'+text+b'}', 9, mtime=0))
    old = {T: S.file(tl[T]['path']).stat().st_size for T in info}
    print('files without anything left', sum(x['empty'] for x in info.values()))
    print('%d files, triangles %d -> %d, corners %d -> %d, MB %.1f -> %.1f, thinned.bin %.0f kB' % (len(info), sum(x['before'] for x in info.values()), sum(x['triangles'] for x in info.values()),
          sum(x['had'] for x in info.values()), sum(x['corners'] for x in info.values()), sum(old.values())/1e6, sum(x['bytes'] for x in info.values())/1e6, (out/'public/props/thinned.bin').stat().st_size/1e3))
    return info


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('layers')
    a.add_argument('light')
    a.add_argument('work')
    a.add_argument('out')
    a.add_argument('--folder', default=None)
    a = a.parse_args()
    t = time.time()
    make(a.layers, a.light, a.work, a.folder or Path(a.work)/'squares', a.out)
    print(round(time.time()-t), 's')
