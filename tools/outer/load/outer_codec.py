"""Files of the outer map: object files of the packages, tile meshes OHM3, walking rows.

    import sys; sys.path.insert(0, '<web>/tools/outer/load'); import outer_codec as oc

An object is one building, hedge run, wall or curb run: <parts>/<package>/<id>.npz with, for near_ and far_,
    xyz f4 (n,3) web metres (x east, y up, z south)      n f4 (n,3) unit normals
    finish u1 (n,4) sRGB colour and the kind byte         tri i4 (m,3) counter-clockwise from outside
    m = oc.Mesh(); m.quad(a, b, c, d, rgb, kind); m.box(...); m.roof(...); m.add(other)
    oc.write_object(path, near=m, far=m2)                 checks what the page cannot survive and complains
    near, far = oc.read_object(path)                      two dicts xyz, n, finish, tri
    oc.KINDS['siding'], oc.lamp(night_only, room)         kind bytes
"""
import json, math, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'shore', 'load'))
import codec as sc
from codec import _bytes, octahedron, unoctahedron, load, save, write_walk, read_walk  # noqa: F401

MESH = 0x334D484F
TILE, BLOCK = 64, 256
KINDS = dict(plaster=0, glass=1, metal=2, roof=3, masonry=4, timber=5, granite=6, brick=7, leaf=9, siding=12, shingle=13, shake=14, paint=15)
HEAD = 52


def lamp(night_only=False, room=0, head=False):
    """Kind byte of a lit pane. The two head corners of the pane get head=True, the two sill corners False."""
    return (18 if night_only else 17) + 32 * (int(room) % 7) + (16 if head else 0)


