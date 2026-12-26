"""Light pages for the flat faces of a room: who sees them, charts, filter, files.
Used by export_rooms.py. room_trace.py has the light itself.

Points are metres relative to the finished floor in the axes of the web page,
soups are corners of triangles as export_rooms.extract() stores them.
"""
from concurrent.futures import ThreadPoolExecutor
import io
import shutil
import struct
import subprocess

import numpy as np
from scipy.ndimage import distance_transform_edt, uniform_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import room_trace as rt

PAGE, GUTTER = 642, 2
LEAN = 1.5
LIMIT = PAGE-2*GUTTER                       # texels of a chart in either direction
CELL = .4                                   # large charts are cut on this grid, whole texels of all fine sizes
LEAST, LEAST_TOP = .25, .1                  # m2 worth a chart, and for the tops of furniture
TOP, FLOOR, WALL, CEILING = .025, .04, .05, .08
NEAR = 6.
MOST = 18                                   # pages of a building
SHIFT = 16                                  # steps of the gain per doubling
DEEP = .01, .08                             # sky share between which it joins the light


def unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def axes(walk):
    a = np.radians(walk['turn'])
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, -s], [-s, 0, -c], [0, 1, 0]])


def place(walk, points):
    """From u, v and height to the axes of the page."""
    return np.asarray(points, 'f8') @ axes(walk)


# Yards below a storey that juts out and corners far from the rooms, as u, v and height
# of an eye: no other eye stands there, and the walls would stay black.
YARDS = {'ANGU': [(u, v, h) for u in (-12, -8, -4) for v in (21, 23) for h in (-.8, -4)]+[(u, v, 1.6) for u in (15, 19) for v in (-51, -47)]}

# Rests of old walls that a room has to draw again, in lanes where hardly any light
# arrives. The light of the campus is far brighter there, and the rest stood black
# between published walls: u0, v0, z0, u1, v1, z1 and the least share of the sky.
LANES = {'ANGU': [(-23.9, 19.05, -6.6, -3.5, 19.25, -.84, .055)]}


def eyes(tracer, walk, stand, code=None):
    """Where visitors look from: everywhere they can stand, and the streets
    around, unless those lie under a roof. Courts and sunken yards between the
    wings count as streets."""
    inside = np.asarray(stand, 'f8')
    # Every second place is enough, they lie .8 m apart.
    inside = inside[(np.rint(inside[:, 0]/.8)+np.rint(inside[:, 1]/.8)) % 2 == 0]+[0, 0, 1.6]
    lo, hi = inside[:, :2].min(0), inside[:, :2].max(0)
    grid = np.stack(np.meshgrid(*(np.arange(l-16, h+16, 2.5) for l, h in zip(lo, hi))), -1).reshape(-1, 2)
    ring = ((grid < lo-3) | (grid > hi+3)).any(1)
    yard = grid[~ring & (cKDTree(inside[:, :2]).query(grid)[0] > 1.5)]
    out = np.concatenate([np.column_stack((q, np.full(len(q), h))) for q in (grid[ring], yard) for h in (1.6, 4.)])
    depth = tracer.hit(place(walk, out[len(out)-len(yard):]), np.tile([0, -1., 0], (len(yard), 1)))[0]
    low = (depth > 6) & (depth < 14)
    out = place(walk, np.concatenate((out, np.column_stack((yard[low], 5.6-depth[low])))))
    sky = tracer.hit(out, np.tile([0, 1., 0], (len(out), 1)))[1] < 0
    return place(walk, inside), np.concatenate((out[sky], place(walk, np.reshape(YARDS.get(code, []), (-1, 3)))))


def visibility(tracer, tri, inside, outside):
    """Points on every triangle with the distance of the nearest eye before and
    behind it: triangle, position, n x 2 distances. 1e6 where nobody looks."""
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    area = np.linalg.norm(n, axis=1)/2
    count = 7+np.ceil(area/.1).astype(int)
    ids = np.repeat(np.arange(len(tri)), count)
    k = np.arange(len(ids))-np.repeat(np.cumsum(count)-count, count)
    # Close to the three corners, then an even scatter. Of a long triangle
    # behind a board often only the last centimetres of a corner look out, and
    # stayed black. So each corner has a second point a finger's width away.
    r = np.sqrt((k*.75487766+.5) % 1)
    s = (k*.56984029+.5) % 1
    w = np.stack((1-r, r*(1-s), r*s), 1)
    for i in range(3):
        w[k == i] = np.where(np.arange(3) == i, .94, .03)
        a, b = (np.minimum(.03, .012/np.maximum(np.linalg.norm(tri[:, (i+q) % 3]-tri[:, i], axis=1), 1e-6)) for q in (1, 2))
        w[k == 3+i] = np.roll(np.stack((1-a-b, a, b), 1), i, 1)
    p = np.einsum('ij,ijk->ik', w, tri[ids])
    view = tracer.look(p, unit(n)[ids], inside)
    if len(outside):
        far = tracer.look(p, unit(n)[ids], outside)
        view = np.minimum(view, np.maximum(far, 4.*(far < 1e5)))
    return ids, p, view


