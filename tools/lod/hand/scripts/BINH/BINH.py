# BINH: bars and mullions of the windows as long strips, the walls
# behind them in their own colour again.
# Starts from the automatic far mesh built with least=.03 regions=.3 rows=0.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strips
near_file, far_file, out = strips.arguments()
near, far = strips.load(near_file), strips.load(far_file)
print('near', len(near.area), 'far', len(far.area))
show = strips.frames(near, far, least=float(os.environ.get('LEAST', .065)), say='frames')
strips.report(show)
strips.repaint(near, far)
strips.panes(far)
strips.save(far, out, 'BINH')
