"""Step 4: the pieces measured: box, box along the campus grid (28 degrees), height of foot and top over
the shown ground, area, triangles per tier, and how much the 2025 survey asks for below them (first guess).
-> w/pieces.npz, w/corner_piece.npy"""
from concurrent.futures import ProcessPoolExecutor
from lib import *

TURN = np.radians(28.0028)
LIFT = .125                            # level of the model above the survey of 2025 (trial area, open paving)


def later():
    """Pieces for the triangles older.py found no name for: joined by their corners across files"""
    d, P = np.load(TMP/'lost.npz'), load('tri_piece2', None)
    first = load('tri_first')
    t = first[d['of']]+d['tri']
    m = P[t] < 0
    t, q = t[m], d['q'][m].astype('i8')
    _, i = np.unique((q[..., 0]+2**22)*2**42+(q[..., 2]+2**22)*2**19+(q[..., 1] & 2**19-1), return_inverse=True)
    g = i.reshape(-1, 3)
    n, part = parts(np.r_[g[:, :2], g[:, 1:]], g.max()+1)
    base = len(load('piece_object'))
    P[t] = base+part[g[:, 0]]
    c = q.mean(1)/8192
    area = np.linalg.norm(np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]), axis=1)
    # Which thing it is, by place
    kind = np.full(n, 2)
    near = lambda x0, z0, x1, z1: (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 2] > z0) & (c[:, 2] < z1)
    kind[part[g[near(-225, -345, -100, -260), 0]]] = 0
    kind[part[g[near(45, -65, 55, -50), 0]]] = 1
    kind[part[g[near(224, 515, 229, 520), 0]]] = 3
    names = ['Later | Rose terrace seats', 'Later | Barber portal pendant lamps', 'Later | others', 'Later | Engineering cairn']
    print(len(t), 'triangles changed after the export,', n, 'pieces', np.bincount(kind, minlength=4), 'points', int((area == 0).sum()))
    return P, kind, names


def one(k):
    f = FILES[k]
    q, rgba, ns, index = tile(site(f['path']))
    p = TP[TF[k]:TF[k+1]]
    corner = np.full(len(q), -1, 'i4')
    corner[index.ravel()] = np.repeat(p, 3)
    # Corners that two pieces share must move alike
    w = np.argwhere(corner[index] != p[:, None])
    pairs = np.unique(np.sort(np.c_[p[w[:, 0]], corner[index[w[:, 0], w[:, 1]]]], 1), axis=0) if len(w) else np.empty((0, 2), 'i4')
    x = q/8192
    h, kind = GROUND.at(x[:, 0], x[:, 2], True)
    over = x[:, 1]-h
    d = survey(x[:, 0], x[:, 2])+LIFT-h
    t = x[index]
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    area = np.linalg.norm(n, axis=1)/2
    up = np.abs(n[:, 1])/2
    used = np.flatnonzero(corner >= 0)
    o = used[np.argsort(corner[used], kind='stable')]
    u, a = np.unique(corner[o], return_index=True)
    c, s = np.cos(TURN), np.sin(TURN)
    v = np.c_[x, c*x[:, 0]-s*x[:, 2], s*x[:, 0]+c*x[:, 2]][o]
    big = np.nan_to_num(over[o], nan=np.inf)
    small = np.nan_to_num(over[o], nan=-np.inf)
    D = d[o]
    low, high = (np.zeros(len(u), 'i8') for _ in range(2))
    # The foot: corners within 0.3 m of the lowest
    lo, hi = np.minimum.reduceat(v, a), np.maximum.reduceat(v, a)
    row = np.zeros((len(u), 23), 'f4')
    row[:, 0:5], row[:, 5:10] = lo, hi
    row[:, 10] = np.minimum.reduceat(big, a)
    row[:, 11] = np.maximum.reduceat(small, a)
    row[:, 12] = np.minimum.reduceat(np.nan_to_num(D, nan=np.inf), a)
    row[:, 13] = np.maximum.reduceat(np.nan_to_num(D, nan=-np.inf), a)
    row[:, 14] = np.add.reduceat(np.nan_to_num(D), a)
    row[:, 15] = np.add.reduceat(np.isfinite(D).astype('f4'), a)
    i = np.searchsorted(u, p)
    row[:, 16] = np.bincount(i, area, len(u))
    row[:, 17] = np.bincount(i, np.where(up > .8*area, area, 0), len(u))
    row[:, 18+f['tier']] = np.bincount(i, minlength=len(u))
    row[:, 21] = np.diff(np.r_[a, len(o)])
    row[:, 22] = np.bincount(i, np.where(up < .3*area, area, 0), len(u))
    return k, corner, pairs, u, row


def survey(x, z):
    g, x0, z0 = SURVEY
    j, i = np.floor(z-z0).astype('i8'), np.floor(x-x0).astype('i8')
    ok = (i >= 0) & (j >= 0) & (i < g.shape[1]) & (j < g.shape[0])
    out = np.full(len(x), np.nan)
    out[ok] = g[j[ok], i[ok]]
    return out


def start():
    global FILES, TP, TF, GROUND, SURVEY
    FILES, TP, TF, GROUND = lists()['props'], load('tri_piece3'), load('tri_first'), Ground()
    folder = Path(LOCAL['survey'])
    SURVEY = np.load(folder/'ground25.npy', mmap_mode='r'), -1564, -927


if __name__ == '__main__':
    t0 = time.time()
    P, kind, more = later()
    save('tri_piece3', P)
    base = load('piece_object', None)
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    names = [n for n in names if not n.startswith('Later | ')]
    of = np.r_[base, len(names)+kind].astype('i4')
    (OUT/'names.json').write_text(json.dumps(names+more, ensure_ascii=False), encoding='utf8')
    start()
    # Neighbours in space one after another, so that the ground scenes are used again
    order = sorted(range(len(FILES)), key=lambda k: (int((FILES[k]['box'][0]+4000)//256), int((FILES[k]['box'][1]+4000)//128), k))
    first = load('corner_first')
    corner = np.full(first[-1], -1, 'i4')
    N = len(of)
    R = np.zeros((N, 23), 'f4')
    R[:, [0, 1, 2, 3, 4, 10, 12]], R[:, [5, 6, 7, 8, 9, 11, 13]] = np.inf, -np.inf
    pairs = []
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for k, c, w, u, row in pool.map(one, order, chunksize=16):
            corner[first[k]:first[k+1]] = c
            pairs.append(w)
            for a in (0, 1, 2, 3, 4, 10, 12):
                R[u, a] = np.minimum(R[u, a], row[:, a])
            for a in (5, 6, 7, 8, 9, 11, 13):
                R[u, a] = np.maximum(R[u, a], row[:, a])
            R[u, 14:] += row[:, 14:]
    save('corner_piece', corner)
    pairs = np.unique(np.concatenate(pairs), axis=0)
    np.savez_compressed(TMP/'pieces.npz', object=of, lo=R[:, :3], hi=R[:, 5:8], lo_turned=R[:, 3:5], hi_turned=R[:, 8:10], foot=R[:, 10], top=R[:, 11],
             area=R[:, 16], up=R[:, 17], tiers=R[:, 18:21].astype('i4'), corners=R[:, 21].astype('i4'))
    print(N, 'pieces,', int((R[:, 21] > 0).sum()), 'in the files;', len(pairs), 'pairs share a corner; corners of no triangle', int((corner < 0).sum()), round(time.time()-t0, 1), 's')
