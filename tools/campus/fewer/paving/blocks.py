"""Paving of single blocks: every block becomes one flat face that reaches the middle of the joints.

A modelled block has a top, bevels around it and sides down into the joint. The page draws the joint and
the bevels from four distances at the corners (src/gpu-joints.js), so only the top is left, and the sides
where the block has no neighbour or stands higher than it.
"""
import json
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from tiles import NONE

KINDS = json.loads((Path(__file__).resolve().parents[4]/'src/joint-kinds.json').read_text(encoding='utf8'))
UNIT = 8192.
LAP = .0006         # metres that a face reaches past the middle of the joint, so that no pinhole shows
REACH = .022        # widest joint
LEVEL = .0005       # stones that differ by less than this in height are level
STEP = .0022        # and where one stands this much higher, its side is drawn
SKEW = .966         # up to 15 degrees an edge runs askew and still has a joint: the wedges of a curved border
START = .01         # jointStart in src/joints.js
FAR = 32000         # a distance so great that no wear is drawn: for sides


def kind_of(names, gap, run, deep, worn=True):
    """The kind of joint (1 to 15) nearest to a gap, a bevel and a depth in metres, of those for `names`."""
    fit = [(i, k) for i, k in enumerate(KINDS, 1) if k['for'] == names]
    fit = [(i, k) for i, k in fit if worn == (not k.get('unworn'))] or fit
    return min((2*abs(k['half']-k['run']-gap*500)+abs(k['run']-run*1000)+3*(bool(k.get('shallow')) != (deep < .008)), i)
               for i, k in fit)[1]


def nearest(a, x):
    return ((x[:, None]-a[None])**2).sum(2).argmin(1)


def side_light(uv, tri, along, p):
    """Light coordinates of the points p on the side of a stone, read off its largest old triangle: half of
    the side, so that the point is moved back into the rectangle around it if it lies beyond."""
    flat = lambda x: np.stack((x[..., [0, 2]]@along, x[..., 1]), -1)
    t = flat(tri)
    a, b = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
    det = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]
    k = abs(det).argmax()
    if abs(det[k]) < 1e-7:
        return uv.reshape(-1, 2)[nearest(tri.reshape(-1, 3), p)]
    d = np.clip(flat(p), t[k].min(0), t[k].max(0))-t[k, 0]
    v, w = (d[:, 0]*b[k, 1]-d[:, 1]*b[k, 0])/det[k], (a[k, 0]*d[:, 1]-a[k, 1]*d[:, 0])/det[k]
    return np.rint(np.stack((1-v-w, v, w), -1)@uv[k].astype(float)).clip(0, 65535).astype(int)


def max_square(a, b, c):
    return np.max([((b-a)**2).sum(1), ((c-b)**2).sum(1), ((a-c)**2).sum(1)], 0)


class Faces:
    """The triangles of one object as they lie in the tiles, split into loose pieces."""

    def __init__(self, book, rows):
        self.rows = rows                                    # tile, face in it
        at, ids = np.empty((len(rows), 3, 3), 'i4'), np.empty((len(rows), 3), 'i4')
        for t in np.unique(rows[:, 0]):
            w = rows[:, 0] == t
            page = book[t]
            ids[w] = page.faces[rows[w, 1]]
            at[w] = page.pos[ids[w]]
        self.ids = ids                                      # corner of the tile
        w, inv = np.unique(at.reshape(-1, 3), axis=0, return_inverse=True)
        self.f = inv.reshape(-1, 3)                         # welded corners
        self.w = w/UNIT
        a, b, c = self.w[self.f].transpose(1, 0, 2)
        x = np.cross(b-a, c-a)
        length = np.linalg.norm(x, axis=1)
        self.n, self.area = x/np.maximum(length, 1e-12)[:, None], length/2
        edge = np.sqrt(max_square(a, b, c))
        self.wide = length/np.maximum(edge, 1e-9)           # height over the longest edge
        e = np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]]])
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(w), len(w))), directed=False)
        lab = lab[self.f[:, 0]]
        order = np.argsort(lab, kind='stable')
        self.pieces = np.split(order, np.flatnonzero(np.diff(lab[order]))+1) if len(order) else []


def outline(faces):
    """The one closed line around welded faces, or None."""
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]).tolist()
    have, follow = {(a, b) for a, b in edges}, {}
    for a, b in have:
        if (b, a) in have:
            continue
        if a in follow:
            return None
        follow[a] = b
    if not follow:
        return None
    a, b = follow.popitem()
    line = [a]
    while b != a:
        line.append(b)
        if b not in follow:
            return None
        b = follow.pop(b)
    return None if follow else line


