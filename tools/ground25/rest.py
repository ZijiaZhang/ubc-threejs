"""The files of which there is only one for the whole campus: stand-in ground, floors under roofs,
barriers, lamps, light charts of seats, byte columns, checksums, and the levels typed in the sources."""
import hashlib
from common import *
from cache import tile_box
from codec import StandIn
from scipy import ndimage as nd
import build
import field


def stand_in(corners, centres, i, j, u, v):
    """Height of the 8 m grid as src/terrain-fallback.js draws it, four triangles to a cell"""
    a, b, d, e, m = (q*.005 for q in (corners[j, i], corners[j, i+1], corners[j+1, i], corners[j+1, i+1], centres[j, i]))
    # Each triangle is flat: side value along the edge, centre value inwards
    near = np.minimum.reduce([u, 1-u, v, 1-v])
    side = np.select([near == v, near == 1-v, near == u], [np.stack([a, b]), np.stack([d, e]), np.stack([a, d])], np.stack([b, e]))
    s = np.where((near == v) | (near == 1-v), u, v)
    return side[0]*(1-s-near)+side[1]*(s-near)+m*2*near


def tile(job):
    """For one tile: the softened field at the nodes of the 8 m grid, height and change of the ground every 0.5 m,
    and the change under the rows of the walking data"""
    t, x, y, z, reach = job
    S, b = build.last(), tile_box(t)
    w = field.window([b[0]-8, b[1]-8, b[2]+8, b[3]+8])
    G = Grid(nd.gaussian_filter(S.field.window(w), 2.5/STEP), w[0]*STEP, w[1]*STEP)
    n = np.arange(0, TILE, 8.)
    X, Z = np.meshgrid(b[0]+n, b[1]+n)
    corner, centre = G.at(X, Z), G.at(X+4, Z+4)
    X, Z = np.meshgrid(b[0]+np.arange(.25, TILE, .5), b[1]+np.arange(.25, TILE, .5))
    _, _, h, d = S.below(X.ravel(), Z.ravel())
    _, _, g, e = S.below(x, z)
    return t, corner, centre, h.reshape(X.shape).astype('f4'), d.reshape(X.shape).astype('f4'), np.where(np.abs(y-np.nan_to_num(g, nan=1e9)) < reach, e, 0)


