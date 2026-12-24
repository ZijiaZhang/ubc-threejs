"""lots.py <survey houses.json> <village.json> <places.json> <out.json>

The measured homes, made buildable: which of them this package builds, which
side looks at the street, and small cuts where two of them overlap or reach
into a street. No address, no name: a home is its survey number.
"""
import json, sys, math
import numpy as np
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree

REGIONS = ('uel_middle', 'uel_north', 'uel_west', 'point_grey_north', 'school_north')
STREET = 5.2          # a wall keeps this far from the lane centre


def corners(p):
    a = math.radians(p['angle']); u = np.array([math.cos(a), math.sin(a)]); v = np.array([-u[1], u[0]])
    c = np.array([p['x'], p['z']]); l, w = p['length'] / 2, p['width'] / 2
    return np.array([c - u * l - v * w, c + u * l - v * w, c + u * l + v * w, c - u * l + v * w])


def cut(p, away, by):
    """Takes `by` metres off the side of a part that faces `away` (unit vector)."""
    a = math.radians(p['angle']); u = np.array([math.cos(a), math.sin(a)]); v = np.array([-u[1], u[0]])
    du, dv = u @ away, v @ away
    if abs(du) > abs(dv): p['length'] -= by / abs(du); d = -u * math.copysign(by / abs(du) / 2, du)
    else: p['width'] -= by / abs(dv); d = -v * math.copysign(by / abs(dv) / 2, dv)
    p['x'] += float(d[0]); p['z'] += float(d[1])


def main(survey, village, places, out):
    rows = [b for b in json.load(open(survey))['buildings'] if b['region'] in REGIONS]
    blocks = [Polygon(q['outline']).buffer(0) for q in json.load(open(village)) if q.get('outline')]
    data = json.load(open(places, encoding='utf8'))
    roads = [LineString(r) for r in data['roads'] if len(r) > 1]; tree = STRtree(roads)
    shape = lambda b: unary_union([Polygon(corners(p)) for p in b['parts']])
    homes = []
    for b in rows:
        s = shape(b)
        if any(s.intersection(q).area > .3 * s.area for q in blocks if q.intersects(s)): print('built with the village:', b['id']); continue
        homes.append(b)

    # Streets first: a wall that would stand on the asphalt moves back.
    for b in homes:
        for p in list(b['parts']):
            for _ in range(4):
                f = Polygon(corners(p)); near = [(f.distance(roads[i]), int(i)) for i in tree.query(f.buffer(STREET))]
                near = [q for q in near if q[0] < STREET - .05]
                if not near: break
                d, i = min(near); r = roads[i]
                on = r.interpolate(r.project(f.centroid)); away = np.array([on.x - p['x'], on.y - p['z']]); away /= np.hypot(*away)
                step = (STREET - d) if d > 0 else STREET + max(0, 0)
                cut(p, away, min(step, 2.) + .05); print('street', b['id'], 'part cut, distance was', round(d, 2))
            if min(p['length'], p['width']) < 5.5: b['parts'].remove(p); print('street', b['id'], 'part dropped')
    homes = [b for b in homes if b['parts']]

    # Then neighbours: the smaller one gives way until a passage of 1.2 m is left.
    for i, a in enumerate(homes):
        for b in homes[i + 1:]:
            if math.hypot(a['x'] - b['x'], a['z'] - b['z']) > 60: continue
            for _ in range(30):
                hit = [(Polygon(corners(p)).buffer(.6, join_style=2).intersection(Polygon(corners(q)).buffer(.6, join_style=2)).area, p, q) for p in a['parts'] for q in b['parts']]
                area, p, q = max(hit, key=lambda t: t[0])
                if area < .05: break
                small, other = (p, q) if p['length'] * p['width'] < q['length'] * q['width'] else (q, p)
                best = None
                for ang in (0, 90, 180, 270):
                    t = math.radians(small['angle'] + ang); n = np.array([math.cos(t), math.sin(t)]); trial = dict(small); cut(trial, n, .5)
                    if min(trial['length'], trial['width']) < 5: continue
                    left = Polygon(corners(trial)).buffer(.6, join_style=2).intersection(Polygon(corners(other)).buffer(.6, join_style=2)).area
                    if best is None or left < best[0]: best = (left, trial)
                if best is None: print('cannot part', a['id'], b['id']); break
                small.update(best[1])
            else: print('still overlapping', a['id'], b['id'])
    done = []
    for b in homes:
        s = shape(b); main = max(b['parts'], key=lambda p: p['length'] * p['width'])
        # The street side: the wall whose normal meets a road first. Ends of
        # the house win only when clearly nearer, as on a corner lot.
        ang = math.radians(main['angle']); best = None
        for k in range(4):
            t = ang + k * math.pi / 2; n = np.array([math.cos(t), math.sin(t)]); half = (main['length'] if k % 2 == 0 else main['width']) / 2
            o = np.array([main['x'], main['z']]) + n * half; hit = 1e9
            for turn in (-.45, -.2, 0, .2, .45):
                c, sn = math.cos(turn), math.sin(turn); m = np.array([n[0] * c - n[1] * sn, n[0] * sn + n[1] * c]); ray = LineString([o, o + m * 90])
                for i in tree.query(ray):
                    x = ray.intersection(roads[i])
                    if not x.is_empty: hit = min(hit, Point(o).distance(x) + abs(turn) * 14)
            rank = hit + (5 if k % 2 == 0 and main['length'] > 1.25 * main['width'] else 0)
            if best is None or rank < best[0]: best = (rank, k, hit)
        if best[2] > 1e8:
            d = min((roads[i] for i in tree.query(Point(main['x'], main['z']).buffer(200))), key=lambda r: r.distance(Point(main['x'], main['z'])))
            on = d.interpolate(d.project(Point(main['x'], main['z']))); w = math.atan2(on.y - main['z'], on.x - main['x'])
            best = (0, round((w - ang) / (math.pi / 2)) % 4, on.distance(Point(main['x'], main['z'])))
        if b['use'] == 'house' and min(main['length'], main['width']) < 5.6: print('too small', b['id']); continue
        hull = [corners(p).round(3).tolist() for p in b['parts']]
        done.append(dict(id=b['id'], region=b['region'], use=b['use'], confidence=b['confidence'], x=b['x'], z=b['z'], area=round(s.area, 1),
                         ground=b['ground'], front=best[1], setback=round(best[2], 1), parts=b['parts'], corners=[c for h in hull for c in h]))
        for p, h in zip(b['parts'], hull): p['corners'] = h
    json.dump(done, open(out, 'w'), separators=(',', ':'))
    print(len(done), 'homes,', sum(len(b['parts']) for b in done), 'parts, setback quartiles', np.percentile([b['setback'] for b in done], [10, 25, 50, 75, 90]).round(1))


if __name__ == '__main__': main(*sys.argv[1:])
