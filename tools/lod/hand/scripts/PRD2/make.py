import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('PRD2', sys.argv[sys.argv.index('--')+1])
b.windows(blinds=['metal 646b69'], thin=.035, filled=.72, fins=.13, jambs=True)
b.boxes(b.pick('plaster 323135', (1, .18, 0), (9, .3, .3)), 'dark edge of the balconies')
b.rails('plaster 323135', sides=True)
for look in 'plaster 959695', 'timber 59412d', 'plaster 9f9a8f':
    b.boxes(b.pick(look, (1.5, .05, 0), (9, .35, 3)), look)
b.done()
