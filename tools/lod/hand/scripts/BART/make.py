import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('BART', sys.argv[sys.argv.index('--')+1])
b.letters([i for i in b.pick('plaster 242524', (.02, .4, 0), (.8, .7, .05)) if b.lo[i][1] > 4], 'MORRIS AND HELEN BELKIN ART GALLERY', .06)
# White tiles: each wall as one face in the colour of tiles and joints.
b.tiles('plaster abaaa6', 'plaster aba9a5', 'plaster a9a8a4', 'plaster acaaa6', 'plaster aaa8a5', plain='6f6f73')
b.tiles('masonry a9aba8', 'plaster 989893', plain='6f6f73')
b.done()
