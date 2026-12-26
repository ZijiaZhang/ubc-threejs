"""What the walker tries in an area: mapped ways, flights of steps, straight lines
in random directions and the ways to the doors.    python ways.py [A..H]
writes TESTS/present/ways.<A>.json, lines.<A>.json; doors depend on doors/doors.json
and are made at every check."""
import csv

import shapely
from shapely.geometry import LineString, box as rectangle, shape

from lib import *

REF = Path(SET['references'])
E0, N0 = 481536., 5457152.


def web(lon, lat):
    """Longitude and latitude to web metres: UTM zone 10 N, series of Krueger to the sixth order"""
    a, f = 6378137., 1/298.257222101
    n = f/(2-f)
    e = np.sqrt(f*(2-f))
    A = a/(1+n)*(1+n**2/4+n**4/64+n**6/256)
    al = [n/2-2*n**2/3+5*n**3/16+41*n**4/180, 13*n**2/48-3*n**3/5+557*n**4/1440, 61*n**3/240-103*n**4/140, 49561*n**4/161280]
    p, l = np.radians(np.asarray(lat, 'f8')), np.radians(np.asarray(lon, 'f8')+123)
    t = np.sinh(np.arctanh(np.sin(p))-e*np.arctanh(e*np.sin(p)))
    xi, eta = np.arctan2(t, np.cos(l)), np.arctanh(np.sin(l)/np.hypot(1, t))
    E = 500000+.9996*A*(eta+sum(c*np.cos(2*(j+1)*xi)*np.sinh(2*(j+1)*eta) for j, c in enumerate(al)))
    N = .9996*A*(xi+sum(c*np.sin(2*(j+1)*xi)*np.cosh(2*(j+1)*eta) for j, c in enumerate(al)))
    return E-E0, N0-N


def features(path):
    return json.loads((REF/path).read_text(encoding='utf-8-sig'))['features']


def entrances():
    """Every entrance of the register, moved to the nearest edge of its building: door, building, type, x, z, out"""
    shapes = {i: (c, g) for i, c, g in outlines()}
    out = []
    for i, f in enumerate(features('Buildings/ubcv_building_entraces.geojson')):
        if not f['geometry'] or f['properties'].get('STATUS') not in ('Current', None):
            continue
        x, z = (float(v) for v in web(*f['geometry']['coordinates'][:2]))
        uid = f['properties'].get('BLDG_UID')
        code, g = shapes.get(uid, (None, None))
        if g is None or g.is_empty:
            continue
        p = shapely.Point(x, z)
        q = shapely.ops.nearest_points(g.boundary, p)[0]
        off = q.distance(p)
        if off > 8:
            continue
        # outwards: the side of the edge that is not the building
        best = None
        for k in range(48):
            t = k*np.pi/24
            u = (np.cos(t), np.sin(t))
            open_ = sum(not g.contains(shapely.Point(q.x+u[0]*d, q.y+u[1]*d)) for d in (.3, .8, 1.5, 3))
            sharp = -sum(g.contains(shapely.Point(q.x+u[0]*.5-u[1]*s, q.y+u[1]*.5+u[0]*s)) for s in (-2, -1, 1, 2))
            back = g.contains(shapely.Point(q.x-u[0]*.5, q.y-u[1]*.5))
            near = min(g.boundary.distance(shapely.Point(q.x+u[0]*2, q.y+u[1]*2)), 2)
            s = open_*2+sharp+2*back+2*near
            if best is None or s > best[0]:
                best = (s, u)
        out.append(dict(door=str(i), building=code or uid, type=f['properties'].get('ENTRANCE_TYPE') or '', x=round(q.x, 2), z=round(q.y, 2), out=[round(float(v), 3) for v in best[1]], off=round(off, 1), threshold=None))
    return out


def doors(area=None):
    """The doors with their thresholds where doors/doors.json has them, else the register"""
    p = Path(SET['data'])/'doors'/'doors.json'
    if p.is_file():
        rows = json.loads(p.read_text(encoding='utf8'))
        rows = rows if isinstance(rows, list) else rows['doors']
        out = [dict(door=str(r['door']), building=r.get('building') or '', type=r.get('type') or r.get('kind') or '', x=r['x'], z=r['z'], out=[r['out_x'], r['out_z']], threshold=r.get('threshold'), action=r.get('action')) for r in rows if r.get('x') is not None and r.get('out_x') is not None]
    else:
        out = entrances()
    if area:
        b = AREAS[area] if isinstance(area, str) else area
        out = [d for d in out if b[0] <= d['x'] < b[2] and b[1] <= d['z'] < b[3]]
    return out


