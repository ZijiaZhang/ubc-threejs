# UBC Farm Centre: the name on the sign beside the door.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    n = (.887, 0, .462)
    return far+letters(near, (6.5, 1.8, 8.2, 7.6, 2.2, 10.1), 'metal 3e454b', n)+letters(near, (6.5, 1.5, 9.3, 7, 1.75, 10.1), 'plaster 356851', n, 6)


run('FRM1', work)
