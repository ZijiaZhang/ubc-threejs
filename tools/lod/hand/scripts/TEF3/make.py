import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import UP, Building

b = Building('TEF3', sys.argv[sys.argv.index('--')+1])
c = (b.lo+b.hi)/2


def louvres(some, posts, n, every=1):
    """slats before a dark ground: one strip for each row, right across, and the posts before them"""
    n = np.array([n[0], 0, n[1]])/np.hypot(*n)
    r = np.cross(UP, n)
    box = np.array([b.extent(i, r, n) for i in some])
    rows = {}
    for e in box:
        rows.setdefault(round(e[1]*20), []).append(e)
    for k, y in enumerate(sorted(rows)):
        e = np.array(rows[y])
        if k % every == 0:
            tall = (e[:, 4]-e[:, 1]).mean()*every
            b.quad((r, n), e[:, 0].min(), e[:, 1].mean(), e[:, 3].max(), e[:, 1].mean()+tall, e[:, 5].max(), b.names[b.look[some[0]]])
    for i in posts:
        e = b.extent(i, r, n)
        b.quad((r, n), e[0], e[1], e[3], e[4], max(e[5], box[:, 5].max()+.03), b.names[b.look[i]])
    for i in list(some)+list(posts):
        b.used[i] = True
        b.out[b.of[i]] = True
    print('TEF3 louvres:', len(some), 'as', len(rows)//every, 'posts', len(posts))


def zone(look, least, most, lo, hi):
    return [i for i in b.pick(look, least, most) if (c[i] > lo).all() and (c[i] < hi).all()]


# The field above the car park sign and the two low ones beside it.
some = zone('metal 9ca09f', (1.4, .04, .1), (1.6, .08, .16), (19, 3.8, 26), (25, 8.6, 29.4))
f = b.of[some[0]]
f = f[np.argmax(np.where(np.abs(b.flat[f][:, 1]) < .1, b.area[f], 0))]
n = b.flat[f] if b.flat[f][2] > 0 else -b.flat[f]
louvres(some, zone('metal 9ca0a1', (.1, 4.5, .04), (.16, 5, .08), (19, 3, 26), (25, 9, 29.4)), (n[0], n[2]))
for lo, hi in (((2, 2.7, 29), (5.6, 3.6, 31.6)), ((9, 2.7, 26), (14.4, 3.6, 29.1))):
    louvres(zone('metal 9ca09f', (3, .04, .1), (6, .08, .16), lo, hi), zone('metal 9ca0a1', (.1, .7, .04), (.16, 1, .08), lo, hi), (n[0], n[2]))

# PARK and its arrow, a stroke each as one face.
n = np.array([n[0], 0, n[2]])/np.hypot(n[0], n[2])
r = np.cross(UP, n)
strokes = {'P': [((0, 0), (0, 1)), ((0, 1), (.8, 1)), ((0, .45), (.8, .45)), ((1, .5), (1, .95))],
           'A': [((0, 0), (.5, 1)), ((.5, 1), (1, 0)), ((.2, .3), (.8, .3))],
           'R': [((0, 0), (0, 1)), ((0, 1), (.75, 1)), ((0, .48), (.75, .48)), ((.9, .53), (.9, .95)), ((.45, .48), (1, 0))],
           'K': [((0, 0), (0, 1)), ((0, .4), (.95, 1)), ((.3, .55), (1, 0))]}
letters = [i for i in np.flatnonzero(np.isin(b.look, b.looks('plaster b2b0a6'))) if (c[i] > [19, 2.4, 27.6]).all() and (c[i] < [22.1, 3.4, 29.4]).all()]
letters.sort(key=lambda i: c[i]@r)
thick = .085
for i, s in zip([i for i in letters if len(b.of[i]) > 12], 'PARK'):
    e = b.extent(i, r, n)
    x0, y0, x1, y1 = e[0]+thick/2, e[1], e[3]-thick/2, e[4]
    for p, q in strokes[s]:
        p, q = [np.array([x0+(x1-x0)*u, y0+(y1-y0)*v]) for u, v in (p, q)]
        d = (q-p)/np.linalg.norm(q-p)
        w = np.array([-d[1], d[0]])*thick/2
        if d[1] == 0:  # level strokes stay within the letter
            m = -thick/2 if p[1] > y1-.01 else 0
            p, q = p+[0, m], q+[0, m]
        b.face([r*a[0]+UP*a[1]+n*(e[5]+.02) for a in (p-w, q-w, q+w, p+w)], b.names[b.look[i]], n)
arrow = [i for i in letters if len(b.of[i]) == 12]
for i in arrow:
    t = [t for t in b.of[i] if b.flat[t]@n > .9]
    for t in t:
        b.face(list(b.P[t]+n*.02), b.names[b.look[i]], n)
for i in letters:
    b.used[i] = True
    b.out[b.of[i]] = True
b.done()