def corners(q, tol=3e-4):
    """Numbers of the corners of a line that are not on a straight stretch of it."""
    keep, again = list(range(len(q))), True
    while again and len(keep) > 3:
        again = False
        for j in range(len(keep)):
            a, b, c = q[keep[j-1]], q[keep[j]], q[keep[(j+1) % len(keep)]]
            d = c-a
            l = np.hypot(*d)
            if (l < 1e-9 or np.hypot(*(b-a)) < tol or abs(d[0]*(b-a)[1]-d[1]*(b-a)[0])/l < tol
                    and np.dot(b-a, d) >= -tol*l and np.dot(c-b, d) >= -tol*l):
                keep.pop(j)
                again = True
                break
    return keep


def turn(a, b, c):
    """Twice the area of a triangle, more than 0 counter-clockwise."""
    return (b[..., 0]-a[..., 0])*(c[..., 1]-a[..., 1])-(b[..., 1]-a[..., 1])*(c[..., 0]-a[..., 0])


def triangles(q):
    """A flat outline (counter-clockwise) cut into triangles, best shaped first, or None."""
    if len(q) == 3:
        return [(0, 1, 2)]
    left, out = list(range(len(q))), []
    while len(left) > 3:
        best = None
        for j in range(len(left)):
            a, b, c = left[j-1], left[j], left[(j+1) % len(left)]
            x = turn(q[a], q[b], q[c])
            if x <= 1e-10 or any(turn(q[a], q[b], q[k]) >= 0 and turn(q[b], q[c], q[k]) >= 0 and turn(q[c], q[a], q[k]) >= 0
                                 for k in left if k not in (a, b, c)):
                continue
            shape = x/max(np.hypot(*(q[c]-q[a])), 1e-9)**2
            if best is None or shape > best[0]:
                best = shape, j
        if best is None:
            return None
        j = best[1]
        out.append((left[j-1], left[j], left[(j+1) % len(left)]))
        left.pop(j)
    return out+[tuple(left)]


FLIP = np.array([1., -1.])      # x, z of the page to a map seen from above, counter-clockwise


def tops(g):
    """The blocks of an object and the pieces that are none."""
    blocks, left = [], []
    for c in g.pieces:
        up = c[g.n[c, 1] > .9]
        line = None
        if len(up):
            s = g.n[c]@g.n[up[np.argmax(g.area[up])]]
            # A slab that follows the ground may be bent more than that, but no bevel is this wide.
            t = c[(s > .985) | (s > .8) & (g.wide[c] > .012)]
            line = outline(g.f[t])
        if line is None:
            left.append(c)
            continue
        q = g.w[line][:, [0, 2]]*FLIP
        keep = corners(q)
        if len(keep) < 3:
            left.append(c)
            continue
        whole, high, line = q, g.w[line, 1], np.array(line)[keep]
        q = q[keep]
        r = np.roll(q, -1, 0)-q
        length = np.hypot(*r.T)
        u = r/length[:, None]
        out = np.c_[u[:, 1], -u[:, 0]]
        # The heights along every edge: over a crease of the ground it is no straight line.
        edge = [np.arange(a, b+(b <= a)*len(whole)+1) % len(whole) for a, b in zip(keep, np.roll(keep, -1))]
        edge = [((whole[i]-q[e])@u[e], high[i]) for e, i in enumerate(edge)]
        around = g.w[np.unique(g.f[c])]
        run = ((around[:, [0, 2]]*FLIP@out.T)-(q*out).sum(1)).max(0)
        # The plane of the top, and how far the stone reaches below it.
        p = g.w[g.f[t]].reshape(-1, 3)
        off = p[0, [0, 2]]
        level = lambda v: np.c_[v[:, [0, 2]]-off, np.ones(len(v))]
        plane = np.linalg.lstsq(level(p), p[:, 1], rcond=None)[0]
        blocks.append(dict(c=c, t=t, q=q, line=line, u=u, out=out, length=length, run=run, plane=plane, edge=edge,
                           deep=(level(around)@plane-around[:, 1]).max(), rough=abs(level(p)@plane-p[:, 1]).max(), s=s))
    return blocks, left


