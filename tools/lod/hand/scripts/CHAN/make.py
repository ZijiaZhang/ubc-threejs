import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from kit1 import STAND, UP, Building, linear

b = Building('CHAN', sys.argv[sys.argv.index('--')+1])
c = (b.lo+b.hi)/2


def gone(some):
    for i in some:
        b.used[i] = True
        b.out[b.of[i]] = True


# The drum: each folded diamond as its two halves, those that somebody can see.
look = [k for k in b.looks('metal 9da1a0', 'metal 939c9f', 'metal a1a3a3', 'metal 9da0a3', 'metal 999fa2', 'metal 959ca0')]
scales = [i for i in np.flatnonzero(np.isin(b.look, look)) if len(b.of[i]) <= 4]
eyes = [np.array([np.cos(a)*np.cos(h), np.sin(h), np.sin(a)*np.cos(h)]) for h in (-.04, .12, .7) for a in np.arange(0, 2*np.pi, np.pi/8)]
some = 0
for i in scales:
    n = b.flat[b.of[i]].mean(0)
    n /= np.linalg.norm(n)
    p = np.unique(b.P[b.of[i]].reshape(-1, 3).round(4), axis=0)
    if any(e@n > .1 and b.free(c[i]+n*.12, e, 60) >= 60 for e in eyes):
        name = b.names[b.look[i]]
        if len(b.of[i]) == 4:
            low, high = p[np.argmin(p[:, 1])], p[np.argmax(p[:, 1])]
            r = np.cross(UP, n)
            b.face([low, p[np.argmax(p@r)], high], name, n)
            b.face([low, high, p[np.argmin(p@r)]], name, n)
            b.stand += [(f[0], f[1], STAND) for f in b.faces[-2:]]
        else:
            for t in b.of[i]:
                b.face(list(b.P[t]), name, n)
                b.stand.append((b.faces[-1][0], n, STAND))
        some += 1
gone(scales)
print('CHAN diamonds: %d of %d' % (some, len(scales)))
seams = b.pick('metal 9ca0a2', (.02, 13, .02), (.2, 15, .2))
for i in seams:
    # Its front is that of the nearest diamond.
    k = min(scales, key=lambda k: ((c[k]-c[i])**2).sum())
    n = b.flat[b.of[k]].mean(0)*[1, 0, 1]
    n /= np.linalg.norm(n)
    e = b.extent(i, np.cross(UP, n), n)
    b.quad((np.cross(UP, n), n), e[0], e[1], e[3], e[4], e[5]+.02, b.names[b.look[i]])
gone(seams)
# The glass of the foyer: its leaning posts and the rails between them.
b.twigs(chosen=b.pick('metal 495256', (1.2, 8, .05), (2, 9.5, .2)), wide=1.2)
b.twigs(chosen=[i for i in b.pick('metal 495256', (2, .03, .02), (8, .09, .4)) if len(b.of[i]) in (40, 60)])
# The brackets below the rim, without the middle one of three.
b.twigs(chosen=[i for h in (.14, .87) for i in b.pick('metal 636a6d', (.9, h-.04, .05), (1.4, h+.04, .15))])
gone(b.pick('metal 636a6d', (.9, .38, .05), (1.4, .46, .15)))


def hoop(i, every, top, out):
    """a ring around the drum, its upper and its outer side with every so many of its corners"""
    p = b.P[b.of[i]].reshape(-1, 3)
    m = np.array([(p[:, 0].min()+p[:, 0].max())/2, 0, (p[:, 2].min()+p[:, 2].max())/2])
    q = p-m
    a, d = np.degrees(np.arctan2(q[:, 2], q[:, 0])), np.hypot(q[:, 0], q[:, 2])
    far = p[d > np.array([d[np.abs((a-x+180) % 360-180) < 1.2].max() for x in a])-.15]
    turn = lambda x: np.degrees(np.arctan2(x[:, 2]-m[2], x[:, 0]-m[0]))
    u = np.unique(turn(far).round(1))
    u = u[np.r_[True, np.diff(u) > .6]][::every]
    some = []
    for x in u:
        g = np.abs((a-x+180) % 360-180) < 1.2
        o, n = p[g][np.argmax(d[g])], p[g][np.argmin(d[g])]
        some.append((o*[1, 0, 1], n*[1, 0, 1], p[g][d[g] > d[g].max()-.1, 1].min(), p[g][d[g] > d[g].max()-.1, 1].max(), p[g][d[g] < d[g].min()+.1, 1].max()))
    for (o0, n0, b0, t0, i0), (o1, n1, b1, t1, i1) in zip(some, some[1:]+some[:1]):
        if top:
            b.face([o0+UP*t0, o1+UP*t1, n1+UP*i1, n0+UP*i0], b.names[b.look[i]], UP)
        if out:
            b.face([o0+UP*b0, o1+UP*b1, o1+UP*t1, o0+UP*t0], b.names[b.look[i]], o0-m)
    gone([i])
    print('CHAN hoop', len(some))


for look, every, top in (('glass 4e616e', 1, True), ('metal 9ca0a2', 2, True), ('metal 495256', 3, False)):
    for i in np.flatnonzero(np.isin(b.look, b.looks(look))):
        if (b.hi[i]-b.lo[i])[0] > 30 and (top or b.hi[i][1]-b.lo[i][1] > 9):
            hoop(i, every, top, look.startswith('metal'))

