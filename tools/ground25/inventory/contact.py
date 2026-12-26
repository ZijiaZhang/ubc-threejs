"""Step 5: what touches what, block by block (96 m).

Every triangle of things and structures is covered with points at most 5 cm apart and sorted into cells of 5 cm.
Pieces with points in the same or in neighbouring cells touch. Rays of 7 cm from some of the points find the walls and
floors of buildings; a ray down from every loose piece finds what it lies on.
-> w/contact.npz: pairs (a, b, cells); shell (piece, building, share of its points, share of its foot); below (piece, what)
   what: -1 ground, -2 - k building k, else a piece"""
from concurrent.futures import ProcessPoolExecutor
from lib import *
import rules

STEP, BLOCK = .05, 96
KINDS = ['plant', 'vine', 'water', 'stone', 'thing']
PLANT, VINE, WATER, STONE, THING = range(5)
STEPS = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 2048, 4096, 8192])


def natures():
    names = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    return np.array([KINDS.index(rules.nature(n)) for n in names], 'u1')


def flats(z):
    """Pieces that lie on the ground like paving"""
    h = z['hi'][:, 1]-z['lo'][:, 1]
    size = (z['hi_turned']-z['lo_turned']).max(1)
    return ((h < .12) & (z['foot'] > -.15) & (z['top'] < .15)) | ((z['foot'] > -.35) & (z['top'] < .2) & (size > 3)), size


