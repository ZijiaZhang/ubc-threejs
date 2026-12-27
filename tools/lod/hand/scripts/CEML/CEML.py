# Coal and mineral processing laboratory: the front edge of the bent canopy, the boards
# over the entrance and the concrete feet of the wooden posts came back, and the vents
# are dark with light slats again.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

n = Vector((.88, 0, -.47)).normalized()
u = Vector((n.z, 0, -n.x))


def work(far, near):
    out = louvres(far, near, 'plaster 242524', 'metal 9ca09f', (.4, 2.2), (.8, 5.6))
    # The front edge of the canopy: a band that follows the bend of its sheets.
    q = [q for f in among(near, (36, 4, -49, 47, 6.2, -29), 'metal 9ca0a0') for q in f.p]
    front = max(p.dot(n) for p in q)
    q = [p for p in q if p.dot(n) > front-.6]
    lo, hi = min(p.dot(u) for p in q), max(p.dot(u) for p in q)
    steps, rows = 10, []
    for i in range(steps+1):
        at = lo+(hi-lo)*i/steps
        some = sorted(q, key=lambda p: abs(p.dot(u)-at))[:40]
        rows.append((at, min(p.y for p in some), max(p.y for p in some)))
    for (a, b, c), (d, e, f) in zip(rows, rows[1:]):
        out.append(facing([u*a+n*(front+.01)+Vector((0, b, 0)), u*d+n*(front+.01)+Vector((0, e, 0)), u*d+n*(front+.01)+Vector((0, f, 0)), u*a+n*(front+.01)+Vector((0, c, 0))], 'metal 9ca0a0', n))
    print('canopy', [tuple(round(x, 2) for x in r) for r in rows])
    boards = 0
    for p in pieces(among(near, (28, 2.5, -56, 36, 4.3, -46), 'plaster b2b0a6')):
        if len(p) == 12:
            out.append(plate(p, n))
            boards += 1
    feet = [p for p in pieces(among(near, (34, -.4, -52, 48, 2.4, -28), 'plaster 86837e')) if len(p) > 60]
    for p in feet:
        for way in (n, -n, u, -u):
            a, b = span(p, way)
            out.append(plate(p, way, -.1*(b-a)))
    print(boards, 'boards,', len(feet), 'feet')
    return out


run('CEML', work)
