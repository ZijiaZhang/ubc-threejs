"""The far shapes of street objects: a few large faces in place of thousands of leaves, stones and bricks.

Every function gets the triangles (n,3,3) with their colours in linear light (n,3) and gives
(corners, triangles, colours of the corners in linear light, normals of the corners)."""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import shapely as sh

NOTHING = np.zeros((0, 3)), np.zeros((0, 3), 'i8'), np.zeros((0, 3)), np.zeros((0, 3))


def areas(tri):
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    return n, np.linalg.norm(n, axis=1)/2


def spread(tri, step):
    """points all over the triangles, not further apart than about step: points, number of the triangle, area of each"""
    _, a = areas(tri)
    long = np.maximum.reduce([np.linalg.norm(tri[:, i]-tri[:, i-1], axis=1) for i in range(3)])
    k = np.clip(np.ceil(long/step), 1, 200).astype(int)
    P, I, A = [], [], []
    for n in np.unique(k):
        m = np.flatnonzero(k == n)
        # centres of the n*n small triangles
        i, j = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
        up = i+j < n
        down = i+j < n-1
        u = np.r_[(i[up]+1/3)/n, (i[down]+2/3)/n]
        v = np.r_[(j[up]+1/3)/n, (j[down]+2/3)/n]
        t = tri[m]
        P.append((t[:, None, 0]+u[:, None]*(t[:, None, 1]-t[:, None, 0])+v[:, None]*(t[:, None, 2]-t[:, None, 0])).reshape(-1, 3))
        I.append(np.repeat(m, n*n))
        A.append(np.repeat(a[m]/(n*n), n*n))
    return np.concatenate(P), np.concatenate(I), np.concatenate(A)


def nets(field, level):
    """surface nets: corners in units of the grid, triangles that look outwards (from high to low values)"""
    f = np.pad(field, 1)-level
    inside = f > 0
    x, y, z = np.meshgrid(*[np.arange(n-1) for n in f.shape], indexing='ij')
    count, total = np.zeros(x.shape, 'i4'), np.zeros(x.shape+(3,))
    corners = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    value = lambda c: f[c[0]:f.shape[0]-1+c[0], c[1]:f.shape[1]-1+c[1], c[2]:f.shape[2]-1+c[2]]
    for a in range(8):
        for b in range(a+1, 8):
            if abs(corners[a]-corners[b]).sum() != 1:
                continue
            p, q = value(corners[a]), value(corners[b])
            m = (p > 0) != (q > 0)
            t = np.where(m, p/np.where(m, p-q, 1), 0)
            count += m
            total += np.where(m[..., None], corners[a]+t[..., None]*(corners[b]-corners[a]), 0)
    used = count > 0
    number = np.full(used.shape, -1)
    number[used] = np.arange(used.sum())
    V = np.stack([x, y, z], -1)[used]+total[used]/count[used][:, None]-1
    F = []
    for axis in range(3):
        u, v = (axis+1) % 3, (axis+2) % 3
        lo = [slice(None)]*3
        hi = [slice(None)]*3
        lo[axis], hi[axis] = slice(0, -1), slice(1, None)
        p, q = inside[tuple(lo)], inside[tuple(hi)]
        at = np.argwhere(p != q)
        at = at[(at[:, u] > 0) & (at[:, v] > 0) & (at[:, u] < number.shape[u]) & (at[:, v] < number.shape[v])]
        out = p[tuple(at.T)]
        eu, ev = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[v]
        c = [number[tuple((at-eu*i-ev*j).T)] for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))]
        quad = np.stack(c, 1)
        quad = np.where(out[:, None], quad, quad[:, ::-1])
        F += [quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]
    return V, np.concatenate(F)


def smooth_normals(V, F):
    n, _ = areas(V[F])
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], n)
    return N/np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]


def compact(V, F, *more):
    used = np.unique(F)
    to = np.zeros(len(V), 'i8')
    to[used] = np.arange(len(used))
    return (V[used], to[F], *[m[used] for m in more])


