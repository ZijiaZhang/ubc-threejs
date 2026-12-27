# CSCA, brick and plaster: the white frames, bars and sills of the windows as strips.
# The courses of the bricks stay the mean colour of the wall.
# Starts from the automatic far mesh with the settings of the table.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strips
near_file, far_file, out = strips.arguments()
near, far = strips.load(near_file), strips.load(far_file)
print('near', len(near.area), 'far', len(far.area))
show = strips.frames(near, far, least=float(os.environ.get('LEAST', .015)), looks=lambda w: w.split()[1] in ('a2a5a7', '9ca0a2', '808491', '636a6d', '988c7e', '6c6861'), short=.12, side=.12, cut=.2, say='frames')
strips.report(show)
# Without what the sills had added to it.
strips.repaint(near, far, near_to=90, before=.5)
# The sills of the first floor had become a pale band across the bricks.
y = far.p[:, :, 1]
far.paint((far.kind == 2) & (y.min(1) > 3.4) & (y.max(1) < 3.6) & (far.area > .2), [123, 84, 75])
strips.save(far, out, 'CSCA')