def neighbours(blocks, step=.02):
    """For every edge of every block: width of the joint, share of the edge that has a neighbour, how much
    higher this block stands than the lowest and than the highest of them. Gives back the points along the
    edges that have a neighbour: place, way out, height, width, block and edge, and place, height, block there."""
    at, own, out, height, start, side_of = [], [], [], [], [], []
    for i, b in enumerate(blocks):
        for e in range(len(b['q'])):
            n = max(1, int(np.ceil(b['length'][e]/step)))
            q = b['q'][e]+((np.arange(n)+.5)/n*b['length'][e])[:, None]*b['u'][e]
            at.append(q)
            own.append(np.full(n, i))
            out.append(np.repeat(b['out'][e][None], n, 0))
            height.append(np.interp((np.arange(n)+.5)/n*b['length'][e], *b['edge'][e]))
            start.append(n)
            side_of.append(np.full(n, e))
    at, own, out, height, side_of = map(np.concatenate, (at, own, out, height, side_of))
    d, j = cKDTree(at).query(at, k=10, distance_upper_bound=REACH+step)
    ok = j < len(at)
    j = np.where(ok, j, 0)
    v = at[j]-at[:, None]
    gap, side = (v*out[:, None]).sum(2), abs(v[..., 0]*out[:, None, 1]-v[..., 1]*out[:, None, 0])
    ok &= (own[j] != own[:, None]) & ((out[j]*out[:, None]).sum(2) < -.95) & (gap > -.004) & (gap < REACH)
    ok &= (side < step*1.01) & (abs(height[j]-height[:, None]) < .034)
    gap = np.where(ok, gap, 9)
    other = j[np.arange(len(j)), gap.argmin(1)]
    gap = gap.min(1)
    above = height-height[other]
    k = a = 0
    for b in blocks:
        rows = []
        for _ in b['q']:
            g, h = gap[a:a+start[k]], above[a:a+start[k]]
            hit = g < 1
            rows.append((np.median(g[hit]), hit.mean(), h[hit].max(), h[hit].min()) if hit.any() else (9, 0, 0, 0))
            a += start[k]
            k += 1
        b['gap'] = np.array(rows, 'f8')
    w = np.flatnonzero(gap < 1)
    o = other[w]
    return at[w], out[w], height[w], gap[w], own[w], side_of[w], at[o], height[o], own[o]


def measure(blocks):
    """Width of the open joint, of the bevel and the depth, the middle of all blocks, in metres, and
    whether the joints differ so much that every block needs a kind of its own."""
    gap, run = np.concatenate([b['gap'] for b in blocks]), np.concatenate([b['run'] for b in blocks])
    joined = gap[:, 1] > .5
    run = float(np.median(run))
    deep = float(np.median([b['deep'] for b in blocks]))
    if not joined.any():
        return .004, run, deep, False
    low, mid, high = np.percentile(gap[joined, 0], (10, 50, 90))
    return mid-2*run, run, deep, high-low > .0016


SIDES = np.array([(-1, 0), (1, 0), (0, -1), (0, 1)])


def done(g, b, book):
    """Whether this stone has a kind of joint already."""
    page, corner = book[g.rows[b['t'][0], 0]].tile, g.ids[b['t'][0], 0]
    return page.first <= corner < page.first+len(page.edges) and page.edges[corner-page.first].max() > FAR+500


def worn_edges(g, blocks, book):
    """Whether the page draws chips and dirt along the edges of a stone today. It never does where one cannot
    tell the stones from other concrete (finish 0 and 4); then the answer is yes and means nothing."""
    data, flag = [], {}
    tiles = [t for t in np.unique(g.rows[:, 0]) if np.isin(book[t].ink[:, 3], (9, 11)).any()]
    for t in tiles:
        page = book[t]
        data += [np.array([len(page.pos), page.faces.size], '<u4'), page.pos.astype('<f4')/8192, page.faces.astype('<u4'), page.ink]
    if tiles:
        got = subprocess.run(['node', str(Path(__file__).with_name('worn.mjs'))], input=b''.join(x.tobytes() for x in data),
                             stdout=subprocess.PIPE, check=True).stdout
        for t in tiles:
            flag[t], got = np.frombuffer(got[:len(book[t].pos)], '?'), got[len(book[t].pos):]
    for b in blocks:
        t, corner = g.rows[b['t'], 0], g.ids[b['t']]
        ink = np.array([book[x].ink[c[0], 3] for x, c in zip(t, corner)])
        b['worn'] = not np.isin(ink, (9, 11)).any() or any(flag[x][c].any() for x, c in zip(t, corner) if x in flag)


