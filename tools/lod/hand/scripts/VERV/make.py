import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# The dark frames of the windows: a mullion runs through all floors behind the walls.
b.bars(420, colour=['292f30', '181b1f'], wide=.35, long=.6, level=False)
b.bars(480, colour=['292f30', '181b1f'], wide=.35, long=.8, level=True)
b.bars(60, colour=['595856'], wide=.3, long=1.5, level=True)

b.save()
