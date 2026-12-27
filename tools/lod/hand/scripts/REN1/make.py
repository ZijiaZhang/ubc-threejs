import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# Handrails, bars across the windows, and the posts of rails and frames in the same pale grey.
b.bars(480, colour=['888988'], wide=.4, long=.8, level=True)
b.bars(480, colour=['888988'], wide=.4, long=.6, level=False)
b.save()