def far_and_walking(out, pool, tiles):
    """Both stand-in grounds, floors under roofs (covered.bin) and barriers"""
    covered, barriers = start('ground/covered.bin'), start('ground/barriers.bin')
    k = struct.unpack_from('<I', covered.raw)[0]
    chead = np.frombuffer(covered.raw, '<f4', 3*k, 4).reshape(-1, 3).copy()
    cells = np.frombuffer(covered.raw, 'u1', 1024*k, 4+12*k).reshape(-1, 1024).copy()
    b, c = np.nonzero(cells)
    C = np.c_[(chead[b, 0].astype('f8')*32+c % 32+.5)*.2, chead[b, 2]+.1*(cells[b, c].astype('f8')-1), (chead[b, 1].astype('f8')*32+c//32+.5)*.2]
    m, total = struct.unpack_from('<II', barriers.raw)
    bhead = np.frombuffer(barriers.raw, '<i2', 4*m, 8).reshape(4, m).astype(int)
    tag, low = np.frombuffer(barriers.raw, 'u1', 2*total, 8+8*m).reshape(2, total)
    own = np.repeat(np.arange(m), bhead[3])
    level = (tag >> 7).astype(int)*256+low
    B = np.c_[(bhead[0, own]*8+(tag & 7)+.5)*.2, .1*(bhead[2, own]+level), (bhead[1, own]*8+(tag >> 3 & 7)+.5)*.2]
    Q, reach = np.concatenate([C, B]), np.r_[np.full(len(C), .2), np.full(len(B), .35)]
    rows, none = {t: q for t, q in build.by_tile(Q[:, 0], Q[:, 2])}, np.empty(0, int)
    follow, have = np.zeros(len(Q)), {}
    for t, *q, f in pool.map(tile, [(t, *Q[rows.get(t, none)].T, reach[rows.get(t, none)]) for t in tiles]):
        have[t] = q
        follow[rows.get(t, none)] = f

    # What stands on a thing goes with it
    on = [build.carriers(p) for p in ('ground/covered.bin', 'ground/barriers.bin')]
    if on[0] is not None and on[1] is not None:
        assert len(on[0]) == len(C) and len(on[1]) == len(B)
        on = np.concatenate(on)
        follow = np.where(on > 1, build.TABLE[np.where(on < 65535, on, 0)], follow)

    # Stand-in ground, drawn 0.4 m lower while a cell is missing: the mean of the 8 m around
    g = (np.arange(2*TILE)*.5+.25)/8
    i_, j_ = np.meshgrid(np.floor(g).astype(int), np.floor(g).astype(int))
    u, v = np.meshgrid(g % 1, g % 1)
    n = TILE//8
    for path in ('ground/cells/base.bin', 'shore/ground/base.bin'):
        file = start(path)
        s = StandIn(file.raw)
        corners, centres, place = s.corners.copy(), s.centres.copy(), {}
        for t, (corner, centre, _, _) in have.items():
            i, j = int((t[0]*TILE-s.x[0])//8), int((t[1]*TILE-s.z[0])//8)
            if i >= 0 and j >= 0 and i+n < s.w and j+n < s.h:
                corners[j:j+n, i:i+n] += np.rint(corner/.005).astype('i8')
                centres[j:j+n, i:i+n] += np.rint(centre/.005).astype('i8')
                place[t] = i, j
        was = {t: stand_in(s.corners, s.centres, i+i_, j+j_, u, v) for t, (i, j) in place.items()}
        said = []
        for _ in range(3):
            # Where the 8 m grid would now come through the ground, its nodes go down
            worst, most, m2 = np.zeros(corners.shape), 0., 0.
            for t, (i, j) in place.items():
                _, _, h, d = have[t]
                over = stand_in(corners, centres, i+i_, j+j_, u, v)-d-np.maximum(was[t], h+.35)
                over = np.where(np.isfinite(over), over, 0)
                most, m2 = max(most, float(over.max())), m2+float((over > .01).sum()*.25)
                worst[j:j+n, i:i+n] = np.maximum(worst[j:j+n, i:i+n], over.reshape(n, 16, n, 16).max((1, 3)))
            said.append((round(most, 3), round(m2, 1)))
            if most <= .005:
                break
            # The corners of a cell go down as far as its worst place
            q = np.ceil(worst/.005).astype('i8')
            deep = q.copy()
            deep[1:] = np.maximum(deep[1:], q[:-1])
            deep[:, 1:] = np.maximum(deep[:, 1:], deep[:, :-1].copy())
            corners, centres = corners-deep, centres-q
        out.save(file, s.changed(corners, centres))
        print(f'  {path}: above the ground more than before (most m, m2) per round {said}')

    # Floors and barriers that belong to the ground move with it in steps of 0.1 m
    d, y, far = follow[:len(C)], C[:, 1], 0
    order = np.flatnonzero(np.isin(b, np.unique(b[np.abs(d) > .1])))
    for s in np.split(order, np.flatnonzero(np.diff(b[order]))+1) if len(order) else []:
        q, h = b[s[0]], y[s]+d[s]
        chead[q, 2] = np.float32(h.min())
        v_ = np.rint((h-h.min())/.1)+1
        far += int((v_ > 255).sum())
        cells[q, c[s]] = np.minimum(v_, 255)
    out.save(covered, covered.raw[:4]+chead.tobytes()+cells.tobytes())
    d2, new = follow[len(C):], level.copy()
    q = np.unique(own[np.abs(d2) >= .05])
    if len(q):
        s = np.isin(own, q)
        h = bhead[2, own]+level+np.rint(d2/.1).astype(int)
        least = np.full(m, 10**6)
        np.minimum.at(least, own[s], h[s])
        bhead[2, q] = np.minimum(bhead[2, q], least[q])
        new = np.where(s, h-bhead[2, own], level)
        assert new.min() >= 0 and new.max() < 512, 'a barrier block spans more than 51 m'
    out.save(barriers, barriers.raw[:8]+bhead.astype('<i2').tobytes()+((tag & 127) | (new >> 8 << 7)).astype('u1').tobytes()+(new & 255).astype('u1').tobytes())
    print(f'  {int((np.abs(d) > .1).sum())} cells of floors under roofs moved ({far} beyond reach), {int((np.rint(d2/.1) != 0).sum())} barrier entries')


# ---- JSON
def edit(text, change):
    """Replaces single numbers of a JSON text and keeps the spelling of all others. change: {path as tuple: number}"""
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


def write_table(out, path, change):
    file = start(path)
    out.save(file, edit(file.raw.decode('utf8'), change).encode('utf8') if change else file.raw)


def lamps_and_charts(out, T, values):
    """Lamps and the light charts of seats go with their group. A lamp that is in no group follows the ground at its foot"""
    lamp, chart, lamps = {}, {}, table('finishes/street-lamps.json')
    charts = table('src/receivers.json')['charts']
    number, taken = {c['name']: k for k, c in enumerate(charts)}, set()
    for g in T.groups:
        v = values.get(g['id'], 0)
        for k in g.get('lamps') or []:
            taken.add(k)
            if v:
                lamp[k, 1] = round(lamps[k][1]+v, 3)
        for name in g.get('receivers') or []:
            for c, corner in enumerate(charts[number[name]]['corners']):
                if v:
                    chart['charts', number[name], 'corners', c, 1] = round(corner[1]+v, 5)
    left = [k for k in range(len(lamps)) if k not in taken and build.loud([lamps[k][0], lamps[k][2]]*2)]
    if left:
        q = np.array([lamps[k][:3] for k in left], 'f8')
        for k, v in zip(left, build.last().below(q[:, 0], q[:, 2])[3]):
            if abs(v) > 1e-3:
                lamp[k, 1] = round(lamps[k][1]+float(v), 3)
    write_table(out, 'finishes/street-lamps.json', lamp)
    write_table(out, 'src/receivers.json', chart)
    print(f'  {len(lamp)} lamps ({len(left)} without a group), {len(chart)//4} light charts')


def shore_list(out, crc):
    """The beaches keep a checksum of every ground cell they cut, and size and hash of their own files"""
    cut = table('shore/ground/faces.json')
    write_table(out, 'shore/ground/faces.json', {(name, 'crc'): v for name, v in crc.items() if name in cut})
    file = start('shore/index.json')
    text, old, n = file.raw.decode('utf8'), table('shore/index.json')['files'], 0
    for name in ('ground/base.bin', 'ground/faces.json'):
        data, entry = out.read('shore/'+name).bytes, f'"{name}":[%d,"%s"]'
        assert text.count(entry % tuple(old[name])) == 1, name
        text = text.replace(entry % tuple(old[name]), entry % (len(data), hashlib.sha1(data).hexdigest()[:8]))
    out.save(file, text.encode('utf8'))
    return sum(name in cut and cut[name]['crc'] != v for name, v in crc.items())


def typed(out, D, placed):
    """Levels typed in the sources. The text is taken from the working copy, where others may work too;
    placed: what an earlier full run has put there {path: [[old, now]]}, taken back first"""
    for path in sorted(set(D.typed) | set(placed)):
        text = (REPO/path).read_bytes().decode('utf8')
        for old, now in placed.get(path, []):
            if text.count(now) == 1 and old not in text.replace(now, ''):
                text = text.replace(now, old)
        for old, now in D.typed.get(path, []):
            assert text.count(old) == 1, f'typed: "{old}" is not once in {path}'
            text = text.replace(old, now)
        target = out.folder/path
        if text == (REPO/path).read_bytes().decode('utf8') and not out.all:
            target.unlink(missing_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode('utf8'))


def place(out):
    """Puts a full run into public/ and src/. Files of an earlier run that this one leaves alone go back to the commit"""
    n = back = 0
    every = lists()
    one = ['ground/cells/index.json', 'ground/cells/base.bin', 'ground/covered.bin', 'ground/barriers.bin', 'props/index.json', 'props/cells/index.json', 'props/cells/heights.json',
           'finishes/street-lamps.json', 'src/receivers.json', 'shore/ground/base.bin', 'shore/ground/faces.json', 'shore/index.json']
    for path in one+[f['path'] for k in ('ground', 'props', 'plants', 'beds') for f in every[k]]:
        new, here = out.folder/full(path), REPO/full(path)
        data = new.read_bytes() if new.exists() else committed(full(path))
        if here.read_bytes() != data:
            here.write_bytes(data)
            n, back = n+1, back+(not new.exists())
    for new in [p for k in ('src', 'tools') for p in sorted((out.folder/k).rglob('*'))]:
        here = REPO/new.relative_to(out.folder)
        if new.is_file() and here.read_bytes() != new.read_bytes():
            here.write_bytes(new.read_bytes())
            n += 1
    print(f'  {n} files written into the working copy, {back} of them back to the start commit')