def fewer(V, F, count, agg=3):
    """quadric simplification down to count triangles; agg up to 10 gets further, and is rougher"""
    import fast_simplification
    if len(F) <= count:
        return V, F
    o = V.mean(0)
    v, f = fast_simplification.simplify((V-o).astype('f4'), F.astype('i4'), target_count=int(max(count, 4)), agg=agg)
    return v.astype('f8')+o, f.astype('i8')


def dye(V, points, colours, weights, near):
    """mean colour of what is around every corner"""
    tree = cKDTree(points)
    d, i = tree.query(V, k=min(24, len(points)))
    d, i = d.reshape(len(V), -1), i.reshape(len(V), -1)
    w = weights[i]/(d+.25*near)**2
    return (colours[i]*w[..., None]).sum(1)/w.sum(1)[:, None]


def mass(tri, colours, step=.5, face=.6, fill=.35, least=.4, ground=None, shade=.35):
    """Foliage, boulders and heaps: a lumpy skin around everything that is dense enough.

    step: size of the grid in metres. face: mean area of a face of the result in m2. fill: how much area per
    step*step makes a place solid. least: smallest piece in m2 of its skin. ground: height of the ground
    (function of x, z): faces that lie on it are left out. shade: how much darker the foot is"""
    P, I, A = spread(tri, step*.6)
    lo = np.floor(P.min(0)/step-2)*step
    at = np.floor((P-lo)/step).astype(int)
    shape = at.max(0)+3
    field = np.zeros(shape)
    np.add.at(field, tuple(at.T), A/step**2)
    solid = field > fill
    # What is hollow inside is one mass: a clipped hedge has its leaves on the outside only
    closed = ndimage.binary_closing(np.pad(solid, 1), np.ones((3, 3, 3)))[1:-1, 1:-1, 1:-1] | solid
    for j in range(shape[1]):
        closed[:, j] = ndimage.binary_fill_holes(closed[:, j])
    soft = ndimage.gaussian_filter(closed.astype('f8'), .62)
    V, F = nets(soft, .42)
    if not len(F):
        return NOTHING
    V = (V+.5)*step+lo
    n, a = areas(V[F])
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, part = connected_components(coo_matrix((np.ones(2*len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(V),)*2), False)
    size = np.bincount(part[F[:, 0]], a, part.max()+1)
    keep = size[part[F[:, 0]]] > least
    if ground is not None:
        c = V[F].mean(1)
        keep &= ~((n[:, 1] < -.35*2*a) & (c[:, 1] < ground(c[:, 0], c[:, 2])+.5*step+.25))
    if not keep.any():
        return NOTHING
    V, F = compact(V, F[keep])
    a = areas(V[F])[1].sum()
    V, F = fewer(V, F, max(a/face, 6))
    V, F = compact(V, F)
    C = dye(V, P, colours[I], A, step)
    if ground is not None:
        up = V[:, 1]-ground(V[:, 0], V[:, 2])
        C = C*(1-shade*np.exp(-np.maximum(up, 0)/.45))[:, None]
    return V, F, C, smooth_normals(V, F)


def _seen(c, a, step, cover):
    """number of the square of every leaf, area in it, and how much of that still shows: leaves hide leaves"""
    cell = np.floor(c/step).astype('i8')
    cell -= cell.min(0)
    size = cell.max(0)+1
    _, cell = np.unique((cell[:, 0]*size[1]+cell[:, 1])*size[2]+cell[:, 2], return_inverse=True)
    whole = np.bincount(cell, a)
    most = step*step*cover
    return cell, whole, np.minimum(whole, 1.25*most*(1-np.exp(-whole/most)))


def leaves(tri, colours, normals, count, cover=1., own=.5, up=0., size=None, seed=1):
    """Loose crowns, climbers, beds, heaps of stones: few large leaves in place of the many small ones.

    Every so many leaves one stays where it was, turned as it was, and grows until all together cover what
    all covered before. count: how many. cover: the more, the denser. own: how much of its own colour a leaf
    keeps, the rest is the mean around it. up: 0 to 1, how far its light is that of a face that looks up, for
    stones, whose dark undersides nobody sees. size: edge in metres instead of a count"""
    n, a = areas(tri)
    good = (a > 1e-9) & ((up <= 0) | (normals[:, :, 1].mean(1) > -.2))
    tri, colours, normals, n, a = tri[good], colours[good], normals[good], n[good], a[good]
    if not len(tri):
        return NOTHING
    c = tri.mean(1)
    if size is None:
        size = .5
        for _ in range(7):
            now = _seen(c, a, 1.6*size, cover)[2].sum()/(size*size*3**.5/4)
            size = min(max(size*(now/count)**.5, .05), 2.5)
            if abs(now-count) < .03*count:
                break
    step = 1.6*size
    cell, whole, seen = _seen(c, a, step, cover)
    order = np.lexsort((np.round(c[:, 1]/step*3), cell))
    tri, colours, normals, n, a, c, cell = (v[order] for v in (tri, colours, normals, n, a, c, cell))
    share = a/whole[cell]*seen[cell]/(size*size*3**.5/4)
    rng = np.random.default_rng(seed)
    run = np.cumsum(share)+rng.random()
    take = np.flatnonzero(np.floor(run) > np.floor(np.r_[run[0]-share[0], run[:-1]]))
    if not len(take):
        return NOTHING
    mean = np.stack([np.bincount(cell, a*colours[:, k])/whole for k in range(3)], 1)[cell[take]]
    C = own*colours[take]+(1-own)*mean
    N = normals[take].mean(1)*(1-up)+np.array([0, up, 0])
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    flat = n[take]/(2*a[take])[:, None]
    u = tri[take, 1]-tri[take, 0]
    u /= np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]
    v = np.cross(flat, u)
    turn = rng.random(len(take))*2*np.pi
    r = size/3**.5*(.8+.4*rng.random(len(take)))
    V = np.stack([c[take]+r[:, None]*(np.cos(turn+k*2*np.pi/3)[:, None]*u+np.sin(turn+k*2*np.pi/3)[:, None]*v) for k in range(3)], 1)
    # Not above the plants around it, nor below: a low bed stays low
    at = np.floor(c[:, [0, 2]]/step).astype('i8')
    _, at = np.unique((at[:, 0]-at[:, 0].min())*1000003+at[:, 1], return_inverse=True)
    lo, hi = np.full(at.max()+1, np.inf), np.full(at.max()+1, -np.inf)
    np.minimum.at(lo, at, tri[:, :, 1].min(1)), np.maximum.at(hi, at, tri[:, :, 1].max(1))
    V[:, :, 1] = np.clip(V[:, :, 1], lo[at[take], None], hi[at[take], None])
    return V.reshape(-1, 3), np.arange(3*len(take)).reshape(-1, 3), np.repeat(C, 3, 0), np.repeat(N, 3, 0)


