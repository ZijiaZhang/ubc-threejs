# University Hill Secondary School: the name on the wall, one flat face for each letter.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    return far+letters(near, (-90.2, .2, 29.4, -85.3, .6, 38.4), 'metal 393d40', (-.881, 0, .472))


run('UHIL', work)
