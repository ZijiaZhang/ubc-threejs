"""Place 5 cm charts in a virtual 16-column page grid and bind original vertices."""
from bisect import bisect_left, insort
import gzip
import math
import struct

import numpy as np

PAGE = 640
COLUMNS = 16
# A ushort at 1/4 pixel, reserving 65535 for unmapped points.
MAX_V = 16383
SPAN = 416


def _layout(rects, order, width):
    # Keep a best-fit set of shelves. A second pass with strictly descending
    # heights can trade spatial locality for an otherwise oversized mesh.
    shelves = []
    y = 0
    out = np.empty_like(rects)
    for index in order.tolist():
        w, h = rects[index].tolist()
        at = bisect_left(shelves, (w,))
        while at < len(shelves) and shelves[at][1] < h:
            at += 1
        if at == len(shelves):
            row, remain, height = y, width, h
            y += h
        else:
            remain, height, row = shelves.pop(at)
        out[index] = width-remain, row
        if remain-w >= 3:
            insort(shelves, (remain-w, height, row))
    return out, y


def place(charts):
    offsets = charts.vertex_offsets
    uv = charts.uv.copy()
    if not np.isfinite(uv).all():
        raise ValueError('Invalid chart projection')
    low = np.minimum.reduceat(uv, offsets[:-1], axis=0)
    high = np.maximum.reduceat(uv, offsets[:-1], axis=0)
    bounds = high-low
    # Rotate tall charts to use the longest edge for shelf packing.
    swap = bounds[:,1] > bounds[:,0]
    bounds[swap] = bounds[swap,::-1]
    rects = np.ceil(bounds+3).astype('i4')
    area = np.prod(rects,axis=1,dtype='i8').sum()
    min_w = int(rects[:,0].max())
    if min_w > COLUMNS*PAGE:
        raise ValueError(f'Chart wider than virtual grid: {min_w}')
    wide = min(COLUMNS,math.ceil(max(min_w, math.sqrt(area*1.18))/PAGE))
    # For the small charts, group similar heights within each local area.
    # A nearby chair should not have to fetch an entire building.
    x, y, z = np.floor(charts.xyz[offsets[:-1]].T/12).astype('i4')
    h = rects[:,1]
    band = np.where(h>72, h, np.ceil(np.log2(h)*3).astype('i4'))
    order = np.lexsort((-h, y, z, x, -band))
    placement, used = _layout(rects,order,wide*PAGE)
    if used > MAX_V:
        order = np.lexsort((-rects[:,0],-h))
        placement, used = _layout(rects,order,COLUMNS*PAGE)
    if used > MAX_V:
        raise ValueError(f'Atlas height {used} exceeds {MAX_V}')
    labels = np.repeat(np.arange(len(swap),dtype='i4'),np.diff(offsets))
    uv -= low[labels]
    flip = swap[labels]
    uv[flip] = uv[flip,::-1]
    uv += placement[labels]+1.5
    return uv.astype('f4')


def vertex_map(n, charts, uv):
    # Splits are sparse: preserve source IDs at the first appearance, and
    # patch only triangles touching another chart across the same vertex.
    ids = charts.source_ids
    first = np.full(n,len(ids),'i4')
    np.minimum.at(first, ids, np.arange(len(ids),dtype='i4'))
    extra = first[ids] != np.arange(len(ids))
    new = ids.copy()
    m = int(extra.sum())
    new[extra] = n+np.arange(m,dtype='i4')
    change = extra[charts.faces].any(axis=1)
    affected = charts.faces[change]
    remap = np.column_stack((ids[affected],new[affected])).astype('<u4')
    coords = np.full((n+m,2),65535,'<u2')
    q = np.rint(uv*4)
    if q.min() < 0 or q.max() >= 65535:
        raise ValueError('Atlas UV overflow')
    coords[new] = q.astype('<u2')
    planes = coords.view('u1').T.copy()
    planes[:,1:] -= planes[:,:-1]
    data = (struct.pack('<4I',n,m,len(affected),1)+planes.tobytes()
            +ids[extra].astype('<u4').tobytes()+remap.tobytes())
    return gzip.compress(data,compresslevel=5,mtime=0)


def pages(charts, uv):
    # Each face participates in every intersecting page, including filter
    # borders. This allows a single lawn or long wall to span several pages.
    points = uv[charts.faces]
    low = np.maximum(0,np.floor((points.min(axis=1)-1.21)/PAGE).astype('i4'))
    high = np.floor((points.max(axis=1)+1.21)/PAGE).astype('i4')
    high[:,0] = np.minimum(COLUMNS-1,high[:,0])
    x,y = (high-low+1).T
    counts = x*y
    if np.any(counts<=0):
        raise ValueError('Empty page span')
    face = np.repeat(np.arange(len(counts),dtype='i4'), counts)
    i = np.arange(len(face),dtype='i4') - np.repeat(counts.cumsum()-counts,counts)
    ids = (low[face,0]+i%x[face]) + COLUMNS*(low[face,1]+i//x[face])
    order = ids.argsort(kind='stable')
    labels = np.repeat(np.arange(1,len(charts.face_offsets),dtype='i4'),np.diff(charts.face_offsets))
    sizes = np.bincount(ids)
    cursor = 0
    for page in np.flatnonzero(sizes):
        if page >= SPAN:
            raise ValueError('Invalid virtual page')
        index = face[order[cursor:cursor+sizes[page]]]
        yield int(page), charts.faces[index], labels[index]
        cursor += sizes[page]
