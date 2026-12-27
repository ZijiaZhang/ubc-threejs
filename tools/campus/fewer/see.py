"""How much of every leaf can be seen from anywhere a visitor can be. Rays go from his eyes to points of the
leaf. What one can see from one side only must not get lost among the many places that do not see it, so the
eight sides, and looks from above and from below, are counted one by one."""
import json
from pathlib import Path

from street import *           # noqa: F401,F403
from solids import Solids
from stand import Rays, STEP, X0, Z0, NX, NZ, LEVELS, EYE
import numpy as np

_a = np.radians([[159, 32], [204.50202, 7.54718]])                  # LIGHTS of tools/campus/bounce.py: by day, in the evening
SUNS = np.stack([np.cos(_a[:, 0])*np.cos(_a[:, 1]), np.sin(_a[:, 1]), np.sin(_a[:, 0])*np.cos(_a[:, 1])], 1)


class Now:
    """what gather.py wrote"""

    def __init__(self, work):
        w = self.work = Path(work)
        self.p, self.n, self.c, self.v = (np.load(w/f'{k}.npy', mmap_mode='r') for k in 'pncv')
        t = np.load(w/'t.npz')
        self.object, self.face, self.tile, self.piece = (t[k] for k in ('object', 'face', 'tile', 'piece'))
        b = np.load(w/'blocks.npz')
        self.block, self.first = b['block'], b['first']
        self.floors, self.film = np.load(w/'floors.npy', mmap_mode='r'), np.load(w/'film.npy')
        self.solids, self.street = Solids(w), _Street(w)
        self.names = {int(k): v for k, v in json.loads((w/'names.json').read_text(encoding='utf8')).items()}
        self.tiles = json.loads((w/'tiles.json').read_text())

    def corner(self, k):
        """west and north edge of a square"""
        b = int(self.block[k])
        return (b//1024-512)*24., (b % 1024-512)*24.

    def around(self, x0, z0, x1, z1, but=()):
        """plant triangles of the squares that touch the box, f4 metres"""
        out = []
        for i in range(int(np.floor(x0/24))-1, int(np.floor(x1/24))+2):
            for j in range(int(np.floor(z0/24))-1, int(np.floor(z1/24))+2):
                k = np.searchsorted(self.block, (i+512)*1024+j+512)
                if k < len(self.block) and self.block[k] == (i+512)*1024+j+512 and k not in but:
                    q = (np.asarray(self.p[self.first[k]:self.first[k+1]])/8192).astype('f4')
                    lo, hi = q.min(1), q.max(1)
                    out.append(q[(hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 2] > z0) & (lo[:, 2] < z1)])
        return np.concatenate(out) if out else np.zeros((0, 3, 3), 'f4')


class _Street(Solids):
    def __init__(self, work):
        self.t = {'street': np.load(Path(work)/'street.npy', mmap_mode='r')}
        self.at = {'street': dict(np.load(Path(work)/'street-at.npz'))}


