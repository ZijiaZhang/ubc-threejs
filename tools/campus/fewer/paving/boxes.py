"""Slats, seats and boards: of every rounded box the faces that somebody can see, flat to its outer planes.

The page draws the rounded edges and the joints, as for paving (blocks.py). A face that lies against its
neighbour goes, and the underside of a box near the ground.
"""
from collections import Counter

import numpy as np
from scipy.spatial import cKDTree

from blocks import KINDS, LAP, REACH, Faces, kind_of, nearest, spell
from tiles import NONE


def boxes(g):
    """The pieces that are boxes: axes, extent along them, width of the rounding."""
    out, left = [], []
    for c in g.pieces:
        axes = []
        for i in c[np.argsort(-g.area[c], kind='stable')]:
            if all(abs(g.n[i]@a) < .05 for a in axes):
                axes.append(g.n[i])
                if len(axes) == 3:
                    break
        if len(axes) < 3:
            left.append(c)
            continue
        a = axes[0]
        b = axes[1]-a*(axes[1]@a)
        b /= np.linalg.norm(b)
        axes = np.array([a, b, np.cross(a, b)])
        at = g.w[np.unique(g.f[c])]@axes.T
        lo, hi = at.min(0), at.max(0)
        size, along = hi-lo, g.n[c]@axes.T
        flat = (abs(along) > .995).any(1)
        whole = 2*(size[0]*size[1]+size[1]*size[2]+size[0]*size[2])
        if g.area[c][flat].sum() < .8*g.area[c].sum() or not .86 < g.area[c].sum()/whole < 1.03:
            left.append(c)
            continue
        round_ = []
        for x in range(3):
            for sign in (1, -1):
                face = c[along[:, x]*sign > .995]
                if len(face):
                    p, o = g.w[np.unique(g.f[face])]@axes.T, [k for k in range(3) if k != x]
                    round_ += [*(p[:, o].min(0)-lo[o]), *(hi[o]-p[:, o].max(0))]
        out.append(dict(c=c, axes=axes, lo=lo, hi=hi, round=np.median(round_), middle=(lo+hi)/2@axes))
    return out, left


def contacts(all_boxes):
    """For the six faces of every box: the share of it that lies against another box, and how far away."""
    at, out, own = [], [], []
    for i, b in enumerate(all_boxes):
        size = b['hi']-b['lo']
        for x in range(3):
            o = [k for k in range(3) if k != x]
            u, v = np.meshgrid(*[(np.arange(n)+.5)/n*size[k]+b['lo'][k] for k in o for n in [int(np.clip(size[k]/.03, 2, 14))]])
            z = np.empty((u.size, 3))
            z[:, o[0]], z[:, o[1]] = u.ravel(), v.ravel()
            for side, (sign, end) in enumerate(((1, b['hi']), (-1, b['lo']))):
                z[:, x] = end[x]
                at.append(z@b['axes'])
                out.append(np.repeat(sign*b['axes'][x][None], len(z), 0))
                own.append(np.full(len(z), 6*i+2*x+side))
    at, out, own = map(np.concatenate, (at, out, own))
    j = cKDTree(at).query(at, k=12, distance_upper_bound=.05)[1]
    ok, j = j < len(at), np.minimum(j, len(at)-1)
    gap = ((at[j]-at[:, None])*out[:, None]).sum(2)
    ok &= (own[j]//6 != own[:, None]//6) & ((out[j]*out[:, None]).sum(2) < -.95) & (gap > -.004) & (gap < REACH)
    gap = np.where(ok, gap, 9).min(1)
    count = lambda *weight: np.bincount(own, *weight, minlength=6*len(all_boxes))
    hit = count(gap < 1)
    return (hit/np.maximum(count(), 1)).reshape(-1, 3, 2), (count(np.where(gap < 1, gap, 0))/np.maximum(hit, 1)).reshape(-1, 3, 2)


def shell(book, rows, edit):
    g = Faces(book, rows)
    all_boxes, left = boxes(g)
    log = Counter(faces=len(rows), blocks=len(all_boxes), left=sum(map(len, left)))
    if not all_boxes:
        return log
    share, gap = contacts(all_boxes)
    hidden = share > .6
    run = float(np.median([b['round'] for b in all_boxes]))
    code = kind_of('boxes', float(np.median(gap[hidden]))-2*run if hidden.any() else 0, run, 1)
    half, run = KINDS[code-1]['half']/1000, KINDS[code-1]['run']/1000
    free = half-.4*run
    log[f'kind {code}'] = len(all_boxes)
    ground = cKDTree(g.w[:, [0, 2]])
    for b, hid, near in zip(all_boxes, hidden, gap):
        c, axes, lo, hi = b['c'], b['axes'], b['lo'], b['hi']
        along = g.n[c]@axes.T
        low = g.w[ground.query_ball_point(b['middle'][[0, 2]], 12)][:, 1].min()
        for x in range(3):
            o = [(x+1) % 3, (x+2) % 3]
            for side, sign in enumerate((1, -1)):
                normal, face = sign*axes[x], c[along[:, x]*sign > .995]
                if hid[x, side] or not len(face) or normal[1] < -.7 and b['middle'][1] < low+1.5:
                    continue
                tile = g.rows[face, 0]
                home = max(np.unique(tile), key=lambda t: g.area[face[tile == t]].sum())
                page, mine = book[home], face[tile == home]
                grow = lambda k, s: near[k, s]/2+LAP if hid[k, s] else 0
                start = lambda k, s: half-run-grow(k, s) if hid[k, s] else free
                e = [(lo[k]-grow(k, 1), hi[k]+grow(k, 0)) for k in o]
                p = np.empty((4, 3))
                p[:, x] = (hi if sign > 0 else lo)[x]
                p[:, o[0]], p[:, o[1]] = np.array(e[0])[[0, 1, 1, 0]], np.array(e[1])[[0, 0, 1, 1]]
                far = np.c_[p[:, o[0]]-e[0][0]+start(o[0], 1), e[0][1]-p[:, o[0]]+start(o[0], 0),
                            p[:, o[1]]-e[1][0]+start(o[1], 1), e[1][1]-p[:, o[1]]+start(o[1], 0)]
                ref, spot = g.ids[mine].ravel(), g.w[g.f[mine]].reshape(-1, 3)
                old = np.clip(p, lo, hi)@axes
                j, uv = nearest(spot, old), None
                if page.uv is not None:
                    uv = page.uv[page.lit[g.rows[mine, 1]]].reshape(-1, 2)
                    has = uv[:, 0] != NONE
                    if has.sum() > 2:
                        m = np.c_[(spot[has]-spot[has][0])@axes[o].T, np.ones(has.sum())]
                        fit, _, rank, _ = np.linalg.lstsq(m, uv[has].astype('f8'), rcond=None)
                        if rank == 3 and abs(m@fit-uv[has]).max() <= 4:
                            to = np.c_[(old-spot[has][0])@axes[o].T, np.ones(4)]@fit
                            uv = np.rint(np.clip(to, uv[has].min(0), uv[has].max(0))).astype('i4')
                        else:
                            uv = uv[has][nearest(spot[has], old)]
                    else:
                        uv = None
                edit(home).add(p@axes, page.ink[ref][j], np.repeat(np.rint(127*normal).astype('i1')[None], 4, 0), uv,
                               spell(far, code),
                               [[0, 1, 2], [0, 2, 3]] if sign > 0 else [[0, 2, 1], [0, 3, 2]])
                log['new'] += 2
        for t in np.unique(g.rows[c, 0]):
            edit(t).drop.append(g.rows[c[g.rows[c, 0] == t], 1])
    return log
