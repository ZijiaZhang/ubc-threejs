"""Railings and fences on walls. A run is a list of points [x, y, z] on top of the wall, up the
height from there to the hand rail; posts stand at the corners and in even steps between them."""
import numpy as np

STEEL, DARK, BLACK, WHITE, BROWN = (0x90, 0x93, 0x95, 2), (0x4a, 0x4d, 0x50, 2), (0x24, 0x26, 0x28, 2), (0xc9, 0xc9, 0xc4, 0), (0x5d, 0x47, 0x35, 0)
GLASS = (0x9f, 0xc0, 0xb8, 129)
KINDS = dict(tube=(STEEL, 1.6), dark=(DARK, 1.6), white=(WHITE, 1.6), picket=(BLACK, 2.2), fence=(BLACK, 2.4), mesh=(DARK, 2.45), hand=(BROWN, 1.8), glass=(STEEL, 1.5))


def nodes(run, step):
    out = [run[0]]
    for a, b in zip(run[:-1], run[1:]):
        m = max(int(round(np.linalg.norm(b-a)/step)), 1)
        out += [a+(b-a)*k/m for k in range(1, m+1)]
    return np.array(out)


def strip(S, a, b, w, col):
    """flat wire seen from both sides"""
    u = b-a
    v = np.array([-u[2], 0, u[0]])
    v /= np.linalg.norm(v)+1e-9
    t = np.cross(u/np.linalg.norm(u), v)*w/2
    for s in (1, -1):
        S.quad(a-t, b-t, b+t, a+t, v*s, col)


def rail(S, run, up, kind='tube'):
    """returns the metres built"""
    run = np.asarray(run, 'f8')
    col, step = KINDS[kind]
    q, y = nodes(run, step), np.array([0, 1., 0])
    thick = .05 if kind in ('tube', 'dark', 'white', 'mesh') else .045
    for k, p in enumerate(q):
        S.bar(p-y*.06, p+y*(up-.01), thick, thick, col)
        if k:
            a, b = q[k-1], p
            if np.linalg.norm(b-a) < .05:
                continue
            bars = dict(tube=(1., .52), dark=(1., .52), white=(1., .52), picket=(1., .12), fence=(1., .12), mesh=(1., .06), hand=(1.,), glass=(1.,))[kind]
            for f in bars:
                w = thick if f == 1 else .034
                S.bar(a+y*up*f, b+y*up*f, w, w*(.7 if kind in ('picket', 'fence') else 1), col)
            u = b-a
            l = np.linalg.norm(u)
            if kind in ('picket', 'fence'):
                m = max(int(round(l/.125)), 1)
                for j in range(1, m):
                    c = a+u*j/m
                    S.post(c+y*up*.12, c+y*up*(1. if kind == 'picket' else 1.06), .016, u/l, col)
            elif kind == 'mesh':
                h, m = up*.94, max(int(round(l/.16)), 2)
                for j in range(-int(h/(l/m)), m):
                    for way in (1, -1):
                        t0, t1 = max(-j/m*l/h, 0.), min((m-j)/m*l/h, 1.)
                        if t1-t0 < .02:
                            continue
                        e = [(j/m*l+t*h)/l for t in (t0, t1)]
                        e = e if way > 0 else [1-v for v in e]
                        strip(S, a+u*e[0]+y*(up*.06+t0*h), a+u*e[1]+y*(up*.06+t1*h), .007, col)
            elif kind == 'glass':
                n = np.array([-u[2], 0, u[0]])/l
                for s in (1, -1):
                    S.quad(a+u*.04+y*.05+n*s*.005, b-u*.04+y*.05+n*s*.005, b-u*.04+y*(up-.06)+n*s*.005, a+u*.04+y*(up-.06)+n*s*.005, n*s, GLASS)
    return float(np.linalg.norm(np.diff(run, axis=0), axis=1).sum())
