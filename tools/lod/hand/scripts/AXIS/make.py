import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('AXIS', sys.argv[sys.argv.index('--')+1])
b.windows(wall=-.15, thin=.03)
# Hand rails of the steps, sloping ones too.
b.twigs(chosen=b.pick('metal 7a7c7e', (1.2, .3, 0), (9, 2, .12)), wide=1.2)
b.rails('metal 919697', 'metal 7a7c7e')
# The name on the wall by the door.
b.letters([i for i in b.pick('metal 474a48', (.1, .1, .02), (.9, .8, .09)) if b.lo[i][0] < -14 and -.1 < b.lo[i][1] < .9], 'AXIS', .13)
b.rails('plaster a0a6a6', panes='', every=2)
b.done()
