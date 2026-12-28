"""The path tracer of the campus light on the graphics card (NVIDIA Warp).

The estimator of transport.py step by step, with other random numbers. All constants (sky,
window light, sun directions, gains) come from the modules of the site, never from copies.
GpuTracer.sample() stands in for atlas_trace.AtlasTracer, GpuTracer.trace() for
transport.DiffuseTransport.trace(), GpuTracer.seat() moves receivers that lie just below
another surface. bake15_scene.py makes the scene.
"""
import operator
import os
from pathlib import Path
import sys
import threading

import numpy as np
import warp as wp

sys.dont_write_bytecode = True
import bounce as b                          # of the site, bake15_scene.modules() has set the path
from transport import DiffuseTransport

FAR = 115.0

# BVH2 traversal over bvh.cpp's nodes: four float4 per node (x, y, z bounds of both children, then
# the two child codes) and three float4 per triangle in leaf order (corner, edge, edge). The packed
# colours sit in the unused w lanes. Moeller-Trumbore, two sided, t >= 0, like Embree's default kernel.
# bvh.cpp limits the tree depth to about 44 levels, below the 64 stack entries.
_WALK = """
    const wp::vec4* N = nodes.data; const wp::vec4* T = tris.data;
    const float tiny = 1e-20f;
    const float ix = 1.f/(fabsf(d[0])>tiny?d[0]:copysignf(tiny,d[0]));
    const float iy = 1.f/(fabsf(d[1])>tiny?d[1]:copysignf(tiny,d[1]));
    const float iz = 1.f/(fabsf(d[2])>tiny?d[2]:copysignf(tiny,d[2]));
    int stack[64]; float entry[64]; int sp = 0, node = 0, best = -1; float t = limit;
    for (;;) {
        while (node >= 0) {
            const float4 a = *(const float4*)(N+4*node), b = *(const float4*)(N+4*node+1), c = *(const float4*)(N+4*node+2);
            const int2 kids = *(const int2*)(N+4*node+3);
            const float ax0=(a.x-o[0])*ix, ax1=(a.y-o[0])*ix, ay0=(b.x-o[1])*iy, ay1=(b.y-o[1])*iy, az0=(c.x-o[2])*iz, az1=(c.y-o[2])*iz;
            const float bx0=(a.z-o[0])*ix, bx1=(a.w-o[0])*ix, by0=(b.z-o[1])*iy, by1=(b.w-o[1])*iy, bz0=(c.z-o[2])*iz, bz1=(c.w-o[2])*iz;
            const float n0=fmaxf(fmaxf(fminf(ax0,ax1),fminf(ay0,ay1)),fmaxf(fminf(az0,az1),0.f));
            const float f0=fminf(fminf(fmaxf(ax0,ax1),fmaxf(ay0,ay1)),fminf(fmaxf(az0,az1),t))*1.0000004f;
            const float n1=fmaxf(fmaxf(fminf(bx0,bx1),fminf(by0,by1)),fmaxf(fminf(bz0,bz1),0.f));
            const float f1=fminf(fminf(fmaxf(bx0,bx1),fmaxf(by0,by1)),fminf(fmaxf(bz0,bz1),t))*1.0000004f;
            const bool h0 = n0<=f0, h1 = n1<=f1;
            if (h0 && h1) {
                const bool swap = n1 < n0;
                stack[sp] = swap ? kids.x : kids.y; entry[sp++] = swap ? n0 : n1;
                node = swap ? kids.y : kids.x;
            } else if (h0) node = kids.x;
            else if (h1) node = kids.y;
            else {
                do { if (!sp) goto done; node = stack[--sp]; } while (entry[sp] > t);
            }
        }
        {
            const int code = ~node, first = code>>3, last = first+(code&7);
            for (int i = first; i <= last; i++) {
                const float4 v = *(const float4*)(T+3*i), e = *(const float4*)(T+3*i+1), g = *(const float4*)(T+3*i+2);
                const float px=d[1]*g.z-d[2]*g.y, py=d[2]*g.x-d[0]*g.z, pz=d[0]*g.y-d[1]*g.x;
                const float det=e.x*px+e.y*py+e.z*pz, inv=1.f/det;
                const float sx=o[0]-v.x, sy=o[1]-v.y, sz=o[2]-v.z;
                const float u=(sx*px+sy*py+sz*pz)*inv;
                if (!(u>=0.f && u<=1.f)) continue;
                const float qx=sy*e.z-sz*e.y, qy=sz*e.x-sx*e.z, qz=sx*e.y-sy*e.x;
                const float w=(d[0]*qx+d[1]*qy+d[2]*qz)*inv;
                if (!(w>=0.f && u+w<=1.f)) continue;
                const float h=(g.x*qx+g.y*qy+g.z*qz)*inv;
                if (h>=0.f && h<t) { HIT }
            }
        }
        do { if (!sp) goto done; node = stack[--sp]; } while (entry[sp] > t);
    }
    done:
"""


