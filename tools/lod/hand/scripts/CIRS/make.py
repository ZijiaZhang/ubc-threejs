"""CIRS: the mullions and transoms of the glass fronts."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(230, worth=.004)
b.save()
