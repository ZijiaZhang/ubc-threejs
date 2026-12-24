"""ShoreSite.npz: what InstallShore.py needs to know from the page's files.

    python install_data.py <site public> <shore public> <height.npy> <inside.npy> <out.npz>

face_<sector>  centres (east, north) of the old terrain faces that the page closes, from
               ground/faces.json and ground/cells
trees          east, north and new height (nan = hidden) of the old trees on the strip,
               from woods/old.bin and trees/cells/trunks.bin
inside, shape  the strip at 1 m nodes, packed; row -north + 1536, column east + 1280
probe          200 points on land with the height that the new ground must have
"""
import gzip, json, os, struct, sys
import numpy as np


def planes(buf, off, n, w=4):
    c = np.frombuffer(buf, 'u1', n*w, off).reshape(w, n)
    v = c[-1].astype('u4')
    for q in c[-2::-1]:
        v = (v << np.uint32(8)) | q
    return v


def cell(path):
    """Corners, faces and source face numbers, in the order of src/terrain-codec.js."""
    b = gzip.decompress(open(path, 'rb').read())
    n, count, paint, used = struct.unpack_from('<4I', b)
    xyz = np.stack([np.bitwise_xor.accumulate(planes(b, 16+4*n*i, n)).view('f4') for i in range(3)], 1)
    s = 16+17*n
    tags = np.frombuffer(b, 'u1', count, s)
    ref = np.arange(count)-tags
    while True:
        q = ref[ref]
        if (q == ref).all():
            break
        ref = q
    w = planes(b, s+count, used)
    d = ((w >> np.uint32(1)).view('i4')) ^ -((w & np.uint32(1)).view('i4'))
    idx = np.zeros(count, 'i4')
    idx[tags == 0] = np.cumsum(d, dtype='i4')
    f, at, src = idx[ref].reshape(-1, 3), s+count+4*used, None
    if at < len(b):
        q = np.frombuffer(b, 'u1', len(b)-at, at)
        end = np.flatnonzero(q < 128)
        st = np.r_[0, end[:-1]+1]
        length, val = end-st, np.zeros(len(end), 'i8')
        for k in range(length.max()+1):
            m = length >= k
            val[m] += (q[st[m]+k].astype('i8') & 127) << (7*k)
        src = np.cumsum(val)
    return xyz, f, np.arange(len(f)) if src is None else src


def trunks(folder):
    """x, y, z of the rows of trunks.bin, which are numbered 0 to trees-1."""
    b = np.frombuffer(gzip.decompress(open(folder+'/trees/cells/trunks.bin', 'rb').read()), 'u1')
    n = len(b)//35
    b = b.reshape(35, n)
    ids = np.cumsum(sum(b[k].astype('i8') << (8*k) for k in range(4)))
    out = np.zeros((ids.max()+1, 3), 'f4')
    out[ids] = b[5:17].T.copy().view('<f4')
    return out


def main():
    site, shore, height, inside, out = sys.argv[1:6]
    H, I = np.load(height, mmap_mode='r'), np.load(inside)
    data = dict(inside=np.packbits(I), shape=np.array(I.shape))
    cuts = json.load(open(shore+'/shore/ground/faces.json'))
    faces = {}
    for name, cut in cuts.items():
        ranges = cut['ranges'] if isinstance(cut, dict) else cut
        xyz, f, src = cell(f'{site}/ground/cells/{name}.bin')
        r = np.array(ranges).reshape(-1, 2)
        k = np.searchsorted(r[:, 0], src, 'right')-1
        dead = (k >= 0) & (src < r[np.maximum(k, 0), 1])
        faces.setdefault(name.split('.')[0], []).append(xyz[f[dead]].mean(1)[:, [0, 2]]*(1, -1))
    for sector, parts in faces.items():
        data['face_'+sector] = np.concatenate(parts).astype('f4')
    trees = np.zeros((0, 3), 'f4')
    for old in json.load(open(shore+'/shore/index.json', encoding='utf-8')).get('woods', {}).get('old', []):
        rows, y = old_rows(gzip.decompress(open(shore+'/shore/'+old, 'rb').read()))
        at = trunks(site)
        keep = rows < len(at)                       # the rest are shrubs and ferns, scattered in Blender
        trees = np.concatenate((trees, np.column_stack((at[rows[keep], 0], -at[rows[keep], 2], y[keep])).astype('f4')))
    data['trees'] = trees
    rng = np.random.default_rng(11)
    r, c = np.nonzero(I & (np.asarray(H) > .3))
    pick = rng.choice(len(r), 200, replace=False)
    # Not on the rim, where the old ground carries on
    data['probe'] = np.column_stack((c[pick]-1280., 1536.-r[pick], H[r[pick], c[pick]])).astype('f4')
    np.savez_compressed(out, **data)
    print(out, os.path.getsize(out), 'bytes;', len(faces), 'sectors', sum(len(v) for k, v in data.items() if k.startswith('face_')), 'faces', len(trees), 'trees')


def old_rows(raw):
    """Row numbers and new heights (nan = hidden) of woods/old.bin, see src/shore-old-plants.js."""
    magic, n = struct.unpack_from('<2I', raw)
    assert magic == 0x314f4853, 'Not a list of old plants'
    ids = np.cumsum(planes(raw, 16, n).astype('i8')) & 0xffffffff
    to = planes(raw, 16+4*n, n, 2).astype('u2').view('i2')
    return ids, np.where(to == -32768, np.nan, to*.005)


if __name__ == '__main__':
    main()
