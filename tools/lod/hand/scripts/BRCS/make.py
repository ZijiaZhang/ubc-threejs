import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import Building

b = Building('BRCS', sys.argv[sys.argv.index('--')+1])
b.windows(wall=-.15, thin=.03)
# The red wall of the entrance and its studs.
b.asis(np.flatnonzero(np.isin(b.look, b.looks('942d39', '9b313e', '9f3442', 'a23645'))), least=.05)
b.done()
