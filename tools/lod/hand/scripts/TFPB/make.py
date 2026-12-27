"""TFPB: green barge boards, muntins, battens of the siding."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(110, colour='354046', worth=.001)
b.bars(120, worth=.002)
b.save()