class Looks:
    """now: Now; box: x0, z0, x1, z1 of the leaves in question; t: their triangles, first in the scene"""

    def __init__(self, now, t, other, box, seed=1):
        self.now, self.t = now, t
        x0, z0, x1, z1 = self.box = box
        m = 14.
        w = (x0-m, z0-m, x1+m, z1+m)
        self.still = np.concatenate([now.street.box('street', *w), now.solids.box('ground', *w), now.solids.box('house', *w)])
        self.rays = Rays(np.concatenate([t, other, self.still]).astype('f4'))
        self.r = np.random.default_rng(seed)
        # the part of the floors around, up to 90 m
        i0, j0 = int((x0-90-X0)/STEP), int((z0-90-Z0)/STEP)
        i1, j1 = int((x1+90-X0)/STEP)+1, int((z1+90-Z0)/STEP)+1
        self.i0, self.j0 = max(i0, 0), max(j0, 0)
        self.f = np.asarray(now.floors[self.j0:min(j1, NZ), self.i0:min(i1, NX)])/100.
        self.levels = (self.f > 0).sum(2)
        f = now.film
        self.film = f[(f[:, 0] > x0-30) & (f[:, 0] < x1+30) & (f[:, 2] > z0-30) & (f[:, 2] < z1+30)] if len(f) else f

    def eyes(self, at, side, near, far):
        """an eye for every place at (n,3), on the given eighth of the circle, at a distance between near and far; nan: none there"""
        r, n = self.r, len(at)
        d = near*(far/near)**r.random(n)
        a = (side+r.random(n))*np.pi/4
        x, z = at[:, 0]+d*np.sin(a), at[:, 2]+d*np.cos(a)
        i, j = np.floor((x-X0)/STEP).astype(int)-self.i0, np.floor((z-Z0)/STEP).astype(int)-self.j0
        ok = (i >= 0) & (j >= 0) & (i < self.f.shape[1]) & (j < self.f.shape[0])
        i, j = np.where(ok, i, 0), np.where(ok, j, 0)
        l = self.levels[j, i]
        ok &= l > 0
        y = self.f[j, i, (r.random(n)*np.maximum(l, 1)).astype(int)]
        return np.where(ok[:, None], np.c_[x, y+EYE, z], np.nan)

    def _shoot(self, e, unit, tri, of):
        """does the look from e reach a random point of one of the unit's triangles? unit number per triangle: of"""
        w = self.r.random((len(e), 2))
        f = w.sum(1) > 1
        w[f] = 1-w[f]
        t = self.t[tri].astype('f8')
        q = t[:, 0]+(t[:, 1]-t[:, 0])*w[:, :1]+(t[:, 2]-t[:, 0])*w[:, 1:]
        d = q-e
        l = np.linalg.norm(d, axis=1)
        i = self.rays.hit(e, d/l[:, None])
        own = (i >= 0) & (i < len(of))
        own[own] = of[i[own]] == unit[own]
        return own, l

    def share(self, of, n, rounds=(4, 8, 16), most=9., enough=.012, side=.05):
        """for the units of (triangle -> number of its unit): share of the looks that reach it from each of the eight sides, is it seen.
        rounds: looks from every eighth of the circle in each round; what is clearly seen needs no further round"""
        cnt = np.bincount(of, minlength=n)
        o = np.argsort(of, kind='stable')
        first = np.r_[0, np.cumsum(cnt)][:-1]
        mid = np.stack([np.bincount(of, self.t.mean(1)[:, a], n)/np.maximum(cnt, 1) for a in range(3)], 1)
        hit, sent = np.zeros((n, 8)), np.zeros((n, 8))
        up, ups = np.zeros(n), np.zeros(n)
        live = np.flatnonzero(cnt > 0)
        pick = lambda u: o[first[u]+(self.r.random(len(u))*cnt[u]).astype(int)]

        def go(u, s, near, far):
            e = self.eyes(mid[u], s, near, far)
            k = np.flatnonzero(~np.isnan(e[:, 0]))
            if not len(k):
                return
            u, s, e = u[k], s[k], e[k]
            own, _ = self._shoot(e, u, pick(u), of)
            np.add.at(hit, (u[own], s[own]), 1)
            np.add.at(sent, (u, s), 1)
            high = e[:, 1] > mid[u, 1]+.8                    # looks down on it from well above
            np.add.at(up, u[own & high], 1)
            np.add.at(ups, u[high], 1)
        for turn, k in enumerate(rounds):
            u, s = np.repeat(live, 8*k), np.tile(np.repeat(np.arange(8), k), len(live))
            for a in range(0, len(u), 2_000_000):
                go(u[a:a+2_000_000], s[a:a+2_000_000], .6, most)
            # nobody can stand that near: from farther off
            few = live[sent[live].sum(1) < 6*(turn+1)]
            for far0, far1 in ((most, 28.), (28., 85.)):
                few = few[sent[few].sum(1) < 6*(turn+1)]
                if len(few):
                    go(np.repeat(few, 8*k), np.tile(np.repeat(np.arange(8), k), len(few)), far0, far1)
            h = hit[live].sum(1)
            live = live[~((h >= 3) & (h > 3*enough*sent[live].sum(1)))]
            if not len(live):
                break
        with np.errstate(invalid='ignore', divide='ignore'):
            all_ = hit.sum(1)/sent.sum(1)
            one = np.where(sent >= 8, hit/np.maximum(sent, 1), 0).max(1)
            above = np.where(ups >= 8, up/np.maximum(ups, 1), 0)
        h = hit.sum(1)
        seen = (all_ >= enough) | ((h >= 2) & (np.maximum(one, above) >= side)) | (sent.sum(1) < 6)
        if len(self.film):
            u = np.flatnonzero(~seen & (cnt > 0))
            k = 32
            if len(u):
                q = np.repeat(u, k)
                e = self.film[self.r.integers(len(self.film), size=len(q))]
                near = np.linalg.norm(e-mid[q], axis=1) < 26
                q, e = q[near], e[near]
                if len(q):
                    own, _ = self._shoot(e, q, pick(q), of)
                    f = np.bincount(q, own, n)
                    seen |= (f >= 2) & (f >= .04*np.bincount(q, minlength=n))
        return np.where(sent > 0, hit/np.maximum(sent, 1), 0), seen

    def sun(self, of, units, n, rays=8):
        """share of a unit that the sun reaches, the larger of day and evening"""
        cnt = np.bincount(of, minlength=n)
        o = np.argsort(of, kind='stable')
        first = np.r_[0, np.cumsum(cnt)][:-1]
        out = np.zeros(n)
        u = np.repeat(units, rays)
        for s in SUNS:
            tri = o[first[u]+(self.r.random(len(u))*cnt[u]).astype(int)]
            w = self.r.dirichlet((1, 1, 1), len(u))
            q = (self.t[tri]*w[:, :, None]).sum(1)
            i = self.rays.hit(q+s*30, np.tile(-s, (len(u), 1)))
            own = (i >= 0) & (i < len(of))
            own[own] = of[i[own]] == u[own]
            out = np.maximum(out, np.bincount(u, own, n)/rays)
        return out
