import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
b.paint(b.ink('granite'), 'masonry')
b.tint(b.ink('masonry'), (.945, .955, .99))
b.bars(160, kind=['timber', 'metal'], wide=.3, long=.3)
b.save()
