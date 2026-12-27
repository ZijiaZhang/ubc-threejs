import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# The walls of small stones: the scan of the page has stones, a plain face has not.
b.paint(b.ink('granite'), 'masonry')
b.tint(b.ink('masonry'), (.985, .985, .985))
b.bars(420, kind=['timber', 'metal'], wide=.3, long=.3)
b.save()
