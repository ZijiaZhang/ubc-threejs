"""Step 14: what the beaches and the outer map hold of the campus cells, and whether the change reaches it.

public/shore/ground/faces.json lists for some cells the triangles the beach has taken over ("ranges" of triangle
numbers of the source: a cell cut from a larger one keeps them in its last bytes, see order()) with the crc32 of the unpacked cell. The page takes only the ranges; the checksum is for the test
(tools/shore/load/verify.mjs). shore/index.json holds [size, first 8 letters of sha1] of every shore file.
public/outer holds nothing of single campus cells: its edge stands on the campus rim (map.outer.npy of the map part).
-> shore.json: per cell the number of triangles taken over, crc right or not, and the largest change of map/change.npy
   at the seam (corners that a triangle taken over shares with one that is still shown, also of the next cell),
   and in the whole cell
-> shore-cut.npz: cells, first, faces: the triangles taken over as places in the triangle list of the cell file"""
import zlib
from lib import *
import codec
from decide import Change


def order(raw):
    """Source numbers of the triangles (src/terrain-codec.js), whole, as closeFaces of src/shore-ground.js gets them; without: 0, 1, 2 ..."""
    n, m, _, used = struct.unpack_from('<4I', raw)
    b = np.frombuffer(raw, 'u1', offset=16+17*n+m+4*used)
    if not len(b):
        return np.arange(m//3)
    last = np.flatnonzero(b < 128)
    first = np.r_[0, last[:-1]+1]
    shift = 7*(np.arange(len(b))-np.repeat(first, last-first+1))
    return np.cumsum(np.add.reduceat((b & 127).astype('i8') << shift, first))


def main():
    faces = jsite('shore/ground/faces.json')
    m = Path(LOCAL['data'])/'map'
    g = json.loads((m/'grid.json').read_text(encoding='utf8'))
    a = np.load(m/'change.npy', mmap_mode='r')
    def at(x, z):
        i, j = np.floor((x-g['corner'][0])/g['step']).astype('i8'), np.floor((z-g['corner'][1])/g['step']).astype('i8')
        ok = (i >= 0) & (j >= 0) & (i < a.shape[1]) & (j < a.shape[0])
        out = np.zeros(len(x))
        out[ok] = np.nan_to_num(a[j[ok], i[ok]])
        return out
    # Corners by place: 1 = of a triangle taken over, 2 = of a triangle that is shown
    cells = {}
    box = {c['name']: c['box'] for c in lists()['ground']}
    near = lambda b: any(b[0] <= box[n][2]+.1 and b[2] >= box[n][0]-.1 and b[1] <= box[n][3]+.1 and b[3] >= box[n][1]-.1 for n in faces)
    key, flag = [], []
    for name in box:
        if name not in faces and not near(box[name]):
            continue
        raw = site(f'ground/cells/{name}.bin')
        c = codec.Cell(raw)
        r = np.array(faces.get(name, {'ranges': []})['ranges'], 'i8')
        gone = np.searchsorted(r, order(raw), 'right') % 2 == 1
        u = np.zeros(c.n, 'u1')
        u[np.unique(c.index[gone])] |= 1
        u[np.unique(c.index[~gone])] |= 2
        p = np.rint(c.xyz[:, [0, 2]].astype('f8')*1000).astype('i8')
        k = (p[:, 0]+10**7)*10**8+p[:, 1]+10**7
        cells[name] = raw, c, gone, k
        key.append(k); flag.append(u)
    key, flag = np.concatenate(key), np.concatenate(flag)
    u, i = np.unique(key, return_inverse=True)
    both = np.zeros(len(u), 'u1')
    np.bitwise_or.at(both, i.ravel(), flag)
    seam = u[both == 3]
    rows, right = [], 0
    for name, q in faces.items():
        raw, c, gone, k = cells[name]
        ok = zlib.crc32(raw) == q['crc']
        right += ok
        v = np.abs(at(c.xyz[:, 0].astype('f8'), c.xyz[:, 2].astype('f8')))
        s = np.isin(k, seam)
        w = int(np.argmax(v*s))
        rows.append(dict(cell=name, faces=int(gone.sum()), of=len(gone), crc=q['crc'], crc_right=ok, seam_corners=int(s.sum()), change_at_seam=round(float((v*s).max(initial=0)), 4),
                         at=np.round(c.xyz[w].astype('f8'), 1).tolist() if (v*s).max(initial=0) > 5e-4 else None, change_in_cell=round(float(v.max(initial=0)), 3), corners_changed=int((v > 5e-4).sum())))
    cut = [np.flatnonzero(cells[n][2]) for n in faces]
    np.savez_compressed(OUT/'shore-cut.npz', cells=np.array(list(faces)), first=np.r_[0, np.cumsum([len(c) for c in cut])], faces=np.concatenate(cut).astype('u4'))
    files = jsite('shore/index.json')['files']
    (OUT/'shore.json').write_text(json.dumps(dict(cells=rows, own_files={k: files[k] for k in ('ground/base.bin', 'ground/faces.json')}), indent=0))
    print(len(rows), 'cells with triangles taken over by the beach,', sum(r['faces'] for r in rows), 'triangles; checksums right', right, '; cells the change reaches', sum(r['corners_changed'] > 0 for r in rows),
          '; cells with a change at the seam itself', sum(r['change_at_seam'] > 5e-4 for r in rows), 'largest', max(r['change_at_seam'] for r in rows))


if __name__ == '__main__':
    main()
