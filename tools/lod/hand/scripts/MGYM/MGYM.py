# War Memorial Gym: of the names on its walls single letters were left. Here they are
# whole again, one flat face for each letter, and the railings of the stairs came back.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

wall = (2, 6, 12.6, 29, 7.2, 27.1)
north, side = (-.47, 0, -.883), (-.883, 0, .47)


def work(far, near):
    out = []
    for f in far:
        if f.ink == '1e3d5b' and f.within(wall, .1):
            continue
        if f.ink == '626b78' or f.ink == '1f3d5b':
            f.look = 'plaster 1e3d5b'
        # Half a window beside the small sign.
        if f.ink == '7e8082' and f.within((-35.2, 2.7, -10.5, -33.2, 4.7, -9.3)):
            continue
        out.append(f)
    out.append(plate(among(near, (-35.2, 2.7, -10.5, -33.2, 4.7, -9.2), 'plaster 181d1f'), north, 0, 'metal 717677'))
    out += letters(near, wall, 'plaster 1e3d5b', (.47, 0, .883), 14)
    out += letters(near, (-39.1, 1.4, 15.5, -34.6, 2.3, 23.7), 'plaster abacab', side, 14)
    out += letters(near, (-35.3, 5.4, -11.5, -32.5, 6.3, -9.8), 'plaster abacab', north, 18)
    out += letters(near, (-35.5, 4.1, -11.6, -32.4, 4.5, -9.7), 'plaster ac8727', north, 8)
    return out+tubes(far, near, (-46, -3, -48, 47, 5, 40), 'plaster 1e609a')


run('MGYM', work)
