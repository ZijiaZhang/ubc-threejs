# TPR3: bands, frames and bars of the windows as long strips. The courses of the bricks
# and shingles stay the mean colour of the wall.
# Starts from the automatic far mesh built with rows=0.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import strips
near_file, far_file, out = strips.arguments()
near, far = strips.load(near_file), strips.load(far_file)
print('near', len(near.area), 'far', len(far.area))
bricks = ('968766', '928972', '948160', '928566', '714b46', '623c2f', '52342d', '5f3f37', '5d5047')
show = strips.frames(near, far, least=float(os.environ.get('LEAST', .1)), looks=lambda w: w.split()[1] not in bricks, short=.12, beams=False, cut=.2, say='frames')
strips.report(show)
# Without what the trims had added to it.
strips.repaint(near, far, near_to=90)
strips.save(far, out, 'TPR3')