def flatten(book, rows, edit, names='paving'):
    """Replaces the blocks among the faces `rows` (tile, face) by flat tops with a kind of joint for `names`."""
    g = Faces(book, rows)
    blocks, left = tops(g)
    log = Counter(faces=len(rows), blocks=len(blocks), left=sum(map(len, left)))
    if not blocks:
        return log
    every, points = blocks, neighbours(blocks)
    for b in every:
        b['top'], b['under'] = (np.array([b['plane'][0], -b['plane'][1]]), 0.), np.zeros(len(b['q']), '?')
    old = [b for b in blocks if done(g, b, book)]
    if old:
        log['before'], log['blocks'] = sum(len(b['c']) for b in old), len(blocks)-len(old)
        blocks = [b for b in blocks if not done(g, b, book)]
        if not blocks:
            return log
    gap, run, deep, uneven = measure(blocks)
    worn_edges(g, blocks, book)
    for b in blocks:
        own = gap
        if uneven and (b['gap'][:, 1] > .5).any():
            own = np.median(b['gap'][b['gap'][:, 1] > .5, 0])-2*run
        b['kind'] = kind_of(names, own, run, deep, b['worn'])
        log[f"kind {b['kind']}"] += 1
        # Lower than all its neighbours along these edges: there it goes on below them.
        b['under'] = (b['gap'][:, 2] < -LEVEL) & (b['gap'][:, 1] > .95) & (b['rough'] < LEVEL)
        b['shape'] = shape(g, b, book)
    # A block that does not go on below its neighbour may lie lower than before, and bare the edge of the next.
    while again := covered(every, points):
        for b in again:
            b['shape'] = shape(g, b, book)
        log['not under'] += len(again)
    for b in blocks:
        flat(g, b, book, edit, log)
    return log


def spell(distances, code):
    """Metres and a kind of joint as the tile keeps them, see jointLanes() in src/gpu-joints.js."""
    return np.clip(np.rint((distances+START)*10000), 0, FAR).astype('i4')+32768*((code >> np.arange(4)) & 1)


def covered(blocks, points):
    """Leaves in `under` only the edges along which the new tops of the neighbours lie over that of the block.
    Gives back the blocks for which that changes something."""
    at, out, height, gap, own, side, there, high, other = points
    slope, lift = (np.array([b['top'][k] for b in blocks]) for k in range(2))

    def level(block, x, start, y):
        """Height of the new top at x, from a point on the old edge."""
        return y+((x-start)*slope[block]).sum(1)+lift[block]
    bare = np.zeros(len(at), '?')
    for far in (.003, START):
        x = at+out*(gap/2+far)[:, None]
        bare |= level(other, x, there, high)-level(own, x, at, height) < .0002
    changed = set()
    for i, e in {*zip(own[bare].tolist(), side[bare].tolist())}:
        if blocks[i]['under'][e]:
            blocks[i]['under'][e] = False
            changed.add(i)
    return [blocks[i] for i in changed]


