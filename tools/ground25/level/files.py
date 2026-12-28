"""Phase 3: the changed heights into the files. Only changed files go into the overlay, all else in them stays as it is."""
import hashlib
import zlib
from along import *


def edit(text, change):
    """Replaces single numbers of a JSON text and keeps the spelling of all others. change: {path as tuple: number}
    (as in tools/ground25/rest.py)"""
    out, last, space = [], 0, ' \n\r\t'
    inside = {k[:j] for k in change for j in range(len(k))}
    decode = json.JSONDecoder().raw_decode

    def skip(i):
        while text[i] in space:
            i += 1
        return i

    def value(i, at):
        nonlocal last
        i = skip(i)
        if at in inside and text[i] in '{[':
            keyed, i, k = text[i] == '{', skip(i+1), 0
            while text[i] not in '}]':
                if keyed:
                    k, i = decode(text, i)
                    i = skip(skip(i)+1)
                i = skip(value(i, at+(k,)))
                if text[i] == ',':
                    i = skip(i+1)
                k = 0 if keyed else k+1
            return i+1
        old, end = decode(text, i)
        if at in change and change[at] != old:
            v = change[at]
            out.extend((text[last:i], str(int(v)) if v == int(v) else repr(float(v))))
            last = end
        return end

    value(0, ())
    return ''.join(out)+text[last:]


class Out:
    """The overlay: public/ and src/ with changed files only"""

    def __init__(self, folder, site):
        self.folder, self.site, self.names = Path(folder), site, {}

    def save(self, path, raw, zipped=None, sub='public'):
        """size on disk, or None if nothing changed"""
        old = self.site.file(path).read_bytes() if sub == 'public' else None
        if old is not None:
            zipped = old[:2] == b'\x1f\x8b'
            if (gzip.decompress(old) if zipped else old) == raw:
                return None
        data = gzip.compress(raw, 9, mtime=0) if zipped else bytes(raw)
        p = self.folder/sub/path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        self.names[sub+'/'+path] = len(data)
        return len(data)

    def raw(self, path):
        p = self.folder/'public'/path
        if p.is_file():
            b = p.read_bytes()
            return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
        return self.site.raw(path)


def turn(xyz, new, index, ns, flat):
    """normals after the change. flat: weight with which a corner that looks up gets the normal of the faces it has now"""
    def mean(y):
        p = np.c_[xyz[:, 0], y, xyz[:, 2]]
        n = np.cross(p[index[:, 1]]-p[index[:, 0]], p[index[:, 2]]-p[index[:, 0]])
        s = np.stack([np.bincount(index.ravel(), np.repeat(n[:, k], 3), len(xyz)) for k in range(3)], 1)
        return s/np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12)
    a, b = mean(xyz[:, 1]), mean(new)
    m = np.abs(a-b).max(1) > .002
    n = ns/127.+(b-a)*np.sign((ns*a).sum(1))[:, None]
    up = flat*(ns[:, 1] > 105)
    n = n*(1-up[:, None])+b*np.sign(b[:, 1:2]+1e-9)*up[:, None]
    n = np.rint(127*n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9))
    return np.where((m | (up > .5))[:, None], n, ns).astype('i1')


def cell_file(site, out, c, y, w, hard):
    """one ground cell: y new heights, w weight of the place"""
    raw = site.raw(c['path'])
    q = codec.Cell(raw)
    x = q.xyz.astype('f8')
    dy = np.where(np.abs(y-x[:, 1]) < 2e-4, 0, y-x[:, 1])
    if not dy.any():
        return None, None
    new = x[:, 1]+dy
    raw = q.raised(dy, turn(x, new, q.index, q.ns, w*hard))
    return out.save(c['path'], raw), zlib.crc32(raw)


def tile_file(site, out, path, dy, w):
    raw = site.raw(path)
    t = codec.Tile(raw)
    dy = np.rint(dy*8192)/8192
    if not dy.any():
        return None, None
    new = t.xyz[:, 1]+dy
    flat = np.where((t.rgba[:, 3] >> 4 & 3) == 0, w, 0)*(np.abs(dy) > 0)
    raw = t.raised(dy, turn(t.xyz, new, t.index, t.ns, np.where(flat > 0, flat, 0)*(t.ns[:, 1] > 118)))
    y = new.astype('f4').astype('f8')
    return out.save(path, raw), int(np.ceil(y.max()-y.min()))


# ---- the small things of the page (props/small/places.bin, src/small-codec.js of batch-3)
SMALL = [('kind', '<u2', 1), ('at', '<i4', 3), ('turn', '<u2', 1), ('lean', '<i2', 2), ('scale', '<u2', 3), ('paint', 'u1', 9), ('made', '<u2', 1)]


def small_at(raw):
    """(where the column with the places begins, their number)"""
    magic, n = struct.unpack_from('<II', raw)
    if magic != 0x31504d53:
        raise ValueError('not a file of small things')
    return 8+(2*n+3)//4*4, n


def small_read(site):
    try:
        raw = site.raw('props/small/places.bin')
    except FileNotFoundError:
        return None
    at, n = small_at(raw)
    return np.frombuffer(raw, '<i4', 3*n, at).reshape(-1, 3)/4096.


def small_raised(raw, dy):
    at, n = small_at(raw)
    a = np.frombuffer(raw, '<i4', 3*n, at).reshape(-1, 3).copy()
    a[:, 1] += np.rint(dy*4096).astype('i4')
    return raw[:at]+a.tobytes()+raw[at+12*n:]
