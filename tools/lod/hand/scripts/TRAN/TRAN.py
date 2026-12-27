# UBC Exchange: the name over the door.
import sys
from os.path import dirname
sys.path.insert(0, dirname(dirname(__file__)))
from hand6 import *


def work(far, near):
    return far+letters(near, (3.5, 2.6, 5.8, 4.8, 3, 7.3), 'plaster aca697', (.764, 0, .646), 14)


run('TRAN', work)
