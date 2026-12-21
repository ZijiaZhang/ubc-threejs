"""Connected, non-overlapping lightmap charts for one campus mesh packet.

Each operation is batched over a packet, including the many two-triangle
stones. No Python graph or individual mesh object is built for each chart.
UV units are texels. Input coordinates and all geometric comparisons are
in world metres, with Y pointing up.
"""
from typing import NamedTuple

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
import shapely


class Charts(NamedTuple):
    xyz: np.ndarray
    uv: np.ndarray
    faces: np.ndarray
    source_ids: np.ndarray
    vertex_offsets: np.ndarray
    face_offsets: np.ndarray
    face_ids: np.ndarray


def _components(n, a, b):
    if not len(a):
        return n, np.arange(n, dtype='i4')
    graph = csr_matrix((np.ones(len(a), 'u1'), (a, b)), shape=(n, n))
    return connected_components(graph, directed=False)


def _dot(a, b):
    return np.einsum('ij,ij->i', a, b)


def _unit(v):
    return v / np.sqrt(_dot(v, v))[:, None]


def _adjacency(xyz, tri, normal):
    # Join coordinates across colour/normal seams. The output still keeps
    # the original vertex IDs, including different IDs at the same point.
    positions = np.ascontiguousarray(xyz + np.float32(0))
    records = positions.view(np.dtype(('V', positions.itemsize*3))).ravel()
    weld = np.unique(records, return_inverse=True)[1].astype('i4', copy=False)
    ids = weld[tri]
    a, b = ids.ravel(), ids[:, (1, 2, 0)].ravel()
    key = np.minimum(a, b).astype('i8') * len(xyz) + np.maximum(a, b)
    order = key.argsort(kind='stable').astype('i4')
    keys = key[order]
    same = keys[1:] == keys[:-1]
    # Reject non-manifold edges and same-direction overlaps.
    paired = same & ~np.r_[False, same[:-1]] & ~np.r_[same[1:], False]
    i, j = order[:-1][paired], order[1:][paired]
    # A finite normal cone prevents a cylindrical wall from gradually
    # wrapping back over its own projection. Preserve rolling lawns in XZ.
    x, y, z = normal.T
    heading = np.rint(np.arctan2(z, x)*(8/np.pi)).astype('i4') % 16
    tilt = np.rint(np.arcsin(np.clip(y, -1., 1.))*(8/np.pi)).astype('i4')
    sector = np.where(np.abs(y) >= .86, np.where(y > 0, 100, -100), heading + 16*tilt)
    f, g = i//3, j//3
    ok = (a[i] != a[j]) & (sector[f] == sector[g]) & (_dot(normal[f], normal[g]) > .8)
    boundary = np.ones(len(key), bool)
    boundary[i[ok]] = boundary[j[ok]] = False
    return f[ok], g[ok], boundary, ids


def _basis(points, tri, area, chart, sizes, boundary):
    # Project against the area-weighted chart normal. Keep large, gently
    # graded surfaces in world XZ, with opposite signs on top and bottom.
    w = _unit(np.column_stack([np.bincount(chart, weights=s) for s in area.T]))
    flat = (np.abs(w[:,1]) > .98) & (sizes > 4)
    w[flat] = np.column_stack((np.zeros(flat.sum()),np.sign(w[flat,1]),np.zeros(flat.sum())))
    u = np.column_stack((w[:,2], np.zeros(len(w)), -w[:,0]))
    u[np.abs(w[:,1]) > .999] = (1., 0., 0.)
    # Independent brick tops and narrow strips pack tightly when a real
    # outer edge determines the axis. Never choose the diagonal of a quad.
    edges = np.flatnonzero(boundary.reshape(-1,3) & (sizes[chart,None] <= 4))
    f, k = np.divmod(edges, 3)
    line = points[tri[f, (k+1)%3]] - points[tri[f, k]]
    groups = chart[f]
    length = _dot(line,line)
    longest = np.zeros(len(w))
    np.maximum.at(longest, groups, length)
    keep = length == longest[groups]
    u[groups[keep]] = line[keep]
    u = _unit(u - _dot(u, w)[:,None]*w)
    return u, np.cross(w, u)


def _project(points, tri, chart, u, v):
    # One shared projection per (chart, original vertex). The integer key
    # also orders vertices by chart without reordering a face's corners.
    key = chart[:,None].astype('i8')*len(points) + tri
    keys, mapped = np.unique(key.ravel(), return_inverse=True)
    labels, source = np.divmod(keys, len(points))
    source = source.astype('i4')
    offsets = np.r_[0, np.bincount(labels).cumsum()].astype('i4')
    local = points[source] - points[source[offsets[:-1]]][labels]
    uv = np.column_stack((_dot(local, u[labels]), _dot(local, v[labels])))
    return source, mapped.reshape(-1,3).astype('i4'), offsets, uv


