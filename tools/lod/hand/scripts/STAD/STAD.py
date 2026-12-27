# Thunderbird stadium: the word on both ends of the field and the lettering of the score
# board letter by letter, and the lamps on the masts, which had become loose triangles.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

white, blue, dark = 'plaster a9a9a2', 'plaster 162e5c', 'metal 393d40'
board = (-112.6, -4.1, -36.9, -101.7, 2.5, -30.7)


def work(far, near):
    out = []
    for f in far:
        if f.look == dark and f.lo.y > 17.3:
            continue
        if f.look == white and -5.9 < f.lo.y < -5.6 and f.flat.y > .9:
            continue
        if f.ink in ('20325d', '1c315d'):
            f.look = blue
        if f.within(board, .1) and f.ink in ('695e67', '1d3676', '434671', '4f4d6e', '1b3576'):
            f.look = 'plaster 163476'
        # The blue wall by the field and the dark boards on it lay in one plane.
        if f.ink == '163476' and f.hi.y < -2.8 and 5 < f.area < 6.5:
            f.p = [q-f.flat*.03 for q in f.p]
        out.append(f)
    # What is painted on the grass. The lines are bars, the letters are thinned out.
    some = [f for f in near if f.look == white and f.flat.y > .9 and -5.9 < f.lo.y < -5.6]
    before = len(out)
    for p in pieces(some):
        out += [Face([q+Vector((0, .01, 0)) for q in f.p], f.look) for f in flatten(p, (0, 1, 0), 0, 12)]
    print(len(some), '->', len(out)-before, 'on the grass')
    n = (.469, 0, .883)
    out += letters(near, board, 'plaster ad8e39', n, 14)+letters(near, board, 'plaster abacab', n, 10)
    lamps, lenses = [p for p in pieces([f for f in near if f.look == dark and f.lo.y > 17])], [p for p in pieces([f for f in near if f.look == 'plaster abacab' and f.lo.y > 17])]
    middle = lambda p: sum((f.middle for f in p), Vector((0, 0, 0)))/len(p)
    for p in lamps:
        m = middle(p)
        to = (min((middle(q) for q in lenses), key=lambda q: (q-m).length)-m)
        to = Vector((to.x, 0, to.z)).normalized()
        out += [plate(p, to, -.1, 'plaster abacab'), plate(p, -to, -.1)]
    print(len(lamps), 'lamps')
    return out


run('STAD', work)
