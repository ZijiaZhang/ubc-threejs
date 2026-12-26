"""Step 3: every file of props/: which piece of which named object each triangle is.

Triangles without a counterpart in the export (files changed later) hang together by their
corners across files; they get the names 'Later | <file>' until rules.py knows better.
-> w/corner_piece.npy (all files one after another, order of files.json), w/tri.npz per file is not kept;
   w/piece.npz: object, box, height over the shown ground, triangles per tier; first corner of every file"""
from concurrent.futures import ProcessPoolExecutor
from lib import *


def one(k):
    f = FILES[k]
    q, rgba, ns, index = tile(site(f['path']))
    h = hashes(q[index])
    j = np.minimum(np.searchsorted(KEYS, h), len(KEYS)-1)
    p = np.where(KEYS[j] == h, KP[j], -1).astype('i4')
    lost = np.flatnonzero(p < 0)
    return k, len(q), p, q[index[lost]].astype('i4'), index[lost].astype('i4')


def start():
    global FILES, KEYS, KP
    FILES, KEYS, KP = lists()['props'], load('keys'), load('key_piece')


if __name__ == '__main__':
    t0 = time.time()
    start()
    order = sorted(range(len(FILES)), key=lambda k: -(SITE/'public'/FILES[k]['path']).stat().st_size)
    n, P, L, Q, W = np.zeros(len(FILES), 'i8'), [None]*len(FILES), [], [], []
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for k, corners, p, q, i in pool.map(one, order, chunksize=8):
            n[k], P[k] = corners, p
            if len(q):
                L.append(np.full(len(q), k)); Q.append(q); W.append(np.flatnonzero(p < 0))
    print('read', round(time.time()-t0, 1), 's')
    tier = np.array([f['tier'] for f in FILES])
    m = np.array([len(p) for p in P])
    lost = np.array([(p < 0).sum() for p in P])
    for t in range(3):
        print('tier', t, 'files', (tier == t).sum(), 'triangles', m[tier == t].sum(), 'without a name', lost[tier == t].sum())
    print('corners', n.sum(), 'triangles', m.sum(), 'files with lost ones', (lost > 0).sum())
    save('tri_piece', np.concatenate(P)); save('tri_first', np.r_[0, np.cumsum(m)]); save('corner_first', np.r_[0, np.cumsum(n)])
    np.savez(TMP/'lost.npz', of=np.concatenate(L), tri=np.concatenate(W), q=np.concatenate(Q))
    print(round(time.time()-t0, 1), 's')
