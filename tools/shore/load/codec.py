"""Write and read the shore's files: meshes SHM1, instance rows SHI1, walking rows SHW1.

    import sys; sys.path.insert(0, '<web>/tools/shore/load'); import codec
    record = codec.mesh(position, normal, ink, index, light=None, uv=None)      one mesh as bytes
    offsets = codec.write(path, [record, ...])      gzip file of many meshes, gives [[offset, bytes], ...]
    codec.write_rows(path, x=, y=, z=, quaternion=, scale=, part=, tint=, flags=, light=)
    codec.write_walk(path, [dict(type=1, floor=0, a=(x, y, z), b=(x, y, z), r=.4, h=0), ...])
    codec.ink(rgb, material, grain=0, moss=False)      n x 4 bytes, colour as sRGB 0..255
    codec.tidy(position, normal, ink, index, ...)      weld equal corners and order them for small files

All positions are web metres: x east, y up, z south. Everything is little-endian.
"""
import gzip, math, os, struct
import numpy as np

MESH, ROWS, WALK = 0x314D4853, 0x31494853, 0x31574853
TILE = 128
MATERIALS = ('driftwood bark cut timber rubble stone concrete painted rust metal plain rope canvas grit lamp weed').split()


# ---------------------------------------------------------------- planes
def _bytes(v):
    v = np.asarray(v).astype(np.uint8)
    return np.diff(v, prepend=np.uint8(0)).astype(np.uint8).tobytes()

def _words(v):
    """u16 values as zigzag deltas, all low bytes, then all high bytes."""
    d = np.diff(np.asarray(v).astype(np.int64), prepend=0)
    d = (d + 32768) % 65536 - 32768
    z = np.where(d < 0, -2 * d - 1, 2 * d).astype(np.uint16)
    return (z & 255).astype(np.uint8).tobytes() + (z >> 8).astype(np.uint8).tobytes()

