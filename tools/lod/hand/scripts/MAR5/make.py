"""MAR5: the dark frames of the windows: the panes end where the frames begin, the dark plate behind them shows. Then
the transoms, sills and what else is missing."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(150, worth=.004, colour='393d40', level=True)
b.bars(45, colour='919697', box=[-13, 0, 2.3, -8.6, 47.3, 9.4], worth=.004)
b.bars(140, worth=.004)
b.save()
