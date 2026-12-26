"""Checks the delivered files against the files of the site, read like the tool reads them (things.py).

no triangle lies in two groups or pieces; triangles and boxes of every group equal the corners; carriers are rigid groups"""
from concurrent.futures import ProcessPoolExecutor
from lib import *


def start():
    global T, CAR
    T = json.loads((OUT/'things.json').read_text(encoding='utf8'))
    CAR = np.frombuffer(gzip.open(OUT/'piece-carrier.bin.gz').read(), '<u2')


def one(k):
    f = T['files'][k]
    q, _, _, index = tile(site(f['path']))
    v = []
    for name, kind, at in (('corner-group.bin.gz', '<u2', 'group_at'), ('corner-piece.bin.gz', '<u4', 'piece_at')):
        with open(OUT/name, 'rb') as b:
            b.seek(f[at][0])
            v.append(np.frombuffer(gzip.decompress(b.read(f[at][1])), kind).astype('i8'))
    g, p = v
    assert len(g) == len(p) == len(q) == f['corners'], f['path']
    cut = int((g[index] != g[index[:, :1]]).any(1).sum()), int((p[index] != p[index[:, :1]]).any(1).sum())
    n = len(T['groups'])
    box = np.full((n, 6), np.inf)
    u = np.unique(g)
    for a in range(3):
        np.minimum.at(box[:, a], g, q[:, a]/8192); np.minimum.at(box[:, 3+a], g, -q[:, a]/8192)
    pg = np.unique(p*65536+g)
    return cut, u, box[u], np.bincount(g[index[:, 0]], minlength=n)[u], pg, int(((CAR[p] > 0) & (g > 1)).sum())


if __name__ == '__main__':
    t0 = time.time()
    start()
    G = T['groups']
    n = len(G)
    assert [r['id'] for r in G] == list(range(n))
    box, tri, pg, cut, both = np.full((n, 6), np.inf), np.zeros(n, 'i8'), [], np.zeros(2, int), 0
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for c, u, b, t, q, w in pool.map(one, range(len(T['files'])), chunksize=16):
            cut += c; box[u] = np.minimum(box[u], b); tri[u] += t; pg.append(q); both += w
    pg = np.unique(np.concatenate(pg))
    p = pg >> 16
    box[:, 3:] *= -1
    want = np.array([[*r['box'][:1], r['y'][0], r['box'][1], r['box'][2], r['y'][1], r['box'][3]] if r['pieces'] else [0]*6 for r in G])
    some = np.array([r['pieces'] > 0 for r in G])
    print('triangles in two groups', cut[0], 'in two pieces', cut[1], '; pieces in two groups', len(p)-len(np.unique(p)))
    print('triangles differ in', int((tri != [r['triangles'] for r in G]).sum()), 'groups; boxes off by at most', round(float(np.abs(box[some]-want[some]).max()), 4), 'm; empty numbers', int((~some).sum()))
    rigid = np.array([r['follow'] in ('stand', 'set', 'building') for r in G]+[False]*(65536-n))
    c = CAR[(CAR > 0) & (CAR < 65535)]
    print('carriers that are no rigid group', int((~rigid[c]).sum()), 'or have no pieces', int((~some[c]).sum()), '; corners of rigid groups with a carrier', both)
    print('rigid pieces', int((pg & 65535 > 1).sum()), 'loose', int((pg & 65535 == 0).sum()), 'flat', int((pg & 65535 == 1).sum()), 'largest number of pieces', int(p.max())+1, len(CAR))
    print(round(time.time()-t0), 's')