def shape(g, b, book):
    """The flat top of a block: new corners, triangles, how far the old top lies off, how much higher it lies,
    the light. Sets b['top']: slope and how much higher the new one lies; for a block that stays modelled the depth
    of its rounded edge."""
    c, t, q, gap, code = b['c'], b['t'], b['q'], b['gap'], b['kind']
    half, run = KINDS[code-1]['half']/1000, KINDS[code-1]['run']/1000
    n, joined = len(q), gap[:, 1] > .3
    grow = np.where(joined, np.clip(gap[:, 0], 0, REACH)/2+LAP, b['run'])
    # Under a stone that stands higher it goes on for a bit, or one would look through the crack below its edge
    # from the side. Where it might come out on top, no further than the joint is dark.
    under = np.where(b['under'], START, half-run)
    grow = grow+np.where(joined & (gap[:, 3] < -LEVEL), np.clip(under, 0, half+START-grow), 0)
    # The new outline: every line moved outward, corners where they meet.
    d, new = (q*b['out']).sum(1)+grow, np.empty_like(q)
    for e in range(n):
        m = np.array([b['out'][e-1], b['out'][e]])
        new[e] = np.linalg.solve(m, [d[e-1], d[e]]) if abs(np.linalg.det(m)) > .05 else q[e]+b['out'][e]*grow[e]
        far = np.hypot(*(new[e]-q[e]))
        if far > .03:
            new[e] = q[e]+(new[e]-q[e])*.03/far
    cut = triangles(new)
    slope = np.array([b['plane'][0], -b['plane'][1]])
    b['top'] = slope, -.003
    if cut is None or not joined.any() and len(cut) >= len(c):
        return None
    y = g.w[b['line'], 1]+(new-q)@slope
    old = g.w[g.f[t]]
    old = np.concatenate([*old.transpose(1, 0, 2), *((old+np.roll(old, 1, 1))/2).transpose(1, 0, 2), old.mean(1)])

    def bend(cut):
        """How far the old top lies off the new one, and how far above it."""
        high = low = 0.
        for tri in cut:
            m = np.c_[new[list(tri)], np.ones(3)]
            if abs(np.linalg.det(m)) < 1e-9:
                return 9, 9
            w = np.linalg.solve(m.T, np.c_[old[:, 0], -old[:, 2], np.ones(len(old))].T).T
            inside = (w > -.02).all(1)
            if inside.any():
                off = old[inside, 1]-w[inside]@y[list(tri)]
                high, low = max(high, off.max()), max(low, -off.min())
        return max(high, low), high

    # Home is the tile with most of the top, rather one that people walk on.
    tile = g.rows[t, 0]
    pages = np.unique(tile)
    home = max(pages, key=lambda x: g.area[t[tile == x]].sum()*(1 if book.tier[x] < 2 else .3))
    page, mine = book[home], t[tile == home]
    ref, spot = g.ids[mine].ravel(), g.w[g.f[mine]].reshape(-1, 3)[:, [0, 2]]*FLIP
    light = page.uv[page.lit[g.rows[mine, 1]]].reshape(-1, 2) if page.uv is not None else np.full((len(ref), 2), NONE)
    has, zero, fit, split = light[:, 0] != NONE, None, None, False
    if has.sum() >= 3:
        zero = spot[has][0]
        m = np.c_[spot[has]-zero, np.ones(has.sum())]
        fit, _, rank, _ = np.linalg.lstsq(m, light[has].astype('f8'), rcond=None)
        # Where another tile has a part of the top, this one has no light for it.
        split = rank < 3 or abs(m@fit-light[has]).max() > 4 or len(mine) < len(t) or not has.all()
    if n == 4:      # the diagonal that follows a bent top better
        both = [x for x in ([(0, 1, 2), (0, 2, 3)], [(1, 2, 3), (1, 3, 0)]) if all(turn(*new[list(y)]) > 0 for y in x)]
        (off, lift), cut = min(((bend(x), x) for x in both or [cut]), key=lambda x: x[0][0])
    else:
        off, lift = bend(cut)
    # Four distances along and across the longest edge.
    e0 = int(np.argmax(b['length']))
    axes = np.array([b['u'][e0], -b['out'][e0]])
    away = b['out']@axes.T@SIDES.T > SKEW
    lanes = [on[np.argmax(b['length'][on])] if len(on) else -1 for on in map(np.flatnonzero, away.T)]
    # A joint along a cut at a slant cannot be spelled in four distances: such a stone stays modelled.
    drawn = [any(on >= 0 and abs((new[on]-new[[e, (e+1) % n]])@b['out'][on]).max() < .001 for on in lanes) for e in range(n)]
    b['slant'] = b['length'][joined & ~np.array(drawn)].sum() > .03
    if b['slant']:
        return None

    # Never below the old top: the ground lies directly beneath.
    b['top'] = slope, lift+.0002 if off <= .0008 and not split else 0.
    return joined, half, run, grow, new, cut, y, slope, off, axes, lanes, tile, pages, home, page, ref, spot, light, has, zero, fit, split