@wp.func_native(_WALK.replace('HIT', 't = h; best = i;') + 'return wp::vec_t<2,int>(__float_as_int(t), best);')
def closest(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), o: wp.vec3, d: wp.vec3, limit: wp.float32) -> wp.vec2i:
    ...


@wp.func_native(_WALK.replace('HIT', 'return true;') + 'return false;')
def blocked(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), o: wp.vec3, d: wp.vec3, limit: wp.float32) -> wp.bool:
    ...


@wp.struct
class Light:
    sun0: wp.vec3
    sun1: wp.vec3
    sun2: wp.vec3
    sky0: wp.vec3
    sky1: wp.vec3
    sky2: wp.vec3
    window: wp.vec3


@wp.func
def unpack(c: wp.uint32):
    return wp.vec3(float(c & wp.uint32(255)), float((c >> wp.uint32(8)) & wp.uint32(255)),
                   float((c >> wp.uint32(16)) & wp.uint32(255)))


@wp.func
def largest(v: wp.vec3):
    return wp.max(v[0], wp.max(v[1], v[2]))


@wp.func
def reach(p: wp.vec3):
    return wp.max(wp.abs(p[0]), wp.max(wp.abs(p[1]), wp.abs(p[2])))


@wp.kernel(enable_backward=False)
def trace_texels(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), xyz: wp.array(dtype=wp.vec3), normals: wp.array(dtype=wp.vec3),
                 lut: wp.array(dtype=wp.float32),
                 light: Light, seed: wp.int32, samples: wp.int32, bounces: wp.int32,
                 out: wp.array2d(dtype=wp.float32)):
    tid = wp.tid()
    rng = wp.rand_init(seed, tid)
    n = wp.normalize(normals[tid])
    origin = xyz[tid] + n * (0.001 + 5.0e-7 * reach(xyz[tid]))
    # Duff et al. basis, stratified cosine disk, one rotation per texel (atlas_trace._directions).
    sign = 1.0
    if n[2] < 0.0:
        sign = -1.0
    a = -1.0 / (sign + n[2])
    bxy = n[0] * n[1] * a
    tangent = wp.vec3(1.0 + sign * n[0] * n[0] * a, sign * bxy, -sign * n[0])
    bitangent = wp.vec3(bxy, sign + n[1] * n[1] * a, -n[1])
    spin = wp.randf(rng) * 6.2831853

    open_sky = float(0.0)
    e0 = wp.vec3(0.0, 0.0, 0.0)
    e1 = wp.vec3(0.0, 0.0, 0.0)
    e2 = wp.vec3(0.0, 0.0, 0.0)
    # One loop over path segments: a finished path starts the next sample at once,
    # so neighbouring GPU lanes do not wait for the longest path of every sample.
    s = int(0)
    depth = int(0)
    p = wp.vec3(0.0, 0.0, 0.0)
    ray = wp.vec3(0.0, 1.0, 0.0)
    through = wp.vec3(1.0, 1.0, 1.0)
    while s < samples:
        if depth == 0:
            r2 = (float(s) + wp.randf(rng)) / float(samples)
            theta = float(s) * 2.39996323 + spin
            r = wp.sqrt(r2)
            ray = n * wp.sqrt(wp.max(0.0, 1.0 - r2)) + tangent * (r * wp.cos(theta)) + bitangent * (r * wp.sin(theta))
            p = origin
            through = wp.vec3(1.0, 1.0, 1.0)
        # Beyond FAR only a true escape above the horizon matters, and only after a bounce.
        limit = FAR
        if depth > 0 and ray[1] > 0.0:
            limit = 1.0e6
        q = closest(nodes, tris, p, ray, limit)
        t = wp.cast(q[0], wp.float32)
        slot = q[1]
        alive = slot >= 0 and t < FAR
        if not alive:
            if depth == 0:
                open_sky += 1.0
            elif slot < 0 and ray[1] > 0.0:
                e0 += wp.cw_mul(through, light.sky0)
                e1 += wp.cw_mul(through, light.sky1)
                e2 += wp.cw_mul(through, light.sky2)
        else:
            corner = tris[3 * slot]
            edge = tris[3 * slot + 1]
            side = tris[3 * slot + 2]
            rgb = wp.cast(corner[3], wp.uint32)
            leaf = wp.cast(edge[3], wp.uint32)
            normal = wp.normalize(wp.cross(wp.vec3(edge[0], edge[1], edge[2]), wp.vec3(side[0], side[1], side[2])))
            facing = wp.dot(normal, ray)
            if (rgb & wp.uint32(1 << 24)) != wp.uint32(0):
                # A lit room behind glazing, night only (transport.py window_radiance).
                gain = (0.34 + 0.66 * wp.min(wp.abs(facing) * 1.55, 1.0)) * (1.0 - 0.52 * wp.abs(normal[1]))
                e2 += wp.cw_mul(through, light.window) * gain
            if depth == bounces:
                alive = False
        if alive:
            albedo = wp.vec3(lut[int(rgb & wp.uint32(255))], lut[int((rgb >> wp.uint32(8)) & wp.uint32(255))],
                             lut[int((rgb >> wp.uint32(16)) & wp.uint32(255))])
            thin = leaf != wp.uint32(0)
            trans = wp.vec3(0.0, 0.0, 0.0)
            if thin:
                trans = wp.cw_mul(wp.min(unpack(leaf) / 255.0, wp.vec3(1.0, 1.0, 1.0) - albedo), through)
            through = wp.cw_mul(through, albedo)
            if facing > 0.0:
                normal = -normal
            hit = p + ray * t
            offset = normal * wp.min(0.00035 + 5.0e-7 * reach(hit), t * 0.15)
            front = hit + offset
            behind = hit - offset
            for k in range(3):
                sun = light.sun0
                if k == 1:
                    sun = light.sun1
                elif k == 2:
                    sun = light.sun2
                cos = wp.dot(normal, sun)
                gain3 = wp.vec3(0.0, 0.0, 0.0)
                if cos > 0.0:
                    if not blocked(nodes, tris, front, sun, 1.0e6):
                        gain3 = through * cos
                elif thin and cos < 0.0:
                    if not blocked(nodes, tris, behind, sun, 1.0e6):
                        gain3 = trans * (-cos)
                if k == 0:
                    e0 += gain3
                elif k == 1:
                    e1 += gain3
                else:
                    e2 += gain3
            p = front
            if thin:
                refl = largest(through)
                tran = largest(trans)
                chosen = refl
                if wp.randf(rng) * (refl + tran) < tran:
                    normal = -normal
                    p = behind
                    through = trans
                    chosen = tran
                through = through * ((refl + tran) / wp.max(chosen, 1.0e-30))
            keep = wp.clamp(largest(through), 0.30, 0.95)
            if wp.randf(rng) < keep:
                through = through / keep
                # Bisecting a uniform sphere direction with the normal is cosine weighted.
                z = 2.0 * wp.randf(rng) - 1.0
                phi = wp.randf(rng) * 6.2831853
                ring = wp.sqrt(wp.max(0.0, 1.0 - z * z))
                bent = normal + wp.vec3(wp.cos(phi) * ring, z, wp.sin(phi) * ring)
                size = wp.dot(bent, bent)
                if size < 1.0e-9:
                    ray = normal
                else:
                    ray = bent / wp.sqrt(size)
            else:
                alive = False
        if alive:
            depth += 1
        else:
            depth = 0
            s += 1
    w = 1.0 / float(samples)
    out[tid, 0] = open_sky * w
    for c in range(3):
        out[tid, 1 + c] = e0[c] * w
        out[tid, 4 + c] = e1[c] * w
        out[tid, 7 + c] = e2[c] * w


