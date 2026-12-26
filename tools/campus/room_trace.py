"""Light inside a room and its surroundings, on the GPU with NVIDIA Warp or on
the processor with Embree. Used by export_rooms.py.

Sun, evening and night follow transport.py: four diffuse bounces, the sun by
shadow rays at every bounce, the sky where a path leaves the scene. What a point
receives directly from the sun and the sky is not in the light, the page adds
it. The lamps are lenses with an area, a beam and a flux, see lamps().

A receiver is a texel of a flat chart: a frame of six vectors (corner, one texel
to the right, one down, and the same for the normal) and a mask of the 4 x 4
points of the texel that lie in the open. A single point is a chart without
extent. light() returns CHANNELS columns per receiver.

A room is traced twice. A coarse pass follows whole paths and leaves with cache()
what every face gives off. In the fine pass a ray ends at the first such face, so
a thousand rays per texel cost little more than their first hit. That adds one
bounce to the four.
"""
import glob
import os
import time
import numpy as np

FAR = 115.          # beyond that a ray has left for the sky, as in atlas_trace.py
CONTACT = .75       # metres within which neighbours dim the reflections
STEEP = .06         # smallest cosine used for the tilt of the light
BELOW = -.2         # a ray that falls faster than this and meets nothing is below the ground
CHANNELS = 26       # sky, 3 x rgb, lamps rgb, 4 x 2 tilts, contact, 1/distance, 3 suns
SKY, SUN, LAMP, TILT, NEAR, SPREAD, LIT = 0, 1, 10, 13, 21, 22, 23
LUMA = np.float32([.2126, .7152, .0722])


def keys():
    """Suns, sky and lit windows of transport.py, never copies of the numbers."""
    import bounce as b
    from transport import DiffuseTransport
    suns = [b.sunlight(*b.LIGHTS[k]) for k in ('sun', 'gold', 'night')]
    t = DiffuseTransport(None, np.zeros((1, 7), 'u1'), suns, bounces=b.BOUNCES)
    gain = np.repeat(np.float32([4/b.radiance_range(k) for k in ('sun', 'gold', 'night')]), 3)
    return np.concatenate(suns), t.sky.astype('f4'), t.window_radiance.astype('f4'), gain, t.lut.astype('f4'), b.BOUNCES


class Emitters:
    """Lamps as groups of lens triangles, each no longer than about 70 cm.

    centre, radius   of the group
    flux             lumens in arbitrary units
    beam             exponent: the intensity follows cos**beam from the lens
    axis             where the group shines, zero when to all sides
    start, count     its triangles. Without any it is a small sphere.
    tri, share       corners, and the running share of the area within the group
    """
    def __init__(self, groups):
        self.centre = np.float32([g['centre'] for g in groups]).reshape(-1, 3)
        self.radius = np.float32([g['radius'] for g in groups])
        self.flux = np.float32([g['flux'] for g in groups])
        self.beam = np.float32([g['beam'] for g in groups])
        self.axis = np.float32([g['axis'] for g in groups]).reshape(-1, 3)
        self.count = np.int32([len(g['tri']) for g in groups])
        self.start = np.r_[0, np.cumsum(self.count)[:-1]].astype('i4')
        tri = np.concatenate([np.reshape(g['tri'], (-1, 3, 3)) for g in groups]+[np.zeros((1, 3, 3))]).astype('f4')
        self.corner, self.right, self.down = tri[:, 0], tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
        n = np.cross(self.right, self.down)
        size = np.linalg.norm(n, axis=1)
        self.normal = n/np.maximum(size, 1e-12)[:, None]
        self.share = np.ones(len(tri), 'f4')
        for a, c in zip(self.start, self.count):
            if c:
                part = np.cumsum(size[a:a+c])
                self.share[a:a+c] = part/part[-1]


def lenses(tracer, tri, lamps, stray=.6, reach=3.):
    """Emitters from the lens triangles of a room and its list of lamps, rows of
    x, y, z, watts and reach. Watts count as flux, so the kind of fixture does
    not change its power. A lens belongs to the lamp that hangs just below it.
    A lamp without one stands for a group, for instance two rows of tubes, and
    shares its flux among the free lenses around it that look down."""
    from scipy.spatial import cKDTree
    lamps = np.asarray(lamps, 'f8').reshape(-1, 5)
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    area = np.linalg.norm(n, axis=1)/2
    tri, n, area = tri[area > 1e-7], n[area > 1e-7], area[area > 1e-7]
    n = n/(2*area[:, None])
    # Long tubes in pieces, or one ray would stand for metres of light.
    while len(tri):
        edge = np.linalg.norm(tri[:, [1, 2, 0]]-tri, axis=2)
        big = np.flatnonzero(edge.max(1) > .7)
        if not len(big):
            break
        k, r = edge[big].argmax(1), np.arange(len(big))
        a, b, c = (tri[big][r, (k+i) % 3] for i in range(3))
        rest = np.setdiff1d(np.arange(len(tri)), big)
        part = np.concatenate((rest, big, big))
        tri = np.concatenate((tri[rest], np.stack((a, (a+b)/2, c), 1), np.stack(((a+b)/2, b, c), 1)))
        n, area = n[part], np.concatenate((area[rest], area[big]/2, area[big]/2))
    middle = tri.mean(1)
    if len(tri) and len(lamps):
        away, near = cKDTree(middle).query(lamps[:, :3])
        piece = touching(tri)
        up = np.bincount(piece, n[:, 1]*area)/np.bincount(piece, area)
        turned = (away < stray) & (up[piece[near]] > .3) & (middle[near, 1] > lamps[:, 1])
        if turned.any():
            print('TURN', turned.sum(), 'LENSES OVER IN THE PLAN: they shine up, away from the lamps below them, first at', lamps[turned][0, :3].round(2), flush=True)
    clear = tracer.hit(middle+.004*n, n, .06)[1] < 0 if len(tri) else np.zeros(0, bool)
    tri, n, area, middle = tri[clear], n[clear], area[clear], middle[clear]
    groups, bare = [], np.ones(len(lamps), bool)
    if len(tri) and len(lamps):
        piece = touching(tri)
        size = np.bincount(piece, area)
        axis = np.stack([np.bincount(piece, n[:, k]*area) for k in range(3)], 1)/size[:, None]
        long = np.linalg.norm(axis, axis=1, keepdims=True)
        axis = np.where(long > .6, axis/np.maximum(long, 1e-9), 0)
        dist, near = cKDTree(middle).query(lamps[:, :3])
        bare = dist >= stray
        watts = np.bincount(piece[near[~bare]], lamps[~bare, 3], len(size))
        flux = watts[piece]*area/size[piece]
        # Closed bulbs and tubes have no axis. Screens and signs look sideways.
        free = np.flatnonzero((watts == 0)[piece] & ((axis[:, 1] < -.3) & (size > 5e-4) | ~axis.any(1) & (size > .01))[piece])
        if bare.any() and len(free):
            away, owner = cKDTree(lamps[:, :3]).query(middle[free])
            taken = bare[owner] & (away < reach)
            free, owner = free[taken], owner[taken]
            flux[free] = lamps[owner, 3]*area[free]/np.bincount(owner, area[free], len(lamps))[owner]
            bare[owner] = False
        for part in np.flatnonzero(np.bincount(piece, flux)):
            ids = np.flatnonzero(piece == part)
            span = np.ptp(tri[ids].reshape(-1, 3), axis=0)
            # A small lens that looks down sits in a reflector.
            beam = 5. if axis[part, 1] < -.3 and span.max() < .4 else 1.
            along = middle[ids][:, span.argmax()]
            bin = np.floor((along-along.min())/.7+1e-3).astype(int)
            for b in np.unique(bin[flux[ids] > 0]):
                own = ids[bin == b]
                corner = tri[own].reshape(-1, 3)
                centre = (corner.min(0)+corner.max(0))/2
                groups.append(dict(centre=centre, radius=np.linalg.norm(corner-centre, axis=1).max(), beam=beam, axis=axis[part], tri=tri[own],
                                   flux=flux[own].sum()))
    for x, y, z, watts, _ in lamps[bare]:
        groups.append(dict(centre=(x, y, z), radius=min(.2, .02*watts**.5), flux=watts, beam=1., axis=(0, 0, 0), tri=np.zeros((0, 3, 3))))
    kinds = [sum(1 for g in groups if ok(g)) for ok in (lambda g: g['beam'] > 1, lambda g: g['beam'] == 1 and len(g['tri']) and np.any(g['axis']),
                                                       lambda g: len(g['tri']) and not np.any(g['axis']), lambda g: not len(g['tri']))]
    print(len(lamps), 'lamps:', kinds[0], 'spots,', kinds[1], 'pieces of panels and tubes,', kinds[2], 'that shine to all sides,', kinds[3], 'without a lens', flush=True)
    return Emitters(groups)