def points(line, step=1.5):
    n = max(1, int(np.ceil(line.length/step)))
    return [[round(p.x, 2), round(p.y, 2)] for p in (line.interpolate(float(s), normalized=True) for s in np.linspace(0, 1, n+1))]


def mapped(area):
    A = rectangle(*AREAS[area])
    out = []
    for i, f in enumerate(features('GIS/ubcv_routes.geojson')):
        p = f['properties']
        if not f['geometry'] or p['ROAD_TYPE'] == 'Bldg_Inside':
            continue
        g = shape(f['geometry'])
        for l in g.geoms if hasattr(g, 'geoms') else [g]:
            c = np.array(l.coords)
            x, z = web(c[:, 0], c[:, 1])
            if x.max() < A.bounds[0] or x.min() > A.bounds[2] or z.max() < A.bounds[1] or z.min() > A.bounds[3]:
                continue
            m = LineString(np.c_[x, z]).intersection(A)
            for k, q in enumerate(m.geoms if hasattr(m, 'geoms') else [m]):
                if q.geom_type == 'LineString' and q.length >= 1:
                    out.append(dict(name=f'r{i}.{k}', type='stairs' if p['STAIRS'] == 'Y' else p['ROAD_TYPE'] or '', pts=points(q)))
    for r in csv.DictReader(open(Path(SET['lists'])/'flights.csv', encoding='utf-8-sig')):
        a = np.array([[float(r['foot_x']), float(r['foot_z'])], [float(r['top_x']), float(r['top_z'])]])
        if not all(A.contains(shapely.Point(*q)) for q in a):
            continue
        d = a[1]-a[0]
        d /= np.hypot(*d) or 1
        out.append(dict(name=r['id'], type='flight '+r['in_model'], pts=points(LineString([a[0]-1.5*d, a[1]+1.5*d]))))
    return out


def lines(area, seed=7):
    """Straight lines of 9 to 18 m over the fine squares, more of them on paving than on lawn"""
    box = AREAS[area]
    b = np.load(TESTS/'present'/'blocks.npz')['near']
    c = (b+.5)*12.8
    b = b[(c[:, 0] >= box[0]) & (c[:, 0] < box[2]) & (c[:, 1] >= box[1]) & (c[:, 1] < box[3])]
    r = np.random.default_rng(seed)
    U = shapely.union_all([g for _, _, g in outlines() if g.intersects(rectangle(*box))] or [shapely.Point(1e9, 1e9)]).buffer(.4)
    shapely.prepare(U)
    g = Ground(box)
    D = Down(g.a)
    P = np.concatenate([(b+r.uniform(0, 1, b.shape))*12.8 for _ in range(3)])
    h = D.hit(P[:, 0], P[:, 1])
    kind = np.where(h >= 0, g.kind[h], 255)
    out = []
    for p, k, n in zip(P, kind, range(len(P))):
        if k in (255, 18, 19) or k in GREEN and n % 3 or U.intersects(shapely.Point(*p)):
            continue
        for _ in range(8):
            t, l = r.uniform(0, 2*np.pi), r.uniform(9, 18)
            q = p+l*np.array([np.cos(t), np.sin(t)])
            s = LineString([p, q])
            if box[0] < q[0] < box[2] and box[1] < q[1] < box[3] and not U.intersects(s):
                out.append(dict(name=f'l{len(out)}', type='lawn' if k in GREEN else 'paved', pts=points(s, 2)))
                break
    return out


def approaches(area):
    """From 8 m in front of every door to 0.6 m"""
    out = []
    for d in doors(area):
        x, z, (u, v) = d['x'], d['z'], d['out']
        out.append(dict(name=d['door'], type=f"{d['building']} {d['type']}", landing=d['threshold'], pts=[[round(x+u*s, 2), round(z+v*s, 2)] for s in (8, 6, 4.5, 3, 2, 1.2, .6)]))
    return out


def jobs(area, what):
    p = TESTS/'present'/f'{what}.{area}.json'
    if not p.exists():
        p.write_text(json.dumps(dict(ways=mapped, lines=lines)[what](area)))
    return p


if __name__ == '__main__':
    e = entrances()
    print(len(e), 'entrances', [d for d in e if d['building'] == 'IRSC'])
    for a in sys.argv[1:] or EIGHT:
        w, l = (json.loads(jobs(a, k).read_text()) for k in ('ways', 'lines'))
        length = lambda q: sum(np.hypot(*np.diff(np.array(j['pts']), axis=0).T).sum() for j in q)/1000
        print(a, len(w), f'ways {length(w):.1f} km', len(l), f'lines {length(l):.1f} km', len(doors(a)), 'doors', flush=True)
