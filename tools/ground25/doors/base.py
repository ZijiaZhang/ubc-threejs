"""Shared by the scripts of this folder: folders, the register of entrances in web metres, small geometry.
Folders outside the repository come from tools/ground25/local.json (or the file named in GROUND25_LOCAL):
data (exchange folder), survey (2025 heights), references (UBC's own lists).  Everything is written to data/doors."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PUBLIC = ROOT/'public'
sys.path.insert(0, str(HERE.parent))
LOCAL = json.loads(Path(os.environ.get('GROUND25_LOCAL', HERE.parent/'local.json')).read_text(encoding='utf8'))
DATA = Path(LOCAL['data'])
OUT, WORK = DATA/'doors', DATA/'doors'/'w'
SURVEY = Path(LOCAL['survey'])
REFERENCES = Path(LOCAL['references'])
START = '2c622945'                    # commit whose public/ is the present state
JOBS = 3


def ll2web(lon, lat):
    """WGS84 degrees to web metres: UTM zone 10 (Krueger's series), minus the origin"""
    a, f, k0 = 6378137., 1/298.257223563, .9996
    n = f/(2-f)
    A = a/(1+n)*(1+n**2/4+n**4/64)
    al = (n/2-2*n**2/3+5*n**3/16, 13*n**2/48-3*n**3/5, 61*n**3/240)
    p, l = np.radians(lat), np.radians(np.asarray(lon, 'd')+123)
    c = 2*np.sqrt(n)/(1+n)
    t = np.sinh(np.arctanh(np.sin(p))-c*np.arctanh(c*np.sin(p)))
    xi, eta = np.arctan2(t, np.cos(l)), np.arctanh(np.sin(l)/np.hypot(1, t))
    E, N = eta.copy(), xi.copy()
    for j, q in enumerate(al, 1):
        E += q*np.cos(2*j*xi)*np.sinh(2*j*eta)
        N += q*np.sin(2*j*xi)*np.cosh(2*j*eta)
    return 500000+k0*A*E-481536, 5457152-k0*A*N


def features(name):
    return json.loads((REFERENCES/'Buildings'/(name+'.geojson')).read_text(encoding='utf-8-sig'))['features']


def buildings():
    """places.json: id -> row"""
    return {b['id']: b for b in json.loads((PUBLIC/'places.json').read_text(encoding='utf8'))['buildings']}


def register():
    """All entrances of the register: number (= position in the file), building, plan position, outward direction"""
    parent = {f['properties']['SBLDG_UID']: f['properties']['PARENT_ID'] for f in features('ubcv_subbuildings')}
    F = features('ubcv_building_entraces')
    x, z = ll2web(*np.array([f['geometry']['coordinates'][:2] for f in F]).T)
    B, out = buildings(), []
    for i, f in enumerate(F):
        p = f['properties']
        uid = p['BLDG_UID']
        uid = parent.get(uid, uid)
        # The turn of the map sign runs against the clock from west
        a = np.radians((270-float(p['ROT'])) % 360)
        b = B.get(uid)
        out.append(dict(door=i, uid=uid, code=(b or {}).get('code') or '', name=(b or {}).get('name') or '', type=p['ENTRANCE_TYPE'],
                        status=p['STATUS'], leaves=p['NUM_DOORS'], x=round(float(x[i]), 3), z=round(float(z[i]), 3),
                        nx=round(float(np.sin(a)), 4), nz=round(float(-np.cos(a)), 4)))
    return out


def blocks():
    """The eight areas: name -> box"""
    return {b['name']: b['box'] for b in json.loads((DATA/'blocks.json').read_text())}


def area_of(x, z):
    for n, (x0, z0, x1, z1) in blocks().items():
        if x0 <= x < x1 and z0 <= z < z1:
            return n
    return ''


class Survey:
    """The raw 2025 ground (1 m cells) and surface, metres of the survey, no offset"""

    def __init__(self):
        g = json.loads((SURVEY/'grid.json').read_text())
        self.x0, self.z0, self.step = g['corner']['x'], g['corner']['z'], g['step']
        self.ground = np.load(SURVEY/'ground25.npy', mmap_mode='r')
        self.surface = np.load(SURVEY/'surface25.npy', mmap_mode='r')

    def at(self, a, x, z):
        u = np.clip((np.asarray(x, 'd')-self.x0)/self.step-.5, 0, a.shape[1]-1.001)
        v = np.clip((np.asarray(z, 'd')-self.z0)/self.step-.5, 0, a.shape[0]-1.001)
        i, j = u.astype('i8'), v.astype('i8')
        s, t = u-i, v-j
        p, q = a[j, i]*(1-s)+a[j, i+1]*s, a[j+1, i]*(1-s)+a[j+1, i+1]*s
        return p*(1-t)+q*t


class Below:
    """Rays down on triangles (n,3,3); centre keeps float32 precise"""

    def __init__(self, tri, centre=None):
        from embreex import rtcore_scene as rs
        from embreex.mesh_construction import TriangleMesh
        self.tri = np.asarray(tri, 'f8')
        self.o = np.array(centre if centre is not None else [self.tri[..., 0].mean(), 0, self.tri[..., 2].mean()], 'f8')
        self.scene = rs.EmbreeScene()
        self.mesh = TriangleMesh(self.scene, (self.tri-self.o).astype('f4'))

    def id(self, x, z, top=300.):
        x, z = np.asarray(x, 'f8').ravel(), np.asarray(z, 'f8').ravel()
        o = np.stack([x-self.o[0], np.broadcast_to(np.asarray(top, 'f8'), x.shape), z-self.o[2]], 1).astype('f4')
        d = np.zeros_like(o)
        d[:, 1] = -1
        return self.scene.run(o, d, query='INTERSECT')

    def y(self, x, z, top=300.):
        x, z = np.asarray(x, 'f8').ravel(), np.asarray(z, 'f8').ravel()
        i = self.id(x, z, top)
        t = self.tri[np.maximum(i, 0)]
        a, b, c = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
        px, pz = x-a[:, 0], z-a[:, 2]
        det = b[:, 0]*c[:, 2]-b[:, 2]*c[:, 0]
        det = np.where(np.abs(det) < 1e-12, np.nan, det)
        return np.where(i >= 0, a[:, 1]+(px*c[:, 2]-pz*c[:, 0])/det*b[:, 1]+(pz*b[:, 0]-px*b[:, 2])/det*c[:, 1], np.nan), i


def layers(tri, x, z):
    """Heights of all triangles over one place: (heights, triangle numbers)"""
    a, b, c = tri[:, 0], tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
    det = b[:, 0]*c[:, 2]-b[:, 2]*c[:, 0]
    px, pz = x-a[:, 0], z-a[:, 2]
    with np.errstate(all='ignore'):
        u, v = (px*c[:, 2]-pz*c[:, 0])/det, (pz*b[:, 0]-px*b[:, 2])/det
        ok = (np.abs(det) > 1e-9) & (u > -1e-6) & (v > -1e-6) & (u+v < 1+1e-6)
        y = a[:, 1]+u*b[:, 1]+v*c[:, 1]
    return y[ok], np.flatnonzero(ok)


class Map:
    """The map part's answer for the ground: .at(name, x, z), nearest cell, NaN outside"""
    def __init__(self):
        p = DATA/'map'/'grid.json'
        self.g = json.loads(p.read_text(encoding='utf8')) if p.exists() else None
        self.a = {}

    def at(self, name, x, z):
        x, z = np.asarray(x, 'f8'), np.asarray(z, 'f8')
        if self.g is None:
            return np.full(x.shape, np.nan)
        if name not in self.a:
            self.a[name] = np.load(DATA/'map'/(name+'.npy'))         # read whole: an open map would block the map part
        a, (x0, z0), s = self.a[name], self.g['corner'], self.g['step']
        i, j = np.floor((x-x0)/s).astype(int), np.floor((z-z0)/s).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < a.shape[1]) & (j < a.shape[0])
        out = np.full(x.shape, np.nan)
        out[ok] = a[j[ok], i[ok]]
        return out