@wp.kernel(enable_backward=False)
def trace_rays(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), xyz: wp.array(dtype=wp.vec3), rays: wp.array(dtype=wp.vec3),
                 lut: wp.array(dtype=wp.float32),
                 light: Light, seed: wp.int32, far: wp.float32, bounces: wp.int32,
                 out: wp.array2d(dtype=wp.float32)):
    tid = wp.tid()
    rng = wp.rand_init(seed, tid)
    first = float(1.0e9)
    e0 = wp.vec3(0.0, 0.0, 0.0)
    e1 = wp.vec3(0.0, 0.0, 0.0)
    e2 = wp.vec3(0.0, 0.0, 0.0)
    # One loop over path segments: a finished path starts the next sample at once,
    # so neighbouring GPU lanes do not wait for the longest path of every sample.
    depth = int(0)
    p = xyz[tid]
    ray = rays[tid]
    through = wp.vec3(1.0, 1.0, 1.0)
    while depth >= 0:
        # Beyond FAR only a true escape above the horizon matters, and only after a bounce.
        limit = far
        if depth > 0 and ray[1] > 0.0:
            limit = 1.0e6
        q = closest(nodes, tris, p, ray, limit)
        t = wp.cast(q[0], wp.float32)
        slot = q[1]
        alive = slot >= 0 and t < far
        if depth == 0 and alive:
            first = t
        if not alive:
            if depth > 0 and slot < 0 and ray[1] > 0.0:
                e0 += wp.cw_mul(through, light.sky0)
                e1 += wp.cw_mul(through, light.sky1)
                e2 += wp.cw_mul(through, light.sky2)
        else:
            corner = tris[3 * slot]
            edge = tris[3 * slot + 1]
            side = tris[3 * slot + 2]
            rgb = wp.cast(corner[3], wp.uint32)
            leaf = wp.cast(edge[3], wp.uint32)
            normal = wp.normalize(wp.cross(wp.vec3(edge[0], edge[1], edge[2]), wp.vec3(side[0], side[1], side[2])))
            facing = wp.dot(normal, ray)
            if (rgb & wp.uint32(1 << 24)) != wp.uint32(0):
                # A lit room behind glazing, night only (transport.py window_radiance).
                gain = (0.34 + 0.66 * wp.min(wp.abs(facing) * 1.55, 1.0)) * (1.0 - 0.52 * wp.abs(normal[1]))
                e2 += wp.cw_mul(through, light.window) * gain
            if depth == bounces:
                alive = False
        if alive:
            albedo = wp.vec3(lut[int(rgb & wp.uint32(255))], lut[int((rgb >> wp.uint32(8)) & wp.uint32(255))],
                             lut[int((rgb >> wp.uint32(16)) & wp.uint32(255))])
            thin = leaf != wp.uint32(0)
            trans = wp.vec3(0.0, 0.0, 0.0)
            if thin:
                trans = wp.cw_mul(wp.min(unpack(leaf) / 255.0, wp.vec3(1.0, 1.0, 1.0) - albedo), through)
            through = wp.cw_mul(through, albedo)
            if facing > 0.0:
                normal = -normal
            hit = p + ray * t
            offset = normal * wp.min(0.00035 + 5.0e-7 * reach(hit), t * 0.15)
            front = hit + offset
            behind = hit - offset
            for k in range(3):
                sun = light.sun0
                if k == 1:
                    sun = light.sun1
                elif k == 2:
                    sun = light.sun2
                cos = wp.dot(normal, sun)
                gain3 = wp.vec3(0.0, 0.0, 0.0)
                if cos > 0.0:
                    if not blocked(nodes, tris, front, sun, 1.0e6):
                        gain3 = through * cos
                elif thin and cos < 0.0:
                    if not blocked(nodes, tris, behind, sun, 1.0e6):
                        gain3 = trans * (-cos)
                if k == 0:
                    e0 += gain3
                elif k == 1:
                    e1 += gain3
                else:
                    e2 += gain3
            p = front
            if thin:
                refl = largest(through)
                tran = largest(trans)
                chosen = refl
                if wp.randf(rng) * (refl + tran) < tran:
                    normal = -normal
                    p = behind
                    through = trans
                    chosen = tran
                through = through * ((refl + tran) / wp.max(chosen, 1.0e-30))
            keep = wp.clamp(largest(through), 0.30, 0.95)
            if wp.randf(rng) < keep:
                through = through / keep
                # Bisecting a uniform sphere direction with the normal is cosine weighted.
                z = 2.0 * wp.randf(rng) - 1.0
                phi = wp.randf(rng) * 6.2831853
                ring = wp.sqrt(wp.max(0.0, 1.0 - z * z))
                bent = normal + wp.vec3(wp.cos(phi) * ring, z, wp.sin(phi) * ring)
                size = wp.dot(bent, bent)
                if size < 1.0e-9:
                    ray = normal
                else:
                    ray = bent / wp.sqrt(size)
            else:
                alive = False
        if alive:
            depth += 1
        else:
            depth = -1
    out[tid, 0] = first
    for c in range(3):
        out[tid, 1 + c] = e0[c]
        out[tid, 4 + c] = e1[c]
        out[tid, 7 + c] = e2[c]