# ---------------------------------------------------------------- objects
class Mesh:
    """Collects flat faces. Colours are sRGB 0..255. Points are web metres (x, y up, z)."""
    def __init__(self):
        self.v, self.k, self.f, self.t, self.size = [], [], [], [], 0

    def tris(self, xyz, tri, rgb, kind, normal=None):
        """Any triangles. Without normals every triangle is flat and gets its own corners."""
        xyz, tri = np.asarray(xyz, float).reshape(-1, 3), np.asarray(tri, int).reshape(-1, 3)
        if normal is None:
            c = xyz[tri]
            n = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            xyz, normal, tri = c.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(3 * len(tri)).reshape(-1, 3)
            if np.ndim(rgb) == 2: rgb = np.asarray(rgb)[np.asarray(tri).reshape(-1)] if len(rgb) == len(xyz) else rgb
        f = np.zeros((len(xyz), 4), np.uint8)
        f[:, :3] = np.round(np.asarray(rgb, float)).clip(0, 255)
        f[:, 3] = kind
        self.v.append(xyz); self.k.append(np.asarray(normal, float).reshape(-1, 3)); self.f.append(f); self.t.append(tri + self.size)
        self.size += len(xyz)
        return self

    def poly(self, points, rgb, kind, normal=None):
        """A flat convex face, corners counter-clockwise seen from outside."""
        p = np.asarray(points, float)
        if normal is None:
            q = np.roll(p, -1, 0)
            normal = np.array([((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])).sum(), ((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])).sum(),
                               ((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1])).sum()])
        normal = np.asarray(normal, float) / max(np.linalg.norm(normal), 1e-12)
        t = [(0, i, i + 1) for i in range(1, len(p) - 1)]
        return self.tris(p, t, rgb, kind, np.repeat(normal[None], len(p), 0))

    def quad(self, a, b, c, d, rgb, kind):
        """a b c d counter-clockwise from outside: sill left, sill right, head right, head left for a wall face."""
        return self.poly([a, b, c, d], rgb, kind)

    def pane(self, a, b, c, d, rgb=(38, 44, 48), dusk=False, night=True, room=0):
        """A window pane, corners as in quad(). dusk: lit at dusk and at night; night: only at night."""
        if not (dusk or night): return self.poly([a, b, c, d], rgb, 1)
        k = [lamp(not dusk, room), lamp(not dusk, room), lamp(not dusk, room, True), lamp(not dusk, room, True)]
        self.poly([a, b, c, d], rgb, 1)
        self.f[-1][:, 3] = k
        return self

    def box(self, center, half, yaw=0., rgb=(150, 150, 150), kind=0, skip=''):
        """A box: centre, half sizes (along, up, across), yaw in radians from +x towards +z. skip: faces left out, any of
        'b' bottom, 't' top, 'w' -along, 'e' +along, 'n' -across, 's' +across."""
        c, s = math.cos(yaw), math.sin(yaw)
        u, w, y = np.array([c, 0, s]), np.array([-s, 0, c]), np.array([0, 1., 0])
        o = np.asarray(center, float); a, h, b = half
        P = lambda i, j, k: o + i * a * u + j * h * y + k * b * w
        for name, q in dict(t=[(-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)], b=[(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)],
                            s=[(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], n=[(1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)],
                            e=[(1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1)], w=[(-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)]).items():
            if name not in skip: self.poly([P(*v) for v in q], rgb, kind)
        return self

    def add(self, other):
        o = other.arrays() if isinstance(other, Mesh) else other
        self.v.append(np.asarray(o['xyz'], float)); self.k.append(np.asarray(o['n'], float)); self.f.append(np.asarray(o['finish']).astype(np.uint8))
        self.t.append(np.asarray(o['tri'], int) + self.size); self.size += len(o['xyz'])
        return self

    @property
    def triangles(self): return sum(len(t) for t in self.t)

    def arrays(self):
        if not self.size: return empty()
        return dict(xyz=np.concatenate(self.v).astype('f4'), n=np.concatenate(self.k).astype('f4'),
                    finish=np.concatenate(self.f), tri=np.concatenate(self.t).astype('i4'))


def empty():
    return dict(xyz=np.zeros((0, 3), 'f4'), n=np.zeros((0, 3), 'f4'), finish=np.zeros((0, 4), 'u1'), tri=np.zeros((0, 3), 'i4'))


def check(o, name=''):
    """Raises for broken arrays, returns a list of doubts."""
    x, n, f, t = o['xyz'], o['n'], o['finish'], o['tri']
    if not (len(x) == len(n) == len(f)) or x.shape[1:] != (3,) or f.shape[1:] != (4,) or t.shape[1:] != (3,):
        raise ValueError(f'{name}: shapes {x.shape} {n.shape} {f.shape} {t.shape}')
    if not len(t): return []
    if t.min() < 0 or t.max() >= len(x): raise ValueError(f'{name}: index outside the vertices')
    if not (np.isfinite(x).all() and np.isfinite(n).all()): raise ValueError(f'{name}: not a number')
    out = []
    length = np.linalg.norm(n, axis=1)
    if (abs(length - 1) > .02).any(): out.append(f'{(abs(length - 1) > .02).sum()} normals are not unit')
    k = f[:, 3]
    bad = ~(np.isin(k, list(KINDS.values())) | (np.isin(k & 15, (1, 2)) & (k > 16) & (k <= 242)))
    if bad.any(): out.append(f'kind bytes that the page does not know: {sorted(set(k[bad].tolist()))}')
    kt = k[t]
    mixed = (kt.max(1) != kt.min(1)) & ~((kt > 16).all(1))
    if mixed.any(): out.append(f'{mixed.sum()} triangles mix kinds, the shader interpolates them')
    c = x[t]
    g = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]).astype(float)
    area = np.linalg.norm(g, axis=1)
    back = (g * n[t].sum(1)).sum(1) < 0
    if back[area > 1e-6].any(): out.append(f'{(back & (area > 1e-6)).sum()} triangles are wound against their normals')
    if (area < 1e-8).any(): out.append(f'{(area < 1e-8).sum()} triangles without area')
    return out


def write_object(path, near, far=None, quiet=False, **extra):
    """near and far: Mesh or dict. extra arrays are stored as they are."""
    data = {}
    for key, o in (('near', near), ('far', far)):
        o = empty() if o is None else o.arrays() if isinstance(o, Mesh) else {k: np.asarray(o[k]) for k in ('xyz', 'n', 'finish', 'tri')}
        for doubt in check(o, f'{path} {key}'):
            if not quiet: print(f'{os.path.basename(path)} {key}: {doubt}')
        for k, kind in (('xyz', 'f4'), ('n', 'f4'), ('finish', 'u1'), ('tri', 'i4')): data[f'{key}_{k}'] = o[k].astype(kind)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    np.savez_compressed(path + '.part.npz', **data, **extra)
    os.replace(path + '.part.npz', path)


def read_object(path):
    with np.load(path) as d:
        return tuple({k: d[f'{key}_{k}'] for k in ('xyz', 'n', 'finish', 'tri')} if f'{key}_xyz' in d else empty() for key in ('near', 'far'))


