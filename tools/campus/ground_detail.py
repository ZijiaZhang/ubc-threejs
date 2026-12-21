"""Bake the 5 cm ground field into square-root RGB + sky access RGBA8 packets.

Run python -B tools/campus/ground_detail.py after the modular export.
The same 32-row jobs are used on a full bake and for local band replacements.
Use --verify to check the shared sky channel and every two-pixel halo.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from pathlib import Path

import numpy as np
from embreex.rtcore_scene import EmbreeScene
from scipy.ndimage import gaussian_filter

if __package__:
    from . import bounce as b, surface_light as surface
    from .transport import DiffuseTransport
else:
    import bounce as b
    import surface_light as surface
    from transport import DiffuseTransport

OUTPUT = b.ROOT/'test-results/ground-5'
STEP = .05
TILE_W, TILE_H, BORDER = 768, 896, 2
COLS, BANDS = 8, 32
WIDTH, ROWS = COLS*TILE_W, 28640
STRIP = 32
SAMPLES = 6
SIGMA = (1.25, 2.1)
CHANNELS = 1+3*len(b.LIGHTS)
ACROSS = surface.LEFT+(np.arange(WIDTH,dtype='f4')+.5)*STEP-79.63
THETA = np.float32(2.399963)
STRATA = np.arange(0,SAMPLES*9,9,dtype='f4')


def patch_positions(terrain,start):
    along = surface.SOUTH+(np.arange(start,start+STRIP,dtype='f4')+.5)*STEP
    p = np.empty((STRIP,WIDTH,3),'f4')
    p[:,:,0] = 10.44009164+surface.A*ACROSS-surface.B*along[:,None]
    p[:,:,2] = -55.54872128-surface.B*ACROSS-surface.A*along[:,None]
    p[:,:,1] = 220.
    p = p.reshape(-1,3)
    p[:,1] += .047-terrain.run(p,np.float32([[0,-1,0]]),query='DISTANCE')
    return p


def trace_strip(pool,terrain,tracer,start):
    origins = patch_positions(terrain,start)
    result = np.zeros((STRIP*WIDTH,CHANNELS),'f4')
    # Within each 3x3 cell every pixel integrates six distinct strata.
    # Together they cover the entire cosine hemisphere at 54 directions.
    # Share the azimuth rotation but break long-range repetitions.
    cell0 = start//3
    phases = np.stack([np.random.default_rng(31415+i).random(WIDTH//3,dtype='f4')
                       for i in range(cell0,(start+STRIP-1)//3+1)])
    phases *= np.float32(2*np.pi)

    def trace(ids):
        ids = ids[origins[ids,1]>-5]
        if not len(ids):
            return
        rng = np.random.default_rng(127+start*WIDTH+int(ids[0]))
        y,x = np.divmod(ids,WIDTH)
        y += start
        offset = ((y%3)*3+x%3).astype('f4')
        k = STRATA+offset[:,None]
        az = THETA*k+phases[y//3-cell0,x//3,None]
        r2 = (k+rng.random(k.shape,dtype='f4'))/(9*SAMPLES)
        radius = np.sqrt(r2)
        rays = np.stack([np.cos(az)*radius,np.sqrt(1.-r2),np.sin(az)*radius],-1).reshape(-1,3)
        points = np.repeat(origins[ids],SAMPLES,axis=0)
        d,energy = tracer.trace(points,rays,rng,far=115.)
        result[ids,0] = (d>=115.).reshape(-1,SAMPLES).mean(1)
        result[ids,1:] = energy.reshape(-1,SAMPLES,CHANNELS-1).mean(1)

    for _ in pool.map(trace,np.split(np.arange(STRIP*WIDTH,dtype='i4'),8)):
        pass
    return result.reshape(STRIP,WIDTH,CHANNELS)


def export_band(dest,band,data,offset):
    # Filtering includes a full strip above and below every interior band.
    # Only the north edge is padded where the last 32 rows fall off campus.
    rows = np.clip(np.arange(-BORDER,TILE_H+BORDER)+band*TILE_H,0,ROWS-1)-offset
    def smooth(index,sigma):
        src = np.ascontiguousarray(data[:,:,index])
        return gaussian_filter(src,sigma)[rows]
    rgba = np.empty((len(rows),WIDTH,4),'u1')
    rgba[:,:,3] = np.round(255*smooth(0,SIGMA[0]).clip(0,1))
    for i,key in enumerate(b.LIGHTS):
        gain = 4./b.radiance_range(key)
        for c in range(3):
            light = smooth(1+3*i+c,SIGMA[1])
            rgba[:,:,c] = np.round(255*np.sqrt(np.clip(light*gain,0,1)))
        wide = np.pad(rgba,((0,0),(BORDER,BORDER),(0,0)),mode='edge')
        for col in range(COLS):
            x = col*TILE_W
            file = dest/key/f'{col}-{band}.rgba'
            tmp = file.with_suffix('.tmp')
            tmp.write_bytes(wide[:,x:x+TILE_W+2*BORDER].tobytes())
            tmp.replace(file)
    b.log('Published band',band)


def bake(dest,bands,workers):
    for key in b.LIGHTS:
        (dest/key).mkdir(exist_ok=True,parents=True)
    terrain,world = EmbreeScene(),EmbreeScene()
    terrain_mesh,_ = b.mesh(terrain,surface.nearby(b.terrain()))
    geometry,colors = b.mesh(world,surface.nearby(chain(b.terrain(),b.occluders())))
    world.run(np.float32([[0,220,0]]),np.float32([[0,-1,0]]))
    tracer = DiffuseTransport(world,colors,[b.sunlight(*v) for v in b.LIGHTS.values()],bounces=b.BOUNCES)
    b.log(WIDTH*ROWS,'ground points',len(colors),'faces',SAMPLES,'rays/pixel')
    cache = {}
    with ThreadPoolExecutor(workers) as pool:
        for band in bands:
            first = max(0,band*TILE_H-STRIP)
            stop = min(ROWS,(band+1)*TILE_H+STRIP)
            group = {}
            for start in range(first,stop,STRIP):
                group[start] = cache.get(start)
                if group[start] is None:
                    group[start] = trace_strip(pool,terrain,tracer,start)
                if start%(8*STRIP)==0:
                    b.log('band',band,'row',start)
            data = np.concatenate(list(group.values()))
            cache = {i:rgb for i,rgb in group.items() if i>=stop-2*STRIP}
            del group
            export_band(dest,band,data,first)
            del data


def verify(dest,bands):
    above = {}
    overlap = BORDER*2
    shape = TILE_H+overlap,TILE_W+overlap,4
    peak = {key:0 for key in b.LIGHTS}
    for band in sorted(bands):
        left = {}
        for col in range(COLS):
            sky = None
            for key in b.LIGHTS:
                path = dest/key/f'{col}-{band}.rgba'
                rgba = np.fromfile(path,'u1').reshape(shape)
                if sky is not None and not np.array_equal(sky,rgba[:,:,3]):
                    raise ValueError(f'Inconsistent sky coverage in {path}')
                sky = rgba[:,:,3]
                if col and not np.array_equal(left[key],rgba[:,:overlap]):
                    raise ValueError(f'Horizontal seam in {path}')
                up = above.pop((key,col,band-1),None)
                if up is not None and not np.array_equal(up,rgba[:overlap]):
                    raise ValueError(f'Vertical seam in {path}')
                above[key,col,band] = rgba[-overlap:].copy()
                left[key] = rgba[:,-overlap:].copy()
                peak[key] = max(peak[key],int(rgba[:,:,:3].max()))
    b.log('Verified',len(bands)*COLS*len(b.LIGHTS),'packets, RGB peaks',peak)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--bands',type=int,nargs='+',choices=range(BANDS))
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    bands = args.bands or range(BANDS)
    if not args.verify:
        bake(args.output,bands,args.workers)
    verify(args.output,bands)