# Leaves and crowns shade, but they never cover a surface like a slab
@wp.func
def covered(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), p: wp.vec3, limit: wp.float32):
    """Distance to the first face above that is no plant, and how much it looks up"""
    at = p
    gone = float(0.0)
    for _ in range(12):
        q = closest(nodes, tris, at, wp.vec3(0.0, 1.0, 0.0), limit - gone)
        if q[1] < 0:
            break
        t = wp.cast(q[0], wp.float32)
        e = tris[3 * q[1] + 1]
        g = tris[3 * q[1] + 2]
        mark = wp.cast(tris[3 * q[1]][3], wp.uint32)
        if (mark & wp.uint32(1 << 25)) == wp.uint32(0):
            up = wp.normalize(wp.cross(wp.vec3(e[0], e[1], e[2]), wp.vec3(g[0], g[1], g[2])))[1]
            if (mark & wp.uint32(1 << 26)) != wp.uint32(0) and wp.abs(up) > 0.7:
                up = wp.where(up > 0.0, -2.0, -1.0)     # a sheet roof over a wall buries nothing
            return wp.vec2(gone + t, up)
        gone += t + 0.0005
        at = at + wp.vec3(0.0, t + 0.0005, 0.0)
        if gone >= limit:
            break
    return wp.vec2(-1.0, 0.0)


