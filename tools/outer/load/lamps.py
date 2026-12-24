"""The street lanterns of the outer map that shine live, each with the shadow it throws: public/outer/lamps.bin.

Called by light.py. Lamps: parts/edges/lamps.json, [[x, y, z, height above ground, strength], ...] with y in the middle of the
flame, and parts/*/spots.json for lamps of shops and doors that only throw light down. The page (src/street-light.js) adds them to the 543 lamps of the campus: same formula, same kind of shadow map.

OLM1: u32 magic, u32 count, u32 side; count x 8 f4: x, y, z, height, radius of the lens (0: the mesh glows by itself), type,
strength, radius of the halo; then count x side x side bytes round(255*sqrt(distance/24)), each row as differences.
Projection and first row as in tools/campus/lamp_depth.py. The ground and what is lower than .3 m throw no shadow: the lamps of the
campus do not know the ground either, and nearly every byte is then 255.
"""
import os, struct
import numpy as np
SIDE, FAR, MAGIC = 128, 24., 0x314D4C4F
LOW, STAND = .30, .26         # metres above the ground that throw nothing; radius of the lantern's own foot


def directions():
    v, u = (np.indices((SIDE, SIDE), dtype='f4')+.5)*(2/SIDE)-1
    x, z = .5*(u-v), .5*(u+v); y = np.abs(x)+np.abs(z)-1; rays = np.stack((x, y, z), -1).reshape(-1, 3); return rays/np.linalg.norm(rays, axis=1)[:, None]


def bake(s, lamps, path, spots=()):
    """lamps: lanterns on posts (type 4); spots: discs under an awning (type 1), so narrow that they have no halo of their own."""
    import trace as tr, bounce as B, outer_codec as oc
    from embreex.rtcore_scene import EmbreeScene
    posts = len(lamps); lamps = [*lamps, *spots]
    if not lamps: return
    # Crowns are left out: their stand-ins are closed and would put out a lantern that stands under a tree.
    world = EmbreeScene(); keep = B.mesh(world, list(tr.ours())+list(tr.blockers(s['zone'], skip=('b', 'e', 'c'), crowns=False))); rays = directions(); flat = np.hypot(rays[:, 0], rays[:, 2])
    code = np.empty((len(lamps), SIDE*SIDE), 'u1'); cover = []
    for k, (x, y, z, h, power) in enumerate(lamps):
        near = np.maximum(.3, np.minimum(h+.2, STAND/np.maximum(flat, 1e-4))).astype('f4'); o = np.float32([x, y, z])
        d = near+world.run(o+near[:, None]*rays, rays, query='DISTANCE'); p = o+np.minimum(d, 100)[:, None]*rays
        low = p[:, 1] < s['ground'](p[:, 0], p[:, 2])+LOW; d = np.where(low | (d > min(FAR, 3*h+3.5)), FAR, d); cover.append((d < FAR).mean()); code[k] = np.rint(255*np.sqrt(d/FAR))
    rows = np.array([[x, y, z, h, 0., 4., 1.5*power, .2] if k < posts else [x, y, z, h, 0., 1., power, -.15/6.5] for k, (x, y, z, h, power) in enumerate(lamps)], '<f4'); img = code.reshape(len(lamps), SIDE, SIDE)
    raw = struct.pack('<3I', MAGIC, len(lamps), SIDE)+rows.tobytes()+np.diff(img, axis=2, prepend=np.uint8(0)).astype('u1').tobytes()
    tr.log(len(lamps), 'live lanterns,', oc.save(str(path), raw), 'bytes, shadow over', round(float(np.mean(cover)), 3), 'of what they see, at most', round(float(np.max(cover)), 3)); del keep
