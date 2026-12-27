"""Step 1: all triangles that can belong to a small thing, out of the published tiles, as one table.

<work>/small.npz: tile (row of tiles.json), face (number in it), piece (number of the inventory, 10,000,000 and more for the tiles of
2025), object (-1 there), tier; <work>/small.f32 corners (n,3,3), <work>/small.i8 their normals, <work>/small.u8 colour
and finish of the first corner."""
from concurrent.futures import ProcessPoolExecutor
import re
import struct
import time
from live import *
import numpy as np
import codec

# Things whose name sounds like paving or plants. Blanks do not count in a pattern of this kind (re.X), so names of two words are
# not found here; they come in with late.py, because the numbers in table.py hang on what this step gave.
MORE = re.compile(r'''^Field \| (Hawthorn lantern|Village Square|Brockhouse Park drinking|Walter Gage (Tallwood parking lamp|driveway exit|north verge hydrant)|Wesbrook Park)
|^West crossing \| Walk lamps|^Walk \| Planted bowl|^Theology \| Granite returns|^Hampton \| Paired terracotta|^Village Lane \| Hanging|^MUSC \| Flowering planters|^Fairview One \| Service court planters
|covers\b|\blids?\b|manhole|\bgrates?\b|gully|inlets|wheel stops|verge stops|precast stops|end markers|^WestGate \| Planters|^BRC \| Silver caps|^SHED \| Curbs and forecourt|^Village shops \| Trailing
|^Vanier edge \| Concrete table|^Scarfe lane \| Low walls|^KPWK \| (Walk|Long)|^PARC \| Circular bed|^Old Barn \| Furniture|^Parterre \| Seat walls|^BUCH \| Wheel|^S Mall \| Great|^Hampton court|^AMBS|^PHRM \| Plaza details
|^Marine walk \| Granite, iron|^TRFH \| Paver and metal|^East signs|^Toronto|^DNTY \| Cedar''', re.X)


def names():
    return json.loads((INV/'names.json').read_text(encoding='utf8'))


def wanted():
    """per piece of the inventory: does it take part"""
    N = names()
    z = np.load(INV/'w/pieces.npz')
    ob = z['object']
    c = np.load(INV/'w/comps.npz')
    more = np.array([bool(MORE.search(n)) for n in N])
    return (c['nat'] == 4) | more[ob], ob


def start(first, group):
    global FIRST, WANT, PIECE
    FIRST = first
    WANT = np.load(WORK/'want.npy', mmap_mode='r')
    PIECE = np.memmap(WORK/'corner-piece.u32', '<u4', 'r')


def one(job):
    k, f = job
    raw = read(f['path'])
    t = codec.Tile(raw)
    if f['path'] in FIRST:
        a, n = FIRST[f['path']]
        assert n == t.n, f['path']
        p = np.asarray(PIECE[a:a+n]).astype('i4')[t.index[:, 0]]
        m = np.flatnonzero(WANT[p])
        p = p[m]
    elif 950 <= f['col'] < 980:
        # the new things are numbered after all files are read
        m = np.arange(len(t.index))
        p = np.full(len(m), -1, 'i4')
    else:
        return None
    if not len(m):
        return None
    i = t.index[m]
    return k, f['tier'], m.astype('u4'), p, t.xyz[i].astype('f4'), t.ns[i], t.rgba[i[:, 0]]


def main():
    t0 = time.time()
    F = {f['path']: (f['first'], f['corners']) for f in json.loads((INV/'things.json').read_text(encoding='utf8'))['files']}
    if not (WORK/'corner-piece.u32').is_file():
        (WORK/'corner-piece.u32').write_bytes(gzip.open(INV/'corner-piece.bin.gz').read())
    want, ob = wanted()
    np.save(WORK/'want.npy', want)
    T = tiles()
    (WORK/'tiles.json').write_text(json.dumps(T))
    out, n = [], 0
    with ProcessPoolExecutor(3, initializer=start, initargs=(F, None)) as e, open(WORK/'small.f32', 'wb') as v, open(WORK/'small.i8', 'wb') as w, open(WORK/'small.u8', 'wb') as c:
        for r in e.map(one, enumerate(T), chunksize=8):
            if r is None:
                continue
            k, tier, m, p, x, q, col = r
            x.tofile(v), q.tofile(w), col.tofile(c)
            out.append((np.full(len(m), k, 'u2'), np.full(len(m), tier, 'u1'), m, p))
            n += len(m)
    file, tier, face, piece = (np.concatenate(q) for q in zip(*out))
    obj = np.where(piece >= 0, ob[np.maximum(piece, 0)], -1).astype('i2')
    (WORK/'late.json').unlink(missing_ok=True)
    np.savez(WORK/'small.npz', tile=file, tier=tier, face=face, piece=piece, object=obj)
    print(n, 'triangles', [int((tier == t).sum()) for t in range(3)], 'pieces', len(np.unique(piece)), 'of 2025', int((piece < 0).sum()), round(time.time()-t0), 's')


if __name__ == '__main__':
    main()
