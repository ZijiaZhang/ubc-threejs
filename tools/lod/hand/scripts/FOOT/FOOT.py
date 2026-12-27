# UBC football academic centre: the name on the blue box beside the door.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    n, white = (.621, 0, -.784), 'plaster abacab'
    return far+letters(near, (8, 2.1, -1.4, 9.8, 2.6, 0), white, n, 22)+letters(near, (8, 3.3, -1.4, 9.8, 3.8, 0), white, n, 10)


run('FOOT', work)