def sheet(tri, colours, normals, count=None, cell=.5, lift=.03, join=1, span=8., fill=.3):
    """Paving of small blocks, rows of earth: a plain cloth over their upper faces, lift metres above.

    cell: grid that finds the outline. join: gaps up to 2*join*cell are closed. span: longest edge inside, for
    ground that is not flat. fill: share of a cell that must be covered, less for rows with gaps. The mean colour of every span is kept, not that of a single block"""
    n, a = areas(tri)
    up = n[:, 1]*np.sign(normals[:, :, 1].mean(1)+1e-9) > 1.6*a
    tri, colours = tri[up], colours[up]
    if not len(tri):
        return NOTHING
    P, I, A = spread(tri, cell*.6)
    lo = np.floor(P[:, [0, 2]].min(0)/span-1)*span
    at = np.floor((P[:, [0, 2]]-lo)/cell).astype(int)
    shape = tuple(at.max(0)+4)
    w, h = np.zeros(shape), np.zeros(shape)
    np.add.at(w, tuple(at.T), A)
    np.add.at(h, tuple(at.T), A*P[:, 1])
    on = w > fill*cell*cell
    k = np.ones((2*join+1,)*2)
    on = np.pad(ndimage.binary_erosion(ndimage.binary_dilation(np.pad(on, 4), k), k), 0)[4:-4, 4:-4] | on
    # Height where there are blocks, and around them that of the nearest
    q = np.where(w > 0, h/np.where(w > 0, w, 1), 0)
    near = ndimage.distance_transform_edt(w <= 0, return_distances=False, return_indices=True)
    q = ndimage.gaussian_filter(q[tuple(near)], .8)
    rows = []
    for i in range(shape[0]):
        edge = np.flatnonzero(np.diff(np.r_[0, on[i].astype(int), 0]))
        rows += [(i, s, e) for s, e in edge.reshape(-1, 2)]
    if not rows:
        return NOTHING
    r = np.array(rows, 'f8')*cell
    area = sh.union_all(sh.box(lo[0]+r[:, 0]-1e-4, lo[1]+r[:, 1], lo[0]+r[:, 0]+cell+1e-4, lo[1]+r[:, 2]))
    area = area.simplify(cell*.75).buffer(0)
    area = sh.union_all([g for g in sh.get_parts(area) if g.area > 1.5])
    if area.is_empty:
        return NOTHING
    area = sh.set_precision(area, .01)
    x0, z0, x1, z1 = area.bounds
    gx, gz = np.meshgrid(np.arange(np.floor(x0/span), np.ceil(x1/span))*span, np.arange(np.floor(z0/span), np.ceil(z1/span))*span)
    parts = sh.get_parts(sh.intersection(area, sh.box(gx.ravel(), gz.ravel(), gx.ravel()+span, gz.ravel()+span)))
    parts = sh.get_parts(parts[sh.get_dimensions(parts) == 2])
    parts = parts[sh.area(parts) > .05]
    T = sh.get_parts(sh.constrained_delaunay_triangles(parts))
    xz = sh.get_coordinates(T).reshape(-1, 4, 2)[:, :3]
    c, d = xz[:, 1]-xz[:, 0], xz[:, 2]-xz[:, 0]
    xz = np.where((c[:, 0]*d[:, 1]-c[:, 1]*d[:, 0] > 0)[:, None, None], xz[:, ::-1], xz)
    flat, F = np.unique(np.round(xz.reshape(-1, 2), 3), axis=0, return_inverse=True)
    g = (flat-lo)/cell-.5
    y = ndimage.map_coordinates(q, g.T, order=1, mode='nearest')+lift
    F = F.reshape(-1, 3)
    # One colour for every square of the span
    block = lambda p: np.floor((p-lo)/span).astype(int)
    size = tuple(np.ceil(np.array(shape)*cell/span).astype(int)+1)
    s = np.zeros(size+(3,))
    t = np.zeros(size)
    np.add.at(s, tuple(block(P[:, [0, 2]]).T), A[:, None]*colours[I])
    np.add.at(t, tuple(block(P[:, [0, 2]]).T), A)
    s = ndimage.gaussian_filter(s, (.7, .7, 0))/np.maximum(ndimage.gaussian_filter(t, .7), 1e-9)[..., None]
    C = s[tuple(np.minimum(block(flat), np.array(size)-1).T)]
    V = np.c_[flat[:, 0], y, flat[:, 1]]
    N = smooth_normals(V, F)
    return V, F, C, N


