"""SWNG: the crosses of the windows and the mullions of the stair tower."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(210, worth=.003)
b.save()
