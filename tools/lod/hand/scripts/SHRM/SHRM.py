# Sherrington: the thin fins before its windows had gone on some walls and stayed on
# others, and behind those of the end wall the glass was mixed into one pale slab. Here
# every fin has its two faces again, the end wall is dark and has all its panes.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

fin, dark = 'plaster adacab', 'plaster 181b1f'
end = (30.6, 4.5, -14.4, 31.3, 24, -4.8)


def work(far, near):
    for f in far:
        if f.within(end, .1) and f.ink in ('a2a4a4', '7c7e7f', '7e8081', '7c7d7e', '707172'):
            f.look = dark
    have, glass, number, panes = Near([f for f in far if f.look == fin]), Near([f for f in far if f.kind == 'glass']), 0, 0
    out = list(far)
    for p in pieces([f for f in near if f.look == fin]):
        if len(p) != 12 or span(p, Vector((0, 1, 0)))[1]-span(p, Vector((0, 1, 0)))[0] < 1.5:
            continue
        for f in sorted((f for f in p if abs(f.flat.y) < .1), key=lambda f: -f.area)[:4:2]:
            n = f.flat
            a, b = span(p, Vector((n.z, 0, -n.x)))
            if b-a < .2 or have.at(sum((g.middle for g in p), Vector((0, 0, 0)))/12+n*(span(p, n)[1]-span(p, n)[0])/2, n, .1, .1, .9):
                continue
            out.append(plate(p, n))
            number += 1
    for p in pieces([f for f in near if f.kind == 'glass' and f.within(end, .1)]):
        n = Vector((1, 0, .046)).normalized()
        if not glass.at(sum((g.middle for g in p), Vector((0, 0, 0)))/len(p)+n*.01, n, .1, .1, .9):
            out.append(plate(p, n))
            panes += 1
    # On the curved wall one sees the fins aslant: their narrow edge in the shade counts.
    rows = {}
    for p in pieces([f for f in near if f.look == fin and f.hi.z < -14.5 and f.lo.y > 4.5 and f.hi.y < 24]):
        m = sum((f.middle for f in p), Vector((0, 0, 0)))/len(p)
        rows.setdefault((round(m.x*4), round(m.z*4)), []).extend(p)
    for p in rows.values():
        f = min((f for f in p if abs(f.flat.y) < .1 and f.flat.z < -.5), key=lambda f: f.area, default=None)
        if f and f.area < .3:
            out.append(plate([g for g in p if g.flat.dot(f.flat) > .99], f.flat))
    print(len(rows), 'edges')
    print(number, 'faces of fins,', panes, 'panes')
    return out


run('SHRM', work)