def _suspect(uv, mapped, chart, sizes, boundary, welded, n):
    # Adjacent triangles have opposite directions on their common edge.
    # Their projected interiors cannot overlap unless a larger component
    # winds around or its boundary crosses itself. Check the boundary as
    # one line network per chart. Holes are valid clockwise contours.
    edges = np.flatnonzero(boundary.reshape(-1,3) & (sizes[chart,None] > 2))
    if not len(edges):
        return np.zeros(len(sizes),bool)
    edges = edges[chart[edges//3].argsort(kind='stable')]
    f, i = np.divmod(edges,3)
    j = (i+1)%3
    group = chart[f]
    ids, sub = np.unique(group,return_inverse=True)
    a, b = uv[mapped[f,i]], uv[mapped[f,j]]
    lines = shapely.linestrings(np.stack((a,b),axis=1))
    outlines = shapely.multilinestrings(lines, indices=sub)
    suspect = np.zeros(len(sizes),bool)
    suspect[ids] = ~shapely.is_simple(outlines)
    # Winding number equals coverage because every face is positive and
    # internal edges cancel. A chart with one simple positive contour and
    # disjoint negative holes can never cover a point twice.
    base = group.astype('i8')*n
    vertices, index = np.unique(np.r_[base+welded[f,i],base+welded[f,j]],return_inverse=True)
    start, end = np.split(index,2)
    suspect[vertices[np.bincount(index) != 2]//n] = True
    _, loop = _components(len(vertices),start,end)
    signed = np.bincount(loop[start],weights=a[:,0]*b[:,1]-a[:,1]*b[:,0])
    which = np.empty(len(signed),'i4')
    which[loop[start]] = group
    positive = np.bincount(which[signed > 0],minlength=len(sizes))
    return suspect | ((sizes > 2) & (positive != 1))


def _conflicts(uv, mapped, chart, suspect):
    # Only ambiguous contours need an exact triangle test. Isolate the
    # later face of each overlapping pair; shared edges and points are OK.
    result = np.zeros(len(chart),bool)
    face = np.flatnonzero(suspect[chart])
    if not len(face):
        return result
    p = uv[mapped[face]]
    lo, hi = p.min(axis=1), p.max(axis=1)
    offset = chart[face]*(np.ptp(p[:,:,0])+1.)
    boxes = shapely.box(lo[:,0]+offset,lo[:,1],hi[:,0]+offset,hi[:,1])
    tree = shapely.STRtree(boxes)
    for start in range(0,len(boxes),4096):
        l, r = tree.query(boxes[start:start+4096])
        l += start
        mask = l < r
        l, r = l[mask], r[mask]
        for swap in (False,True):
            for j in range(3):
                a, b = (r,l) if swap else (l,r)
                origin = p[a,j]
                axis = p[a,(j+1)%3]-origin
                delta = p[b]-origin[:,None,:]
                keep = (axis[:,0,None]*delta[:,:,1] > axis[:,1,None]*delta[:,:,0]).any(axis=1)
                l, r = l[keep], r[keep]
        result[face[r]] = True
    return result


def unwrap_batch(xyz, faces, mask, step=.05):
    """Return packed charts, with global indices and exclusive end offsets.

    faces[face_ids] == source_ids[result.faces] in original corner order.
    Zero-area faces have no parameterisation and are omitted.
    """
    xyz = np.asarray(xyz)
    points = xyz.astype('f8',copy=False)
    face_ids = np.flatnonzero(mask).astype('i4')
    tri = np.asarray(faces)[face_ids].astype('i4',copy=False)
    a, b, c = points[tri].transpose(1,0,2)
    area = np.cross(b-a,c-a)
    keep = _dot(area,area) > 0
    del a,b,c
    if not keep.all():
        area, tri, face_ids = area[keep], tri[keep], face_ids[keep]
    if not len(tri):
        zero = np.zeros(1,'i4')
        return Charts(xyz[:0], np.empty((0,2)), tri, face_ids, zero, zero, face_ids)
    left, right, boundary, weld = _adjacency(xyz,tri,_unit(area))
    count, chart = _components(len(tri),left,right)
    sizes = np.bincount(chart)
    u,v = _basis(points,tri,area,chart,sizes,boundary)
    source,mapped,offsets,uv = _project(points,tri,chart,u,v)
    suspect = _suspect(uv,mapped,chart,sizes,boundary,weld,len(points))
    if suspect.any():
        split = _conflicts(uv,mapped,chart,suspect)
        if split.any():
            merge = ~(split[left] | split[right])
            count, new = _components(len(tri),left[merge],right[merge])
            parent = np.empty(count,'i4')
            parent[new] = chart
            chart = new
            sizes = np.bincount(chart)
            source,mapped,offsets,uv = _project(points,tri,chart,u[parent],v[parent])
    order = chart.argsort(kind='stable')
    starts = np.r_[0,sizes.cumsum()].astype('i4')
    return Charts(xyz[source],uv/step,mapped[order],source,offsets,starts,face_ids[order])


def unwrap(xyz, faces, mask, step=.05):
    """Yield one (coordinates, UVs, local faces, source vertex IDs) per chart."""
    batch = unwrap_batch(xyz,faces,mask,step)
    for i in range(len(batch.face_offsets)-1):
        a,b = batch.vertex_offsets[i:i+2]
        c,d = batch.face_offsets[i:i+2]
        yield batch.xyz[a:b],batch.uv[a:b],batch.faces[c:d]-a,batch.source_ids[a:b]
