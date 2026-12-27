"""BOSS, service building: the siding has a rib every 33 cm. In the sun their flanks make the long walls dark when one
looks along them, so the far version has fins, one for two ribs and twice as deep."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.fins('9ca0a2', deeper=.045)
b.save()
