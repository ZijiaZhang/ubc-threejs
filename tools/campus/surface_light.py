"""Cosine-weighted ground irradiance in Main Mall coordinates. Run after bounce.py."""
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import gzip
import json

import numpy as np
from embreex.rtcore_scene import EmbreeScene
from scipy.ndimage import gaussian_filter
if __package__:
    from .bounce import W as PROBE_WIDTH, H, RAW, LIGHTS, BOUNCES, radiance_range, log, mesh, terrain, occluders, sunlight
    from .transport import DiffuseTransport
else:
    from bounce import W as PROBE_WIDTH, H, RAW, LIGHTS, BOUNCES, radiance_range, log, mesh, terrain, occluders, sunlight
    from transport import DiffuseTransport

# Each of five bands is five pages wide (other atlases use four).
# Preserve the old 307.2 m by 1432 m area and its original origin at a
# finer 16 cm pitch. The array shares the campus field's sampler and a one-row
# overlap on both sides so bilinear filtering is continuous at each join.
W = PROBE_WIDTH//4*5
TILES, STEP = 5, .16
ROWS = (H - 2) * TILES
LEFT, SOUTH = -138., -1000.
A, B = .88294759, .46947156
COUNT = 48


def nearby(items):
    # Keep a generous guard band for low sun. Use the same geometry bank
    # for sky access and both bounce directions.
    for v, f, c in items:
        if not len(v):
            continue
        x, z = v[:,0]-10.44009164, v[:,2]+55.54872128
        u = A*x-B*z+79.63
        if u.min() > LEFT+STEP*W+145 or u.max() < LEFT-145:
            continue
        t = -B*x-A*z
        if t.min() < SOUTH+STEP*ROWS+145 and t.max() > SOUTH-145:
            yield v, f, c


def points():
    ground = EmbreeScene()
    base, _ = mesh(ground, nearby(terrain()))
    along = SOUTH+(np.arange(ROWS,dtype='f4')+.5)*STEP
    across = LEFT+(np.arange(W,dtype='f4')+.5)*STEP-79.63
    p = np.empty((ROWS,W,3),'f4')
    p[:,:,0] = 10.44009164+A*across-B*along[:,None]
    p[:,:,2] = -55.54872128-B*across-A*along[:,None]
    p[:,:,1] = 220.
    p = p.reshape(-1,3)
    p[:,1] += .047-ground.run(p, np.float32([[0,-1,0]]), query='DISTANCE')
    return p


def bake(bounces=BOUNCES, dest=RAW/'finishes', *, gold_only=False):
    origins = points()
    valid = np.flatnonzero(origins[:,1]>-5)
    channels = 3*len(LIGHTS)
    field = np.zeros((ROWS*W,1+channels),'f4')
    world = EmbreeScene()
    geo, colors = mesh(world,nearby(chain(terrain(),occluders())))
    world.run(origins[valid[:1]],np.float32([[0,1,0]]))
    log(len(valid),'ground samples',len(colors),'faces')
    directions = [sunlight(*light) for light in LIGHTS.values()]
    tracer = DiffuseTransport(world,colors,directions,bounces=bounces,gold_only=gold_only)
    theta = np.arange(COUNT,dtype='f4')*2.399963
    slots = np.arange(COUNT,dtype='f4')

    def trace(ids):
        rng = np.random.default_rng(127+int(ids[0]))
        az = theta + rng.random((len(ids),1),dtype='f4')*6.283185
        r2 = (slots+rng.random((len(ids),1),dtype='f4'))/COUNT
        radius = np.sqrt(r2)
        rays = np.stack([np.cos(az)*radius,np.sqrt(1.-r2),np.sin(az)*radius],-1).reshape(-1,3)
        start = np.repeat(origins[ids],COUNT,axis=0)
        d,energy = tracer.trace(start,rays,rng,far=115.)
        seen = d < 115.
        # The path tracer accounts for bounced skylight. Reserve alpha
        # for the unoccluded fraction of direct sky only.
        field[ids,0] = 1.-seen.reshape(-1,COUNT).mean(1)
        field[ids,1:] = energy.reshape(-1,COUNT,channels).mean(1)

    parts = np.array_split(valid,len(valid)//4096+1)
    with ThreadPoolExecutor(8) as pool:
        for i,_ in enumerate(pool.map(trace,parts)):
            if i%100==0:
                log('ground',i,'/',len(parts))
    field = field.reshape(ROWS,W,1+channels)
    # Keep the high-contrast contact component local, filter Monte Carlo
    # noise from the lower-frequency diffuse bounce over a wider area.
    field[:,:,0] = gaussian_filter(field[:,:,0],.83)
    for i,key in enumerate(LIGHTS):
        if gold_only and key != 'gold':
            continue
        pix = np.empty((ROWS,W,4),'u1')
        for c in range(3):
            channel = gaussian_filter(field[:,:,1+3*i+c],1.48)
            pix[:,:,c] = np.round(255*np.sqrt(np.clip(channel*(4./radiance_range(key)),0,1)))
        pix[:,:,3] = np.round(255*field[:,:,0].clip(0,1))
        wide = np.pad(pix,((1,1),(0,0),(0,0)),mode='edge')
        data = b''.join(wide[i*(H-2):i*(H-2)+H].tobytes() for i in range(TILES))
        packed = gzip.compress(data,compresslevel=4,mtime=0)
        (dest/(key+'-ground.bin')).write_bytes(packed)
        log(key,len(packed),'bytes',np.mean(pix,axis=(0,1)))
    info = dict(tiles=TILES,width=W,step=STEP,origin=[LEFT,SOUTH],samples=COUNT,lights=LIGHTS,bounces=bounces)
    (dest/'surface.json').write_text(json.dumps(info)+'\n')


if __name__=='__main__':
    bake()
