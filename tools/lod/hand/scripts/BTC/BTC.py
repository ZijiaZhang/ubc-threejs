# Baseball indoor training centre: the big lettering fell apart into grey bars. Here the
# bars are gone and each letter is one flat face; the dark frames round the two wide
# gates came back.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

n = (-.47, 0, -.883)


def work(far, near):
    sign = (-10, 5.7, -25.6, -1.2, 7.6, -20.5)
    out = [f for f in far if not (f.within(sign) and f.ink in ('9fa2a4', 'abacab'))]
    for f in out:
        if f.within(sign) and f.kind == 'metal' and f.ink not in have:
            f.look = 'metal 282e37'
    # The rims of the gates are dark, their panels light.
    for f in out:
        if f.kind == 'metal' and f.flat.dot(Vector((-.883, 0, .469))) > .99 and f.within((-15, 0, -5, -4.3, 3.97, 15.1), .02) and f.ink not in have:
            f.look = 'metal 9fa2a4' if f.ink[0] == '9' else 'metal 282e37'
    print(len(far)-len(out), 'faces of the old lettering')
    return out+letters(near, sign, 'metal 9fa2a4', n, 24)+letters(near, sign, 'plaster abacab', n, 12)+letters(near, (-19.3, 2.6, -23.6, -15.8, 2.95, -21.6), 'plaster 182f4e', n, 10)


have = set()


def first(far, near):
    have.update(f.ink for f in near)
    return work(far, near)


run('BTC', first)
