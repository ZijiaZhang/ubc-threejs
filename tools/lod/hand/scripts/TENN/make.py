import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('TENN', sys.argv[sys.argv.index('--')+1])
# The name in big letters on two sides.
b.letters(b.pick('plaster a0a6a6', (.1, 2, .05), (2.2, 2.2, .11)), 'UBC TENNIS CENTRE', .26)
b.letters(b.pick('plaster 29282b', (.1, 2.7, .08), (2.9, 3, .14)), 'UBC TENNIS CENTRE', .35)
b.done()