def abut(tri, n, offset, edges):
    """Pairs of triangles in one plane whose open edges lie side by side for five
    centimetres or more. edges: numbers of the edges, three for each triangle."""
    f, k = edges//3, edges % 3
    p, q = tri[f, k], tri[f, (k+1) % 3]
    way = unit(q-p)
    long = np.linalg.norm(q-p, axis=1) > .05
    f, p, q, way = f[long], p[long], q[long], way[long]
    # A direction without a sign, then all edges of one straight line together
    lead = np.where(abs(way).argmax(1)[:, None] == np.arange(3), way, 0).sum(1)
    way = way*np.where(lead < 0, -1, 1)[:, None]
    foot = p-way*dot(p, way)[:, None]
    a, b = dot(p, way), dot(q, way)
    a, b = np.minimum(a, b), np.maximum(a, b)
    out = [[], []]
    # Twice, with the grid shifted by half, or a line on its border would part
    for shift in (0, .5):
        code = np.column_stack((np.floor(foot/.004+shift), np.floor(way/.02+shift), np.floor(n[f]/.05+shift))).astype('i8')
        _, line = np.unique(code, axis=0, return_inverse=True)
        line = line.ravel()
        order = np.lexsort((a, line))
        for step in range(1, 24):
            i, j = order[:-step], order[step:]
            on = (line[i] == line[j]) & (np.minimum(b[i], b[j])-a[j] > .05) & (dot(n[f[i]], n[f[j]]) > .99995) & \
                (abs(offset[f[i]]-offset[f[j]]) < .002) & (np.linalg.norm(foot[i]-foot[j], axis=1) < .001) & (dot(way[i], way[j]) > .9999)
            out[0].append(f[i[on]])
            out[1].append(f[j[on]])
    return tuple(np.concatenate(q) for q in out)


def planes(tri, usable):
    """Connected flat patches: a number per triangle, -1 for the unusable. Edges
    count as shared when their corners agree within a quarter of a millimetre."""
    ids = np.flatnonzero(usable)
    q = np.rint(tri[ids]*4096).astype('i4')
    _, weld = np.unique(np.ascontiguousarray(q.reshape(-1, 3)).view('V12').ravel(), return_inverse=True)
    weld = weld.reshape(-1, 3).astype('i8')
    n = unit(np.cross(tri[ids, 1]-tri[ids, 0], tri[ids, 2]-tri[ids, 0]))
    offset = dot(n, tri[ids].mean(1))
    a, b = weld.ravel(), weld[:, [1, 2, 0]].ravel()
    key = np.minimum(a, b)*(weld.max()+1)+np.maximum(a, b)
    order = np.argsort(key, kind='stable')
    left, right = [], []
    alone = np.ones(len(key), bool)
    for step in (1, 2, 3):
        i, j = order[:-step], order[step:]
        same = key[i] == key[j]
        f, g = i[same]//3, j[same]//3
        flat = (dot(n[f], n[g]) > .99995) & (abs(offset[f]-offset[g]) < .002)
        left.append(f[flat])
        right.append(g[flat])
        alone[i[same][flat]] = alone[j[same][flat]] = False
    # Pieces of one board or wall can also meet without a common corner, the
    # strips above and beside a window for instance.
    f, g = abut(tri[ids], n, offset, np.flatnonzero(alone))
    left.append(f)
    right.append(g)
    left, right = np.concatenate(left), np.concatenate(right)
    _, part = connected_components(coo_matrix((np.ones(len(left), 'u1'), (left, right)), shape=(len(ids),)*2), directed=False)
    out = np.full(len(tri), -1)
    out[ids] = part
    return out


class Chart:
    """Part of a flat patch in one rectangle of a page."""
    __slots__ = ('frame', 'normal', 'step', 'size', 'source', 'uv', 'weight', 'parent')