def flat(g, b, book, edit, log):
    if b['shape'] is None:
        log['left'] += len(b['c'])
        log['cut at a slant'] += int(b.get('slant', False))
        return
    c, t, q, gap, n = b['c'], b['t'], b['q'], b['gap'], len(b['q'])
    (joined, half, run, grow, new, cut, y, slope, off, axes, lanes, tile, pages, home, page, ref, spot, light, has, zero, fit,
     split) = b['shape']

    def distances(points):
        o = np.empty((len(points), 4))
        for j, on in enumerate(lanes):
            if on < 0:
                o[:, j] = (new@axes.T@SIDES[j]).max()-points@axes.T@SIDES[j]+.5
            else:
                # The edge of the top lies `half` from the middle of a joint of this kind, however wide this one is.
                o[:, j] = (new[on]-points)@b['out'][on]+(half-grow[on] if joined[on] else half-run)
        return spell(o, b['kind'])

    if off > .0008 or split:
        # Bent over a crease of the ground, or its light lies in several pieces or tiles: the old triangles, each in
        # its own file with its own light, only the outer corners move out.
        ids, inv = np.unique(g.f[t], return_inverse=True)
        inv = inv.reshape(-1, 3)
        xy, height = g.w[ids][:, [0, 2]]*FLIP, g.w[ids, 1].copy()
        moved = xy.copy()
        for j, x in enumerate(xy):
            at = np.flatnonzero((abs(q-x) < 2e-4).all(1))
            on = np.flatnonzero(abs((q*b['out']).sum(1)-b['out']@x) < 3e-4)
            if len(at):
                moved[j] = new[at[0]]
            elif len(on):
                moved[j] = x+b['out'][on[0]]*grow[on[0]]
        if (turn(*moved[inv].transpose(1, 0, 2)) < 0).any():
            log['left'] += len(c)
            return
        height += (moved-xy)@slope
        far = distances(moved)
        for x in pages:
            w, p = np.flatnonzero(tile == x), book[x]
            lit, own, at = p.lit[g.rows[t[w], 1]].ravel(), g.ids[t[w]].ravel(), inv[w].ravel()
            _, first, back = np.unique(lit.astype('i8')*4096+at, return_index=True, return_inverse=True)
            at = at[first]
            edit(x).add(np.c_[moved[at, 0], height[at], -moved[at, 1]], p.ink[own[first]], p.normal[own[first]],
                        p.uv[lit[first]] if p.uv is not None else None, far[at], back.reshape(-1, 3))
        log['bent' if off > .0008 else 'split'] += 1
        log['new'] += len(inv)
    else:
        y = y+b['top'][1]
        j = nearest(spot, q)
        if fit is not None:
            uv = np.rint(np.clip(np.c_[q-zero, np.ones(n)]@fit, light[has].min(0), light[has].max(0))).astype('i4')
        else:
            uv = light[j]
        edit(home).add(np.c_[new[:, 0], y, -new[:, 1]], page.ink[ref[j]], page.normal[ref[j]], uv, distances(new), np.array(cut))
        log['new'] += len(cut)
    # The sides that show stay, straight down from the new edge.
    side, step = c[abs(b['s']) < .3], joined & (gap[:, 2] > STEP)
    if len(side):
        facing = g.n[side][:, [0, 2]]*FLIP
        for e in np.flatnonzero(~joined | step):
            w = side[facing@b['out'][e] > .9]
            if not len(w):
                continue
            a = (e+1) % n
            deep = min(b['deep'], gap[e, 2]+.004) if joined[e] else b['deep']
            top = np.array([[new[e, 0], y[e], -new[e, 1]], [new[a, 0], y[a], -new[a, 1]]])
            if off > .0008 and len(b['edge'][e][0]) > 2:        # along the crease
                far, high = (v[1:-1] for v in b['edge'][e])
                x = q[e]+far[:, None]*b['u'][e]+grow[e]*b['out'][e]
                top = np.r_[top[:1], np.c_[x[:, 0], high+grow[e]*(b['out'][e]@slope), -x[:, 1]], top[1:]]
            k = len(top)
            p = np.r_[top, top-[0, deep, 0]]
            i = np.arange(k-1)
            two = np.r_[np.c_[i, i+k+1, i+1], np.c_[i, i+k, i+k+1]]
            # In the tile where it was, that is where its light is.
            w = w[g.area[w].argsort()[::-1]]
            own = g.rows[w[0], 0]
            w = w[g.rows[w, 0] == own]
            page, uv = book[own], None
            if page.uv is not None:
                uv = side_light(page.uv[page.lit[g.rows[w, 1]]], g.w[g.f[w]], np.array([-b['out'][e, 1], -b['out'][e, 0]]), p)
            normal = np.rint(127*np.array([b['out'][e, 0], 0, -b['out'][e, 1]])).astype('i1')
            edit(own).add(p, np.repeat(page.ink[g.ids[w[0], 0]][None], 2*k, 0), np.repeat(normal[None], 2*k, 0), uv,
                          np.full((2*k, 4), FAR), two)
            log['sides'] += len(two)
    for x in np.unique(g.rows[c, 0]):
        edit(x).drop.append(g.rows[c[g.rows[c, 0] == x], 1])
