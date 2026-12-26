"""Step 2: the named objects of the export cache (site.raw), one after another: key and piece of every triangle.

A piece is what hangs together by its corners inside one object. The site files carry no
names, so a triangle of a file finds its object and piece by its key (step 3).
-> w/keys.npy (sorted), w/key_piece.npy; w/piece_object.npy; names in names.json"""
from concurrent.futures import ProcessPoolExecutor
from lib import *

CACHE = Path(LOCAL['props_cache'])


def read(job):
    at, objects = job
    raw = np.memmap(CACHE/'site.raw', 'u1', 'r')
    K, P, n = [], [], []
    for name, corners, faces, tint in objects:
        q = np.rint(np.frombuffer(raw[at:at+12*corners], '<f4').reshape(-1, 3).astype('f8')*8192).astype('i8')
        f = np.frombuffer(raw[at+12*corners:at+12*corners+12*faces], '<i4').reshape(-1, 3)
        at += corners*(15 if tint else 12)+faces*23
        K.append(hashes(q[f]))
        _, i = np.unique((q[:, 0]+2**22)*2**42+(q[:, 2]+2**22)*2**19+(q[:, 1] & 2**19-1), return_inverse=True)
        g = i.ravel()[f]
        count, part = parts(np.r_[g[:, :2], g[:, 1:]], i.max()+1)
        P.append(part[g[:, 0]].astype('i4'))
        n.append(count)
    return K, P, n


if __name__ == '__main__':
    t0 = time.time()
    site_ = json.loads((CACHE/'site.json').read_text(encoding='utf8'))
    O = site_['objects']
    size = np.array([n*(15 if tint else 12)+c*23 for _, n, c, tint in O], 'i8')
    at = np.r_[0, np.cumsum(size)]
    assert at[-1] == (CACHE/'site.raw').stat().st_size
    # Jobs of about 15 MB
    cut = np.unique(np.searchsorted(at, np.arange(0, at[-1], 15e6)))
    jobs = [(int(at[a]), O[a:b]) for a, b in zip(cut, np.r_[cut[1:], len(O)])]
    K, P, n = [], [], []
    with ProcessPoolExecutor(JOBS) as pool:
        for k, p, m in pool.map(read, jobs):
            for a, b, c in zip(k, p, m):
                K.append(a); P.append(b+sum(n)); n.append(c)
    K, P = np.concatenate(K), np.concatenate(P)
    o = np.argsort(K, kind='stable')
    save('keys', K[o]); save('key_piece', P[o].astype('i4'))
    save('piece_object', np.repeat(np.arange(len(O)), n).astype('i4'))
    (OUT/'names.json').write_text(json.dumps([q[0] for q in O], ensure_ascii=False), encoding='utf8')
    same = K[o][1:] == K[o][:-1]
    print(len(O), 'objects', len(K), 'triangles', sum(n), 'pieces;', int(same.sum()), 'triangles twice;', round(time.time()-t0, 1), 's')