def charts(soup, tri, patch, u, points, scale=1.):
    """Cut the patches worth a chart into rectangles. patch: from planes(), u:
    an axis of the building, points: from visibility(). Returns each Chart with
    the triangles of its whole patch, and which triangles have one."""
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    area = np.linalg.norm(n, axis=1)/2
    count = patch.max()+1
    use = patch >= 0
    size = np.bincount(patch[use], area[use], count)
    mean = unit(np.stack([np.bincount(patch[use], n[use, k], count) for k in range(3)], 1))
    loose = np.bincount(patch[use], (~soup['fabric'][use]), count) > 0
    up = mean[:, 1]
    top = loose & (up > .9) & (size < 8)
    worth = (size >= np.where(top, LEAST_TOP, LEAST))
    chosen = np.flatnonzero(use & worth[np.maximum(patch, 0)])
    order = chosen[np.argsort(patch[chosen], kind='stable')]
    starts = np.flatnonzero(np.r_[True, np.diff(patch[order]) != 0, True])
    seen_tri, seen_at, view = points
    rows = np.argsort(seen_tri, kind='stable')
    first = np.searchsorted(seen_tri[rows], np.arange(len(tri)+1))
    found, taken = [], np.zeros(len(tri), bool)
    for a, b in zip(starts[:-1], starts[1:]):
        ids = order[a:b]
        k = patch[ids[0]]
        normal = mean[k]
        e = u-normal*dot(u, normal) if abs(normal[1]) > .7 else np.cross([0, 1, 0], normal)
        e = unit(e)
        f = np.cross(normal, e)
        p = tri[ids]
        origin = p[0, 0]
        flat = np.stack((dot(p-origin, e), dot(p-origin, f)), -1)
        # The turn with the smallest rectangle, among the longest edges
        edge = flat[:, [1, 2, 0]]-flat
        length = np.hypot(edge[..., 0], edge[..., 1])
        angle = np.arctan2(edge[..., 1], edge[..., 0]) % (np.pi/2)
        bins = np.bincount((angle.ravel()/(np.pi/2)*180).astype(int) % 180, length.ravel(), 180)
        best = None
        for q in np.argsort(-bins)[:5]:
            member = (angle.ravel()/(np.pi/2)*180).astype(int) % 180 == q
            if not member.any():
                continue
            t = angle.ravel()[member][length.ravel()[member].argmax()]
            r = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
            z = flat.reshape(-1, 2) @ r.T
            box = np.prod(np.ptp(z, axis=0))
            if best is None or box < best[0]*.995:
                best = box, r
        r = best[1]
        uv = flat @ r.T
        low = uv.min((0, 1))
        uv -= low
        wide = np.ptp(uv.reshape(-1, 2), axis=0)
        # Strips a few centimetres wide have light at their corners only.
        if size[k]/wide.max() < .07:
            continue
        e, f = r[0, 0]*e+r[0, 1]*f, r[1, 0]*e+r[1, 1]*f
        corner = origin+low[0]*e+low[1]*f
        rows_k = np.concatenate([rows[first[i]:first[i+1]] for i in ids])
        spots = np.stack((dot(seen_at[rows_k]-corner, e), dot(seen_at[rows_k]-corner, f)), -1)
        dist = view[rows_k, 0]
        usual = TOP if top[k] else FLOOR if up[k] > .7 else CEILING if up[k] < -.7 else WALL
        # The normal over the patch, for walls whose flat pieces follow a curve
        given = soup['normals'].reshape(-1, 3, 3)[ids].reshape(-1, 3)
        A = np.column_stack((np.ones(3*len(ids)), uv.reshape(-1, 2)))
        bend = np.linalg.lstsq(A, given, rcond=None)[0]
        if abs(A @ bend-given).max() > .05 or abs(unit(bend[0]) @ normal) < .5:
            bend = np.stack((normal, normal*0, normal*0))
        whole = uv
        taken[ids] = True
        weights = np.tile(np.eye(3), (len(ids), 1, 1))
        todo = [(uv, weights, ids)]
        while todo:
            uv, w, source = todo.pop()
            if not len(uv):
                continue
            lo, hi = uv.min((0, 1)), uv.max((0, 1))
            within = ((spots > lo-.3) & (spots < hi+.3)).all(1)
            near = dist[within].min() if within.any() else dist.min()
            step = scale*(usual if near < NEAR else .15 if near < 15 else .25)
            # Nobody looks closely at what is large and far, small things keep a few texels.
            step = min(step, max(usual, wide.max()/6))
            base = np.floor(lo/step+1e-6)*step
            extent = np.ceil((hi-base)/step-1e-4).astype(int)
            side = uv[:, 1:]-uv[:, :1]
            waste = np.prod(extent)-abs(side[:, 0, 0]*side[:, 1, 1]-side[:, 0, 1]*side[:, 1, 0]).sum()/2/step**2
            lines = []
            for axis in (0, 1):
                grid = np.arange(np.ceil(lo[axis]/CELL+.5), np.floor(hi[axis]/CELL-.5)+1)*CELL
                if len(grid):
                    lines.append((axis, grid))
            mixed = near < NEAR and step == usual*scale and np.prod(extent) > 40000 and \
                (dist[within] > NEAR+1).mean() > .35
            if lines and (extent.max() > LIMIT or waste > 6000 or mixed):
                # The cut that leaves the smallest rectangles, near the middle if equal
                best = None
                for axis, grid in lines:
                    for line in grid[np.unique(np.linspace(0, len(grid)-1, 24).astype(int))]:
                        cost = 0.
                        for half in (0, 1):
                            side = uv[:, :, axis].min(1) < line-1e-6 if half == 0 else uv[:, :, axis].max(1) > line+1e-6
                            if not side.any():
                                continue
                            l, h = uv[side].min((0, 1)), uv[side].max((0, 1))
                            if half == 0:
                                h[axis] = min(h[axis], line)
                            else:
                                l[axis] = max(l[axis], line)
                            texel = step
                            if mixed:
                                part = ((spots > l) & (spots < h)).all(1)
                                texel = step if part.any() and dist[part].min() < NEAR else .15*scale
                            cost += np.prod((h-l)/texel+6)
                        cost *= 1+.15*abs(2*(line-lo[axis])/(hi[axis]-lo[axis])-1)
                        if extent.max() > LIMIT and axis != extent.argmax():
                            cost *= 4
                        if best is None or cost < best[0]:
                            best = cost, axis, line
                if extent.max() > LIMIT or best[0] < .8*np.prod(extent):
                    todo += split(uv, w, source, best[1], best[2])
                    continue
            c = Chart()
            c.step, c.size, c.parent = step, extent, k
            c.frame = np.stack((corner+base[0]*e+base[1]*f, step*e, step*f))
            c.normal = np.stack((bend[0]+base @ bend[1:], step*bend[1], step*bend[2]))
            c.source, c.weight, c.uv = source, w, (uv-base)/step
            if extent[0] > extent[1]:
                # Upright charts leave fewer gaps on a page.
                c.size, c.uv, c.frame, c.normal = extent[::-1], c.uv[..., ::-1], c.frame[[0, 2, 1]], c.normal[[0, 2, 1]]
                found.append((c, whole[..., ::-1], base[::-1]))
            else:
                found.append((c, whole, base))
    return found, taken


