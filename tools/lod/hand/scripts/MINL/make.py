"""MINL: the blue cladding low on the west side in one piece, handrails, bicycle posts, lamps, mullions."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.band((-14.36, 11.84), (-10.66, 18.75), (-.77, -.77), (1.95, 1.95), .09, 'metal 7c8b9c')
b.tubes('949595', [-30, -1.5, -3, -9, 3.2, 20], long=.6)
b.bars(230, worth=.003, kind=['metal', 'plaster', 'timber'])
b.save()