# ---------------------------------------------------------------- OHM3
def light_rows(q, normal, kind, cell):
    """The row of the light table for every vertex, and the first vertex of every row. One row per direction and cube of `cell` units;
    leaves have cubes twice as wide and 6 instead of 26 directions. Whole numbers only: the page works out the same from
    the same bytes (outer-codec.js), so the file does not carry the rows. q (n,3) units, normal (n,2) signed bytes of the octahedron."""
    q, cell = np.asarray(q, np.int64), int(cell)
    side = 65535 // cell + 1
    if cell < 160: raise ValueError(f'a light cell of {cell} units is too small')
    a, b = np.asarray(normal).astype(np.int8).astype(np.int64).T; y = 127 - abs(a) - abs(b); under = y < 0
    x = np.where(under, (127 - abs(b)) * np.where(a < 0, -1, 1), a); z = np.where(under, (127 - abs(a)) * np.where(b < 0, -1, 1), b)
    leaf = np.asarray(kind) == KINDS['leaf']; v = np.stack([x, y, z], 1); most = abs(v).max(1)[:, None]
    d = np.where(np.where(leaf[:, None], abs(v) == most, 26 * abs(v) >= 10 * most), np.sign(v), 0) + 1
    c = q // np.where(leaf, 2 * cell, cell)[:, None]
    code = ((((d[:, 0] * 3 + d[:, 1]) * 3 + d[:, 2]) * 2 + leaf) * side + c[:, 1]) * side * side + c[:, 0] * side + c[:, 2]
    _, first, key = np.unique(code, return_index=True, return_inverse=True)
    return key.reshape(-1), first

def units_for(size):
    return min(2000, max(1, math.floor(65534 / max(size, 1e-6))))

