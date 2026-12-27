import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('OAKR', sys.argv[sys.argv.index('--')+1])
b.windows(wall=-.155, sides='lrb', thin=.03)
b.rails('metal 9ca0a2')
b.done()