def split(uv, w, source, axis, line):
    """Split triangles along a line. w has the weights of the corners of the
    triangle each piece comes from."""
    side = uv[:, :, axis]-line
    side = np.where(abs(side) < 1e-6, 0, side)
    low = (side <= 0).all(1)
    high = ~low & (side >= 0).all(1)
    out = [[[uv[low]], [w[low]], [source[low]]], [[uv[high]], [w[high]], [source[high]]]]
    for i in np.flatnonzero(~low & ~high):
        for half, sign in ((0, -1), (1, 1)):
            p, q = [], []
            for k in range(3):
                m = (k+1) % 3
                if sign*side[i, k] >= 0:
                    p.append(uv[i, k])
                    q.append(w[i, k])
                if side[i, k]*side[i, m] < 0:
                    t = side[i, k]/(side[i, k]-side[i, m])
                    p.append(uv[i, k]+(uv[i, m]-uv[i, k])*t)
                    q.append(w[i, k]+(w[i, m]-w[i, k])*t)
            for k in range(1, len(p)-1):
                out[half][0].append(np.array([[p[0], p[k], p[k+1]]]))
                out[half][1].append(np.array([[q[0], q[k], q[k+1]]]))
                out[half][2].append(source[i:i+1])
    return [tuple(np.concatenate(z) for z in half) for half in out]