def _unwords(raw, n):
    a = np.frombuffer(raw, np.uint8, 2 * n).astype(np.int64)
    z = a[:n] | a[n:] << 8
    return np.cumsum(np.where(z & 1, -(z + 1) // 2, z // 2)) % 65536

def _index(v):
    d = np.diff(np.asarray(v).astype(np.int64), prepend=0)
    z = np.where(d < 0, -2 * d - 1, 2 * d)
    return b''.join(((z >> s) & 255).astype(np.uint8).tobytes() for s in (0, 8, 16))


# ---------------------------------------------------------------- normals
def octahedron(normal):
    """Unit normals to i8 x 2: x and z over the ground plane, folded below it."""
    n = np.asarray(normal, float).reshape(-1, 3)
    n = n / np.maximum(np.abs(n).sum(1, keepdims=True), 1e-9)
    x, y, z = n.T
    u = np.where(y < 0, (1 - np.abs(z)) * np.where(x < 0, -1, 1), x)
    v = np.where(y < 0, (1 - np.abs(x)) * np.where(z < 0, -1, 1), z)
    return np.round(np.stack([u, v], 1) * 127).clip(-127, 127).astype(np.int8)

def unoctahedron(o):
    x, z = o[:, 0] / 127., o[:, 1] / 127.
    y = 1 - np.abs(x) - np.abs(z)
    u = np.where(y < 0, (1 - np.abs(z)) * np.where(x < 0, -1, 1), x)
    v = np.where(y < 0, (1 - np.abs(x)) * np.where(z < 0, -1, 1), z)
    n = np.stack([u, y, v], 1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


# ---------------------------------------------------------------- meshes
def ink(rgb, material, grain=0, moss=False):
    """n x 4: sRGB colour 0..255 and the byte with material, grain axis (0 x, 1 y, 2 z, 3 uv) and moss."""
    rgb = np.atleast_2d(np.asarray(rgb))
    n = max(len(rgb), np.size(material), np.size(grain), np.size(moss))
    out = np.zeros((n, 4), np.uint8)
    out[:, :3] = np.round(rgb).clip(0, 255)
    m = [MATERIALS.index(k) if isinstance(k, str) else int(k) for k in np.atleast_1d(material)]
    out[:, 3] = np.asarray(m) | np.asarray(grain).astype(int) << 5 | np.asarray(moss).astype(int) << 7
    return out

def mesh(position, normal, ink, index, light=None, uv=None, units=None):
    p = np.asarray(position, float).reshape(-1, 3)
    n, t = len(p), np.asarray(index).reshape(-1)
    if not n or not len(t):
        raise ValueError('empty mesh')
    if len(t) % 3 or t.min() < 0 or t.max() >= n:
        raise ValueError('index outside the vertices')
    if not np.isfinite(p).all():
        raise ValueError('position is not a number')
    low = p.min(0)
    size = float((p.max(0) - low).max())
    units = int(units or min(2000, max(1, math.floor(65534 / max(size, 1e-6)))))
    if size * units > 65535:
        raise ValueError('%.1f m do not fit with %d units per metre' % (size, units))
    q = np.round((p - low) * units).astype(np.int64)
    ink = np.asarray(ink)
    if ink.shape != (n, 4):
        raise ValueError('ink must be n x 4')
    flags = (light is not None) | (uv is not None) << 1
    out = [struct.pack('<5I3f', MESH, n, len(t), flags, units, *low)]
    out += [_words(q[:, k]) for k in range(3)]
    o = octahedron(normal).view(np.uint8)
    if len(o) != n:
        raise ValueError('normal must be n x 3')
    out += [_bytes(o[:, k]) for k in range(2)]
    out += [_bytes(ink[:, k]) for k in range(4)]
    if light is not None:
        light = np.asarray(light)
        if light.shape != (n, 10):
            raise ValueError('light must be n x 10')
        out += [_bytes(light[:, k]) for k in range(10)]
    if uv is not None:
        w = np.round(np.asarray(uv, float) * 1024)
        if w.shape != (n, 2) or w.min() < 0 or w.max() > 65535:
            raise ValueError('uv must be n x 2 between 0 and 63.99')
        out += [_words(w[:, k]) for k in range(2)]
    out.append(_index(t))
    return b''.join(out)

def pack(raw):
    """The same bytes give the same file: no time stamp in the gzip head."""
    return gzip.compress(raw, 9, mtime=0)

def save(path, raw):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = pack(raw)
    with open(path + '.part', 'wb') as f:
        f.write(data)
    os.replace(path + '.part', path)
    return len(data)

def write(path, records):
    out, at, table = [], 0, []
    for r in records:
        r = bytes(r)
        table.append([at, len(r)])
        fill = -len(r) % 4
        out.append(r + bytes(fill))
        at += len(r) + fill
    save(path, b''.join(out))
    return table

def read_mesh(raw, offset=0):
    magic, n, m, flags, units, *origin = struct.unpack_from('<5I3f', raw, offset)
    if magic != MESH:
        raise ValueError('not a shore mesh')
    at = offset + 32
    def words():
        nonlocal at
        v = _unwords(raw[at:at + 2 * n], n); at += 2 * n
        return v
    def planes(k):
        nonlocal at
        v = np.frombuffer(raw, np.uint8, k * n, at).reshape(k, n); at += k * n
        return np.cumsum(v, axis=1).astype(np.uint8).T
    p = np.stack([words() for _ in range(3)], 1) / units + np.array(origin)
    normal = unoctahedron(planes(2).copy().view(np.int8))
    r = dict(position=p, normal=normal, ink=planes(4), light=None, uv=None)
    if flags & 1:
        r['light'] = planes(10)
    if flags & 2:
        r['uv'] = np.stack([words() for _ in range(2)], 1) / 1024
    a = np.frombuffer(raw, np.uint8, 3 * m, at).reshape(3, m).astype(np.int64)
    z = a[0] | a[1] << 8 | a[2] << 16
    r['index'] = np.cumsum(np.where(z & 1, -(z + 1) // 2, z // 2))
    r['bytes'] = at + 3 * m - offset
    return r

def tidy(position, normal, ink, index, light=None, uv=None, units=None):
    """Weld corners that are equal after rounding, drop flat triangles and number
    the vertices in the order of first use. Gives the arguments of mesh()."""
    p = np.asarray(position, float).reshape(-1, 3)
    low = p.min(0)
    size = float((p.max(0) - low).max())
    units = int(units or min(2000, max(1, math.floor(65534 / max(size, 1e-6)))))
    q = np.round((p - low) * units).astype(np.int64)
    cols = [q, octahedron(normal), np.asarray(ink).astype(np.int64)]
    if light is not None: cols.append(np.asarray(light).astype(np.int64))
    if uv is not None: cols.append(np.round(np.asarray(uv, float) * 1024).astype(np.int64))
    key = np.ascontiguousarray(np.concatenate([c.astype(np.int64) for c in cols], 1))
    _, first, back = np.unique(key.view([('', key.dtype)] * key.shape[1]).ravel(), return_index=True, return_inverse=True)
    t = back.reshape(-1)[np.asarray(index).reshape(-1)].reshape(-1, 3)
    c = q[first][t]
    area = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
    t = t[(area != 0).any(1)].reshape(-1)
    _, seen = np.unique(t, return_index=True)
    order = t[np.sort(seen)]
    new = np.full(len(first), -1); new[order] = np.arange(len(order))
    keep = first[order]
    pick = lambda a: None if a is None else np.asarray(a)[keep]
    return dict(position=p[keep], normal=np.asarray(normal, float).reshape(-1, 3)[keep], ink=pick(ink),
                index=new[t], light=pick(light), uv=pick(uv), units=units)


# ---------------------------------------------------------------- rows
def _table(i, j):
    """Sort order and the tile table of rows that lie in tiles i, j."""
    order = np.lexsort((i, j))
    ti, tj = i[order], j[order]
    start = np.flatnonzero(np.r_[True, (np.diff(ti) != 0) | (np.diff(tj) != 0)]) if len(order) else np.array([], int)
    end = np.r_[start[1:], len(order)].astype(int)
    rows = b''.join(struct.pack('<hhII', ti[a], tj[a], a, b - a) for a, b in zip(start, end))
    return order, len(start), rows

def _planes(*cols):
    """Every byte of a row in its own plane."""
    out = []
    for c in cols:
        a = np.ascontiguousarray(c)
        raw = a.view(np.uint8).reshape(len(a), -1)
        out += [raw[:, k].tobytes() for k in range(raw.shape[1])]
    return b''.join(out)

def rows(x, y, z, quaternion, scale, part, tint=None, flags=0, light=None):
    """n instances: quaternion (x, y, z, w), scale 1 or 3 factors up to 5.1, tint 1 = as painted,
    flags bit 0 shadow, 1 floats, 3-4 importance, light n x 10 from trace.py."""
    x, y, z = (np.asarray(v, float).reshape(-1) for v in (x, y, z))
    n = len(x)
    i, j = np.floor(x / TILE).astype(np.int16), np.floor(z / TILE).astype(np.int16)
    q = np.asarray(quaternion, float).reshape(-1, 4)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    q = np.round(q / np.abs(q).max(1, keepdims=True) * 127).astype(np.int8)
    s = np.asarray(scale, float)
    s = np.repeat(s.reshape(n, -1), 3, 1) if s.size == n else s.reshape(n, 3)
    if n and (s.max() > 5.1 or s.min() <= 0):
        raise ValueError('scale must be above 0 and at most 5.1')
    c = np.full((n, 3), 128) if tint is None else np.broadcast_to(np.asarray(tint, float).reshape(-1, 3), (n, 3)) * 128
    f = np.broadcast_to(np.asarray(flags), (n,))
    l = np.full((n, 10), 255) if light is None else np.asarray(light).reshape(n, 10)
    u8 = lambda v: np.round(v).clip(0, 255).astype(np.uint8)
    cols = [np.round((x - i * TILE) / .002).clip(0, 65535).astype('<u2'), np.round((z - j * TILE) / .002).clip(0, 65535).astype('<u2'),
            np.round(y / .005).astype('<i2'), q, np.maximum(u8(s * 50), 1), u8(np.broadcast_to(np.asarray(part), (n,))), u8(c), u8(f), u8(l)]
    order, count, table = _table(i, j)
    return struct.pack('<4I', ROWS, n, count, 0) + table + _planes(*(a[order] for a in cols))

def write_rows(path, **kw):
    return save(path, rows(**kw))

def read_rows(raw):
    magic, n, count, _ = struct.unpack_from('<4I', raw)
    if magic != ROWS:
        raise ValueError('not an instance file')
    tiles = [struct.unpack_from('<hhII', raw, 16 + 12 * k) for k in range(count)]
    a = np.frombuffer(raw, np.uint8, 28 * n, 16 + 12 * count).reshape(28, n)
    word = lambda k: a[k].astype(int) | a[k + 1].astype(int) << 8
    i = np.concatenate([np.full(t[3], t[0]) for t in tiles] or [[]]); j = np.concatenate([np.full(t[3], t[1]) for t in tiles] or [[]])
    return dict(tiles=tiles, x=i * TILE + word(0) * .002, z=j * TILE + word(2) * .002, y=word(4).astype(np.int16) * .005,
                quaternion=a[6:10].T.copy().view(np.int8) / 127, scale=a[10:13].T / 50, part=a[13], tint=a[14:17].T / 128, flags=a[17], light=a[18:28].T)


# ---------------------------------------------------------------- walking
def walk(things):
    """type 0 post (a bottom, b top), 1 lying log (axis a to b), 2 block (centre line a to b, half width r,
    height h over it), 3 ramp or deck (one walks on the line). Points are (x, y, z)."""
    out = []
    for t in things:
        a, r = t['a'], t.get('r', 0.)
        b = t.get('b', a)
        if t['type'] == 0:
            b = (a[0], b[1], a[2])
        if not 0 <= r <= 5.1 or not 0 <= t.get('h', 0.) <= 10.2:
            raise ValueError('r up to 5.1 m, h up to 10.2 m: %r' % (t,))
        # The walker's shoulder reaches .28 m further.
        lo = [math.floor((min(a[k], b[k]) - r - .3) / TILE) for k in (0, 2)]
        hi = [math.floor((max(a[k], b[k]) + r + .3) / TILE) for k in (0, 2)]
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                line = [a[0] - i * TILE, a[2] - j * TILE, a[1], b[0] - i * TILE, b[2] - j * TILE, b[1]]
                line = [round(v * 100) for v in line]
                if max(map(abs, line)) > 32767:
                    raise ValueError('longer than 199 m: %r' % (t,))
                out.append((i, j, [t['type'], t.get('floor', 0)], line, [round(r / .02), round(t.get('h', 0.) / .04)]))
    n = len(out)
    i, j = np.array([o[0] for o in out], int), np.array([o[1] for o in out], int)
    order, count, table = _table(i, j)
    cols = [np.array([o[2] for o in out], np.uint8).reshape(n, 2), np.array([o[3] for o in out], '<i2').reshape(n, 6),
            np.array([o[4] for o in out], np.uint8).reshape(n, 2)]
    return struct.pack('<4I', WALK, n, count, 0) + table + _planes(*(c[order] for c in cols))

def write_walk(path, things):
    return save(path, walk(things))

def read_walk(raw):
    magic, n, count, _ = struct.unpack_from('<4I', raw)
    if magic != WALK:
        raise ValueError('not a walking file')
    tiles = [struct.unpack_from('<hhII', raw, 16 + 12 * k) for k in range(count)]
    a = np.frombuffer(raw, np.uint8, 16 * n, 16 + 12 * count).reshape(16, n)
    out = []
    for i, j, first, size in tiles:
        for k in range(first, first + size):
            v = a[2:14, k].copy().view('<i2') * .01
            out.append(dict(tile=(i, j), type=int(a[0, k]), floor=int(a[1, k]), a=(v[0] + i * TILE, v[2], v[1] + j * TILE),
                            b=(v[3] + i * TILE, v[5], v[4] + j * TILE), r=a[14, k] * .02, h=a[15, k] * .04))
    return out

def load(path):
    with open(path, 'rb') as f:
        return gzip.decompress(f.read())


if __name__ == '__main__':
    # Round trip in Python and a small file of every kind for the browser test.
    import sys
    out = sys.argv[1]
    rng = np.random.default_rng(3)
    k = 24
    ring = [(math.cos(a) * r, y, math.sin(a) * r) for y, r in ((0, .5), (1.2, .42), (2.4, .3)) for a in np.linspace(0, 2 * math.pi, k, False)]
    p = np.array(ring) + (100.25, 3.5, -40.125)
    normal = np.array([(x, .1, z) for x, y, z in ring]); normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    t = [v for h in range(2) for a in range(k) for b in [(a + 1) % k] for v in (h * k + a, (h + 1) * k + a, h * k + b, h * k + b, (h + 1) * k + a, (h + 1) * k + b)]
    c = ink(rng.integers(60, 200, (len(p), 3)), 'driftwood', 1)
    light = rng.integers(0, 256, (len(p), 10)); uv = rng.random((len(p), 2)) * 4
    a = mesh(p, normal, c, t, light, uv); b = mesh(**tidy(p, normal, c, t))
    table = write(out + '/test-mesh.bin', [a, b])
    raw = load(out + '/test-mesh.bin')
    r = read_mesh(raw, table[0][0])
    assert np.abs(r['position'] - p).max() < 1e-3 and (r['ink'] == c).all() and (r['light'] == light).all() and (r['index'] == t).all()
    assert np.abs(r['uv'] - uv).max() < 1e-3 and np.abs(r['normal'] - normal).max() < .02 and r['bytes'] == table[0][1]
    r = read_mesh(raw, table[1][0]); assert len(r['index']) == len(t)
    down = np.array([[0, -1, 0], [.6, -.8, 0], [-.6, -.5, .62], [0, 1, 0], [1, 0, 0], [0, 0, -1.]]); down /= np.linalg.norm(down, axis=1, keepdims=True)
    assert np.abs(unoctahedron(octahedron(down)) - down).max() < .02
    n = 200
    q = rng.normal(size=(n, 4)); q /= np.linalg.norm(q, axis=1, keepdims=True)
    x, z = rng.uniform(-900, 900, n), rng.uniform(-900, 900, n); y = rng.uniform(-3, 60, n); s = rng.uniform(.3, 4, (n, 3)); part = rng.integers(0, 40, n)
    l = rng.integers(0, 256, (n, 10))
    write_rows(out + '/test-rows.bin', x=x, y=y, z=z, quaternion=q, scale=s, part=part, tint=np.ones((n, 3)) * 1.25, flags=1, light=l)
    r = read_rows(load(out + '/test-rows.bin')); assert len(r['x']) == n
    o = np.lexsort((np.floor(x / 128), np.floor(z / 128)))
    assert np.abs(r['x'] - x[o]).max() < .002 and np.abs(r['z'] - z[o]).max() < .002 and np.abs(r['y'] - y[o]).max() < .003
    assert np.abs(r['scale'] - s[o]).max() < .011 and (r['part'] == part[o]).all() and (r['light'] == l[o]).all() and np.allclose(r['tint'], 1.25)
    d = r['quaternion'] / np.linalg.norm(r['quaternion'], axis=1, keepdims=True); assert np.abs(np.abs((d * q[o]).sum(1)) - 1).max() < 1e-3
    things = [dict(type=0, a=(-566.1, 1, 500.2), b=(0, 2.2, 0), r=.1), dict(type=1, a=(-575, 1.4, 505), b=(-566, 1.6, 511.5), r=.42),
              dict(type=2, floor=2, a=(-640, .5, 700), b=(-637, .5, 706), r=.6, h=1.2), dict(type=3, a=(-420, 60, 420), b=(-424, 57, 424), r=1, floor=0)]
    write_walk(out + '/test-walk.bin', things)
    r = read_walk(load(out + '/test-walk.bin'))
    for t in things:
        assert any(q['type'] == t['type'] and np.allclose(q['a'], t['a'], atol=.006) and abs(q['r'] - t['r']) < .011 for q in r), t
    assert len(r) == 6, len(r)      # the block and the log reach over a tile border
    print('codec.py: round trips hold;', *(f'{f} {os.path.getsize(out + "/" + f)}' for f in ('test-mesh.bin', 'test-rows.bin', 'test-walk.bin')))
