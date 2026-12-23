"""Choose what casts the sun's shadows into an open ground floor on a phone.

A phone draws the shadows of a building from the coarse shell of the distance,
which takes a tenth of the triangles. That shell has no openings, so no sun
came in. Here it loses the same panes as the detailed shell, and gains the few
fine triangles that stand between the sun and a surface of the room: mullions,
posts, slabs, rails and furniture. The sun has one direction per time of day,
so rays from the room find them.

The facade casts with both sides of its faces, the room with the back only. Some
roofs are a single sheet that faces the sky, so faces towards the sun count too.
"""
from concurrent.futures import ThreadPoolExecutor

from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
import numpy as np

INSIDE, OUTSIDE = .04, .1    # metres between the points that ask for the sun
LEAST = .008                # square metres a triangle has to shade
HITS = 24


def normals(tri):
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    size = np.linalg.norm(n, axis=1)
    return n/np.maximum(size, 1e-12)[:, None], size/2


def scatter(tri, n, area, step, rng):
    """Points spread evenly over triangles, just above them."""
    want = area/step**2
    count = np.floor(want+rng.random(len(tri))).astype(int)
    ids = np.repeat(np.arange(len(tri)), count)
    r, s = np.sqrt(rng.random(len(ids))), rng.random(len(ids))
    w = np.stack((1-r, r*(1-s), r*s), 1)
    return np.einsum('ij,ijk->ik', w, tri[ids])+.03*n[ids], n[ids]


class World:
    def __init__(self, tri, ids, pool):
        self.ids, self.pool, self.scene = ids, pool, EmbreeScene()
        self.mesh = TriangleMesh(self.scene, tri[ids].astype('f4'))

    def run(self, p, d):
        """Distance and triangle of the first hit, or -1. One direction or many."""
        far, prim = np.full(len(p), np.inf), np.full(len(p), -1)

        def part(i):
            s = slice(i, i+100_000)
            q = p[s].astype('f4')
            hit = self.scene.run(q, np.ascontiguousarray(np.broadcast_to(d[s] if d.ndim == 2 else d, q.shape), 'f4'), output=1)
            found = hit['primID'] >= 0
            far[s] = np.where(found, hit['tfar'], np.inf)
            prim[s] = np.where(found, self.ids[hit['primID']], -1)
        list(self.pool.map(part, range(0, len(p), 100_000)))
        return far, prim


def through(world, points, sun):
    """Every triangle between each point and the sun: numbers of points and of
    triangles, in pairs."""
    ray, blocker, alive, at = [], [], np.arange(len(points)), points.copy()
    for _ in range(HITS):
        if not len(alive):
            break
        far, hit = world.run(at[alive], sun)
        found = hit >= 0
        alive = alive[found]
        ray.append(alive)
        blocker.append(hit[found])
        at[alive] += sun*(far[found]+.0005)[:, None]
    return np.concatenate(ray or [alive]), np.concatenate(blocker or [alive])


def cover(rays, blockers, weight, total, least):
    """A small set of blockers that leaves no ray open. Every ray votes for the
    blocker that serves the most others, then the votes gather on the winners."""
    votes = np.bincount(blockers, weight[rays], total)
    count = rays.max()+1 if len(rays) else 0
    for _ in range(12):
        best = np.zeros(count)
        np.maximum.at(best, rays, votes[blockers])
        first = votes[blockers] == best[rays]
        # Equal votes: the lower number, so that neighbouring rays agree.
        pick = np.full(count, total)
        np.minimum.at(pick, rays[first], blockers[first])
        votes = np.bincount(pick, weight, total+1)[:total]
    return np.flatnonzero(votes >= least)


def choose(shell, coarse, room, suns):
    """shell: triangles of the building without its opened panes, coarse: which
    of them the distant shell has, room: triangles of the interior. All are
    relative to the floor of the room. Returns for each sun the triangles to
    draw, all with their backs to the sun, as a shadow map wants them."""
    rng = np.random.default_rng(11)
    tri = np.concatenate((shell, room)).astype('f8')
    n, area = normals(tri)
    solid = area > 1e-7
    inside = np.arange(len(tri)) >= len(shell)
    base = np.concatenate((coarse, np.zeros(len(room), bool)))
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    lists = []
    with ThreadPoolExecutor(12) as pool:
        everything = World(tri, np.flatnonzero(solid), pool)
        for k, sun in enumerate(suns):
            sun = np.asarray(sun, 'f8').ravel()
            away = solid & (n @ sun < -1e-4)
            points, weight = [], []
            for sel, step in ((inside, INSIDE), (~inside, OUTSIDE)):
                sel = np.flatnonzero(sel & solid & (n @ sun > .02))
                q, up = scatter(tri[sel], n[sel], area[sel], step, rng)
                # Not the hidden faces between two layers of a wall
                q = q[everything.run(q, up)[0] > .1]
                points.append(q)
                weight.append(np.full(len(q), step**2))
            # The ground around the building, as far as its shadow matters
            x, z = np.meshgrid(np.arange(lo[0]-40, hi[0]+40, OUTSIDE), np.arange(lo[2]-40, hi[2]+40, OUTSIDE))
            points.append(np.column_stack((x.ravel(), np.full(x.size, .02), z.ravel())))
            weight.append(np.full(x.size, OUTSIDE**2))
            points, weight = np.concatenate(points), np.concatenate(weight)
            _, hit = World(tri, np.flatnonzero(away & base), pool).run(points, sun)
            open_ = hit < 0
            points, weight = points[open_], weight[open_]
            # What shades them with its back to the sun, then the sheets of the
            # facade that face it, for what is still open.
            sheets = solid & ~inside & (n @ sun > 1e-4)
            chosen, added = np.flatnonzero(away & base), []
            for kind in (away, sheets):
                todo = np.flatnonzero(World(tri, chosen, pool).run(points, sun)[1] < 0)
                ray, blocker = through(World(tri, np.flatnonzero(kind), pool), points[todo], sun)
                shaded, ray = np.unique(ray, return_inverse=True)
                more = cover(ray, blocker, weight[todo[shaded]], len(tri), LEAST)
                added.append(len(more))
                chosen = np.union1d(chosen, more)
            dark = World(tri, np.flatnonzero(away | sheets), pool).run(points, sun)[1] >= 0
            leak = dark & (World(tri, chosen, pool).run(points, sun)[1] < 0)
            flip = sheets[chosen]
            drawn = tri[chosen]
            drawn[flip] = drawn[flip][:, ::-1]
            lists.append(drawn)
            print('Sun', k, len(chosen), 'triangles, of them', added[0], 'fine ones and', added[1], 'sheets;', round(float(weight[leak].sum()), 1), 'of',
                  round(float(weight[dark].sum())), 'm2 beyond the coarse ones left open', flush=True)
    return lists