def blocks(tri, colours, piece, wide=.03, long=.6, least=.02):
    """Rails, wires, slats, seats: every piece as a crossed band, a face or a box.

    wide: thinnest band in metres, so that it does not flicker. long: shorter pieces are left out if they are thin.
    least: smallest face in m2"""
    n, a = areas(tri)
    V, F, C, k = [], [], [], 0
    order = np.argsort(piece, kind='stable')
    cut = np.r_[0, np.flatnonzero(np.diff(piece[order]))+1, len(order)]

    def quad(p, u, v, c):
        nonlocal k
        V.append(np.stack([p-u-v, p+u-v, p+u+v, p-u+v]))
        F.append(np.array([[0, 1, 2], [0, 2, 3]])+k)
        C.append(np.tile(c, (4, 1)))
        k += 4

    for s, e in zip(cut[:-1], cut[1:]):
        m = order[s:e]
        if a[m].sum() < least:
            continue
        p, c = tri[m].reshape(-1, 3), (colours[m]*a[m, None]).sum(0)/a[m].sum()
        o = p.mean(0)
        _, _, ax = np.linalg.svd(p-o, full_matrices=False)
        q = (p-o)@ax.T
        lo, hi = q.min(0), q.max(0)
        o, h = o+(lo+hi)/2@ax, (hi-lo)/2
        if h[1] < .12 and h[0] < long/2:
            continue
        if h[2] > .6*h[0]:
            # As wide as long: upright, not across a corner of it
            a0, b0 = p.min(0), p.max(0)
            o, h, ax = (a0+b0)/2, (b0-a0)/2*.92, np.eye(3)
        if h[1] < .35*h[0] and h[1] < .4 and h[0] >= long/2:
            # Along a bent rail or a hanging wire a few straight ones
            parts = int(np.clip(np.ceil(h[0]/4), 1, 12)) if h[1] > .06 or h[0] > 6 else 1
            f = q[:, 0]-(lo[0]+hi[0])/2
            r = max(wide/2, min(h[1], (a[m].sum()/(2*h[0]))/6)) if parts > 1 else max(h[1], wide/2)
            knots = np.linspace(-h[0], h[0], parts+1)
            mid = []
            for t in knots:
                w = np.exp(-np.minimum(((f-t)/(.35*h[0]/parts+.05))**2, 60))
                mid.append((p*w[:, None]).sum(0)/max(w.sum(), 1e-12) if parts > 1 and w.sum() > 1e-6 else o+t*ax[0])
            for p0, p1 in zip(mid[:-1], mid[1:]):
                u = (p1-p0)/2
                l = np.linalg.norm(u)
                if l < .05:
                    continue
                side = np.cross(u/l, [0, 1, 0])
                side = side/np.linalg.norm(side) if np.linalg.norm(side) > .1 else np.array([1., 0, 0])
                other = np.cross(u/l, side)
                quad((p0+p1)/2, u, side*r, c)
                quad((p0+p1)/2, u, other*max(r if parts > 1 else h[2], wide/2), c)
        elif h[2] < .25*h[1]:
            quad(o, h[0]*ax[0], h[1]*ax[1], c)
        else:
            for i in range(3):
                for sign in (-1, 1):
                    if sign*ax[i][1] < -.9:
                        continue
                    quad(o+sign*h[i]*ax[i], h[(i+1) % 3]*ax[(i+1) % 3]*sign, h[(i+2) % 3]*ax[(i+2) % 3], c)
    if not k:
        return NOTHING
    V, F, C = np.concatenate(V), np.concatenate(F), np.concatenate(C)
    n, _ = areas(V[F])
    N = np.zeros_like(V)
    N[F[:, 0]] = N[F[:, 1]] = N[F[:, 2]] = n
    return V, F, C, N/np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]


