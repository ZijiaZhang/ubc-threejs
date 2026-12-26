"""Shared by the scripts of the change map: folders, the grid of the campus, the surveys on it, small helpers.

Folders outside the repository come from tools/ground25/local.json (or the file named in GROUND25_LOCAL):
data (exchange folder), survey (heights of 2025 and 2016), lists, references."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '3')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '3')
sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding='utf8')
import numpy as np
from scipy import ndimage as nd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCAL = json.loads(Path(os.environ.get('GROUND25_LOCAL', HERE.parent/'local.json')).read_text(encoding='utf8'))
OUT = Path(LOCAL['data'])/'map'
W = OUT/'w'                                     # large intermediate files
SURVEY = Path(LOCAL['survey'])
LISTS = Path(LOCAL['lists'])
REFS = Path(LOCAL['references'])
W.mkdir(parents=True, exist_ok=True)

# The grid: 0.5 m, row = z (south), column = x (east). It holds all ground that may move.
S = .5
X0, Z0, X1, Z1 = -640., -720., 2000., 2832.
NX, NZ = int((X1-X0)/S), int((Z1-Z0)/S)
SHAPE = (NZ, NX)
gx, gz = X0+(np.arange(NX)+.5)*S, Z0+(np.arange(NZ)+.5)*S
E0, N0 = 481536., 5457152.                      # web x = E - E0, z = N0 - N (UTM 10N, NAD83)

ROAD, WALK, LAWN, BED, WOOD, WATER = [11, 13, 14, 15], [12, 16, 17], [0, 3, 4, 5, 7, 8], [6], [1, 2, 10], [18, 19]
PAINT = 20
KINDS = {'roads': ROAD, 'walks and plazas': WALK, 'lawns and fields': LAWN, 'planting beds': BED, 'woods and gravel': WOOD+[9]}


def rows(n=NZ, step=256):
    "slices of rows, to keep large arrays out of memory"
    for a in range(0, n, step):
        yield slice(a, min(n, a+step))


def cell(x, z):
    return np.floor((np.asarray(z)-Z0)/S).astype('i8'), np.floor((np.asarray(x)-X0)/S).astype('i8')


def window(x0, z0, x1, z1, pad=0):
    "slices of the grid for a box in metres"
    j0, i0 = cell(x0-pad, z0-pad)
    j1, i1 = cell(x1+pad, z1+pad)
    return slice(max(int(j0), 0), min(int(j1)+1, NZ)), slice(max(int(i0), 0), min(int(i1)+1, NX))


def bil(g, x, z, x0=X0, z0=Z0, s=S):
    "bilinear between cell centres; NaN when a cell is void or outside"
    c, r = (np.asarray(x, 'f8')-x0)/s-.5, (np.asarray(z, 'f8')-z0)/s-.5
    i, j = np.floor(c).astype('i8'), np.floor(r).astype('i8')
    u, v = (c-i).astype('f4'), (r-j).astype('f4')
    ok = (i >= 0) & (j >= 0) & (i+1 < g.shape[1]) & (j+1 < g.shape[0])
    i, j = np.where(ok, i, 0), np.where(ok, j, 0)
    o = (g[j, i]*(1-u)+g[j, i+1]*u)*(1-v)+(g[j+1, i]*(1-u)+g[j+1, i+1]*u)*v
    return np.where(ok, o, np.nan)


def disk(m, s=S):
    n = int(m/s)
    return np.hypot(*np.mgrid[-n:n+1, -n:n+1])*s <= m+1e-6


def dist(mask):
    "metres to the nearest cell of the mask"
    return nd.distance_transform_edt(~mask).astype('f4')*S if mask.any() else np.full(mask.shape, 1e6, 'f4')


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


def nmad(d):
    d = d[np.isfinite(d)]
    return float(1.4826*np.median(np.abs(d-np.median(d))))


def polygons():
    "buildings of the page: (record, shapely polygon in web metres)"
    from shapely import make_valid, Polygon
    out = []
    for b in json.loads((ROOT/'public/places.json').read_text(encoding='utf8'))['buildings']:
        g = Polygon()
        for r in b['polygons']:
            g = g.symmetric_difference(make_valid(Polygon(r)))
        out.append((b, g))
    return out


def paint(shapes, values=None, touch=False):
    "raster of shapely polygons: 0 none, else 1 + number of the shape (or values)"
    import shapely as sh
    out = np.zeros(SHAPE, 'i4')
    for n, g in enumerate(shapes):
        if g.is_empty:
            continue
        w = window(*g.bounds, pad=1)
        if w[0].start >= w[0].stop or w[1].start >= w[1].stop:
            continue
        x, z = np.meshgrid(gx[w[1]], gz[w[0]])
        sh.prepare(g)
        m = sh.contains_xy(g, x, z)
        out[w][m] = (n+1) if values is None else values[n]
    return out


def geojson(name):
    "properties and shapely shapes of a layer of the references, in web metres"
    import shapely as sh
    f = json.loads((REFS/name).read_text(encoding='utf-8-sig'))['features']
    f = [q for q in f if q['geometry']]
    g = [sh.transform(sh.geometry.shape(q['geometry']), lambda c: ll2web(c)) for q in f]
    return [q['properties'] for q in f], [q if q.is_valid else sh.make_valid(q) for q in g]


def ll2web(c):
    "longitude, latitude (NAD83) -> web metres; Krueger series, good to a millimetre here"
    a, f, k0 = 6378137., 1/298.257222101, .9996
    n = f/(2-f)
    A = a/(1+n)*(1+n**2/4+n**4/64)
    al = [n/2-2/3*n**2+5/16*n**3+41/180*n**4, 13/48*n**2-3/5*n**3+557/1440*n**4, 61/240*n**3-103/140*n**4, 49561/161280*n**4]
    e = np.sqrt(f*(2-f))
    lat, dl = np.radians(c[:, 1]), np.radians(c[:, 0]+123)
    t = np.sinh(np.arctanh(np.sin(lat))-e*np.arctanh(e*np.sin(lat)))
    xi, et = np.arctan2(t, np.cos(dl)), np.arctanh(np.sin(dl)/np.sqrt(1+t*t))
    E = 5e5+k0*A*(et+sum(al[j]*np.cos(2*(j+1)*xi)*np.sinh(2*(j+1)*et) for j in range(4)))
    N = k0*A*(xi+sum(al[j]*np.sin(2*(j+1)*xi)*np.cosh(2*(j+1)*et) for j in range(4)))
    return np.column_stack((E-E0, N0-N))


HEIGHTS = ('mod', 'stand', 'g25', 's25', 'g16', 's16', 'T25')      # kept in steps of 2 mm to save room


def read(name, at=...):
    "an array of w/, or a window of it"
    a = np.load(W/(name+'.npy'), mmap_mode='r')[at]
    if name in HEIGHTS:
        return np.where(a == 65535, np.nan, a*np.float32(.002)-10).astype('f4')
    if name == 'bd':
        return a*np.float32(.01)
    return np.array(a, 'f4' if a.dtype == np.float16 else a.dtype)


def load(name):
    return read(name)


def save(name, a):
    b = a
    if name in HEIGHTS:
        b = np.where(np.isfinite(a), np.clip(np.round((np.nan_to_num(a)+10)/.002), 0, 65534), 65535).astype('u2')
    elif name == 'bd':
        b = np.clip(np.round(a*100), -32000, 32000).astype('i2')
    elif a.dtype.kind == 'f':
        b = a.astype('f2')
    np.save(W/(name+'.npy'), b)
    return a


def cast(tri, x, z, top=300.):
    """Rays straight down on triangles (n,3,3): height and number of the face, NaN and -1 where there is none"""
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    o = np.array([(X0+X1)/2, 0, (Z0+Z1)/2])
    s = rs.EmbreeScene()
    TriangleMesh(s, (tri-o).astype('f4'))
    y, id_ = np.full(len(x), np.nan, 'f4'), np.full(len(x), -1, 'i4')
    for a in range(0, len(x), 1 << 21):
        q = slice(a, a+(1 << 21))
        p = np.stack([x[q]-o[0], np.full(len(x[q]), top), z[q]-o[2]], 1).astype('f4')
        d = np.zeros_like(p)
        d[:, 1] = -1
        i = s.run(p, d, query='INTERSECT')
        ok = i >= 0
        T = tri[np.where(ok, i, 0)].astype('f8')
        b, c = T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]
        dx, dz = x[q]-T[:, 0, 0], z[q]-T[:, 0, 2]
        det = b[:, 0]*c[:, 2]-c[:, 0]*b[:, 2]
        det[det == 0] = np.nan
        u, w = (dx*c[:, 2]-dz*c[:, 0])/det, (dz*b[:, 0]-dx*b[:, 2])/det
        h = T[:, 0, 1]+u*b[:, 1]+w*c[:, 1]
        y[q] = np.where(ok & np.isfinite(h), h, np.nan)
        id_[q] = np.where(ok, i, -1)
    return y, id_