def fold_light(light, steps):
    """Light rows as sky, then per time of day green and what red and blue differ from it, in these steps: about a third smaller."""
    l, (sky, green, colour) = np.asarray(light).astype(int), steps
    out = np.zeros_like(l); out[:, 0] = np.round(l[:, 0] / sky).clip(0, 255 // sky)
    for k in (1, 4, 7):
        out[:, k + 1] = np.round(l[:, k + 1] / green).clip(0, 255 // green); g = out[:, k + 1] * green
        for c in (k, k + 2): out[:, c] = np.round((l[:, c] - g) / colour).astype(int) & 255
    return out.astype(np.uint8)

def unfold_light(light, steps):
    l, (sky, green, colour) = np.asarray(light), steps
    out = np.zeros(l.shape, int); out[:, 0] = l[:, 0].astype(int) * sky
    for k in (1, 4, 7):
        out[:, k + 1] = g = l[:, k + 1].astype(int) * green
        for c in (k, k + 2): out[:, c] = (g + l[:, c].astype(np.int8).astype(int) * colour).clip(0, 255)
    return out.astype(np.uint8)

def calm(light):
    """Light keeps its last value along the table until it moves by more than one step. The error is one step at most,
    less than the noise of the trace, and long runs of the same number take little room."""
    out = np.asarray(light).copy()
    for k in range(10):
        v = out[:, k].astype(int) if k in (0, 2, 5, 8) else out[:, k].astype(np.int8).astype(int)
        w = v.tolist(); last = w[0] if w else 0
        for i, q in enumerate(w):
            if -1 <= q - last <= 1: w[i] = last
            else: last = q
        out[:, k] = np.array(w, int) & 255
    return out

def _planes(v, count):
    """Whole numbers as `count` planes of bytes, the lowest first; a column of v after the other in every plane."""
    v = np.asarray(v, np.int64).reshape(len(v), -1); return b''.join((v >> 8 * k & 255).astype(np.uint8).T.tobytes() for k in range(count))

def _sources(t):
    """For every vertex the three that its place is guessed from, a + b - c, and whether it is the fourth corner of a quad.
    That is the only new corner of a triangle whose two others belong to the triangle before."""
    i = t.reshape(-1); top = np.maximum.accumulate(np.r_[-1, i[:-1]]) + 1; back = top - i
    if len(i) and (back.min() < 0 or i.max() + 1 != (back == 0).sum()): raise ValueError('vertices are not numbered in the order of use')
    n = int((back == 0).sum()); src = np.zeros((n, 3), np.int64); src[1:] = np.arange(n - 1)[:, None]
    fresh = (back == 0).reshape(-1, 3); before = np.roll(t, 1, 0); one = fresh.sum(1) == 1; one[:1] = False
    r = np.flatnonzero(one); k = fresh[r].argmax(1); v = t[r, k]; a, b = t[r, (k + 1) % 3], t[r, (k + 2) % 3]
    ok = (before[r] == a[:, None]).any(1) & (before[r] == b[:, None]).any(1); r, v, a, b = r[ok], v[ok], a[ok], b[ok]
    src[v] = np.stack([a, b, before[r].sum(1) - a - b], 1); quad = np.zeros(n, bool); quad[v] = True
    return back, src, quad

def mesh(xyz, n, finish, light, tri, ranges, cell, origin=None, units=None, steps=None, still=False):
    """One tile. light u1 (L,10) in the order of light_rows() with cubes of `cell` units, ranges [(i, j, first index, count), ...].
    steps (sky, green, colour): light in these steps of 255, each 2 to 255; None keeps every value. still: see calm().
    Vertices must be numbered in the order in which the triangles use them.

    After the head and the ranges: the index, as how far each corner lies behind the next new vertex (3 planes); for every
    vertex, how far its place lies behind the next new place (3 planes); the new places as what they differ from a guess,
    first the common ones, then the fourth corners of quads; normals and finish as they are, vertex after vertex; light."""
    p = np.asarray(xyz, float)
    low = p.min(0) if origin is None else np.asarray(origin, float)
    size = float((p.max(0) - low).max()); units = int(units or units_for(size)); t = np.asarray(tri).reshape(-1, 3).astype(np.int64)
    q = np.round((p - low) * units).astype(np.int64)
    if q.min() < 0 or q.max() > 65535: raise ValueError(f'{size:.1f} m do not fit')
    light, o, f, fold = np.asarray(light), octahedron(n).view(np.uint8), np.asarray(finish), 0
    rows = len(light_rows(q, o, f[:, 3], cell)[1])
    if rows > 65535 or rows != len(light): raise ValueError(f'light table with {len(light)} rows for {rows}')
    if steps:
        light = fold_light(light, steps); fold = steps[0] | steps[1] << 8 | steps[2] << 16
        if still: light = calm(light)
    back, src, quad = _sources(t)
    if len(src) != len(q): raise ValueError('there are vertices without a triangle')
    _, first, place = np.unique(q[:, 0] << 32 | q[:, 1] << 16 | q[:, 2], return_index=True, return_inverse=True); order = np.argsort(first)
    rank = np.empty(len(first), np.int64); rank[order] = np.arange(len(first)); ref = rank[place.reshape(-1)]; own = first[order]
    d = q - (q[src[:, 0]] + q[src[:, 1]] - q[src[:, 2]]); d[0] = q[0]; d = ((d + 32768) % 65536 - 32768)[own]; d = np.where(d < 0, -2 * d - 1, 2 * d); four = quad[own]
    out = [struct.pack('<5I3f5I', MESH, len(p), t.size, fold, units, *low, len(light), len(ranges), int(cell), len(own), int(four.sum()))]
    out += [struct.pack('<hhII', *map(int, r)) for r in ranges]
    out += [_planes(back, 3), _planes(np.maximum.accumulate(np.r_[-1, ref[:-1]]) + 1 - ref, 3), _planes(d[~four], 2), _planes(d[four], 2)]
    out += [np.asarray(o).tobytes(), f.astype(np.uint8).tobytes()] + [_bytes(light[:, k]) for k in range(10)]
    return b''.join(out)

def read_mesh(raw):
    magic, n, m, fold, units, x, y, z, rows, parts, cell, places, quads = struct.unpack_from('<5I3f5I', raw, 0)
    if magic != MESH: raise ValueError('not an outer mesh')
    ranges = [struct.unpack_from('<hhII', raw, HEAD + 12 * k) for k in range(parts)]
    at = HEAD + 12 * parts
    def planes(count, items, columns=1):
        nonlocal at
        v = np.frombuffer(raw, np.uint8, count * items * columns, at).reshape(count, columns, items).astype(np.int64); at += v.size
        return sum(v[k] << 8 * k for k in range(count)).T
    back, ref = planes(3, m)[:, 0], planes(3, n)[:, 0]
    new = np.cumsum(back == 0); t = (new - (back == 0) - back).reshape(-1, 3)
    _, src, quad = _sources(t); s = src.tolist(); four = quad.tolist()
    w = [planes(2, places - quads, 3), planes(2, quads, 3)]; w = [np.where(v & 1, -(v + 1) // 2, v // 2).tolist() for v in w]
    q, known, used = [], [], [0, 0]
    for i, r in enumerate(ref.tolist()):
        if r: q.append(known[len(known) - r]); continue
        a, b, c = s[i]; d = w[four[i]][used[four[i]]]; used[four[i]] += 1
        guess = [q[a][k] + q[b][k] - q[c][k] for k in range(3)] if i else (0, 0, 0)
        q.append(tuple((guess[k] + d[k]) & 65535 for k in range(3))); known.append(q[-1])
    q = np.array(q, np.int64); p = q / units + np.array([x, y, z])
    o = np.frombuffer(raw, np.int8, 2 * n, at).reshape(n, 2); at += 2 * n; finish = np.frombuffer(raw, np.uint8, 4 * n, at).reshape(n, 4); at += 4 * n
    light = np.cumsum(np.frombuffer(raw, np.uint8, 10 * rows, at).reshape(10, rows), axis=1).astype(np.uint8).T; at += 10 * rows
    if at != len(raw): raise ValueError('the file has another length than its head says')
    key, first = light_rows(q, o, finish[:, 3], cell)
    if len(first) != rows: raise ValueError(f'{len(first)} rows of light found, the file has {rows}')
    if fold: light = unfold_light(light, (fold & 255, fold >> 8 & 255, fold >> 16 & 255))
    return dict(xyz=p, n=unoctahedron(o), finish=finish, key=key, light=light, tri=t, ranges=ranges, units=units)


# ---------------------------------------------------------------- walking
def read_solid(path):
    with open(path, encoding='utf-8') as f: d = json.load(f)
    return dict(outlines=d.get('outlines', []), walls=d.get('walls', []), ramps=d.get('ramps', []))

def write_solid(path, outlines=(), walls=(), ramps=()):
    """outlines [[[x,z],...], ...]; walls and ramps {a:[x,y,z], b:[x,y,z], r:half width, h:height} (h only for walls)."""
    r = lambda v: [round(float(q), 3) for q in v]
    d = dict(outlines=[[r(p) for p in ring] for ring in outlines],
             walls=[dict(a=r(w['a']), b=r(w['b']), r=round(float(w['r']), 3), h=round(float(w['h']), 3)) for w in walls],
             ramps=[dict(a=r(w['a']), b=r(w['b']), r=round(float(w['r']), 3)) for w in ramps])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + '.part', 'w', encoding='utf-8') as f: json.dump(d, f, separators=(',', ':'))
    os.replace(path + '.part', path)


if __name__ == '__main__':
    # Round trips, and a small tile for the browser test.
    out = sys.argv[1]; rng = np.random.default_rng(3); m = Mesh()
    m.box((700.4, 90.2, -350.1), (5, 3, 4), .3, (180, 170, 150), KINDS['siding']).pane((700, 88, -340), (701, 88, -340), (701, 89.3, -340), (700, 89.3, -340), dusk=True, room=3)
    write_object(out + '/test.npz', m, m); a, b = read_object(out + '/test.npz')
    assert (a['xyz'] == m.arrays()['xyz']).all() and len(b['tri']) == 14
    p = a['xyz'].astype(float); low = p.min(0); units = units_for(float((p.max(0) - low).max())); q = np.round((p - low) * units).astype(int)
    k, first = light_rows(q, octahedron(a['n']), a['finish'][:, 3], units); l = rng.integers(0, 256, (len(first), 10))
    raw = mesh(a['xyz'], a['n'], a['finish'], l, a['tri'], [(10, -6, 0, 42)], units)
    save(out + '/test-tile.bin', raw); r = read_mesh(load(out + '/test-tile.bin'))
    assert abs(r['xyz'] - a['xyz']).max() < 1e-3 and (r['finish'] == a['finish']).all() and (r['key'] == k).all() and (r['light'] == l).all() and (r['tri'] == a['tri']).all() and r['ranges'] == [(10, -6, 0, 42)]
    assert abs(r['n'] - a['n']).max() < .02
    r = read_mesh(mesh(a['xyz'], a['n'], a['finish'], l, a['tri'], [(10, -6, 0, 42)], units, steps=(3, 4, 6)))
    assert abs(r['light'].astype(int) - l).max() <= 3 and (r['key'] == k).all() and (r['tri'] == a['tri']).all()
    write_solid(out + '/solid.json', [[(1, 2), (3, 4), (5, 0)]], [dict(a=(1, 2, 3), b=(4, 2, 3), r=.5, h=2)]); assert read_solid(out + '/solid.json')['walls'][0]['h'] == 2
    print('outer_codec.py: round trips hold')