@wp.kernel(enable_backward=False)
def seat_texels(nodes: wp.array(dtype=wp.vec4), tris: wp.array(dtype=wp.vec4), xyz: wp.array(dtype=wp.vec3), normals: wp.array(dtype=wp.vec3),
                gap: wp.float32, deep: wp.float32, climb: wp.int32, lift: wp.array(dtype=wp.float32), buried: wp.array(dtype=wp.uint8)):
    tid = wp.tid()
    n = wp.normalize(normals[tid])
    p = xyz[tid] + n * (0.0005 + 5.0e-7 * reach(xyz[tid]))
    up = float(0.0)
    if n[1] > 0.7:
        for _ in range(4):
            q = covered(nodes, tris, p + wp.vec3(0.0, up, 0.0), gap)
            if q[0] < 0.0 or wp.abs(q[1]) < 0.7:
                break
            up += q[0] + 0.0007
    for _ in range(climb):
        # Out of what covers the ground, onto its upper side
        q = covered(nodes, tris, p + wp.vec3(0.0, up, 0.0), deep)
        if q[0] < 0.0 or (q[1] < 0.7 and q[1] > -1.5 and (q[0] > gap or wp.abs(q[1]) < 0.7)):
            break
        up += q[0] + 0.0007
    lift[tid] = up
    if n[1] > -0.5:
        q = covered(nodes, tris, p + wp.vec3(0.0, up, 0.0), deep)
        if q[0] >= 0.0 and q[1] > 0.7:
            buried[tid] = wp.uint8(1)


