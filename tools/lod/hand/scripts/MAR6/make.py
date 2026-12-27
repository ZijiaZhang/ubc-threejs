"""MAR6: the dark frames of the windows: the panes end where the frames begin, the dark plate behind them shows. Then
the transoms, sills and what else is missing."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.bars(150, worth=.004, colour='393d40', level=True)
b.bars(150, worth=.004)
b.save()
