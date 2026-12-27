# FPInnovations: the name on the sign over the entrance.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    return far+letters(near, (33.5, 4.6, -16.1, 35.3, 5.8, -13), 'plaster 234658', (.883, 0, -.47), 16)


run('FPIN', work)