def coarse(tri, colours, count=400):
    """Seats, slides, rocks, anything with a body: its own surface with fewer faces, hard edges stay hard"""
    V, F = np.unique(np.round(tri.reshape(-1, 3), 3), axis=0, return_inverse=True)
    F = F.reshape(-1, 3)
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    a = areas(tri)[1]
    v, f = fewer(V, F, count, 8)
    v, f = compact(v, f)
    n, size = areas(v[f])
    f, n = f[size > 1e-6], n[size > 1e-6]
    unit = n/np.linalg.norm(n, axis=1)[:, None]
    _, near = cKDTree(tri.mean(1)).query(v[f].mean(1), k=min(6, len(tri)))
    near = near.reshape(len(f), -1)
    C = (colours[near]*a[near][..., None]).sum(1)/a[near].sum(1)[:, None]
    at = [[] for _ in v]
    for k, t in enumerate(f):
        for i in t:
            at[i].append(k)
    N = np.zeros((len(f), 3, 3))
    for k, t in enumerate(f):
        for j, i in enumerate(t):
            q = [m for m in at[i] if unit[m]@unit[k] > .7]
            N[k, j] = n[q].sum(0)
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-12)[..., None]
    return v[f].reshape(-1, 3), np.arange(3*len(f)).reshape(-1, 3), np.repeat(C, 3, 0), N.reshape(-1, 3)


def own(tri, colours, normals, count=400):
    """Marks and plates that are simple already: their largest faces as they are"""
    _, a = areas(tri)
    k = np.argsort(-a)[:count]
    return tri[k].reshape(-1, 3), np.arange(3*len(k)).reshape(-1, 3), np.repeat(colours[k], 3, 0), normals[k].reshape(-1, 3)