def cover(t, step):
    """Points on triangles (n,3,3), rows along the longest side: points, number of the triangle"""
    e = np.linalg.norm(t-np.roll(t, -1, 1), axis=2)            # sides 01, 12, 20
    k = e.argmax(1)
    r = np.arange(len(t))
    a, b, c = t[r, k], t[r, (k+1) % 3], t[r, (k+2) % 3]
    L = e[r, k]
    wide = 2*np.linalg.norm(np.cross(b-a, c-a), axis=1)/2/np.maximum(L, 1e-9)
    n = STEPS[np.searchsorted(STEPS, np.clip(np.ceil(L/step), 1, 8192))]
    m = STEPS[np.searchsorted(STEPS, np.clip(np.ceil(wide/step), 1, 8192))]
    P, I = [], []
    for key in np.unique(n*10000+m):
        i = np.flatnonzero(n*10000+m == key)
        u, v = np.meshgrid(np.linspace(0, 1, key//10000+1), np.linspace(0, 1, key % 10000+1))
        u, v = u.ravel()[None, :, None], v.ravel()[None, :, None]
        for q in np.array_split(i, max(1, len(i)*u.size//3000000)):
            A, B, C = a[q][:, None], b[q][:, None], c[q][:, None]
            P.append(((A*(1-u)+B*u)*(1-v)+C*v).reshape(-1, 3))
            I.append(np.repeat(q, u.size))
    return np.concatenate(P), np.concatenate(I)


def touching(key, piece):
    """Pairs of pieces with points in the same or neighbouring cells, and in how many cells.
    key: x, y, z of the cell in 12 bits each, sorted together with piece (local numbers)"""
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    u, last = key[first], np.r_[first[1:], len(key)]
    n = last-first
    N = int(piece.max())+1
    out = []
    def pairs(i, j):
        """All pairs between the lists of cells i and j"""
        # One piece alone in both cells is no pair
        m = ~((n[i] == 1) & (n[j] == 1) & (piece[first[i]] == piece[first[j]]))
        i, j = i[m], j[m]
        total = n[i]*n[j]
        r = np.repeat(np.arange(len(i)), total)
        w = np.arange(len(r))-np.repeat(np.cumsum(total)-total, total)
        a, b = piece[first[i][r]+w//n[j][r]], piece[first[j][r]+w % n[j][r]]
        k = np.minimum(a, b)*N+np.maximum(a, b)
        k, c = np.unique(k[a != b], return_counts=True)
        out.append((k, c))
    many = np.flatnonzero(n > 1)
    pairs(many, many)
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                if (a, b, c) > (0, 0, 0):
                    want = u+(a*(1 << 24)+b*(1 << 12)+c)
                    j = np.minimum(np.searchsorted(u, want), len(u)-1)
                    i = np.flatnonzero(u[j] == want)
                    pairs(i, j[i])
    k, c = (np.concatenate(q) for q in zip(*out))
    k, i = np.unique(k, return_inverse=True)
    return np.c_[k//N, k % N], np.bincount(i, c, len(k)).astype('i8')


def scene(t):
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    s = rs.EmbreeScene()
    TriangleMesh(s, t.astype('f4'))
    return s


def start():
    global FILES, SHELLS, TF, TP, Z, KIND, FLAT, SIZE, PEBBLE
    f = lists()
    FILES, SHELLS = f['props'], f['buildings']
    TF, TP = load('tri_first'), load('tri_piece3')
    Z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('object', 'lo', 'hi', 'foot', 'top', 'lo_turned', 'hi_turned')}
    KIND = natures()[Z['object']]
    FLAT, SIZE = flats(Z)
    PEBBLE = (SIZE < .35) & (Z['foot'] < .12) & (Z['hi'][:, 1]-Z['lo'][:, 1] < .35)


def boxes():
    """Real extent of the triangles of every file, from the pieces is too large; the index has it"""
    return np.array([f['box'] for f in lists()['props']])


def block(job):
    bi, bj = job
    x0, z0 = bi*BLOCK, bj*BLOCK
    B = np.array([x0-.1, z0-.1, x0+BLOCK+.1, z0+BLOCK+.1])
    o = np.array([x0, 0., z0])
    T, P = [], []
    for k, f in enumerate(FILES):
        b = f['box']
        if b[0] > B[2] or b[2] < B[0] or b[1] > B[3] or b[3] < B[1]:
            continue
        q, _, _, index = tile(site(f['path']))
        t = q[index]/8192
        m = (t[:, :, 0].min(1) < B[2]) & (t[:, :, 0].max(1) > B[0]) & (t[:, :, 2].min(1) < B[3]) & (t[:, :, 2].max(1) > B[1])
        T.append(t[m]-o); P.append(np.asarray(TP[TF[k]:TF[k+1]])[m])
    if not T or not sum(map(len, T)):
        return None
    T, P = np.concatenate(T), np.concatenate(P)
    kind, flat = KIND[P], FLAT[P]
    shell, own = [], []
    for k, f in enumerate(SHELLS):
        b = f['box']
        if b[0]-.5 > B[2] or b[2]+.5 < B[0] or b[1]-.5 > B[3] or b[3]+.5 < B[1]:
            continue
        q, _, _, index = tile(site(f['path']))
        t = q[index]/8192+np.array(f['origin'])
        m = (t[:, :, 0].min(1) < B[2]+1) & (t[:, :, 0].max(1) > B[0]-1) & (t[:, :, 2].min(1) < B[3]+1) & (t[:, :, 2].max(1) > B[1]-1)
        a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)
        shell.append(t[m & (a > 1e-9)]-o); own.append(np.full(len(shell[-1]), k))
    # Hard pieces: things (also their thin parts), structures, water
    hard = (kind == THING) & (~flat | (SIZE[P] < 1.5)) | (kind == WATER) & ~flat | (kind == STONE) & ~flat & ~PEBBLE[P]
    pairs = counts = np.empty((0, 2), 'i4'), np.empty(0, 'i4')
    touch = np.empty((0, 4))
    S = scene(np.concatenate(shell)) if shell and sum(map(len, shell)) else None
    own = np.concatenate(own) if shell else None
    if hard.any():
        # A piece of many tiny triangles needs only its corners
        t, p = T[hard], P[hard]
        X, I = cover(t, STEP)
        m = (X[:, 0] > -.1) & (X[:, 0] < BLOCK+.1) & (X[:, 2] > -.1) & (X[:, 2] < BLOCK+.1)
        X, q = X[m], p[I[m]]
        cell = np.floor(X/STEP).astype('i8')+[8, 0, 8]
        # Heights are counted from -25 m; 12 bits of 5 cm are 204 m
        cell[:, 1] = np.clip(cell[:, 1]+500, 0, 4094)
        name, q = np.unique(q, return_inverse=True)
        u, i = np.unique((cell@np.array([1 << 24, 1 << 12, 1], 'i8') << 24)+q, return_index=True)
        X, q = X[i], q[i]
        pairs = touching(u >> 24, q.astype('i8'))
        pairs = name[pairs[0]], pairs[1]
        q = name[q]
        if S is not None:
            # Up to 60 points of every piece, half of them at its foot
            rng = np.random.default_rng(1)
            low = X[:, 1] < Z['lo'][q, 1]+.05
            pick = []
            for part in (np.flatnonzero(low), np.flatnonzero(~low)):
                part = rng.permutation(part)
                s = np.argsort(q[part], kind='stable')
                part = part[s]
                a = np.unique(q[part], return_index=True)[1]
                rank = np.arange(len(part))-np.repeat(a, np.diff(np.r_[a, len(part)]))
                pick.append(part[rank < 30])
            pick = np.concatenate(pick)
            hit, foot, which = np.zeros(len(pick), bool), np.zeros(len(pick), bool), np.full(len(pick), -1)
            c, s = np.cos(np.radians(28.0028)), np.sin(np.radians(28.0028))
            for d in ((0, -1, 0), (0, 1, 0), (c, 0, s), (-c, 0, -s), (-s, 0, c), (s, 0, -c)):
                x = (X[pick]+np.array([0, .01, 0])*(d[1] == -1)).astype('f4')
                r = np.tile(np.float32(d), (len(x), 1))
                far = S.run(x, r, query='DISTANCE')
                ok = far < .07
                if d[1] == -1:
                    foot = ok & low[pick]
                if ok.any():
                    which[ok] = own[S.run(x[ok], r[ok], query='INTERSECT')]
                hit |= ok
            u, i = np.unique(q[pick], return_inverse=True)
            n = np.bincount(i)
            k = np.full(len(u), -1)
            k[i[which >= 0]] = which[which >= 0]
            touch = np.c_[u, k, np.bincount(i, hit)/n, np.bincount(i, foot)/np.maximum(np.bincount(i, low[pick]), 1)][k >= 0]
    # What lies below loose pieces, and below hard pieces whose foot is over the ground
    u, i = np.unique(P, return_inverse=True)
    n = np.bincount(i)
    c = np.stack([np.bincount(i, T[:, :, a].mean(1))/n for a in range(3)], 1)
    m = (c[:, 0] >= 0) & (c[:, 0] < BLOCK) & (c[:, 2] >= 0) & (c[:, 2] < BLOCK) & (Z['foot'][u] > .06)
    u, c = u[m], c[m]
    below = np.empty((0, 2), 'i8')
    if len(u):
        base = np.isin(kind, (STONE, THING)) & ~flat
        n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0])
        base &= np.abs(n[:, 1]) > .3*np.linalg.norm(n, axis=1)
        low = np.maximum(Z['lo'][u, 1], c[:, 1]-.6)
        x = np.c_[c[:, 0], low+.05, c[:, 2]].astype('f4')
        r = np.tile(np.float32([0, -1, 0]), (len(x), 1))
        what, best = np.full(len(u), -1, 'i8'), Z['foot'][u].astype('f8')+.05-.06      # the ground lies this far below
        if S is not None:
            far = S.run(x, r, query='DISTANCE')
            m = far < best
            what[m] = -2-own[S.run(x[m], r[m], query='INTERSECT')] if m.any() else what[m]
            best = np.minimum(best, far)
        if base.any():
            ids = P[base]
            G = scene(T[base])
            # A piece must not find itself: start below it once more when it does
            for _ in range(2):
                hit = G.run(x, r, query='INTERSECT')
                far = G.run(x, r, query='DISTANCE')
                me = (hit >= 0) & (ids[np.maximum(hit, 0)] == u)
                m = (hit >= 0) & ~me & (far < best)
                what[m] = ids[hit[m]]
                best = np.where(m, far, best)
                x[me, 1] -= far[me]+.002
                best = np.where(me, best-far-.002, best)
                if not me.any():
                    break
        below = np.c_[u, what]
    return pairs, touch, below, (bi, bj, len(T))


if __name__ == '__main__':
    t0 = time.time()
    b = boxes()
    jobs = set()
    for x0, z0, x1, z1 in b:
        for i in range(int(np.floor(x0/BLOCK)), int(np.floor(x1/BLOCK))+1):
            for j in range(int(np.floor(z0/BLOCK)), int(np.floor(z1/BLOCK))+1):
                jobs.add((i, j))
    jobs = sorted(jobs)
    print(len(jobs), 'blocks')
    if len(sys.argv) > 1:
        jobs = [(int(a), int(b)) for a, b in (v.split(',') for v in sys.argv[1:])]
    A, C, S, W = [], [], [], []
    with ProcessPoolExecutor(JOBS, initializer=start) as pool:
        for k, r in enumerate(pool.map(block, jobs)):
            if r is None:
                continue
            A.append(r[0][0]); C.append(r[0][1]); S.append(r[1]); W.append(r[2])
            if k % 60 == 0 or len(jobs) < 9:
                print(k, len(jobs), r[3], len(r[0][0]), 'pairs', len(r[1]), 'at buildings', len(r[2]), 'over the ground', round(time.time()-t0), 's', flush=True)
    p, n = np.concatenate(A), np.concatenate(C)
    u, i = np.unique((p[:, 0].astype('i8') << 32)+p[:, 1], return_inverse=True)
    u = np.c_[u >> 32, u & 0xffffffff]
    S, W = np.concatenate(S), np.concatenate(W)
    if len(sys.argv) == 1:
        np.savez(TMP/'contact.npz', pairs=u.astype('i4'), cells=np.bincount(i.ravel(), n).astype('i4'), shell=S.astype('f4'), below=W.astype('i4'))
    print(len(jobs), 'blocks', len(u), 'pairs that touch', len(S), 'pieces at buildings', len(W), 'pieces over the ground, on', (W[:, 1] >= 0).sum(), 'pieces,', (W[:, 1] < -1).sum(), 'buildings', round(time.time()-t0), 's')
