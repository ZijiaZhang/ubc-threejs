import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import Building

b = Building('IBLC', sys.argv[sys.argv.index('--')+1])
c = (b.lo+b.hi)/2
core = (c[:, 0] > -41) & (c[:, 0] < -5) & (c[:, 2] > 3) & (c[:, 2] < 39.5)
# The flight of steps.
b.treads('granite', zone=lambda lo, hi: hi[0] < -29 and hi[1] < 2.8)
# The old front: mullions, quoins, arches and copings, each as its outline.
stone = core & np.isin(b.look, b.looks('masonry aba292', 'granite 90877b', 'masonry b1ada4', 'masonry 847969')) & ~b.used
size = (b.hi-b.lo).max(1)
b.blocks(np.flatnonzero(stone & (size > .3)), least=.05, note='stones')
wood = core & np.isin(b.look, b.looks('timber 64412b', 'timber 926747'))
b.blocks(np.flatnonzero(wood & (size > .3)), least=.05, note='door')
before = b.used.copy()
# Rubble walls in the mean colour of their stones.
rail = (np.abs(c[:, 1]-8.55) < .5) & (c[:, 0] < -22.8) & (c[:, 0] > -27) & (c[:, 2] > 20) & (c[:, 2] < 28)
b.used |= rail  # the balustrade over the door stays open
b.tiles('masonry a9a59d', 'masonry a49f94', 'masonry 9f9b94', 'masonry 918f86', 'masonry 786f62', cell=.06, least=1, apart=.03, plain='8a867c')
b.used &= ~(rail & ~before)
# The chequered fields of the parapet.
b.blocks([i for i in np.flatnonzero(core & np.isin(b.look, b.looks('roof 484d4e')) & (b.lo[:, 1] > 22)) if len(b.of[i]) == 108 and size[i] < .45], note='chequers')
b.done()
