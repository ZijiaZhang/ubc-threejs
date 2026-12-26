"""Highest place to stand on (ground, slab, step, landing, porch floor) per cell, from ground, objects and
buildings: w/stand.npy; w/shell.npy is 1 where a building carries it. Works tile by tile with 3 processes."""
from base import *
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

T = 256
TMP = W/'tiles'


def one(job):
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    name, *box = job
    win = window(box[0]+.01, box[1]+.01, box[2]-.01, box[3]-.01)
    mod = read('mod', win)
    V = np.fromfile(TMP/(name+'.f32'), 'f4').reshape(-1, 3, 3)
    K = np.fromfile(TMP/(name+'.k'), 'u1')
    for e in ('.f32', '.k'):
        (TMP/(name+e)).unlink()
    st, who = np.array(mod), np.zeros(mod.shape, 'u1')
    if not len(V):
        return name, st, who
    fin = np.isfinite(mod)
    b = mod if fin.all() else (mod[tuple(nd.distance_transform_edt(~fin, return_indices=True)[1])] if fin.any() else np.zeros_like(mod))
    o = np.array([(box[0]+box[2])/2, 0, (box[1]+box[3])/2])
    s = rs.EmbreeScene()
    TriangleMesh(s, (V-o).astype('f4'))
    X, Z = np.meshgrid(gx[win[1]]-o[0]+.013, gz[win[0]]-o[2]+.017)
    x, z, b = X.ravel().astype('f4'), Z.ravel().astype('f4'), b.ravel().astype('f8')
    H, C = np.full((len(x), 10), np.nan), np.full((len(x), 10), -1)
    act, y = np.arange(len(x)), b+5.
    for k in range(10):
        p = np.c_[x[act], y[act], z[act]].astype('f4')
        d = np.zeros_like(p)
        d[:, 1] = -1
        r = s.run(p, d, output=True)
        hy = y[act]-r['tfar']
        q = (r['primID'] >= 0) & (hy > b[act]-1.)
        a = act[q]
        H[a, k], C[a, k] = hy[q], r['primID'][q]
        y[a] = hy[q]-.004
        act = a
        if not len(act):
            break
    # From the top down: the first level with at least 1.9 m of air over it
    out, who = st.ravel().astype('f8'), who.ravel()
    ground, done, prev = fin.ravel(), np.zeros(len(x), bool), np.full(len(x), 1e9)
    for k in range(10):
        h = H[:, k]
        q = np.isfinite(h) & ~done & (prev-h > 1.9) & ((h > b-.03) | ~ground) & (h < b+4.)
        out[q] = h[q]
        who[q] = K[C[q, k]]
        done |= q
        prev = np.where(np.isfinite(h), h, prev)
    return name, out.reshape(st.shape).astype('f4'), who.reshape(st.shape)


def main():
    t = time.time()
    TMP.mkdir(exist_ok=True)
    mod = load('mod')
    n = 32
    h = np.nan_to_num(mod[:NZ//n*n, :NX//n*n], nan=-50).reshape(NZ//n, n, NX//n, n).max((1, 3))
    nd.maximum_filter(h, 3).astype('f4').tofile(TMP/'top.f32')
    (TMP/'top.json').write_text(json.dumps(dict(x0=X0, z0=Z0, nx=h.shape[1], nz=h.shape[0], step=n*S)))
    jobs = [('%d_%d' % (i, j), X0+i*T, Z0+j*T, min(X1, X0+i*T+T), min(Z1, Z0+j*T+T)) for j in range(int(np.ceil((Z1-Z0)/T))) for i in range(int(np.ceil((X1-X0)/T)))]
    jobs = [q for q in jobs if np.isfinite(mod[window(*q[1:])]).any()]
    st, who = np.array(mod), np.zeros(SHAPE, 'u1')
    with ThreadPoolExecutor(2) as read, ProcessPoolExecutor(2) as rays:
        def part(k):
            f = TMP/f'list{k}.json'
            f.write_text(json.dumps(jobs[k:k+4]))
            subprocess.run(['node', str(HERE/'things.mjs'), str(TMP), str(f)], check=True, stdout=subprocess.DEVNULL)
            return [r.result() for r in [rays.submit(one, q) for q in jobs[k:k+4]]]
        for res in read.map(part, range(0, len(jobs), 4)):
            for name, a, b in res:
                q = next(q for q in jobs if q[0] == name)
                win = window(q[1]+.01, q[2]+.01, q[3]-.01, q[4]-.01)
                st[win], who[win] = a, b
    shutil.rmtree(TMP)
    save('stand', st)
    save('shell', who)
    r = st-mod
    print(f'{time.time()-t:.0f} s; {len(jobs)} tiles; share above the ground > 3 cm %.3f > 15 cm %.3f > 1 m %.3f' % tuple(np.nanmean(r > v) for v in (.03, .15, 1.)))


if __name__ == '__main__':
    main()
