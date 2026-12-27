"""STRA, tower with balconies: the dark mullions and reveals of the glazing, in lines from floor to floor."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(500)
b.save()
