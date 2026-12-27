# Gateway: the letters UBC on the wall at the corner are two metres high and as deep as
# an arm. Of them only one stem was left. And the name over the door.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *

sign, metal = (47, .6, 49.5, 49.8, 2.8, 55.4), 'metal a1a3a6'


def work(far, near):
    out = [f for f in far if not (f.look == metal and f.within(sign, .1))]
    for p in pieces(among(near, sign, metal)):
        less = solid(p, (.94, 0, -.34), 24)
        print(len(p), '->', len(less))
        out += less
    return out+letters(near, (13.6, 2.4, 29, 17, 2.8, 30.9), 'plaster aca697', (.469, 0, .883), 12)


run('GWHB', work)
