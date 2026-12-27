"""Step 2: pieces (triangles that share corners) of the tiles of 2025, and which pieces touch each other (gap up to
about 3 cm). <work>/piece.npy: number of the piece per triangle; <work>/pairs.npy: pairs that touch."""
from concurrent.futures import ProcessPoolExecutor
import os
import time
from live import *
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

STEP, BLOCK, OWN = .025, 64., 10_000_000


def parts(e, n):
    return connected_components(coo_matrix((np.ones(len(e), 'i1'), (e[:, 0], e[:, 1])), (n, n)), False)[1]


def table():
    return {k: v for k, v in np.load(WORK/'small.npz').items()}


def corners():
    return np.memmap(WORK/'small.f32', '<f4', 'r').reshape(-1, 3, 3)


def cover(t, step):
    """points on triangles, at most step apart (large ones 8 cm); number of the triangle"""
    e = np.linalg.norm(t-np.roll(t, -1, 1), axis=2)
    k, r = e.argmax(1), np.arange(len(t))
    a, b, c, L = t[r, k], t[r, (k+1) % 3], t[r, (k+2) % 3], e[r, k]
    wide = np.linalg.norm(np.cross(b-a, c-a), axis=1)/np.maximum(L, 1e-9)
    step = np.where(L*wide > 1., .08, step)
    n, m = np.clip(np.ceil(L/step), 1, 400).astype(int), np.clip(np.ceil(wide/step), 1, 400).astype(int)
    P, I = [], []
    for key in np.unique(n*1000+m):
        q = np.flatnonzero(n*1000+m == key)
        u, v = np.meshgrid(np.linspace(0, 1, key//1000+1), np.linspace(0, 1, key % 1000+1))
        u, v = u.ravel()[None, :, None], v.ravel()[None, :, None]
        for s in np.array_split(q, max(1, len(q)*u.size//2000000)):
            A, B, C = a[s][:, None], b[s][:, None], c[s][:, None]
            P.append(((A*(1-u)+B*u)*(1-v)+C*v).reshape(-1, 3)), I.append(np.repeat(s, u.size))
    return np.concatenate(P), np.concatenate(I)


def touching(P, piece):
    """pairs of pieces with points in the same or neighbouring cells"""
    q = np.floor(P/STEP).astype('i8')
    q -= q.min(0)-2
    s = q.max(0)+4
    key = (q[:, 0]*s[1]+q[:, 1])*s[2]+q[:, 2]
    N = int(piece.max())+1
    u = np.unique(key*N+piece)
    key, piece = u//N, (u % N)
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    cell, last = key[first], np.r_[first[1:], len(key)]
    n = last-first
    out = []
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                if (a, b, c) < (0, 0, 0):
                    continue
                want = cell+(a*s[1]+b)*s[2]+c
                j = np.minimum(np.searchsorted(cell, want), len(cell)-1)
                i = np.flatnonzero(cell[j] == want)
                j = j[i]
                m = (n[i] > 1) | (n[j] > 1) | (piece[first[i]] != piece[first[j]])
                i, j = i[m], j[m]
                t = n[i]*n[j]
                r = np.repeat(np.arange(len(i)), t)
                w = np.arange(len(r))-np.repeat(np.cumsum(t)-t, t)
                x, y = piece[first[i][r]+w//n[j][r]], piece[first[j][r]+w % n[j][r]]
                x, y = x[x != y], y[x != y]
                out.append(np.unique(np.minimum(x, y)*N+np.maximum(x, y)))
    k = np.unique(np.concatenate(out))
    return np.c_[k//N, k % N]


def start():
    global V, P, LO, HI
    V, P = corners(), np.load(WORK/'piece.npy', mmap_mode='r')
    b = np.load(WORK/'boxes.npy', mmap_mode='r')
    LO, HI = b[:, 0], b[:, 1]


def block(job):
    x, z = job
    m = np.flatnonzero((LO[:, 0] < x+BLOCK+.1) & (HI[:, 0] > x-.1) & (LO[:, 2] < z+BLOCK+.1) & (HI[:, 2] > z-.1))
    if not len(m):
        return np.zeros((0, 2), 'i8')
    o = np.array([x, 0., z])
    pts, i = cover(np.asarray(V[m]).astype('f8')-o, STEP)
    k = (pts[:, 0] > -.1) & (pts[:, 0] < BLOCK+.1) & (pts[:, 2] > -.1) & (pts[:, 2] < BLOCK+.1)
    if not k.any():
        return np.zeros((0, 2), 'i8')
    u, q = np.unique(P[m][i[k]], return_inverse=True)
    if len(u) < 2:
        return np.zeros((0, 2), 'i8')
    return u[touching(pts[k], q.ravel().astype('i8'))]


def main():
    t0 = time.time()
    d, v = table(), corners()
    piece = d['piece'].copy()
    m = np.flatnonzero(piece < 0)
    _, w = np.unique(np.rint(v[m].reshape(-1, 3)*4096).astype('i8'), axis=0, return_inverse=True)
    w = w.reshape(-1, 3)
    piece[m] = OWN+parts(np.r_[w[:, :2], w[:, 1:]], w.max()+1)[w[:, 0]]
    np.save(WORK/'piece.npy', piece)
    np.save(WORK/'boxes.npy', np.stack([v.min(1), v.max(1)], 1))
    print('pieces of 2025', len(np.unique(piece[m])), round(time.time()-t0), 's', flush=True)
    c = v[:, 0]
    jobs = sorted({(float(x)*BLOCK, float(z)*BLOCK) for x, z in np.unique(np.floor(c[:, [0, 2]]/BLOCK).astype(int), axis=0)})
    with ProcessPoolExecutor(3, initializer=start) as e:
        out = [r for r in e.map(block, jobs, chunksize=2)]
    k = np.unique(np.concatenate(out), axis=0)
    np.save(WORK/'pairs.npy', k)
    print(len(jobs), 'blocks', len(k), 'pairs', round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