# The round hall beside it: its bands with 32 sides.
m = np.array([-27.98, 0, 38.515])
ring = [np.array([np.cos(a), 0, np.sin(a)]) for a in np.linspace(0, 2*np.pi, 33)]
for look, y0, y1, tone in (('plaster 8e8d8a', 5.21, 7.67, None), ('plaster 797974', 7.67, 9.29, None), ('plaster 666460', 9.29, 9.6, None)):
    some = [i for i in np.flatnonzero(np.isin(b.look, b.looks(look))) if len(b.of[i]) == 192]
    assert some, look
    for p, q in zip(ring, ring[1:]):
        b.face([m+p*8.83+UP*y0, m+q*8.83+UP*y0, m+q*8.83+UP*y1, m+p*8.83+UP*y1], look, p+q)
        b.stand.append((b.faces[-1][0], b.faces[-1][1], STAND))
    gone(some)
gone([i for i in np.flatnonzero(np.isin(b.look, b.looks('plaster 82807c'))) if len(b.of[i]) == 20])
gone([i for i in np.flatnonzero(np.isin(b.look, b.looks('plaster 666460'))) if len(b.of[i]) == 16])

# The creeper: a curtain where it is dense, and before it one leaf for eight.
leaves = [i for i in np.flatnonzero(np.isin(b.look, b.looks('485c21', '566b2a', '667436', '777d40', '3e6426', '304a16')))]
a = np.degrees(np.arctan2(c[leaves, 2]-m[2], c[leaves, 0]-m[0]))
y = c[leaves, 1]
A, Y = np.linspace(a.min()+.8, a.max()-.8, 13), np.linspace(y.min()+.1, y.max()-.1, 15)
count = np.histogram2d(a, y, bins=(A, Y))[0]
ink = np.zeros(3)
for i in leaves:
    name = b.names[b.look[i]].split()[1]
    ink += np.array([linear(int(name[j:j+2], 16)) for j in (0, 2, 4)])
ink = np.round((ink/len(leaves))**(1/2.2)*255*.86).astype(int)
at = lambda angle, h, r: m+np.array([np.cos(np.radians(angle))*r, h, np.sin(np.radians(angle))*r])
for k, row in enumerate(count > .62*np.median(count)):
    d = np.diff(np.r_[0, row.astype(int), 0])
    for s, e in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
        p, q = at(A[k], 0, 1)-m, at(A[k+1], 0, 1)-m
        b.face([at(A[k], Y[s], 8.87), at(A[k+1], Y[s], 8.87), at(A[k+1], Y[e], 8.87), at(A[k], Y[e], 8.87)], 'plaster %02x%02x%02x' % tuple(ink), p+q)
order = np.lexsort((np.round(y*2), np.round(a)))
size = 1.8
for i in [leaves[k] for k in order[::8]]:
    p = b.P[b.of[i]].reshape(-1, 3)
    m_ = p.mean(0)
    u = p[np.argmax(((p-m_)**2).sum(1))]-m_
    n = m_-m
    n = np.array([n[0], 0, n[2]])/np.hypot(n[0], n[2])
    v = np.cross(n, u)*.7
    m_ = m_+n*max(0, 8.95-np.hypot(m_[0]-m[0], m_[2]-m[2]))
    tone = b.names[b.look[i]].split()[1]
    b.face([m_-u*size, m_-v*size, m_+u*size, m_+v*size], 'plaster %02x%02x%02x' % tuple(int(int(tone[j:j+2], 16)*.9) for j in (0, 2, 4)), n)
gone(leaves)

# The entrance: mullions, the brackets of the canopy and its lettering.
b.twigs(chosen=b.pick('metal 605447', (.03, 3.5, .03), (.12, 4, .12)), wide=1.2)
low = [i for i in np.flatnonzero(np.isin(b.look, b.looks('metal 495256'))) if len(b.of[i]) == 28 and .5 < b.hi[i][1]-b.lo[i][1] < .62 and b.hi[i][1] < 2 and c[i][0] < -30]
for i in low:
    p = b.P[b.of[i]].reshape(-1, 3)
    q = p[:, [0, 2]]-p[:, [0, 2]].mean(0)
    v = np.linalg.eigh(q.T@q)[1][:, 1]
    v = np.array([v[0], 0, v[1]])
    s = np.cross(UP, v)
    t, w = p@v, p@s
    ends = [(x, p[near, 1].min(), p[near, 1].max()) for x, near in ((t.min(), t < t.min()+.15), (t.max(), t > t.max()-.15))]
    side = lambda o: [v*ends[0][0]+s*o+UP*ends[0][1], v*ends[1][0]+s*o+UP*ends[1][1], v*ends[1][0]+s*o+UP*ends[1][2], v*ends[0][0]+s*o+UP*ends[0][2]]
    l, r = side(w.min()), side(w.max())
    b.face(l, b.names[b.look[i]], -s)
    b.face(r, b.names[b.look[i]], s)
    b.face([l[0], l[1], r[1], r[0]], b.names[b.look[i]], -UP)
gone(low)
gone([i for i in np.flatnonzero(np.isin(b.look, b.looks('metal 495256'))) if len(b.of[i]) == 28 and .38 < b.hi[i][1]-b.lo[i][1] < .44 and b.hi[i][1] < 2 and c[i][0] < -30])
b.letters([i for i in np.flatnonzero(np.isin(b.look, b.looks('plaster aca697'))) if c[i][0] < -35 and c[i][2] > 39 and 1.8 < c[i][1] < 2.2], 'CHAN CENTRE FOR THE PERFORMING ARTS', .035)


def rest(P, N, M, names):
    """the wall behind the bands of the round hall goes"""
    q = P.mean(1)-m
    return ~((np.abs(np.hypot(q[:, 0], q[:, 2])-8.7) < .12) & (np.abs(N[:, 0, 1]) < .3) & (q[:, 1] > 5.2) & (q[:, 1] < 9.6))


b.done(rest)
