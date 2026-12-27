# Forest Sciences: on two sides the automatic version showed the mortar between the
# bricks instead of the bricks.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    for f in far:
        if f.ink == '6b645e' and f.area > .5:
            print(round(f.area, 1), [round(x, 1) for x in f.lo], [round(x, 1) for x in f.hi])
            f.look = 'masonry 715a4c'
    return far


run('FORW', work)
