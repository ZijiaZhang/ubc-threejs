import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from far4 import *

b = Building()
s, near = b.far, b.near


def parts(soup, mask):
    """pieces: triangles, sorted corners, first corner of each"""
    at = np.flatnonzero(mask)
    k = pieces(soup.corners[at], soup.m[at])
    order = np.argsort(k, kind='stable')
    at = at[order]
    start = np.r_[0, np.flatnonzero(np.diff(k[order]))+1]
    return at, start, np.diff(np.r_[start, len(at)])


# --- windows: the light board behind the panes reaches from the head to the sill, the dark one behind it comes out of
# the wall so that its edge is seen from the side, and the bars across come back
h = s.hex.astype(int)
grey = (np.ptp(h, 1) < 14) & (s.kind == 0) & (abs(s.face[:, 1]) < .1)
at, start, count = parts(s, grey)
boards = {True: [], False: []}
for a, k in zip(start, count):
    t = at[a:a+k]
    if k <= 4 and s.area[t].sum() > 1 and np.ptp(s.corners[t][:, :, 1]) > 1.5:
        ink = h[t[0], 0]
        if ink < 0x30 or ink > 0x80:
            boards[bool(ink > 0x80)].append(t)
print('  ', len(boards[True]), 'light boards', len(boards[False]), 'dark')
# A pane has a second face behind the first that nobody sees.
at, start, count = parts(s, s.kind == 1)
panes = [at[a:a+k] for a, k in zip(start, count)]
mid = np.array([s.corners[t].reshape(-1, 3).mean(0) for t in panes])
turn = np.array([s.face[t[0]] for t in panes])
left = np.ones(len(panes), bool)
for t in boards[True]:
    n, m = s.face[t[np.argmax(s.area[t])]], s.corners[t].reshape(-1, 3).mean(0)
    f = np.flatnonzero((abs(mid-m) < 1.4).all(1) & (abs(turn@n) > .9))
    for i in f:
        d = mid[f]-mid[i]
        out = d@n
        if ((out > .01) & (out < .1) & (np.linalg.norm(d-out[:, None]*n, axis=1) < .06)).any():
            b.gone[panes[i]], left[i] = True, False
print('  ', int(b.gone.sum()), 'pane faces behind others', int(left.sum()), 'panes left of', len(panes))
nat, nstart, ncount = parts(near, np.isin(near.m, ['plaster 9e9d9c', 'plaster 9b9a99']))
C = near.corners[nat]
middle = np.add.reduceat(C.mean(1), nstart)/ncount[:, None]
wall = np.flatnonzero((s.kind == 0) & (s.area > 3) & (h[:, 0]-h[:, 2] > 25) & (abs(s.face[:, 1]) < .1))
levels = 0


def across(t, n):
    u = np.array([n[2], 0, -n[0]])
    c = s.corners[t].reshape(-1, 3)
    return u, (c@u).min(), (c@u).max(), c[:, 1].min(), c[:, 1].max(), (c@n).max()


def board(u, n, u0, u1, y0, y1, out, look):
    p = lambda a, y: a*u+[0, y, 0]+out*n
    b.quad([p(u0, y0), p(u1, y0), p(u1, y1), p(u0, y1)], look, n)


for t in boards[True]:
    n = s.face[t[np.argmax(s.area[t])]]
    u, u0, u1, y0, y1, out = across(t, n)
    m = s.corners[t].reshape(-1, 3).mean(0)
    near_by = np.flatnonzero((abs(middle-m) < 2.5).all(1))
    some = []
    for i in near_by:
        c = C[nstart[i]:nstart[i]+ncount[i]].reshape(-1, 3)
        some.append(((c@u).min(), (c@u).max(), c[:, 1].min(), c[:, 1].max(), (c@n).min(), (c@n).max()))
    if not some:
        continue
    q = np.array(some)
    whole = (q[:, 0] < u0+.15) & (q[:, 1] > u1-.15) & (q[:, 1]-q[:, 0] < u1-u0+.4) & (q[:, 5] > out-.15) & (q[:, 5] < out+.35)
    top = whole & (abs(q[:, 2]-y1) < .15) & (q[:, 3]-q[:, 2] > .1)
    low = whole & (abs(q[:, 3]-y0) < .15) & (q[:, 3]-q[:, 2] > .1)
    f = left & (abs(mid-m) < 1.2).all(1) & (abs(turn@n) > .9)
    if f.any():
        out = (mid[f]@n).min()-.045
    s1, s0 = (q[top, 3].max() if top.any() else y1), (q[low, 2].min() if low.any() else y0)
    b.gone[t] = True
    board(u, n, u0+.04, u1-.04, s0, s1, out, 'plaster 9b9a99')
    for r in q[whole & (q[:, 2] > y0+.2) & (q[:, 3] < y1-.2) & (q[:, 3]-q[:, 2] < .1)]:
        y = (r[2]+r[3])/2
        board(u, n, u0+.06, u1-.06, y-.022, y+.022, max(r[5], out+.07), 'plaster 9e9d9c')
        levels += 1
