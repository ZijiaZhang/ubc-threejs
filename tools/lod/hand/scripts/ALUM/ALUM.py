# Robert H. Lee Alumni Centre: light fins stand before dark panels and glass on all
# sides, wider or narrower from floor to floor. The automatic version mixed panels and
# fins into one pale grey. Here the panels have their own colour again and the fins are
# strips as wide as they are, the thinnest ones two in one. The posts of the ground
# floor and the name over both doors came back, too.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

fin, panel, post = 'plaster a2a9ab', 'metal 485765', 'metal 9ca0a2'
axes = [Vector((x, 0, z)).normalized() for x, z in ((.225, .974), (.469, .883), (.883, -.469), (-.469, -.883), (-.883, .469))]


def work(far, near):
    panels = Near([f for f in near if f.look == panel and f.area > .2 and abs(f.flat.y) < .1])
    out = []
    for f in far:
        if abs(f.flat.y) < .1:
            if f.look == fin:
                continue
            if f.kind != 'glass' and f.lo.y > 3.4 and f.area > .2 and panels.at(f.middle, f.flat):
                f.look = panel
        out.append(f)
    for k, n in enumerate(axes):
        u, fins, number = Vector((n.z, 0, -n.x)), {}, 0
        for f in near:
            if f.look == fin and f.flat.dot(n) > .99 and f.hi.y-f.lo.y > 1:
                a, b, h = *span([f], u), span([f], n)[1]
                fins.setdefault(round(20*h) if k == 2 else 0, {}).setdefault(round((a+b)*10), []).append((round(f.lo.y, 1), round(f.hi.y, 1), round(b-a, 2), (a+b)/2, h))
        for plane in fins.values():
            row, bands = sorted(plane.values(), key=lambda s: s[0][3]), {}
            for some in row:
                runs = []
                for lo, hi, w, mid, h in sorted(set(some)):
                    if runs and runs[-1][2] == w and lo-runs[-1][1] < .2:
                        runs[-1][1] = hi
                    elif not runs or lo >= runs[-1][1]-.05:
                        runs.append([lo, hi, w, mid, h])
                for lo, hi, w, mid, h in runs:
                    bands.setdefault((lo, hi, w), []).append((mid, h))
            for (lo, hi, w), some in bands.items():
                step = 1 if w > (.03 if k < 2 else .05) else 2
                for i in range(0, len(some), step):
                    part = some[i:i+step]
                    mid, h, half = sum(m for m, _ in part)/len(part), max(h for _, h in part)+.027, w*len(part)/2
                    at = lambda s, y: u*(mid+s*half)+n*h+Vector((0, y, 0))
                    out.append(facing([at(-1, lo), at(1, lo), at(1, hi), at(-1, hi)], fin, n))
                    number += 1
        print([round(x, 2) for x in n], number, 'strips')
    # Posts of the ground floor, each a strip before its glass.
    glass = Near([f for f in near if f.kind == 'glass' and f.lo.y < 0 and abs(f.flat.y) < .1])
    number = 0
    for p in pieces([f for f in near if f.look == post and f.lo.y > -.2 and f.hi.y < 3.6]):
        lo, hi = span(p, (0, 1, 0)) if False else span(p, Vector((0, 1, 0)))
        if hi-lo < 3:
            continue
        middle = sum((f.middle for f in p), Vector((0, 0, 0)))/len(p)
        for n in axes:
            u = Vector((n.z, 0, -n.x))
            if any(glass.at(middle+u*s, n, .15, .15) for s in (.2, -.2)):
                out.append(plate(p, n, .01, wide=.06))
                number += 1
                break
    print(number, 'posts')
    white = 'plaster abadad'
    return out+letters(near, (-.4, 2.9, 10.1, 6, 3.4, 11.7), white, axes[0], 12)+letters(near, (-9.9, 2.8, -10.2, -4, 3.2, -7), white, axes[3], 12)


run('ALUM', work)