def touching(tri):
    """Number of the connected piece each triangle belongs to."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    q = np.rint(tri.reshape(-1, 3)*2048).astype('i4')
    corner = np.unique(q, axis=0, return_inverse=True)[1].reshape(-1, 3)
    a, b = np.concatenate((corner[:, 0], corner[:, 1])), np.concatenate((corner[:, 1], corner[:, 2]))
    size = corner.max()+1
    return connected_components(coo_matrix((np.ones(len(a), 'u1'), (a, b)), shape=(size, size)), directed=False)[1][corner[:, 0]]


def _scaled(gain, out, noise):
    """The day in the units of the atlas, the lamps as they are."""
    out[:, SUN:LAMP] *= gain
    out[:, TILT:TILT+6] *= np.repeat(gain[::3], 2)
    noise[:, :3] *= gain[::3]**2
    assert np.isfinite(out).all(), 'Non-finite light'
    return out, noise


def tracer(*args, gpu=None):
    """The fastest tracer this computer has. gpu=False asks for Embree."""
    if gpu is not False:
        try:
            return GpuTracer(*args)
        except Exception as error:
            if gpu:
                raise
            print('No GPU tracer, using Embree:', error, flush=True)
    return CpuTracer(*args)


# GPU ------------------------------------------------------------------------------
def _warp():
    try:
        import warp
    except ImportError:
        # The environment of the campus bake has Warp, this one may not.
        from pathlib import Path
        import sys
        sys.path.append(str(Path(__file__).resolve().parents[2]/'test-results/gpu-bake/.venv/Lib/site-packages'))
        import warp
    return warp


def _kernels(wp):
    """Compile once per process. Functions first, then what is launched."""
    if hasattr(_kernels, 'made'):
        return _kernels.made

    @wp.struct
    class Scene:
        mesh: wp.uint64
        color: wp.array(dtype=wp.vec4ub)       # sRGB and a mark: 1 lit window, 2 lens of a lamp
        lut: wp.array(dtype=wp.float32)
        sun0: wp.vec3
        sun1: wp.vec3
        sun2: wp.vec3
        sky0: wp.vec3
        sky1: wp.vec3
        sky2: wp.vec3
        window: wp.vec3
        bounces: wp.int32
        groups: wp.int32
        centre: wp.array(dtype=wp.vec3)
        radius: wp.array(dtype=wp.float32)
        flux: wp.array(dtype=wp.float32)
        beam: wp.array(dtype=wp.float32)
        axis: wp.array(dtype=wp.vec3)
        start: wp.array(dtype=wp.int32)
        count: wp.array(dtype=wp.int32)
        corner: wp.array(dtype=wp.vec3)
        right: wp.array(dtype=wp.vec3)
        down: wp.array(dtype=wp.vec3)
        normal: wp.array(dtype=wp.vec3)
        share: wp.array(dtype=wp.float32)
        low: wp.vec3
        cell: wp.float32
        size: wp.vec3i
        seen: wp.array2d(dtype=wp.uint8)       # how much of a lamp a cell sees
        choice: wp.array2d(dtype=wp.float32)   # running sum of the lamps' strength in a cell
        cached: wp.int32                       # 1 once cache() has been called
        first: wp.int32                        # number of the first face of the room
        side: wp.array(dtype=wp.int32)         # which side of a face visitors see, 0 for neither
        start_of: wp.array(dtype=wp.int32)     # its charts, one after the other
        count_of: wp.array(dtype=wp.int32)
        glow: wp.array2d(dtype=wp.vec3)        # sun, evening, night, lamps of a face without a chart
        cell_at: wp.array2d(dtype=wp.vec3)     # corner, right and down in texels per metre
        cell_box: wp.array(dtype=wp.vec4i)     # place on the pages, size
        pages: wp.array3d(dtype=wp.vec3h)

    @wp.func
    def reach(p: wp.vec3):
        return 0.00035+5.0e-7*wp.max(wp.abs(p[0]), wp.max(wp.abs(p[1]), wp.abs(p[2])))

    @wp.func
    def cell_of(s: Scene, p: wp.vec3):
        q = (p-s.low)/s.cell
        x, y, z = int(wp.floor(q[0])), int(wp.floor(q[1])), int(wp.floor(q[2]))
        if x < 0 or y < 0 or z < 0 or x >= s.size[0] or y >= s.size[1] or z >= s.size[2]:
            return -1
        return x+s.size[0]*(y+s.size[1]*z)

    @wp.func
    def strength(s: Scene, g: int, p: wp.vec3, n: wp.vec3):
        """What lamp g would give without anything in between, roughly."""
        d = s.centre[g]-p
        r = s.radius[g]
        d2 = wp.max(wp.dot(d, d), 1.0e-6)
        size = wp.sqrt(d2)
        facing = wp.clamp((wp.dot(n, d)+r)/size, 0.0, 1.0)
        if facing <= 0.0:
            return 0.0
        value = s.flux[g]*facing/wp.max(d2, r*r+0.0025)
        m = s.beam[g]
        if wp.dot(s.axis[g], s.axis[g]) > 0.5:
            down = wp.clamp((r-wp.dot(s.axis[g], d))/size, 0.0, 1.0)
            if down <= 0.0:
                return 0.0
            return value*(m+1.0)*0.159*wp.max(wp.pow(down, m), 0.02)
        return value*0.12

    @wp.func
    def ray_to(s: Scene, g: int, p: wp.vec3, n: wp.vec3, r0: float, r1: float, r2: float):
        """A point on lamp g: direction and distance, and the light it gives if
        nothing is in between, as four numbers with the distance last."""
        c = s.count[g]
        if c == 0:
            z = 2.0*r0-1.0
            a = 6.2831853*r1
            ring = wp.sqrt(wp.max(0.0, 1.0-z*z))
            to = s.centre[g]+s.radius[g]*wp.vec3(ring*wp.cos(a), z, ring*wp.sin(a))-p
            size = wp.length(to)
            to = to/wp.max(size, 1.0e-6)
            gain = s.flux[g]/5.97*(0.3+0.7*wp.max(0.0, to[1]))*wp.max(0.0, wp.dot(n, to))/wp.max(size*size, 0.0025)
            return wp.vec4(to[0], to[1], to[2], size), gain
        i = s.start[g]
        last = i+c-1
        while i < last and s.share[i] < r0:
            i += 1
        a = wp.sqrt(r1)
        m = s.normal[i]
        to = s.corner[i]+s.right[i]*(a*(1.0-r2))+s.down[i]*(a*r2)+m*0.003-p
        size = wp.length(to)
        to = to/wp.max(size, 1.0e-6)
        out = -wp.dot(m, to)
        facing = wp.dot(n, to)
        if out <= 0.0 or facing <= 0.0:
            return wp.vec4(to[0], to[1], to[2], size), 0.0
        k = s.beam[g]
        gain = s.flux[g]*(k+1.0)*0.15915494*wp.pow(out, k)*facing/wp.max(size*size, 0.0025)
        return wp.vec4(to[0], to[1], to[2], size), gain

    @wp.func
    def one_lamp(s: Scene, p: wp.vec3, n: wp.vec3, rng: wp.uint32):
        """Light of all lamps at a point inside, estimated from one of them."""
        c = cell_of(s, p+n*0.05)
        if c < 0 or s.groups == 0:
            return 0.0, rng
        total = s.choice[c, s.groups-1]
        if total <= 0.0:
            return 0.0, rng
        # Four candidates by their strength in this cell, one of them by its
        # strength at this very point.
        best = int(-1)
        score = float(0.0)
        summed = float(0.0)
        for _ in range(4):
            x = wp.randf(rng)*total
            lo = int(0)
            hi = int(s.groups-1)
            while lo < hi:
                mid = (lo+hi)//2
                if s.choice[c, mid] < x:
                    lo = mid+1
                else:
                    hi = mid
            chance = s.choice[c, lo]
            if lo > 0:
                chance -= s.choice[c, lo-1]
            if chance <= 0.0:
                continue
            want = strength(s, lo, p, n)
            w = want*total/chance
            summed += w
            if wp.randf(rng)*summed < w:
                best = lo
                score = want
        if best < 0 or score <= 0.0:
            return 0.0, rng
        ray, gain = ray_to(s, best, p, n, wp.randf(rng), wp.randf(rng), wp.randf(rng))
        if gain <= 0.0:
            return 0.0, rng
        gain *= summed/(4.0*score)
        if wp.mesh_query_ray_anyhit(s.mesh, p, wp.vec3(ray[0], ray[1], ray[2]), ray[3]-0.006):
            return 0.0, rng
        return gain, rng

    @wp.func
    def stored(s: Scene, face: int, sign: float, at: wp.vec3):
        """Column and row on the pages of what a face gives off. Row -1: stored
        per face, -2: unknown."""
        if s.cached == 0 or face < s.first:
            return wp.vec2i(0, -2)
        j = face-s.first
        if float(s.side[j])*sign <= 0.0:
            return wp.vec2i(0, -2)
        if s.count_of[j] == 0:
            return wp.vec2i(j, -1)
        for i in range(s.count_of[j]):
            c = s.start_of[j]+i
            d = at-s.cell_at[c, 0]
            x = wp.dot(d, s.cell_at[c, 1])
            y = wp.dot(d, s.cell_at[c, 2])
            box = s.cell_box[c]
            if x > -0.02 and y > -0.02 and x < float(box[2])+0.02 and y < float(box[3])+0.02:
                return wp.vec2i(box[0]+wp.clamp(int(x), 0, box[2]-1), box[1]+wp.clamp(int(y), 0, box[3]-1))
        return wp.vec2i(0, -2)

    @wp.func
    def given(s: Scene, place: wp.vec2i, k: int):
        if place[1] < 0:
            return s.glow[place[0], k]
        v = s.pages[place[1], place[0], k]
        return wp.vec3(float(v[0]), float(v[1]), float(v[2]))

    @wp.struct
    class Path:
        e0: wp.vec3
        e1: wp.vec3
        e2: wp.vec3
        lamp: wp.vec3
        t: wp.float32
        face: wp.int32
        up: wp.int32

    @wp.func
    def follow(s: Scene, start: wp.vec3, ray0: wp.vec3, bounces: int, first: float, rng: wp.uint32):
        """One path. t and face are those of its first ray, beyond first metres none."""
        out = Path()
        out.face = -1
        out.t = 1.0e6
        p = start
        ray = ray0
        through = wp.vec3(1.0, 1.0, 1.0)
        depth = int(0)
        while depth <= bounces:
            limit = FAR
            if depth == 0:
                limit = first
            elif ray[1] > 0.0:
                limit = 1.0e6
            hit = wp.mesh_query_ray(s.mesh, p, ray, limit)
            if not hit.result or hit.t >= wp.max(first, FAR):
                if depth == 0:
                    if ray[1] > 0.0:
                        out.up = 1
                    elif ray[1] < BELOW:
                        out.up = -1
                elif ray[1] > 0.0 and not hit.result:
                    out.e0 += wp.cw_mul(through, s.sky0)
                    out.e1 += wp.cw_mul(through, s.sky1)
                    out.e2 += wp.cw_mul(through, s.sky2)
                break
            if depth == 0:
                out.t = hit.t
                out.face = hit.face
            c = s.color[hit.face]
            known = stored(s, hit.face, hit.sign, p+ray*hit.t)
            if known[1] > -2:
                through = wp.cw_mul(through, wp.vec3(s.lut[int(c[0])], s.lut[int(c[1])], s.lut[int(c[2])]))
                out.e0 += wp.cw_mul(through, given(s, known, 0))
                out.e1 += wp.cw_mul(through, given(s, known, 1))
                out.e2 += wp.cw_mul(through, given(s, known, 2))
                out.lamp += wp.cw_mul(through, given(s, known, 3))
                break
            normal = hit.normal
            facing = wp.dot(normal, ray)
            if c[3] == wp.uint8(1):
                gain = (0.34+0.66*wp.min(wp.abs(facing)*1.55, 1.0))*(1.0-0.52*wp.abs(normal[1]))
                out.e2 += wp.cw_mul(through, s.window)*gain
            if depth == bounces:
                break
            through = wp.cw_mul(through, wp.vec3(s.lut[int(c[0])], s.lut[int(c[1])], s.lut[int(c[2])]))
            if facing > 0.0:
                normal = -normal
            at = p+ray*hit.t
            p = at+normal*wp.min(reach(at), hit.t*0.15)
            cos = wp.dot(normal, s.sun0)
            if cos > 0.0 and not wp.mesh_query_ray_anyhit(s.mesh, p, s.sun0, 1.0e6):
                out.e0 += through*cos
            cos = wp.dot(normal, s.sun1)
            if cos > 0.0 and not wp.mesh_query_ray_anyhit(s.mesh, p, s.sun1, 1.0e6):
                out.e1 += through*cos
            cos = wp.dot(normal, s.sun2)
            if cos > 0.0 and not wp.mesh_query_ray_anyhit(s.mesh, p, s.sun2, 1.0e6):
                out.e2 += through*cos
            gain, rng = one_lamp(s, p, normal, rng)
            out.lamp += through*gain
            keep = wp.clamp(wp.max(through[0], wp.max(through[1], through[2])), 0.30, 0.95)
            if wp.randf(rng) >= keep:
                break
            through = through/keep
            z = 2.0*wp.randf(rng)-1.0
            phi = wp.randf(rng)*6.2831853
            ring = wp.sqrt(wp.max(0.0, 1.0-z*z))
            bent = normal+wp.vec3(wp.cos(phi)*ring, z, wp.sin(phi)*ring)
            size = wp.length(bent)
            if size < 3.0e-5:
                ray = normal
            else:
                ray = bent/size
            depth += 1
        return out, rng

    @wp.func
    def spot(mask: int, number: int):
        """The number-th open point of a texel."""
        left = number
        for k in range(16):
            if (mask >> k) & 1:
                if left == 0:
                    return wp.vec2((float(k & 3)+0.5)*0.25, (float(k >> 2)+0.5)*0.25)
                left -= 1
        return wp.vec2(0.5, 0.5)

    @wp.func
    def bits(mask: int):
        n = int(0)
        for k in range(16):
            n += (mask >> k) & 1
        return n

    @wp.kernel(enable_backward=False)
    def receive(s: Scene, frame: wp.array2d(dtype=wp.vec3), chart: wp.array(dtype=wp.int32), texel: wp.array(dtype=wp.vec2),
                mask: wp.array(dtype=wp.int32), seed: int, turn: int, turns: int, samples: int, direct: int,
                out: wp.array2d(dtype=wp.float32)):
        tid = wp.tid()
        rng = wp.rand_init(seed+7919*turn, tid)
        still = wp.rand_init(seed, tid)
        open = mask[tid]
        spots = bits(open)
        if spots == 0:
            return
        c = chart[tid]
        at = texel[tid]
        n = wp.normalize(frame[c, 3]+frame[c, 4]*(at[0]+0.5)+frame[c, 5]*(at[1]+0.5))
        # The axes of the tilt, see tangents() in room_light.py
        t1 = wp.vec3(0.0, 0.0, 0.0)
        if wp.abs(n[1]) > 0.7:
            t1 = wp.normalize(frame[0, 0]-n*wp.dot(n, frame[0, 0]))
        else:
            t1 = wp.normalize(wp.cross(wp.vec3(0.0, 1.0, 0.0), n))
        t2 = wp.cross(n, t1)
        spin = wp.randf(still)*6.2831853
        shift = int(wp.randf(still)*16.0)
        luma = wp.vec3(0.2126, 0.7152, 0.0722)
        e0 = wp.vec3(0.0, 0.0, 0.0)
        e1 = wp.vec3(0.0, 0.0, 0.0)
        e2 = wp.vec3(0.0, 0.0, 0.0)
        el = wp.vec3(0.0, 0.0, 0.0)
        a = wp.vec4(0.0, 0.0, 0.0, 0.0)
        b = wp.vec4(0.0, 0.0, 0.0, 0.0)
        lit = wp.vec3(0.0, 0.0, 0.0)
        sky = float(0.0)
        near = float(0.0)
        spread = float(0.0)
        total = float(samples*turns)
        for i in range(samples):
            k = turn+i*turns
            q = at+spot(open, (k+shift) % spots)
            p = frame[c, 0]+frame[c, 1]*q[0]+frame[c, 2]*q[1]
            p = p+n*(0.001+reach(p))
            r2 = (float(k)+wp.randf(rng))/total
            theta = float(k)*2.39996323+spin
            r = wp.sqrt(r2)
            wn = wp.sqrt(wp.max(0.0, 1.0-r2))
            w1 = r*wp.cos(theta)
            w2 = r*wp.sin(theta)
            path, rng = follow(s, p, n*wn+t1*w1+t2*w2, s.bounces, FAR, rng)
            e0 += path.e0
            e1 += path.e1
            e2 += path.e2
            el += path.lamp
            v = wp.vec4(wp.dot(path.e0, luma), wp.dot(path.e1, luma), wp.dot(path.e2, luma), wp.dot(path.lamp, luma))
            if path.face < 0:
                # The ground is open below the rooms, but no sky shines from there.
                if path.up >= 0:
                    sky += 1.0
                if path.up == 1:
                    v = v+wp.vec4(wp.dot(s.sky0, luma), wp.dot(s.sky1, luma), wp.dot(s.sky2, luma), 0.0)
            if s.cached == 0:
                j = k % 3
                sun = s.sun0
                if j == 1:
                    sun = s.sun1
                elif j == 2:
                    sun = s.sun2
                cos = wp.dot(n, sun)
                if cos > 0.0 and not wp.mesh_query_ray_anyhit(s.mesh, p, sun, 1.0e6):
                    lit[j] = lit[j]+3.0*cos
            near += wp.max(0.0, 1.0-path.t/CONTACT)
            spread += 1.0/wp.max(path.t, 0.01)
            a = a+v*(w1/wp.max(wn, STEEP))
            b = b+v*(w2/wp.max(wn, STEEP))
        w = 1.0/float(samples)
        sky *= w
        near *= w
        spread *= w
        e0 = e0*w
        e1 = e1*w
        e2 = e2*w
        el = el*w
        a = a*w
        b = b*w
        # The lamps themselves, more rays to those that matter here
        q = at+spot(open, shift % spots)
        p = frame[c, 0]+frame[c, 1]*q[0]+frame[c, 2]*q[1]+n*0.002
        home = cell_of(s, p+n*0.3)
        if s.groups > 0 and home >= 0 and direct > 0:
            sum = float(0.0)
            for g in range(s.groups):
                sum += strength(s, g, p, n)*(0.04+float(s.seen[home, g])/255.0)
            if sum > 0.0:
                pace = sum/float(direct)
                next = pace*wp.randf(rng)
                done = float(0.0)
                used = int(0)
                for g in range(s.groups):
                    part = strength(s, g, p, n)*(0.04+float(s.seen[home, g])/255.0)
                    done += part
                    turned = wp.randf(rng)
                    while next < done and used < direct:
                        q = at+spot(open, (used+turn+shift) % spots)
                        x = frame[c, 0]+frame[c, 1]*q[0]+frame[c, 2]*q[1]
                        x = x+n*(0.001+reach(x))
                        # Golden ratios spread the rays of one lamp over its lens.
                        h = float(used)
                        r0 = turned+h*0.61803399
                        r1 = wp.randf(rng)
                        ray, gain = ray_to(s, g, x, n, r0-wp.floor(r0), r1, wp.randf(rng))
                        if gain > 0.0:
                            to = wp.vec3(ray[0], ray[1], ray[2])
                            if not wp.mesh_query_ray_anyhit(s.mesh, x, to, ray[3]-0.006):
                                gain = gain*pace/part
                                el = el+wp.vec3(gain, gain, gain)
                                tilt = gain/wp.max(wp.dot(n, to), STEEP)
                                a = a+wp.vec4(0.0, 0.0, 0.0, tilt*wp.dot(t1, to))
                                b = b+wp.vec4(0.0, 0.0, 0.0, tilt*wp.dot(t2, to))
                        used += 1
                        next += pace
        out[tid, 0] = sky
        for i in range(3):
            out[tid, 1+i] = e0[i]
            out[tid, 4+i] = e1[i]
            out[tid, 7+i] = e2[i]
            out[tid, 10+i] = el[i]
        for i in range(4):
            out[tid, 13+2*i] = a[i]
            out[tid, 14+2*i] = b[i]
        out[tid, 21] = near
        out[tid, 22] = spread
        for i in range(3):
            out[tid, 23+i] = lit[i]*w

    @wp.kernel(enable_backward=False)
    def gather(part: wp.array2d(dtype=wp.float32), total: wp.array2d(dtype=wp.float32), square: wp.array2d(dtype=wp.float32)):
        i = wp.tid()
        for k in range(CHANNELS):
            total[i, k] = total[i, k]+part[i, k]
        for k in range(4):
            v = 0.2126*part[i, 1+3*k]+0.7152*part[i, 2+3*k]+0.0722*part[i, 3+3*k]
            square[i, k] = square[i, k]+v*v

    @wp.kernel(enable_backward=False)
    def buried(s: Scene, frame: wp.array2d(dtype=wp.vec3), chart: wp.array(dtype=wp.int32), texel: wp.array(dtype=wp.vec2),
               mask: wp.array(dtype=wp.int32), cover: float, share: float, rays: int, out: wp.array(dtype=wp.int32)):
        """Clear the points that lie inside a wall or an object, are covered
        within a short distance on all sides or lie below a floor, where a wall
        goes on and the ground is open."""
        tid = wp.tid()
        rng = wp.rand_init(11, tid)
        c = chart[tid]
        n = wp.normalize(frame[c, 3]+frame[c, 4]*(texel[tid][0]+0.5)+frame[c, 5]*(texel[tid][1]+0.5))
        left = int(0)
        for k in range(16):
            if ((mask[tid] >> k) & 1) == 0:
                continue
            q = texel[tid]+wp.vec2((float(k & 3)+0.5)*0.25, (float(k >> 2)+0.5)*0.25)
            p = frame[c, 0]+frame[c, 1]*q[0]+frame[c, 2]*q[1]
            p = p+n*(0.001+reach(p))
            # Close under a strip of paint, a mat or a foot
            if wp.mesh_query_ray_anyhit(s.mesh, p, n, wp.min(cover, 0.02)):
                continue
            inside = int(0)
            shut = int(0)
            lost = int(0)
            for i in range(rays):
                z = 2.0*(float(i)+wp.randf(rng))/float(rays)-1.0
                phi = wp.randf(rng)*6.2831853
                ring = wp.sqrt(wp.max(0.0, 1.0-z*z))
                d = wp.normalize(n*1.0001+wp.vec3(wp.cos(phi)*ring, z, wp.sin(phi)*ring))
                hit = wp.mesh_query_ray(s.mesh, p, d, 6.0)
                if hit.result:
                    if hit.sign < 0.0:
                        inside += 1
                    if hit.t < cover:
                        shut += 1
                elif d[1] < BELOW and not wp.mesh_query_ray_anyhit(s.mesh, p, d, FAR):
                    lost += 1
            if inside*10 < rays*7 and float(shut) < float(rays)*share and lost*8 < rays:
                left = left | (1 << k)
        out[tid] = left

    @wp.kernel(enable_backward=False)
    def look(s: Scene, p: wp.array(dtype=wp.vec3), n: wp.array(dtype=wp.vec3), eyes: wp.array(dtype=wp.vec3), out: wp.array(dtype=wp.vec2)):
        """The nearest eye in front of a point that sees it, and the nearest behind."""
        i = wp.tid()
        front = float(1.0e6)
        back = float(1.0e6)
        for k in range(eyes.shape[0]):
            d = eyes[k]-p[i]
            size = wp.length(d)
            d = d/wp.max(size, 1.0e-5)
            side = wp.dot(d, n[i])
            if side > 0.02 and size < front:
                if not wp.mesh_query_ray_anyhit(s.mesh, p[i]+n[i]*0.002, d, size):
                    front = size
            elif side < -0.02 and size < back:
                if not wp.mesh_query_ray_anyhit(s.mesh, p[i]-n[i]*0.002, d, size):
                    back = size
        out[i] = wp.vec2(front, back)

    @wp.kernel(enable_backward=False)
    def first_hit(s: Scene, p: wp.array(dtype=wp.vec3), d: wp.array(dtype=wp.vec3), far: float,
                  out: wp.array(dtype=wp.vec3), face: wp.array(dtype=wp.int32)):
        i = wp.tid()
        hit = wp.mesh_query_ray(s.mesh, p[i], d[i], far)
        face[i] = -1
        out[i] = wp.vec3(1.0e6, 0.0, 0.0)
        if hit.result:
            face[i] = hit.face
            out[i] = wp.vec3(hit.t, hit.u, hit.v)

    @wp.kernel(enable_backward=False)
    def survey(s: Scene, seed: int, rays: int, seen: wp.array2d(dtype=wp.uint8), choice: wp.array2d(dtype=wp.float32)):
        """What each cell of the room sees of each lamp."""
        c = wp.tid()
        rng = wp.rand_init(seed, c)
        x = c % s.size[0]
        y = (c//s.size[0]) % s.size[1]
        z = c//(s.size[0]*s.size[1])
        sum = float(0.0)
        for g in range(s.groups):
            count = int(0)
            for i in range(rays):
                p = s.low+s.cell*wp.vec3(float(x)+wp.randf(rng), float(y)+wp.randf(rng), float(z)+wp.randf(rng))
                to = s.centre[g]-p
                k = s.count[g]
                if k > 0:
                    j = s.start[g]+wp.min(k-1, int(wp.randf(rng)*float(k)))
                    to = s.corner[j]+(s.right[j]+s.down[j])*0.333+s.normal[j]*0.004-p
                size = wp.length(to)
                if not wp.mesh_query_ray_anyhit(s.mesh, p, to/wp.max(size, 1.0e-5), size-0.006):
                    count += 1
            seen[c, g] = wp.uint8(255*count//rays)
            middle = s.low+s.cell*wp.vec3(float(x)+0.5, float(y)+0.5, float(z)+0.5)
            d = s.centre[g]-middle
            sum += s.flux[g]*(0.02+float(count)/float(rays))/wp.max(wp.dot(d, d), 0.5)
            choice[c, g] = sum

    @wp.kernel(enable_backward=False)
    def panorama(s: Scene, eye: wp.vec3, u: wp.vec3, v: wp.vec3, wide: int, high: int, seed: int, samples: int, out: wp.array2d(dtype=wp.float32)):
        """Radiance from all sides: 3 x rgb, lamps rgb, lens, sky above, sky below."""
        tid = wp.tid()
        rng = wp.rand_init(seed, tid)
        e0 = wp.vec3(0.0, 0.0, 0.0)
        e1 = wp.vec3(0.0, 0.0, 0.0)
        e2 = wp.vec3(0.0, 0.0, 0.0)
        el = wp.vec3(0.0, 0.0, 0.0)
        lens = float(0.0)
        up = float(0.0)
        down = float(0.0)
        for i in range(samples):
            a = ((float(tid % wide)+wp.randf(rng))/float(wide)-0.5)*6.2831853
            t = ((float(tid//wide)+wp.randf(rng))/float(high)-0.5)*3.14159265
            d = (u*wp.cos(a)+v*wp.sin(a))*wp.cos(t)+wp.vec3(0.0, wp.sin(t), 0.0)
            path, rng = follow(s, eye, d, s.bounces, 400.0, rng)
            if path.face < 0:
                if d[1] > -0.02:
                    up += 1.0
                else:
                    down += 1.0
                continue
            if s.color[path.face][3] == wp.uint8(2):
                # A screen or a lit pane is darker than the lens of a lamp.
                c = s.color[path.face]
                lens += 0.2126*s.lut[int(c[0])]+0.7152*s.lut[int(c[1])]+0.0722*s.lut[int(c[2])]
                continue
            e0 += path.e0
            e1 += path.e1
            e2 += path.e2
            el += path.lamp
        w = 1.0/float(samples)
        for i in range(3):
            out[tid, i] = out[tid, i]+e0[i]*w
            out[tid, 3+i] = out[tid, 3+i]+e1[i]*w
            out[tid, 6+i] = out[tid, 6+i]+e2[i]*w
            out[tid, 9+i] = out[tid, 9+i]+el[i]*w
        out[tid, 12] = out[tid, 12]+lens*w
        out[tid, 13] = out[tid, 13]+up*w
        out[tid, 14] = out[tid, 14]+down*w

    @wp.kernel(enable_backward=False)
    def soften(slot: wp.array2d(dtype=wp.int32), at: wp.array(dtype=wp.vec2i), chart: wp.array(dtype=wp.int32), noise: wp.array2d(dtype=wp.float32),
               out: wp.array2d(dtype=wp.float32)):
        """The variance is itself an estimate from few turns, too low where no path
        met a sunny spot by chance. Blur it first."""
        i = wp.tid()
        n = float(0.0)
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                x, y = at[i][0]+dx, at[i][1]+dy
                if x < 0 or y < 0 or x >= slot.shape[1] or y >= slot.shape[0]:
                    continue
                j = slot[y, x]
                if j < 0 or chart[j] != chart[i]:
                    continue
                n += 1.0
                for k in range(4):
                    out[i, k] = out[i, k]+noise[j, k]
        for k in range(4):
            out[i, k] = out[i, k]/n

    @wp.kernel(enable_backward=False)
    def tame(slot: wp.array2d(dtype=wp.int32), at: wp.array(dtype=wp.vec2i), chart: wp.array(dtype=wp.int32), light: wp.array2d(dtype=wp.float32),
             out: wp.array2d(dtype=wp.float32)):
        """Single bright dots are luck, no light is that narrow."""
        i = wp.tid()
        top = wp.vec4(0.0, 0.0, 0.0, 0.0)
        n = int(0)
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                x, y = at[i][0]+dx, at[i][1]+dy
                if (dx == 0 and dy == 0) or x < 0 or y < 0 or x >= slot.shape[1] or y >= slot.shape[0]:
                    continue
                j = slot[y, x]
                if j < 0 or chart[j] != chart[i]:
                    continue
                n += 1
                for k in range(4):
                    top[k] = wp.max(top[k], 0.2126*light[j, 1+3*k]+0.7152*light[j, 2+3*k]+0.0722*light[j, 3+3*k])
        for c in range(CHANNELS):
            out[i, c] = light[i, c]
        if n < 3:
            return
        for k in range(4):
            mine = 0.2126*light[i, 1+3*k]+0.7152*light[i, 2+3*k]+0.0722*light[i, 3+3*k]
            if mine > top[k]:
                s = top[k]/mine
                for c in range(3):
                    out[i, 1+3*k+c] = out[i, 1+3*k+c]*s
                out[i, 13+2*k] = out[i, 13+2*k]*s
                out[i, 14+2*k] = out[i, 14+2*k]*s

    @wp.kernel(enable_backward=False)
    def calm(slot: wp.array2d(dtype=wp.int32), at: wp.array(dtype=wp.vec2i), chart: wp.array(dtype=wp.int32), open: wp.array(dtype=wp.float32),
             hop: int, even: int, light: wp.array2d(dtype=wp.float32), noise: wp.array2d(dtype=wp.float32),
             out: wp.array2d(dtype=wp.float32), left: wp.array2d(dtype=wp.float32)):
        """One level of an a-trous filter inside a chart, see calm() below."""
        i = wp.tid()
        weight = wp.vec4(0.0, 0.0, 0.0, 0.0)
        mine = wp.vec4(0.0, 0.0, 0.0, 0.0)
        for k in range(4):
            mine[k] = 0.2126*light[i, 1+3*k]+0.7152*light[i, 2+3*k]+0.0722*light[i, 3+3*k]
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                x, y = at[i][0]+dx*hop, at[i][1]+dy*hop
                if x < 0 or y < 0 or x >= slot.shape[1] or y >= slot.shape[0]:
                    continue
                j = slot[y, x]
                if j < 0 or chart[j] != chart[i]:
                    continue
                r2 = float(dx*dx+dy*dy)
                near = wp.exp(-r2*0.45)
                if j != i:
                    near *= wp.min(1.0, wp.min(open[i], open[j])/float(hop))
                for k in range(4):
                    w = near
                    if even == 1 and k == 3 and j != i:
                        w = 0.0
                    if j != i and even == 0:
                        v = 0.2126*light[j, 1+3*k]+0.7152*light[j, 2+3*k]+0.0722*light[j, 3+3*k]
                        gap = (v-mine[k])/(3.0*wp.sqrt(noise[i, k]+noise[j, k])+0.004*mine[k]+1.0e-9)
                        w *= wp.exp(-gap*gap)
                    weight[k] = weight[k]+w
                    left[i, k] = left[i, k]+w*w*noise[j, k]
                    for c in range(3):
                        out[i, 1+3*k+c] = out[i, 1+3*k+c]+w*light[j, 1+3*k+c]
                    out[i, 13+2*k] = out[i, 13+2*k]+w*light[j, 13+2*k]
                    out[i, 14+2*k] = out[i, 14+2*k]+w*light[j, 14+2*k]
                    # The sky follows the sun, the contact the lamps.
                    if k == 0:
                        out[i, 0] = out[i, 0]+w*light[j, 0]
                    if k == 3:
                        out[i, 21] = out[i, 21]+w*light[j, 21]
        for k in range(4):
            s = 1.0/weight[k]
            left[i, k] = left[i, k]*s*s
            for c in range(3):
                out[i, 1+3*k+c] = out[i, 1+3*k+c]*s
            out[i, 13+2*k] = out[i, 13+2*k]*s
            out[i, 14+2*k] = out[i, 14+2*k]*s
        out[i, 0] = out[i, 0]/weight[0]
        out[i, 21] = out[i, 21]/weight[3]

    _kernels.made = dict(soften=soften, tame=tame, calm=calm, Scene=Scene, receive=receive, gather=gather, buried=buried, look=look, first_hit=first_hit, survey=survey, panorama=panorama)
    return _kernels.made


class GpuTracer:
    """p, f: the scene in metres. color: sRGB and a mark per face, 1 for a lit
    window, 2 for a lens. axis: the building's u axis."""
    def __init__(self, p, f, color, axis):
        wp = self.wp = _warp()
        wp.config.quiet = True
        wp.init()
        self.device = wp.get_device('cuda:0')
        k = self.k = _kernels(wp)
        suns, sky, window, self.gain, lut, bounces = keys()
        self.axis = np.float32(axis)
        with wp.ScopedDevice(self.device):
            self.points, self.faces = wp.array(p.astype('f4'), dtype=wp.vec3), wp.array(f.astype('i4').ravel(), dtype=wp.int32)
            self.mesh = wp.Mesh(self.points, self.faces, bvh_constructor='cubql')
            s = self.scene = k['Scene']()
            s.mesh, s.bounces, s.groups, s.cached = self.mesh.id, bounces, 0, 0
            s.color, s.lut = wp.array(color.astype('u1'), dtype=wp.vec4ub), wp.array(lut, dtype=wp.float32)
            for i in range(3):
                setattr(s, f'sun{i}', wp.vec3(*map(float, suns[i])))
                setattr(s, f'sky{i}', wp.vec3(*map(float, sky[i])))
            s.window = wp.vec3(*map(float, window))
        self.sky = sky

    def lamps(self, e, lo, hi, cell=1.):
        wp, s = self.wp, self.scene
        self.emitters = e
        with wp.ScopedDevice(self.device):
            for name in ('centre', 'axis', 'corner', 'right', 'down', 'normal'):
                setattr(s, name, wp.array(getattr(e, name), dtype=wp.vec3))
            for name in ('radius', 'flux', 'beam', 'share'):
                setattr(s, name, wp.array(getattr(e, name), dtype=wp.float32))
            for name in ('start', 'count'):
                setattr(s, name, wp.array(getattr(e, name), dtype=wp.int32))
            size = np.maximum(1, np.ceil((np.asarray(hi)-lo)/cell)).astype(int)
            count = int(np.prod(size))
            s.low, s.cell, s.size, s.groups = wp.vec3(*map(float, lo)), float(cell), wp.vec3i(*map(int, size)), len(e.flux)
            seen, choice = wp.zeros((count, len(e.flux)), dtype=wp.uint8), wp.zeros((count, len(e.flux)), dtype=wp.float32)
            wp.launch(self.k['survey'], dim=count, inputs=[s, 3, 12], outputs=[seen, choice])
            s.seen, s.choice = seen, choice
        wp.synchronize_device(self.device)

    def _rest(self):
        # The card is shared with browsers, which cannot draw at all while one
        # long kernel follows another. Wait for the work and leave a gap.
        self.wp.synchronize_device(self.device)
        now = time.perf_counter()
        time.sleep(min(.25, (1.5 if self.shared() else .1)*(now-self.rested)))
        self.rested = time.perf_counter()

    rested = 0

    @staticmethod
    def shared():
        """BAKE_YIELD lists patterns, by semicolon, of what other programs leave
        on disk while they draw. They get 8 seconds of every 24: somebody draws
        almost always, and a bake that steps aside for all of it never ends."""
        return time.monotonic() % 24 < 8 and any(glob.glob(p) for p in os.environ.get('BAKE_YIELD', '').split(';') if p)

    def _frames(self, frame):
        # The first row carries the building's u axis for the tilt.
        wp = self.wp
        rows = np.concatenate((np.zeros((1, 6, 3), 'f4'), np.asarray(frame, 'f4')))
        rows[0, 0] = self.axis
        return wp.array(rows, dtype=wp.vec3, device=self.device)

    def light(self, frame, chart, texel, mask, samples, direct=None, seed=1, block=1 << 15):
        """CHANNELS columns per receiver, and the variance of the four
        brightnesses. Channels of the day are scaled as in atlas_trace.py."""
        wp, k = self.wp, self.k
        direct = samples if direct is None else direct
        each = min(samples, 32)
        turns = max(1, samples//each)
        share = max(1, direct//turns)
        frames = self._frames(frame)
        out, noise = np.zeros((len(chart), CHANNELS), 'f4'), np.zeros((len(chart), 4), 'f4')
        first = 0
        while first < len(chart):
            part = slice(first, first+(block >> 3 if self.shared() else block))
            n = len(chart[part])
            with wp.ScopedDevice(self.device):
                c = wp.array(np.asarray(chart[part], 'i4')+1, dtype=wp.int32)
                t, m = wp.array(np.asarray(texel[part], 'f4'), dtype=wp.vec2), wp.array(np.asarray(mask[part], 'i4'), dtype=wp.int32)
                total, square = wp.zeros((n, CHANNELS), dtype=wp.float32), wp.zeros((n, 4), dtype=wp.float32)
                one = wp.empty((n, CHANNELS), dtype=wp.float32)
                for turn in range(turns):
                    one.zero_()
                    wp.launch(k['receive'], dim=n, inputs=[self.scene, frames, c, t, m, seed*1000003+first % 999983, turn, turns, each, share], outputs=[one])
                    wp.launch(k['gather'], dim=n, inputs=[one], outputs=[total, square])
                    self._rest()
                out[part], noise[part] = total.numpy()/turns, square.numpy()/turns
            first += n
        grey = np.stack([out[:, 1+3*i:4+3*i] @ LUMA for i in range(4)], 1)
        noise = np.maximum(noise-grey**2, 0)/max(1, turns-1)
        return _scaled(self.gain, out, noise)

    def buried(self, frame, chart, texel, mask, cover=.02, share=.95, rays=24, block=1 << 17):
        wp = self.wp
        frames = self._frames(frame)
        result = np.zeros(len(chart), 'i4')
        for first in range(0, len(chart), block):
            part = slice(first, first+block)
            with wp.ScopedDevice(self.device):
                got = wp.zeros(len(chart[part]), dtype=wp.int32)
                wp.launch(self.k['buried'], dim=len(got), inputs=[
                    self.scene, frames, wp.array(np.asarray(chart[part], 'i4')+1, dtype=wp.int32), wp.array(np.asarray(texel[part], 'f4'), dtype=wp.vec2),
                    wp.array(np.asarray(mask[part], 'i4'), dtype=wp.int32), float(cover), float(share), int(rays)], outputs=[got])
                result[part] = got.numpy()
        return result

    def calm(self, slot, at, chart, step, light, noise, levels=4, soft=2):
        """Average the noise of each chart, never across what noise cannot explain.
        On the slope of a wide shadow that left ragged clouds. What comes in through
        the windows has no edges in the open, so its last passes ask no questions.

        slot: number of the texel at each place of the pages, one above the
        other, at: the place of each texel. How far the filter reaches follows
        the distance to the next surface, the scale on which indirect light
        changes: nothing beside a table leg, half a metre in the open.
        """
        wp, k = self.wp, self.k
        n = len(at)
        with wp.ScopedDevice(self.device):
            slot, at, chart = wp.array(slot.astype('i4'), dtype=wp.int32), wp.array(at.astype('i4'), dtype=wp.vec2i), wp.array(chart.astype('i4'), dtype=wp.int32)
            room = wp.array((.35/np.maximum(light[:, SPREAD], 1e-3)/step).astype('f4'), dtype=wp.float32)
            a, v = wp.empty((n, CHANNELS), dtype=wp.float32), wp.array(noise, dtype=wp.float32)
            wp.launch(k['tame'], dim=n, inputs=[slot, at, chart, wp.array(light, dtype=wp.float32)], outputs=[a])
            for _ in range(3):
                w = wp.zeros_like(v)
                wp.launch(k['soften'], dim=n, inputs=[slot, at, chart, v], outputs=[w])
                v = w
            for level in range(levels+soft):
                b, w = wp.zeros_like(a), wp.zeros_like(v)
                wp.launch(k['calm'], dim=n, inputs=[slot, at, chart, room, 1 << level % levels, int(level >= levels), a, v], outputs=[b, w])
                a, v = b, w
            out = a.numpy()
        out[:, SPREAD:] = light[:, SPREAD:]
        return out

    def cache(self, first, side, start, count, glow, frame, box, pages):
        """What the faces of the room would give off if they were white, in the
        units of transport.py. The tracer knows their colours.

        side, start, count per face of the room, the faces from number first on.
        glow: n x 4 x 3 for those with count 0. frame, box: of the charts, box
        is the place of the first texel, the pages one above the other, and the
        size. pages: height x width x 4 x 3."""
        wp, s = self.wp, self.scene
        right, down = frame[:, 1], frame[:, 2]
        cell = np.stack((frame[:, 0], right/(right**2).sum(1, keepdims=True), down/(down**2).sum(1, keepdims=True)), 1)
        with wp.ScopedDevice(self.device):
            s.side, s.start_of, s.count_of = (wp.array(np.asarray(q, 'i4'), dtype=wp.int32) for q in (side, start, count))
            s.glow, s.cell_at = wp.array(glow.astype('f4'), dtype=wp.vec3), wp.array(cell.astype('f4'), dtype=wp.vec3)
            s.cell_box, s.pages = wp.array(np.asarray(box, 'i4'), dtype=wp.vec4i), wp.array(pages.astype('f2'), dtype=wp.vec3h)
            s.first, s.cached = int(first), 1

    def look(self, p, n, eyes, block=1 << 15):
        wp = self.wp
        out = np.empty((len(p), 2), 'f4')
        with wp.ScopedDevice(self.device):
            e = wp.array(np.asarray(eyes, 'f4'), dtype=wp.vec3)
            for i in range(0, len(p), block):
                got = wp.empty(len(p[i:i+block]), dtype=wp.vec2)
                wp.launch(self.k['look'], dim=len(got), inputs=[self.scene, wp.array(np.asarray(p[i:i+block], 'f4'), dtype=wp.vec3),
                                                                wp.array(np.asarray(n[i:i+block], 'f4'), dtype=wp.vec3), e], outputs=[got])
                out[i:i+block] = got.numpy()
        return out

    def hit(self, p, d, far=1e6, block=1 << 22):
        """Distance, face and barycentric weights of corners 0 and 1."""
        wp = self.wp
        t, face = np.empty((len(p), 3), 'f4'), np.empty(len(p), 'i4')
        with wp.ScopedDevice(self.device):
            for i in range(0, len(p), block):
                n = len(p[i:i+block])
                a, b = wp.empty(n, dtype=wp.vec3), wp.empty(n, dtype=wp.int32)
                wp.launch(self.k['first_hit'], dim=n, inputs=[self.scene, wp.array(np.asarray(p[i:i+block], 'f4'), dtype=wp.vec3),
                                                              wp.array(np.asarray(d[i:i+block], 'f4'), dtype=wp.vec3), float(far)], outputs=[a, b])
                t[i:i+block], face[i:i+block] = a.numpy(), b.numpy()
        return t[:, 0], face, t[:, 1:]

    def panorama(self, eye, u, v, wide, high, samples, seed):
        wp = self.wp
        with wp.ScopedDevice(self.device):
            out = wp.zeros((wide*high, 15), dtype=wp.float32)
            turns = max(1, samples//32)
            for turn in range(turns):
                wp.launch(self.k['panorama'], dim=wide*high, inputs=[self.scene, wp.vec3(*map(float, eye)), wp.vec3(*map(float, u)), wp.vec3(*map(float, v)),
                                                                     wide, high, seed*1009+turn, 32], outputs=[out])
                if turn % 2:
                    self._rest()
            return out.numpy()/turns

    def memory(self):
        return self.wp.get_mempool_used_mem_high(self.device)/2**20

    def close(self):
        self.mesh = self.scene = None


# Processor ------------------------------------------------------------------------
def _dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def _unit(v):
    return v/np.maximum(np.sqrt(_dot(v, v)), 1e-9)[..., None]


def _reach(p):
    return .00035+5e-7*np.abs(p).max(-1)


class CpuTracer:
    """The light of GpuTracer with Embree, step by step the same estimator. For
    computers without Warp, and to check the kernels against: some hundred times
    slower, so give it few samples."""
    def __init__(self, p, f, color, axis, workers=16):
        from embreex.mesh_construction import TriangleMesh
        from embreex.rtcore_scene import EmbreeScene
        p, f = np.ascontiguousarray(p, 'f4'), np.ascontiguousarray(f, 'i4')
        self.world = EmbreeScene()
        self.mesh = TriangleMesh(self.world, p, f)
        # Embree builds the tree at the first ray, before the threads start.
        self.world.run(np.float32([[0, 900, 0]]), np.float32([[0, -1, 0]]))
        suns, sky, window, self.gain, self.lut, self.bounces = keys()
        self.suns, self.sky, self.window = np.reshape(suns, (3, 3)).astype('f4'), sky, window
        self.normal = _unit(np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]]))
        self.color, self.axis, self.workers = color, np.float32(axis), workers
        self.emitters, self.stored = None, None

    def lamps(self, e, lo, hi, cell=1.):
        self.emitters = e if len(e.flux) else None
        owner = np.repeat(np.arange(len(e.count)), e.count)
        self.shares = owner+e.share[:len(owner)].astype('f8')

    def cache(self, first, side, start, count, glow, frame, box, pages):
        right, down = frame[:, 1], frame[:, 2]
        self.stored = first, side, start, count, glow, frame[:, 0], right/_dot(right, right)[:, None], down/_dot(down, down)[:, None], box, pages

    def _run(self, work, count, block):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(self.workers) as pool:
            for _ in pool.map(lambda first: work(slice(first, min(count, first+block))), range(0, count, block)):
                pass

    def _hit(self, p, d, far=1e6):
        hit = self.world.run(np.ascontiguousarray(p, 'f4'), np.ascontiguousarray(d, 'f4'), dists=np.full(len(p), far, 'f4'), output=1)
        return hit['primID'], np.where(hit['primID'] < 0, 1e6, hit['tfar']), np.stack((1-hit['u']-hit['v'], hit['u']), 1)

    def _free(self, p, d, far):
        d = np.ascontiguousarray(np.broadcast_to(d, p.shape), 'f4')
        return self.world.run(np.ascontiguousarray(p, 'f4'), d, dists=np.broadcast_to(np.float32(far), len(p)).copy(), query='OCCLUDED') < 0

    def _strength(self, p, n):
        """Every lamp at every point without anything in between, roughly."""
        e = self.emitters
        d = e.centre-p[:, None]
        d2 = np.maximum(_dot(d, d), 1e-6)
        size = np.sqrt(d2)
        value = e.flux*np.clip((np.einsum('ni,ngi->ng', n, d)+e.radius)/size, 0, 1)/np.maximum(d2, e.radius**2+.0025)
        down = np.clip((e.radius-np.einsum('gi,ngi->ng', e.axis, d))/size, 0, 1)
        aimed = np.where(down > 0, (e.beam+1)*.159*np.maximum(down**e.beam, .02), 0)
        return value*np.where(_dot(e.axis, e.axis) > .5, aimed, .12)

    def _ray_to(self, g, p, n, r):
        """A point on lamp g: direction, distance, and its light if it is free."""
        e, r = self.emitters, r.astype('f8')
        z, a = 2*r[0]-1, 2*np.pi*r[1]
        ring = np.sqrt(np.maximum(0, 1-z*z))
        ball = e.centre[g]+e.radius[g][:, None]*np.stack((ring*np.cos(a), z, ring*np.sin(a)), 1)
        i = np.minimum(np.searchsorted(self.shares, g+r[0]), max(0, len(self.shares)-1))
        a = np.sqrt(r[1])
        lens = e.corner[i]+e.right[i]*(a*(1-r[2]))[:, None]+e.down[i]*(a*r[2])[:, None]+.003*e.normal[i]
        bare = e.count[g] == 0
        to = np.where(bare[:, None], ball, lens)-p
        size = np.sqrt(_dot(to, to))
        to = to/np.maximum(size, 1e-6)[:, None]
        out, k = np.maximum(0, -_dot(e.normal[i], to)), e.beam[g]
        light = np.where(bare, (.3+.7*np.maximum(0, to[:, 1]))/5.97, (k+1)*out**k*(out > 0)/(2*np.pi))
        return to, size, e.flux[g]*light*np.maximum(0, _dot(n, to))/np.maximum(size*size, .0025)

    def _one_lamp(self, p, n, rng):
        out = np.zeros(len(p), 'f4')
        if self.emitters is None or not len(p):
            return out
        total = np.cumsum(self._strength(p, n), 1, dtype='f8')
        x = rng.random(len(p))*total[:, -1]
        g = np.minimum((total < x[:, None]).sum(1), total.shape[1]-1)
        row = np.arange(len(p))
        chance = total[row, g]-np.where(g > 0, total[row, g-1], 0)
        to, size, gain = self._ray_to(g, p, n, rng.random((3, len(p))))
        use = np.flatnonzero((gain > 0) & (chance > 0))
        use = use[self._free(p[use], to[use], size[use]-.006)]
        out[use] = gain[use]*total[use, -1]/chance[use]
        return out

    def _given(self, face, side, at):
        """What faces give off according to cache(), and where it is known."""
        first, sides, start, count, glow, corner, right, down, box, pages = self.stored
        known, out = np.zeros(len(face), bool), np.zeros((len(face), 4, 3), 'f4')
        ids = np.flatnonzero(face >= first)
        ids = ids[sides[face[ids]-first]*side[ids] > 0]
        j = face[ids]-first
        lone = count[j] == 0
        known[ids[lone]], out[ids[lone]] = True, glow[j[lone]]
        ids, j = ids[~lone], j[~lone]
        i = 0
        while len(ids):
            c = start[j]+i
            d = at[ids]-corner[c]
            x, y = _dot(d, right[c]), _dot(d, down[c])
            ok = (x > -.02) & (y > -.02) & (x < box[c, 2]+.02) & (y < box[c, 3]+.02)
            x, y = (np.clip(q[ok].astype(int), 0, box[c[ok], 2+k]-1)+box[c[ok], k] for k, q in enumerate((x, y)))
            known[ids[ok]], out[ids[ok]] = True, pages[y, x]
            i += 1
            left = ~ok & (count[j] > i)
            ids, j = ids[left], j[left]
        return known, out

    def _follow(self, p, ray, first, rng):
        """follow() above for many paths: sun to night, lamps, distance and face
        of the first ray, and which left upwards, 1, or fell below the ground, -1."""
        day, lamp = np.zeros((len(p), 3, 3), 'f4'), np.zeros((len(p), 3), 'f4')
        dist, seen, up = np.full(len(p), 1e6, 'f4'), np.full(len(p), -1), np.zeros(len(p), 'i1')
        ids, through = np.arange(len(p)), np.ones((len(p), 3), 'f4')
        for depth in range(self.bounces+1):
            face, t, _ = self._hit(p, ray)
            hit = (face >= 0) & (t < max(first, FAR))
            if depth:
                sky = (face < 0) & (ray[:, 1] > 0)
                day[ids[sky]] += through[sky, None]*self.sky
            else:
                up[~hit] = np.sign(ray[~hit, 1])*((ray[~hit, 1] > 0) | (ray[~hit, 1] < BELOW))
                dist[hit], seen[hit] = t[hit], face[hit]
            ids, through, p, ray, face, t = (q[hit] for q in (ids, through, p, ray, face, t))
            color, normal = self.color[face], self.normal[face]
            facing, at = _dot(normal, ray), p+ray*t[:, None]
            if self.stored:
                known, light = self._given(face, -np.sign(facing), at)
                light = light[known]*(through[known]*self.lut[color[known, :3]])[:, None]
                day[ids[known]] += light[:, :3]
                lamp[ids[known]] += light[:, 3]
                ids, through, color, normal, facing, at, ray, t = (q[~known] for q in (ids, through, color, normal, facing, at, ray, t))
            lit = color[:, 3] == 1
            glow = (.34+.66*np.minimum(abs(facing[lit])*1.55, 1))*(1-.52*abs(normal[lit, 1]))
            day[ids[lit], 2] += through[lit]*self.window*glow[:, None]
            if depth == self.bounces or not len(ids):
                break
            through = through*self.lut[color[:, :3]]
            normal = np.where(facing[:, None] > 0, -normal, normal)
            p = at+normal*np.minimum(_reach(at), t*.15)[:, None]
            for k, sun in enumerate(self.suns):
                cos = normal @ sun
                free = np.flatnonzero(cos > 0)
                free = free[self._free(p[free], sun, 1e6)]
                day[ids[free], k] += through[free]*cos[free, None]
            lamp[ids] += through*self._one_lamp(p, normal, rng)[:, None]
            keep = np.clip(through.max(1), .3, .95)
            stay = rng.random(len(ids)) < keep
            ids, p, normal, through = ids[stay], p[stay], normal[stay], through[stay]/keep[stay, None]
            z, a = 2*rng.random(len(ids))-1, 2*np.pi*rng.random(len(ids))
            ring = np.sqrt(np.maximum(0, 1-z*z))
            ray = _unit(normal*1.00001+np.stack((np.cos(a)*ring, z, np.sin(a)*ring), 1)).astype('f4')
        return day, lamp, dist, seen, up

    def _open(self, mask):
        """The open points of each texel, those first, and how many."""
        open = (np.asarray(mask)[:, None] >> np.arange(16)) & 1
        return np.argsort(1-open, axis=1, kind='stable'), open.sum(1)

    def _points(self, frame, chart, texel, spot):
        """Place of one of the 16 points of each texel, lifted off the face."""
        f = frame[chart]
        n = _unit(f[:, 3]+f[:, 4]*(texel[:, :1]+.5)+f[:, 5]*(texel[:, 1:]+.5))
        q = texel+np.stack(((spot & 3)+.5, (spot >> 2)+.5), 1)*.25
        p = f[:, 0]+f[:, 1]*q[:, :1]+f[:, 2]*q[:, 1:]
        return p+n*(.001+_reach(p))[:, None], n

    def light(self, frame, chart, texel, mask, samples, direct=None, seed=1):
        frame, chart, texel, mask = np.asarray(frame, 'f4'), np.asarray(chart), np.asarray(texel, 'f4'), np.asarray(mask)
        direct = samples if direct is None else direct
        out, noise = np.zeros((len(chart), CHANNELS), 'f4'), np.zeros((len(chart), 4), 'f4')

        def work(part):
            rng = np.random.default_rng([seed, part.start])
            order, count = self._open(mask[part])
            rows = np.flatnonzero(count)
            m = len(rows)
            if not m:
                return
            c, uv = chart[part][rows], texel[part][rows]
            order, count, shift, spin = order[rows], count[rows], rng.integers(0, 16, m), rng.random(m)*2*np.pi

            def spots(number, k):
                return self._points(frame, c[k], uv[k], order[k, (number+shift[k]) % count[k]])
            k = np.repeat(np.arange(m), samples)
            i = np.tile(np.arange(samples), m)
            p, n = spots(i, k)
            t1 = np.where(abs(n[:, 1:2]) > .7, self.axis-n*(n @ self.axis)[:, None], np.stack((n[:, 2], 0*n[:, 0], -n[:, 0]), 1))
            t1 = _unit(t1)
            t2 = np.cross(n, t1)
            r2, a = (i+rng.random(len(k)))/samples, i*2.39996323+spin[k]
            wn, w1, w2 = np.sqrt(1-r2), np.sqrt(r2)*np.cos(a), np.sqrt(r2)*np.sin(a)
            day, lamp, dist, seen, up = self._follow(p, (n*wn[:, None]+t1*w1[:, None]+t2*w2[:, None]).astype('f4'), FAR, rng)
            miss = seen < 0
            sums = np.zeros((len(k), CHANNELS), 'f4')
            sums[:, SKY], sums[:, SUN:LAMP], sums[:, LAMP:TILT] = miss & (up >= 0), day.reshape(-1, 9), lamp
            grey = np.column_stack((day @ LUMA, lamp @ LUMA))
            toward = grey+np.column_stack(((miss & (up > 0))[:, None]*(self.sky @ LUMA), 0*miss))
            steep = np.maximum(wn, STEEP)[:, None]
            sums[:, TILT:NEAR:2], sums[:, TILT+1:NEAR:2] = toward*w1[:, None]/steep, toward*w2[:, None]/steep
            sums[:, NEAR], sums[:, SPREAD] = np.maximum(0, 1-dist/CONTACT), 1/np.maximum(dist, .01)
            if not self.stored:
                cos = _dot(n, self.suns[i % 3])
                free = np.flatnonzero(cos > 0)
                free = free[self._free(p[free], self.suns[i[free] % 3], 1e6)]
                sums[free, LIT+i[free] % 3] = 3*cos[free]
            total = sums.reshape(m, samples, -1).mean(1)
            spread = grey.reshape(m, samples, 4).var(1)/samples
            if direct and self.emitters is not None:
                p, n = spots(0, np.arange(m))
                part_ = self._strength(p, n)
                run = np.cumsum(part_, 1, dtype='f8')
                pace = run[:, -1]/direct
                want = (np.arange(direct)+rng.random((m, 1)))*pace[:, None]
                g = np.minimum((run[:, None] < want[..., None]).sum(2), run.shape[1]-1).ravel()
                k, i = np.repeat(np.arange(m), direct), np.tile(np.arange(direct), m)
                p, n = spots(i, k)
                r = np.stack((rng.random(m)[k]+i*.61803399, rng.random(len(k)), rng.random(len(k)))) % 1
                to, size, gain = self._ray_to(g, p, n, r)
                chance = part_[k, g]
                use = np.flatnonzero((gain > 0) & (chance > 0))
                use = use[self._free(p[use], to[use], size[use]-.006)]
                got = np.zeros((len(k), 3), 'f4')
                got[use, 0] = gain[use]*pace[k[use]]/chance[use]
                tilt = got[:, 0]/np.maximum(_dot(n, to), STEEP)
                s1 = np.reshape(np.arange(m), (-1, 1))*samples
                got[:, 1], got[:, 2] = tilt*_dot(t1[s1[k, 0]], to), tilt*_dot(t2[s1[k, 0]], to)
                got = got.reshape(m, direct, 3)
                total[:, LAMP:TILT] += got[:, :, :1].sum(1)
                total[:, TILT+6:TILT+8] += got[:, :, 1:].sum(1)
                spread[:, 3] += got[:, :, 0].var(1)*direct
            out[part.start+rows], noise[part.start+rows] = total, spread
        self._run(work, len(chart), max(1, 32768//max(samples, 1)))
        return _scaled(self.gain, out, noise)

    def buried(self, frame, chart, texel, mask, cover=.02, share=.95, rays=24):
        frame, chart, texel, mask = np.asarray(frame, 'f4'), np.asarray(chart), np.asarray(texel, 'f4'), np.asarray(mask, 'i4')
        out = np.zeros(len(chart), 'i4')

        def work(part):
            rng = np.random.default_rng([11, part.start])
            k, bit = np.nonzero((mask[part][:, None] >> np.arange(16)) & 1)
            p, n = self._points(frame, chart[part][k], texel[part][k], bit)
            free = self._free(p, n, min(cover, .02))
            k, bit, p, n = k[free], bit[free], p[free], n[free]
            z, a = 2*(np.arange(rays)+rng.random((len(k), rays)))/rays-1, 2*np.pi*rng.random((len(k), rays))
            ring = np.sqrt(np.maximum(0, 1-z*z))
            d = _unit(n[:, None]*1.0001+np.stack((np.cos(a)*ring, z, np.sin(a)*ring), -1)).reshape(-1, 3)
            start = np.repeat(p, rays, 0)
            face, t, _ = self._hit(start, d, 6.)
            lost = (face < 0) & (d[:, 1] < BELOW)
            lost[lost] = self._free(start[lost], d[lost], FAR)
            inside = ((face >= 0) & (_dot(self.normal[face], d) > 0)).reshape(-1, rays).sum(1)
            shut = ((face >= 0) & (t < cover)).reshape(-1, rays).sum(1)
            good = (inside*10 < rays*7) & (shut < rays*share) & (lost.reshape(-1, rays).sum(1)*8 < rays)
            out[part] = np.bincount(k[good], 1 << bit[good], part.stop-part.start)
        self._run(work, len(chart), 1024)
        return out

    def calm(self, slot, at, chart, step, light, noise, levels=4, soft=2):
        room = .35/np.maximum(light[:, SPREAD], 1e-3)/step
        high, wide = slot.shape

        def beside(part, dx, dy):
            x, y = at[part, 0]+dx, at[part, 1]+dy
            ok = (x >= 0) & (y >= 0) & (x < wide) & (y < high)
            j = np.where(ok, slot[np.where(ok, y, 0), np.where(ok, x, 0)], -1)
            return np.where((j >= 0) & (chart[j] == chart[part]), j, -1)
        for _ in range(3):
            new = np.zeros_like(noise)

            def work(part):
                count = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        j = beside(part, dx, dy)
                        new[part] += noise[j]*(j >= 0)[:, None]
                        count = count+(j >= 0)
                new[part] /= count[:, None]
            self._run(work, len(at), 1 << 15)
            noise = new
        # Which brightness decides over which channel
        guide = np.r_[0, np.repeat(np.arange(4), 3), np.repeat(np.arange(4), 2), 3]
        grey, light = np.stack([light[:, 1+3*k:4+3*k] @ LUMA for k in range(4)], 1), light.copy()

        def tame(part):
            top, count = np.zeros((part.stop-part.start, 4), 'f4'), 0
            for dx, dy in ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)):
                j = beside(part, dx, dy)
                top = np.maximum(top, grey[j]*(j >= 0)[:, None])
                count = count+(j >= 0)
            scale = np.where((grey[part] > top) & (count[:, None] > 2), top/np.maximum(grey[part], 1e-12), 1)
            light[part, SUN:NEAR] *= scale[:, guide[SUN:NEAR]]
        self._run(tame, len(at), 1 << 15)
        for level in range(levels+soft):
            hop, grey = 1 << level % levels, np.stack([light[:, 1+3*k:4+3*k] @ LUMA for k in range(4)], 1)
            new, left = light.copy(), np.zeros_like(noise)

            def work(part):
                weight, total = np.zeros((part.stop-part.start, 4), 'f4'), np.zeros((part.stop-part.start, SPREAD), 'f4')
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        w = np.exp(-.45*(dx*dx+dy*dy))
                        if dx or dy:
                            j = beside(part, dx*hop, dy*hop)
                            near = w*np.minimum(1, np.minimum(room[part], room[j])/hop)*(j >= 0)
                            gap = (grey[j]-grey[part])/(3*np.sqrt(noise[part]+noise[j])+.004*grey[part]+1e-9)
                            w = near[:, None]*(np.exp(-gap*gap) if level < levels else np.float32([1, 1, 1, 0]))
                        else:
                            j, w = np.arange(part.start, part.stop), np.full_like(weight, w)
                        weight += w
                        left[part] += w*w*noise[j]
                        total += w[:, guide]*light[j, :SPREAD]
                new[part, :SPREAD] = total/weight[:, guide]
                left[part] /= weight**2
            self._run(work, len(at), 1 << 15)
            light, noise = new, left
        return light

    def look(self, p, n, eyes):
        p, n, eyes = np.asarray(p, 'f4'), np.asarray(n, 'f4'), np.asarray(eyes, 'f4')
        out = np.full((len(p), 2), 1e6, 'f4')

        def work(part):
            q, m = p[part], n[part]
            to = eyes-q[:, None]
            size = np.sqrt(_dot(to, to))
            side = np.einsum('ni,nei->ne', m, to)/np.maximum(size, 1e-5)
            for k, sign in enumerate((1, -1)):
                left = np.arange(len(q))
                order = np.argsort(np.where(side*sign > .02, size, np.inf), axis=1)
                # The nearest eyes first, few points need the others.
                for i in range(0, order.shape[1], 8):
                    e = order[left, i:i+8]
                    row, col = np.nonzero(np.take_along_axis(side[left]*sign, e, 1) > .02)
                    if not len(row):
                        break
                    a, b = left[row], e[row, col]
                    free = self._free(q[a]+m[a]*(.002*sign), to[a, b]/size[a, b][:, None], size[a, b])
                    np.minimum.at(out[part, k], a[free], size[a, b][free])
                    left = left[out[part, k][left] > 1e5]
        self._run(work, len(p), 2048)
        return out

    def hit(self, p, d, far=1e6):
        """Distance, face and barycentric weights of corners 0 and 1."""
        face, t, w = np.empty(len(p), 'i4'), np.empty(len(p), 'f4'), np.empty((len(p), 2), 'f4')

        def work(part):
            face[part], t[part], w[part] = self._hit(p[part], d[part], far)
        self._run(work, len(p), 1 << 16)
        return t, face, w

    def panorama(self, eye, u, v, wide, high, samples, seed):
        out = np.zeros((wide*high, 15), 'f4')

        def work(part):
            rng = np.random.default_rng([seed, part.start])
            i = np.repeat(np.arange(part.start, part.stop), samples)
            a, t = ((i % wide+rng.random(len(i)))/wide-.5)*2*np.pi, ((i//wide+rng.random(len(i)))/high-.5)*np.pi
            d = (u*np.cos(a)[:, None]+v*np.sin(a)[:, None])*np.cos(t)[:, None]+np.array([0, 1, 0])*np.sin(t)[:, None]
            day, lamp, _, seen, _ = self._follow(np.repeat(np.float32([eye]), len(i), 0), d.astype('f4'), 400., rng)
            miss = seen < 0
            lens = ~miss & (self.color[seen, 3] == 2)
            got = np.column_stack((day.reshape(-1, 9), lamp))*~(miss | lens)[:, None]
            bright = lens*(self.lut[self.color[seen, :3]] @ np.float32([.2126, .7152, .0722]))
            got = np.column_stack((got, bright, miss & (d[:, 1] > -.02), miss & (d[:, 1] <= -.02)))
            out[part] = got.reshape(-1, samples, 15).mean(1)
        self._run(work, wide*high, max(1, 16384//samples))
        return out

    def memory(self):
        return 0

    def close(self):
        self.world = self.mesh = None
