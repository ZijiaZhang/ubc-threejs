"""Everything one can stand on near a door: triangles of shells and site objects no steeper than 45 degrees, within
REACH of a door by shape or by the register.  WORK/floors.f32 (n,9), floors.u4 (source: shell or props file), floors.json"""
from base import *
from codec import Tile, load
from concurrent.futures import ProcessPoolExecutor

REACH, CELL = 9., 1.
X0, Z0, NX, NZ = -1300, -1100, 3500, 4600


def spots():
    D = json.loads((WORK/'found.json').read_text())
    P = [(d['x'], d['z']) for d in D if any(v is not None and abs(v-d['sill']) < 4 for v in d['ground'])]
    P += [(r['x'], r['z']) for r in register()]
    return np.array(P)


def mask():
    from scipy import ndimage as nd
    m = np.zeros((NZ, NX), bool)
    p = spots()
    j, i = np.floor((p[:, 1]-Z0)/CELL).astype(int), np.floor((p[:, 0]-X0)/CELL).astype(int)
    ok = (j >= 0) & (i >= 0) & (j < NZ) & (i < NX)
    m[j[ok], i[ok]] = True
    near = nd.distance_transform_edt(~m)*CELL < REACH
    # Floors under a roof (rooms.mjs writes them from covered.bin)
    c = np.fromfile(WORK/'covered.f32', '<f4').reshape(-1, 3)
    m[:] = False
    j, i = np.floor((c[:, 1]*.2+.1-Z0)/CELL).astype(int), np.floor((c[:, 0]*.2+.1-X0)/CELL).astype(int)
    ok = (j >= 0) & (i >= 0) & (j < NZ) & (i < NX)
    m[j[ok], i[ok]] = True
    return near | nd.binary_dilation(m, np.ones((5, 5), bool))


def one(job):
    path, o, box = job
    m = np.load(WORK/'mask.npy', mmap_mode='r')
    a, b, c, d = (int(v) for v in (box[0]-X0-1, box[1]-Z0-1, box[2]-X0+2, box[3]-Z0+2))
    if not m[max(b, 0):d, max(a, 0):c].any():
        return None
    t = Tile(load(path, PUBLIC).raw)
    v = (t.xyz+np.array(o))[t.index]
    n = np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0])
    s = np.linalg.norm(n, axis=1)
    keep = (np.abs(n[:, 1]) > .7*s) & (s > 1e-6)
    v = v[keep]
    lo, hi = v.min(1), v.max(1)
    # Any cell under the triangle's box: corners, middle and, for large ones, a net
    hit = np.zeros(len(v), bool)
    w = np.maximum(hi[:, 0]-lo[:, 0], hi[:, 2]-lo[:, 2])
    k = np.clip(np.ceil(w/3).astype(int), 1, 40)
    for q in np.unique(k):
        i = np.flatnonzero(k == q)
        for f in np.linspace(0, 1, q+1):
            for g in np.linspace(0, 1, q+1):
                x, z = lo[i, 0]+(hi[i, 0]-lo[i, 0])*f, lo[i, 2]+(hi[i, 2]-lo[i, 2])*g
                r, s_ = np.clip(np.floor(z-Z0).astype(int), 0, NZ-1), np.clip(np.floor(x-X0).astype(int), 0, NX-1)
                hit[i] |= m[r, s_]
    tag = t.rgba[t.index[keep][hit][:, 0], 3]
    return path, v[hit].astype('<f4').reshape(-1, 9), tag


if __name__ == '__main__':
    np.save(WORK/'mask.npy', mask())
    jobs = []
    for b in json.loads((PUBLIC/'buildings/index.json').read_text()):
        x, y, z = b['origin']
        q = b['bounds']
        jobs.append((f"buildings/{b['uid']}.bin", (x, y, z), (x+q[0], z+q[2], x+q[3], z+q[5])))
    cells = json.loads((PUBLIC/'props/cells/index.json').read_text())
    for tier, i, j, *box in json.loads((PUBLIC/'props/index.json').read_text()):
        key = f'{tier}_{i}_{j}'
        for path, q in [(f'props/{key}.bin', box)] if key not in cells else [(f'props/cells/{key}_{n}.bin', q) for n, q in enumerate(cells[key])]:
            jobs.append((path, (0, 0, 0), q[:4]))
    print(len(jobs), 'files')
    live = Below(np.fromfile(WORK/'live.f32', '<f4').reshape(-1, 3, 3), (400, 0, 900))
    names, out, src, tags = [], open(WORK/'floors.f32', 'wb'), [], []
    with ProcessPoolExecutor(JOBS) as pool:
        for r in pool.map(one, jobs, chunksize=8):
            if r is None or not len(r[1]):
                continue
            path, v, tag = r
            c = v.reshape(-1, 3, 3).mean(1)
            y, _ = live.y(c[:, 0], c[:, 2])
            # No roofs and upper floors; places without ground (cut open, or beside the campus) keep all
            k = ~(np.abs(c[:, 1]-y) > 4)
            v[k].tofile(out)
            src.append(np.full(int(k.sum()), len(names), '<u4'))
            tags.append(tag[k])
            names.append(path)
    np.concatenate(src).tofile(WORK/'floors.u4')
    np.concatenate(tags).tofile(WORK/'floors.tag')
    (WORK/'floors.json').write_text(json.dumps(names))
    print(sum(map(len, src)), 'faces to stand on in', len(names), 'files')
