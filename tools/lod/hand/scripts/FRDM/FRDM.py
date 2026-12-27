# Friedman building: its hedges had become boxes in a pale green. The near ones are round
# bushes that turn most of their faces away from the light; the boxes get that mean
# colour instead.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    number = 0
    for f in far:
        r, g, b = (int(f.ink[i:i+2], 16) for i in (0, 2, 4))
        if f.kind == 'plaster' and g > r+8 and g > b+8:
            f.look = 'plaster 40602f' if f.flat.y > .5 else 'plaster 2c4324'
            number += 1
    print(number, 'faces of hedges')
    return far


run('FRDM', work)
