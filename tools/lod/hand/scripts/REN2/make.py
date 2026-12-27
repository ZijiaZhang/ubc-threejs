import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('REN2', sys.argv[sys.argv.index('--')+1])
b.windows(blinds=['metal 646b69'], thin=.035, filled=.72, fins=.13, jambs=True)
b.done()