class GpuTracer:
    """Drop-in for AtlasTracer.sample(xyz, normals, seed, samples)."""
    def __init__(self, scene, batch=131072):
        wp.config.quiet = True
        wp.init()
        self.device = wp.get_device('cuda:0')
        self.batch = batch
        self.lock = threading.Lock()
        keys = ('sun', 'gold', 'night')
        suns = [b.sunlight(*b.LIGHTS[k]) for k in keys]
        # Constants only. This object never traces: its world is None.
        t = DiffuseTransport(None, np.array([[128, 128, 128, 0, 0, 0, 1]], 'u1'), suns, bounces=b.BOUNCES)
        light = Light()
        for i in range(3):
            setattr(light, f'sun{i}', wp.vec3(*map(float, suns[i][0])))
            setattr(light, f'sky{i}', wp.vec3(*map(float, t.sky[i])))
        light.window = wp.vec3(*map(float, t.window_radiance))
        self.light = light
        self.gain = np.repeat(np.float32([4/b.radiance_range(k) for k in keys]), 3)
        self.bounces = b.BOUNCES
        with wp.ScopedDevice(self.device):
            self.lut = wp.array(t.lut.astype('f4'), dtype=wp.float32)
            self.nodes = wp.array(np.load(scene / 'nodes.npy').reshape(-1, 4), dtype=wp.vec4)
            self.tris = wp.array(np.load(scene / 'tris.npy').reshape(-1, 4), dtype=wp.vec4)
        wp.synchronize_device(self.device)

    active = slice(None)

    def launch(self, xyz, normals, seed, samples):
        """Queue one block of texels and return its GPU array (not yet synchronised)."""
        out = wp.empty((len(xyz), 10), dtype=wp.float32, device=self.device)
        wp.launch(trace_texels, dim=len(xyz), device=self.device, inputs=[
            self.nodes, self.tris, wp.array(xyz, dtype=wp.vec3, device=self.device), wp.array(normals, dtype=wp.vec3, device=self.device),
            self.lut, self.light, seed, samples, self.bounces], outputs=[out])
        return out

    def sample(self, xyz, normals, seed, samples=12):
        xyz = np.ascontiguousarray(xyz, dtype='f4')
        normals = np.ascontiguousarray(normals, dtype='f4')
        samples = operator.index(samples)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or normals.shape != xyz.shape or samples < 1:
            raise ValueError('Expected two Nx3 arrays and a positive sample count')
        if not np.isfinite(xyz).all() or not np.isfinite(normals).all():
            raise ValueError('Non-finite atlas receiver')
        if len(xyz) and np.einsum('ij,ij->i', normals, normals).min() < 1e-14:
            raise ValueError('Zero length atlas normal')
        result = np.empty((len(xyz), 10), dtype='f4')
        for first in range(0, len(xyz), self.batch):
            span = slice(first, first + self.batch)
            # Fixed per-page and per-block seeds: a retry reproduces the same page.
            mixed = int(np.random.SeedSequence([operator.index(seed), first]).generate_state(1)[0] & 0x7fffffff)
            result[span] = self.launch(xyz[span], normals[span], mixed, samples).numpy()
        if not np.isfinite(result).all():
            raise ValueError('Non-finite light')
        result[:, 1:] *= self.gain
        return result

    def seat(self, xyz, normals, gap=.06, deep=.5, climb=0):
        """How far each receiver must rise to lie above thin covers (rugs, sheets, slabs that
        nearly touch), and which receivers lie inside something, where nobody sees them.
        climb: also rise out of up to so many solid things of less than `deep` metres"""
        lift, buried = np.zeros(len(xyz), 'f4'), np.zeros(len(xyz), bool)
        for first in range(0, len(xyz), 1 << 20):
            s = slice(first, first+(1 << 20))
            put = lambda q: wp.array(np.ascontiguousarray(q[s], 'f4'), dtype=wp.vec3, device=self.device)
            p, n = put(xyz), put(normals)
            up = wp.zeros(len(p), dtype=wp.float32, device=self.device)
            deep_ = wp.zeros(len(p), dtype=wp.uint8, device=self.device)
            wp.launch(seat_texels, dim=len(p), device=self.device, inputs=[self.nodes, self.tris, p, n, gap, deep, climb], outputs=[up, deep_])
            lift[s], buried[s] = up.numpy(), deep_.numpy() != 0
        return lift, buried

    def trace(self, start, rays, rng, far):
        """First distances and radiance (N, 3 keys, RGB) as DiffuseTransport.trace(). Threads may share it"""
        out = np.empty((len(rays), 10), 'f4')
        seed = int(rng.integers(1 << 31))
        with self.lock:
            for first in range(0, len(rays), 1 << 20):
                s = slice(first, first+(1 << 20))
                put = lambda q: wp.array(np.ascontiguousarray(q[s], 'f4'), dtype=wp.vec3, device=self.device)
                o = wp.empty((len(rays[s]), 10), dtype=wp.float32, device=self.device)
                wp.launch(trace_rays, dim=len(o), device=self.device, inputs=[self.nodes, self.tris, put(start), put(rays), self.lut, self.light, seed ^ first, float(far), self.bounces], outputs=[o])
                out[s] = o.numpy()
        if not np.isfinite(out).all():
            raise ValueError('Non-finite light')
        return out[:, 0], out[:, 1:].reshape(-1, 3, 3)

    def close(self):
        self.nodes = self.tris = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