gone = 0
light = np.array([s.corners[t].reshape(-1, 3).mean(0) for t in boards[True]])
light_n = np.array([s.face[t[np.argmax(s.area[t])]] for t in boards[True]])
for t in boards[False]:
    m = s.corners[t].reshape(-1, 3).mean(0)
    j = np.argmin(np.linalg.norm(light-m, axis=1))
    if np.linalg.norm(light[j]-m) > .6:
        continue
    n = light_n[j]              # this is the back of the dark slab: its own normal shows inwards
    u, u0, u1, y0, y1, out = across(t, n)
    # the wall beside it
    side = m+(u1-u0)/2*u+.25*u
    side = side+(out-side@n)*n          # beside the window
    f, l = s.hit(side+.4*n, -n, 1)
    if f < 0 or s.kind[f] == 1:
        continue
    d = .4-l
    b.gone[t] = True
    board(u, n, u0-.02, u1+.02, y0, y1, side@n+d+.03, s.m[t[0]])
    gone += 1
print('  ', levels, 'bars across', gone, 'dark boards out')
b.rails(near.m == 'plaster 9e9d9c', every=3, share=.95)

# --- hedge: a card with a tip for every two shrubs before the box
green = np.isin(near.m, ['plaster 375c1d', 'plaster 4d6c28', 'plaster 3a5223'])
lo, hi, look = b.boxes(green)
c, d = (lo+hi)/2, hi-lo
h = s.hex.astype(int)
b.drop((s.kind == 0) & (h[:, 1]-h[:, 0] > 20) & (h[:, 1]-h[:, 2] > 20), 'flat hedge')
todo, pairs = set(range(len(c))), []
while todo:
    i = min(todo, key=lambda k: c[k, 0]+c[k, 2]*.3)
    todo.remove(i)
    near_by = [k for k in todo if np.linalg.norm(c[k]-c[i]) < 1.1]
    pair = [i]
    if near_by:
        k = min(near_by, key=lambda k: np.linalg.norm(c[k]-c[i]))
        todo.remove(k)
        pair.append(k)
    pairs.append(pair)
all_ = np.array([c[p].mean(0) for p in pairs])
for p, m in zip(pairs, all_):
    u = c[p[-1]]-c[p[0]] if len(p) > 1 else (all_[np.argsort(np.linalg.norm(all_-m, axis=1))[1]]-m)
    long = np.hypot(u[0], u[2])
    u = np.array([u[0], 0, u[2]])/max(long, 1e-6)
    w = np.array([-u[2], 0, u[0]])
    y0, y1 = lo[p, 1].min(), hi[p, 1].mean()
    ys = y0+.7*(y1-y0)
    l, r = (long if len(p) > 1 else 0)/2+.27, .38
    at = lambda i, j, y: np.array([m[0], y, m[2]])+i*l*u+j*r*w
    ink = look[p[0]]
    for j in (-1, 1):
        b.quad([at(-1, j, y0), at(1, j, y0), at(1, j, ys), at(-1, j, ys)], ink, j*w)
        b.quad([at(-1, j, ys), at(1, j, ys), at(0, 0, y1)], ink, j*w+[0, .5, 0])
    for i in (-1, 1):
        b.quad([at(i, -1, ys), at(i, 1, ys), at(0, 0, y1)], ink, i*u+[0, .5, 0])
        beyond = (all_-m)@u*i
        if not ((beyond > .2) & (np.linalg.norm(all_-m, axis=1) < 1.8)).any():
            b.quad([at(i, -1, y0), at(i, 1, y0), at(i, 1, ys), at(i, -1, ys)], ink, i*u)
print('  ', len(c), 'shrubs as', len(pairs))
b.bars(80, colour='9e9d9c', box=[-59, 12.8, -49, 56, 17, 44], wide=.5, long=.6)
b.bars(50, colour=['9e9d9c', '3a6d63'], box=[10, 3, 20, 28, 9, 38], wide=.7)
b.thin(b.far.kind != 1)
b.unseen()
b.save()
