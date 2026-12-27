import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
b.thin()
# The blue signs whole, with the fronts of their large letters.
blue = b.near.m == 'plaster 205f99'
lo, hi, look = b.boxes(blue)
for a, d in zip(lo, hi):
    print('  sign', a.round(2), d.round(2))
h = b.far.hex.astype(int)
near_sign = np.zeros(len(h), bool)
for a, d in zip(lo, hi):
    near_sign |= b.inside(b.far, np.r_[a-.12, d+.12])
b.drop(near_sign & (h[:, 2] > h[:, 0]+20) & (h[:, 2] > 0x70), 'torn signs')
f, area = b.near.face, b.near.area
s = b.near
letters = s.m == 'plaster b2b0a6'
llo, lhi, _ = b.boxes(letters)
at = np.flatnonzero(letters)
part = pieces(s.corners[at], s.m[at])
for a, d in zip(lo, hi):
    own = blue & ((s.corners > a-.01) & (s.corners < d+.01)).all((1, 2)) & (abs(f[:, 1]) < .1)
    n = f[np.flatnonzero(own)[np.argmax(area[own])]]
    # the side with the letters is the front
    k = [i for i in range(len(llo)) if (llo[i] > a-.15).all() and (lhi[i] < d+.15).all() and lhi[i, 1]-llo[i, 1] > .33]
    if k:
        m = np.mean([(llo[i]+lhi[i])/2 for i in k], 0)-(a+d)/2
        n = n if m@n > 0 else -n
    b.take(own & (abs(f@n) > .9))
    for i in k:
        t = at[part == i]
        mask = np.zeros(len(s.m), bool)
        mask[t[f[t]@n > .95]] = True
        b.take(mask, up=.01)
b.bars(60, colour=['ac8e2e', 'ac8425', 'a12923'], wide=.5, long=.4)
b.save()
