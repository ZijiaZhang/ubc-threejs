import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('WSW1', sys.argv[sys.argv.index('--')+1])
b.windows(wall=-.15, thin=.03, sides='lrb', under=4, fins=.1)
b.rails('metal 9ca0a2', 'metal 262a2d')
b.done()
