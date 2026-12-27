import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit1 import Building

b = Building('REFL', sys.argv[sys.argv.index('--')+1])
b.windows(blinds=['metal 646b69'], thin=.035, filled=.72, fins=.13, jambs=True)
b.twigs('timber 6c6861')
b.paving('6b615a', '695750', '91897e')
b.lamps('plaster aca697')
b.asis(b.pick('plaster 717575', (5, 1.2, .1), (40, 2.5, 30)))
b.boxes(b.pick('plaster 717575', (.6, 1.9, .1), (1.4, 2.2, .7)), 'garden wall')
b.twigs(chosen=b.pick('plaster 242524', (.02, .8, .02), (.06, 1.2, .06)))
b.done()