def pack(sizes):
    """Place upright rectangles, the highest first, each on the first page with
    room and there as far up as it goes. Everything starts on even texels."""
    page, at, depth = np.empty(len(sizes), int), np.empty((len(sizes), 2), int), []
    for i in np.lexsort((-sizes[:, 0], -sizes[:, 1])):
        w, h = sizes[i]
        for p in range(len(depth)+1):
            if p == len(depth):
                depth.append(np.zeros(PAGE//2, int))
            y = np.lib.stride_tricks.sliding_window_view(depth[p], w//2).max(1)
            x = y.argmin()
            if y[x]+h <= PAGE:
                break
        page[i], at[i] = p, (2*x, y[x])
        depth[p][x:x+w//2] = y[x]+h
    return page, at, len(depth)


def coverage(uv, size):
    """Which of the 4 x 4 points of each texel lie on the chart, as 16 bits.
    uv: triangles in texels, size with the gutter around, which starts at -2."""
    w, h = size
    t = (uv.astype('f8')+GUTTER)*4-.5            # points of the grid at whole numbers
    lo, hi = np.ceil(t[:, :, 1].min(1)-1e-6).astype(int), np.floor(t[:, :, 1].max(1)+1e-6).astype(int)
    lo, hi = np.maximum(lo, 0), np.minimum(hi, 4*h-1)
    rows = np.maximum(hi-lo+1, 0)
    ids = np.repeat(np.arange(len(t)), rows)
    y = np.arange(len(ids))-np.repeat(np.cumsum(rows)-rows, rows)+np.repeat(lo, rows)
    left, right = np.full(len(ids), np.inf), np.full(len(ids), -np.inf)
    for k in range(3):
        a, b = t[ids, k], t[ids, (k+1) % 3]
        rise = b[:, 1]-a[:, 1]
        ok = (np.minimum(a[:, 1], b[:, 1]) <= y+1e-6) & (np.maximum(a[:, 1], b[:, 1]) >= y-1e-6)
        s = np.clip((y-a[:, 1])/np.where(abs(rise) < 1e-9, 1, rise), 0, 1)
        flat = abs(rise) < 1e-9
        x0 = np.where(flat, np.minimum(a[:, 0], b[:, 0]), a[:, 0]+s*(b[:, 0]-a[:, 0]))
        x1 = np.where(flat, np.maximum(a[:, 0], b[:, 0]), x0)
        left = np.where(ok, np.minimum(left, x0), left)
        right = np.where(ok, np.maximum(right, x1), right)
    x0 = np.maximum(np.ceil(left-1e-6), 0)
    x1 = np.minimum(np.floor(right+1e-6), 4*w-1)
    ok = x1 >= x0
    grid = np.zeros((4*h, 4*w+1), 'i4')
    np.add.at(grid, (y[ok], x0[ok].astype(int)), 1)
    np.add.at(grid, (y[ok], x1[ok].astype(int)+1), -1)
    inside = (np.cumsum(grid, 1)[:, :-1] > 0).reshape(h, 4, w, 4).transpose(0, 2, 1, 3).reshape(h, w, 16)
    return (inside << np.arange(16)).sum(-1).astype('i4')


def fill(image, ok):
    """Continue the open texels into walls, objects and the gutter: the nearest
    at the edge, further in ever wider averages, which cost no bytes."""
    if ok.all() or not ok.any():
        return image
    far, (y, x) = distance_transform_edt(~ok, return_indices=True)
    out = image[y, x]
    if far.max() <= 3:
        return out
    steps = [(np.where(ok[..., None], image, 0), ok.astype('f4')[..., None])]
    while not steps[-1][1].all():
        a, w = (np.pad(q, ((0, q.shape[0] % 2), (0, q.shape[1] % 2), (0, 0))) for q in steps[-1])
        steps.append(tuple(q[::2, ::2]+q[1::2, ::2]+q[::2, 1::2]+q[1::2, 1::2] for q in (a, w)))
    wide = steps[-1][0]/steps[-1][1]
    for a, w in steps[-2::-1]:
        wide = np.pad(wide, ((1, 1), (1, 1), (0, 0)), 'edge')
        # Between the centres of the four coarse texels around
        wide = (wide[:, :-1]*.25+wide[:, 1:]*.75, wide[:, :-1]*.75+wide[:, 1:]*.25)
        wide = np.stack((wide[0][:, :-1], wide[1][:, 1:]), 2).reshape(wide[0].shape[0], -1, image.shape[2])
        wide = np.stack((wide[:-1]*.25+wide[1:]*.75, wide[:-1]*.75+wide[1:]*.25), 0)
        wide = np.stack((wide[0][:-1], wide[1][1:]), 1).reshape(-1, wide.shape[2], image.shape[2])[:a.shape[0], :a.shape[1]]
        wide = np.where(w > 0, a/np.maximum(w, 1e-9), wide)
    return np.where(far[..., None] > 3, wide, out)


def times(light, sky, k):
    """Light and sky share at one time of day. Deep inside a room so little sky
    is left that its byte has steps of ten percent and more. There its light
    joins the rest, which has a range of its own on every chart."""
    share = np.maximum(light[..., rt.SKY], 0)
    s = ((share-DEEP[0])/(DEEP[1]-DEEP[0])).clip(0, 1)
    s = s*s*(3-2*s)
    return np.maximum(light[..., 1+3*k:4+3*k], 0)+(share*(1-s))[..., None]*sky[k], share*s


def tilt(light, k, sky):
    """How the light changes when the surface leans, relative to the light. It
    may stay soft: sharp or strong colours in the picture would cost many bytes
    and spill into the share of the sky between them."""
    whole = light[..., 1+3*k:4+3*k] @ rt.LUMA+light[..., rt.SKY]*(sky[k] if k < 3 else 0)
    lean = light[..., rt.TILT+2*k:rt.TILT+2*k+2]/np.maximum(whole, 1e-7)[..., None]
    lean = lean/np.sqrt(1+(lean/1.2)**2)
    return uniform_filter(lean, (9, 9, 0), mode='nearest')


def mesh(board, soup):
    """The triangles of all charts with their number and place on the pages."""
    charts = board.charts
    owner = np.repeat(np.arange(len(charts)), [len(c.source) for c in charts])
    source, weight = np.concatenate([c.source for c in charts]), np.concatenate([c.weight for c in charts])
    out = {k: np.einsum('nij,njk->nik', weight, soup[k].reshape(-1, 3, 3)[source].astype('f8')).reshape(-1, 3) for k in ('points', 'normals', 'color')}
    out['color'] = np.rint(out['color']).astype('u1')
    out.update({k: soup[k][source] for k in ('fabric', 'material', 'kind')})
    uv = np.concatenate([c.uv for c in charts]).reshape(-1, 2)
    return dict(out, chart=owner, uv=np.rint((uv+GUTTER+np.repeat(board.at[owner], 3, 0))*32).astype('i4'))


def layout(soup, tri, patch, u, points):
    """Charts and their places on no more pages than a phone can take."""
    scale = 1.
    while True:
        found, taken = charts(soup, tri, patch, u, points, scale)
        sizes = np.array([c.size for c, *_ in found])+2*GUTTER
        sizes += sizes % 2
        packed = sizes, *pack(sizes)
        if packed[3] <= MOST:
            return found, taken, packed
        scale *= max(1.02, (sizes.prod(1).sum()/PAGE**2/(.955*MOST))**.5)
        print(packed[3], 'pages, once more with texels', round(100*scale-100), '% larger', flush=True)


class Board:
    """The charts on their pages, and the texels of theirs that lie in the open."""
    def __init__(self, tracer, found, packed):
        self.charts = [c for c, *_ in found]
        self.sizes, self.page, self.at, self.count = packed
        self.step = np.array([c.step for c in self.charts])
        print(len(self.charts), 'charts on', self.count, 'pages,', round(100*self.sizes.prod(1).sum()/self.count/PAGE**2), '% filled', flush=True)
        chart, texel, mask = [], [], []
        for i, ((c, whole, base), size) in enumerate(zip(found, self.sizes)):
            # The neighbours of a cut chart go on into its gutter.
            uv = (whole-base)/c.step
            m = coverage(uv[(uv.max(1) > -GUTTER).all(1) & (uv.min(1) < size-GUTTER).all(1)], size)
            y, x = np.nonzero(m)
            chart.append(np.full(len(y), i, 'i4'))
            texel.append(np.column_stack((x, y))-GUTTER)
            mask.append(m[y, x])
        chart, texel, mask = np.concatenate(chart), np.concatenate(texel).astype('f4'), np.concatenate(mask)
        self.frame = np.array([np.concatenate((c.frame, c.normal)) for c in self.charts], 'f4')
        mask = tracer.buried(self.frame, chart, texel, mask)
        good = np.flatnonzero(mask)
        print(len(chart), 'texels,', len(chart)-len(good), 'inside walls and objects', flush=True)
        self.chart, self.texel, self.mask = chart[good], texel[good], mask[good]
        self.inner = self.texel.astype(int)+GUTTER
        self.spot = self.at[self.chart]+self.inner
        self.spot[:, 1] += PAGE*self.page[self.chart]
        self.slot = np.full((self.count*PAGE, PAGE), -1, 'i4')
        self.slot[self.spot[:, 1], self.spot[:, 0]] = np.arange(len(good))
        self.starts = np.searchsorted(self.chart, np.arange(len(self.charts)+1))

    def trace(self, tracer, samples):
        light, noise = tracer.light(self.frame, self.chart, self.texel, self.mask, samples, max(32, samples//2))
        return tracer.calm(self.slot, self.spot, self.chart, self.step[self.chart], light, noise)

    def each(self, values, work):
        """work(chart, its image with every texel filled, which were open, place)"""
        def one(i):
            s = slice(self.starts[i], self.starts[i+1])
            if s.start == s.stop:
                return
            w, h = self.sizes[i]
            ok, image = np.zeros((h, w), bool), np.zeros((h, w, values.shape[1]), 'f4')
            x, y = self.inner[s].T
            ok[y, x], image[y, x] = True, values[s]
            x, y = self.at[i]
            y += PAGE*self.page[i]
            work(i, fill(image, ok), ok, np.s_[y:y+h, x:x+w])
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(one, range(len(self.charts))))


def warm(tracer, board, first, tri, patch, taken, seen, turn, samples):
    """Trace the room coarsely and leave its light with the tracer. Then a ray
    of the fine pass finds the light of all further bounces where it lands.
    first: number of the first face of the room in the scene."""
    def given(light):
        bounced = (light[:, rt.SUN:rt.LAMP]/tracer.gain).reshape(-1, 3, 3)
        return np.concatenate((bounced+light[:, rt.LIT:rt.LIT+3, None]+light[:, rt.SKY, None, None]*tracer.sky, light[:, None, rt.LAMP:rt.LAMP+3]), 1)
    small = np.flatnonzero(seen & ~taken)
    frame = np.zeros((len(small), 6, 3), 'f4')
    frame[:, 0], frame[:, 3] = tri[small].mean(1), unit(np.cross(tri[small, 1]-tri[small, 0], tri[small, 2]-tri[small, 0]))
    good = np.flatnonzero(np.linalg.norm(frame[:, 3], axis=1) > .5)
    glow = np.zeros((len(tri), 4, 3), 'f4')
    glow[small[good]] = given(tracer.light(frame, good, np.zeros((len(good), 2), 'f4'), np.ones(len(good), 'i4'), samples)[0])
    pages = np.zeros((board.count*PAGE, PAGE, 12), 'f4')

    def put(i, image, ok, place):
        pages[place] = image
    board.each(given(board.trace(tracer, samples)).reshape(-1, 12), put)
    parent = np.array([c.parent for c in board.charts])
    order = np.argsort(parent, kind='stable')
    start = np.searchsorted(parent[order], patch)
    count = np.where(taken, np.searchsorted(parent[order], patch, side='right')-start, 0)
    box = np.column_stack((board.at+GUTTER, [c.size for c in board.charts]))
    box[:, 1] += PAGE*board.page
    tracer.cache(first, np.where(seen, np.where(turn, -1, 1), 0), start, count, glow, board.frame[order], box[order], pages.reshape(-1, PAGE, 4, 3))


def pages(tracer, board, samples, lamp_scale, walk=None, code=None):
    """Trace, filter and store the light of all charts. Returns the gains of each,
    and for the times of day and the lamps the images colour, extra, colour, ..."""
    light = board.trace(tracer, samples)
    if code in LANES:
        q, f = board.texel+.5, board.frame[board.chart]
        at = (f[:, 0]+f[:, 1]*q[:, :1]+f[:, 2]*q[:, 1:]) @ axes(walk).T
        for *box, least in LANES[code]:
            inside = ((at > box[:3]) & (at < box[3:])).all(1)
            light[inside, rt.SKY] = np.maximum(light[inside, rt.SKY], least)
            print('Lane', box, int(inside.sum()), 'texels', flush=True)
    light[:, rt.LAMP:rt.LAMP+3] *= lamp_scale
    light[:, rt.TILT+6:rt.TILT+8] *= lamp_scale
    sky = tracer.sky*np.reshape(tracer.gain, (3, 3))
    keys = 'sun', 'gold', 'night', 'lamps'
    images = {k: np.zeros((2, board.count*PAGE, PAGE, 3), 'u1') for k in keys}
    gains = np.full((len(board.charts), 4), 255)

    def finish(i, image, ok, place):
        for k, key in enumerate(keys):
            value, share = times(image, sky, k) if k < 3 else (np.maximum(image[..., rt.LAMP:rt.LAMP+3], 0), None)
            gain = gains[i, k] = np.clip(np.ceil(255+SHIFT*np.log2(max(value[ok].max(), 1e-9))), 0, 255)
            lean = .5+.5*tilt(image, k, sky @ rt.LUMA)/LEAN
            middle = share**.5 if k < 3 else 1-.8*image[..., rt.NEAR]
            images[key][0][place] = np.rint(np.clip(value/2**((gain-255)/SHIFT), 0, 1)**.5*255)
            images[key][1][place] = np.rint(np.clip(np.stack((lean[..., 0], middle, lean[..., 1]), -1), 0, 1)*255)
    board.each(light, finish)
    # Black gaps between the charts would cost bytes and ring into them.
    empty = np.ones((board.count, PAGE, PAGE), bool)
    for p, (x, y), (w, h) in zip(board.page, board.at, board.sizes):
        empty[p, y:y+h, x:x+w] = False
    for p, gap in enumerate(empty):
        _, (y, x) = distance_transform_edt(gap, return_indices=True)
        for pair in images.values():
            sheet = pair[:, p*PAGE:(p+1)*PAGE]
            sheet[:] = sheet[:, y, x]
    return gains, {k: [q for pair in zip(*v.reshape(2, -1, PAGE, PAGE, 3)) for q in pair] for k, v in images.items()}


def stitch(soups, before):
    """A cut that ends on the edge of a neighbour leaves a corner there that the
    neighbour does not have. Rounded to the grid of the file, both sides of the
    edge part by a hair and single pixels shine through. Give the neighbour the
    same corner. The first soup is the paged faces, whose floors and walls need
    it at every corner. Among the rest, before holds the corners of the model:
    its own joints are small and stay."""
    grid = 4096
    def code(q):
        q = q.astype('i8')+(1 << 20)
        return q[..., 0] << 42 | q[..., 1] << 21 | q[..., 2]
    lattice = lambda p: np.rint(p*grid).astype('i8')

    def wide(p, q, r):
        s = np.stack((q-p, r-q, p-r))
        return np.linalg.norm(np.cross(s[0], s[1]), axis=1) > 2*np.sqrt(dot(s, s)).max(0)
    every = np.unique(np.concatenate([lattice(s['points']) for s in soups]), axis=0)
    kept = np.setdiff1d(code(lattice(before)), code(lattice(soups[0]['points'])))
    new = every[~np.isin(code(every), kept)].astype('f8')
    tree, added = cKDTree(new), 0
    for soup in soups:
        parts = {k: soup[k].reshape(-1, 3, soup[k].shape[-1]) for k in ('points', 'normals', 'color', 'uv') if k in soup}
        parts.update({k: soup[k] for k in ('fabric', 'coarse', 'material', 'kind', 'chart') if k in soup})
        done = {k: [] for k in parts}
        for turn in range(41):
            a = np.rint(parts['points']*grid)
            side = a[:, [1, 2, 0]]-a
            size = np.sqrt(dot(side, side))
            # Both triangles of an edge ask once.
            ends = np.sort(np.stack((code(a), code(a[:, [1, 2, 0]])), -1), -1).reshape(-1, 2)
            _, first, back = np.unique(ends, axis=0, return_index=True, return_inverse=True)
            # Long edges in pieces, a ball around the whole would hold half the room.
            parted = np.ceil(size.ravel()[first]/grid/.4).clip(1).astype(int)
            piece = np.repeat(first, parted)
            step = np.arange(len(piece))-np.repeat(np.cumsum(parted)-parted, parted)
            parted = np.repeat(parted, parted)
            near = tree.query_ball_point(a.reshape(-1, 3)[piece]+side.reshape(-1, 3)[piece]*((step+.5)/parted)[:, None],
                                         size.ravel()[piece]/parted/2+2, workers=-1)
            count = np.fromiter(map(len, near), int, len(near))
            edge, spot = np.repeat(piece, count), np.fromiter((j for q in near for j in q), int, count.sum())
            away = new[spot]-a.reshape(-1, 3)[edge]
            length = size.ravel()[edge]
            along = dot(away, side.reshape(-1, 3)[edge])/np.maximum(length, 1e-9)
            on = (along > 8) & (along < length-8) & (dot(away, away)-along**2 < 1.3**2)
            edge, spot, along = edge[on], spot[on], (along/np.maximum(length, 1e-9))[on]
            # Of several corners the one closest to the middle comes first.
            order = np.lexsort((abs(along-.5), edge))
            best = np.full(len(first), -1)
            keep = order[np.r_[True, np.diff(edge[order]) != 0]] if len(order) else order
            best[back.ravel()[edge[keep]]] = spot[keep]
            hit = best[back.ravel()].reshape(-1, 3)
            rows = np.flatnonzero((hit >= 0).any(1))
            k = np.where(hit[rows] >= 0, size[rows], -1).argmax(1)
            corner = new[hit[rows, k]]
            # Halves without width would take turns without end.
            p, q, r = (a[rows, (k+i) % 3] for i in range(3))
            good = wide(p, corner, r) & wide(corner, q, r) & (turn < 40)
            rows, k, corner = rows[good], k[good], corner[good]
            split = np.zeros(len(a), bool)
            split[rows] = True
            for name, v in parts.items():
                done[name].append(v[~split])
            if not len(rows):
                break
            added += len(rows)
            t = (dot(corner-a[rows, k], side[rows, k])/size[rows, k]**2)[:, None]
            for name, v in parts.items():
                old = v[rows]
                if v.ndim == 1:
                    parts[name] = np.concatenate((old, old))
                    continue
                p, q, r = (old[np.arange(len(rows)), (k+i) % 3] for i in range(3))
                m = p+(q.astype('f8')-p)*t
                m = corner/grid if name == 'points' else unit(m) if name == 'normals' else np.rint(m)
                m = m.astype(v.dtype)
                parts[name] = np.concatenate((np.stack((p, m, r), 1), np.stack((m, q, r), 1)))
        for k, v in done.items():
            v = np.concatenate(v)
            soup[k] = v.reshape(-1, v.shape[-1]) if v.ndim == 3 else v
    print(len(new), 'corners,', added, 'triangles split to meet them', flush=True)


# Files ----------------------------------------------------------------------------
def container(images, quality, charts=False):
    """Pictures as WebP. charts: pages of many charts, side by side.

    The smoothing of WebP across the edges of its blocks carried the colour of
    a bright chart into the dark one beside it, a green streak on a grey wall.
    Pillow cannot turn it off. ffmpeg can, by the preset for icons, and its
    files are no larger. Without ffmpeg the pages are made as before."""
    from PIL import Image
    ffmpeg = charts and shutil.which('ffmpeg')
    if charts and not ffmpeg:
        print('No ffmpeg: colours will run between the charts', flush=True)

    def one(q):
        k, a = q
        level = quality[k % len(quality)]
        if ffmpeg:
            way = '-f rawvideo -pix_fmt bgra -s %dx%d -i - -c:v libwebp -pix_fmt bgra -lossless 0 -preset icon -compression_level 6 -quality %d -f webp -'
            body = np.dstack((a[:, :, ::-1], np.full(a.shape[:2], 255, 'u1'))).tobytes()
            return subprocess.run([ffmpeg, '-v', 'error', *(way % (*a.shape[1::-1], level)).split()], input=body, stdout=subprocess.PIPE, check=True).stdout
        f = io.BytesIO()
        Image.fromarray(a).save(f, 'WEBP', quality=level, method=6)
        return f.getvalue()
    with ThreadPoolExecutor(6) as pool:
        files = list(pool.map(one, enumerate(images)))
    return b'VGL1'+struct.pack('<I', len(files))+struct.pack(f'<{len(files)}I', *map(len, files))+b''.join(files)


def unpack(data):
    from PIL import Image
    assert data[:4] == b'VGL1'
    n, = struct.unpack_from('<I', data, 4)
    at, out = 8+4*n, []
    for size in struct.unpack_from(f'<{n}I', data, 8):
        out.append(np.asarray(Image.open(io.BytesIO(data[at:at+size]))))
        at += size
    return out


def half(a):
    """2 x 2 average, as light for the colour codes."""
    q = a.astype('f4').reshape(a.shape[0]//2, 2, a.shape[1]//2, 2, -1)
    return np.rint(q.mean((1, 3))).astype('u1')
