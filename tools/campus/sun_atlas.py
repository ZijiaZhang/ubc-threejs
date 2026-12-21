"""Offline, orthographic first-hit maps of UBC for all direct-light keys.

From the repository root: python -B tools/campus/sun_atlas.py
Run with --verify to check an existing atlas, including its tile overlaps.
No active WebGL scene, render target or deployed file is required.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path
import argparse
import gzip
import json
import math

import numpy as np
from PIL import Image
from embreex.rtcore_scene import EmbreeScene

if __package__:
    from . import bounce as b
else:
    import bounce as b

OUT = b.ROOT / 'test-results/sun-atlas/production'
TILE, BORDER = 512, 2
SPAN = TILE - 2*BORDER
OFFSET, SCALE = 16, 250
STEPS = (1.6, .4, .1)
CEILING = 230.
BUDGET = 178_000_000


def axes(azimuth, elevation):
    az, el = np.deg2rad([azimuth, elevation])
    u = np.array([-np.sin(az), 0., np.cos(az)])
    d = np.array([np.cos(az)*np.cos(el), np.sin(el), np.sin(az)*np.cos(el)])
    return np.stack((u, np.cross(u, d), d))


def solid():
    # Keep the same transparent-glass exclusions and detailed Main Mall oak
    # triangles as the indirect bake. Upgrade all distant facades, and add
    # the smaller prop tiers (these are disjoint, not duplicate meshes).
    yield from b.terrain()
    rows = json.loads((b.RAW/'buildings/index.json').read_bytes())
    props = json.loads((b.RAW/'props/index.json').read_bytes())
    oak = json.loads((b.RAW/'trees/mall.json').read_bytes())
    end = len(rows) + sum(t[0] == 0 for t in props) + len(oak)
    # Do not include the indirect bake's ellipsoids. Use real alpha cards
    # below, so branches and gaps in a crown survive in the hard shadow.
    for i, item in enumerate(islice(b.occluders(), end)):
        if i < len(rows) and not b.detailed_facade(rows[i]):
            v, f, c = b.opaque_building(rows[i], True)
            item = v + np.float32(rows[i]['origin']), f, c
        yield item[:2]
    for tier, i, j, *_ in props:
        if tier:
            yield b.unpack(b.RAW/'props'/f'{tier}_{i}_{j}.bin', props=True)[:2]


def build_world(bases):
    bounds = {k: np.array([[np.inf, np.inf], [-np.inf, -np.inf]]) for k in bases}
    def objects():
        for item in solid():
            v,f = item[:2]
            if not len(f):
                continue
            if np.min(v[:,1]) <= -OFFSET or np.max(v[:,1]) >= CEILING:
                raise ValueError(f'Out-of-range Y: {v[:,1].min()}, {v[:,1].max()}')
            # Bound along U,V without allocating all projected vertices.
            for k, basis in bases.items():
                for i in (0,1):
                    p = v @ basis[i].astype('f4')
                    bounds[k][0,i] = min(bounds[k][0,i],p.min())
                    bounds[k][1,i] = max(bounds[k][1,i],p.max())
            yield v, f, np.zeros((len(f),3),'u1')
    world = EmbreeScene()
    mesh, palette = b.mesh(world,objects())
    b.log('Solid triangles',len(palette))
    del palette
    world.run(np.float32([[0, CEILING, 0]]), np.float32([[0,-1,0]]))
    b.log('Static BVH ready')
    return world, mesh, bounds


def plants():
    # The same four alpha frames and reverse angles as src/trees.js. Include
    # shrubs but skip herbs, which do not cast a shadow in the real-time path.
    folder = b.RAW/'trees'
    meta = json.loads((folder/'canopy.json').read_bytes())
    data = gzip.decompress((folder/'canopy.bin').read_bytes())
    n = meta['count']
    type_id = np.frombuffer(data,'u1',n,meta['species']) & 127
    roots = np.frombuffer(data,'<f4',3*n,meta['roots']).reshape(-1,3)
    transform = np.frombuffer(data,'<i2',9*n,meta['axes']).reshape(-1,3,3)
    for i,model in enumerate(meta['models']):
        if model['kind'] not in ('tree','shrub'):
            continue
        selected = type_id == i
        # Storage is row-major, while instanceMatrix[0..2] in the card
        # shader are the columns of that transform.
        basis = transform[selected].transpose(0,2,1).astype('f4')/2048
        scale = np.linalg.norm(basis,axis=2)
        basis[:,:,1] = 0
        horizontal = np.linalg.norm(basis,axis=2)
        file = (b.ROOT/'public/trees'/model['sheet']).with_suffix('.webp')
        with Image.open(file) as im:
            mask = np.asarray(im.getchannel('A')) >= (64 if model['kind']=='shrub' else 113)
        span, center = model['size']
        yield (roots[selected],basis/np.maximum(horizontal[:,:,None],.0001),
               scale[:,0]*span,scale[:,1]*span,scale[:,1]*center,mask)


def foliage(items, basis, origin, step):
    """Bin cards by intersecting tile, including both guard texels."""
    u,v,d = basis
    groups = {}
    for p,mat,w,h,c,alpha in items:
        uv = (p@basis[:2].T-origin)/step
        uv[:,1] += c*v[1]/step
        size = np.column_stack((w,h*v[1]))/step
        y = p[:,1]+c
        angle = np.arctan2(mat[:,0]@d, mat[:,2]@d)
        frame = np.floor(angle*(4/np.pi)+.5).astype('i4') % 8
        lo = np.floor((uv-.5*size-BORDER)/SPAN).astype('i4')
        hi = np.floor((uv+.5*size+BORDER)/SPAN).astype('i4')
        # A few large mature trees span more than one 50.8 m tile.
        dx_max,dy_max = (hi-lo).max(axis=0)
        records = np.column_stack((uv,size,y,frame))
        for dy in range(dy_max+1):
            for dx in range(dx_max+1):
                keys = lo + [dx,dy]
                rows = np.flatnonzero(np.all(keys<=hi,axis=1))
                if not len(rows):
                    continue
                code = keys[rows,0]+65536*keys[rows,1]
                idx = np.argsort(code,kind='stable')
                order = rows[idx]
                starts = np.flatnonzero(np.r_[True,np.diff(code[idx])!=0])
                sorted_rows = records[order]
                for start,end in zip(starts,np.r_[starts[1:],len(rows)]):
                    key = tuple(keys[order[start]])
                    groups.setdefault(key,[]).append((sorted_rows[start:end],alpha))
    return groups


def leaf_depth(out, cards, xy, step, vy):
    # Rasterize upright foliage cards in the directional-light plane. Each
    # sample reconstructs world Y and merges with the solid nearest hit.
    tx,ty = xy
    left,bottom = tx*SPAN-BORDER,ty*SPAN-BORDER
    for records,mask in cards:
        mw,mh = mask.shape[1]//2,mask.shape[0]//2
        for start in range(0,len(records),512):
            u,v,w,h,y,frame = records[start:start+512].T
            x0 = np.maximum(0,np.ceil(u-w*.5-left-.5)).astype('i4')
            x1 = np.minimum(TILE,np.ceil(u+w*.5-left-.5)).astype('i4')
            y0 = np.maximum(0,np.ceil(v-h*.5-bottom-.5)).astype('i4')
            y1 = np.minimum(TILE,np.ceil(v+h*.5-bottom-.5)).astype('i4')
            nx,ny = np.maximum(x1-x0,0),np.maximum(y1-y0,0)
            n = nx*ny
            # Bounded batches avoid huge temporary arrays in dense forests.
            if n.sum()>300000 and len(n)>1:
                rows = records[start:start+512]
                for part in np.array_split(rows,2):
                    leaf_depth(out,[(part,mask)],xy,step,vy)
                continue
            if not n.any():
                continue
            obj = np.repeat(np.arange(len(n),dtype='i4'),n)
            off = np.arange(len(obj),dtype='i4') - np.repeat(np.cumsum(n,dtype='i4')-n,n)
            ix = x0[obj]+off%nx[obj]
            iy = y0[obj]+off//nx[obj]
            fx = (ix+left+.5-u[obj])/w[obj]
            fy = iy+bottom+.5-v[obj]
            a = frame[obj].astype('i4')
            sx = (mw*(.5+np.where(a>=4,fx,-fx))).astype('i4').clip(0,mw-1)+(a%2)*mw
            sy = (mh*(.5-fy/h[obj])).astype('i4').clip(0,mh-1)+(a//2%2)*mh
            solid = mask[sy,sx]
            q = np.rint((y[obj]+fy*(step/vy)+OFFSET)*SCALE).clip(1,65535).astype('u2')
            np.maximum.at(out,(iy[solid],ix[solid]),q[solid])


def depth(world, basis, origin, xy, step, cards):
    u,v,d = basis
    x,y = xy
    # Start at a common Y for numerical stability under the grazing evening
    # direction. U and V are orthogonal to d, so the row stays on this ray.
    a = origin[0]+(np.arange(TILE)+x*SPAN-BORDER+.5)*step
    c = origin[1]+(np.arange(TILE)+y*SPAN-BORDER+.5)*step
    start = c[:,None]*v+((CEILING-c*v[1])/d[1])[:,None]*d
    point = (start[:,None,:]+a[None,:,None]*u).astype('f4').reshape(-1,3)
    dist = world.run(point,np.float32([-d]),query='DISTANCE').reshape(TILE,TILE)
    hit = dist < (CEILING+OFFSET)/d[1]
    out = np.zeros((TILE,TILE),'<u2')
    out[hit] = np.rint((CEILING+OFFSET-dist[hit]*d[1])*SCALE).clip(1,65535).astype('u2')
    leaf_depth(out,cards.get(xy,()),xy,step,v[1])
    return out


def encode(pixels):
    # The first sample in each row is absolute. Modulo-65536 differences
    # preserve all bits, including the reserved zero for sky.
    delta = pixels.astype('<u2',copy=True)
    np.subtract(pixels[:,1:],pixels[:,:-1],out=delta[:,1:])
    return gzip.compress(delta.tobytes(),compresslevel=4,mtime=0)


def decode(path, width=TILE):
    q = np.frombuffer(gzip.decompress(path.read_bytes()),'<u2').reshape(-1,width)
    return np.cumsum(q,axis=1,dtype='u2')

def focus_points():
    """Prioritize Main Mall and entrances before progressively wider streets."""
    data = json.loads((b.ROOT/'public/places.json').read_bytes())
    z = np.arange(-550,1050,16.)
    mall = np.column_stack((z*.532-50,z))
    places = np.float64([[p['x'],p['z']] for p in data['places']])
    roads = []
    for line in data['roads']+data['paths']:
        a = np.float64(line)
        if len(a)<2:
            continue
        count = np.ceil(np.linalg.norm(np.diff(a,axis=0),axis=1)/28).astype('i4')
        for i,n in enumerate(count):
            if n:
                roads.append(np.linspace(a[i],a[i+1],n,endpoint=False))
    streets = np.concatenate(roads)
    streets = streets[np.argsort(np.linalg.norm(streets,axis=1))]
    return mall,places,streets


def priorities(basis,origin):
    mall,places,streets = focus_points()
    ordered = {}
    for points,radius,heights in [(mall,1,[85,110]),(places,1,[85,115]),
                                    (mall,2,[85]),(streets,0,[85,60,115]),
                                    (streets,1,[85,55,110])]:
        projected = np.vstack([np.column_stack((points[:,0],np.full(len(points),y),
                               points[:,1])) @ basis[:2].T for y in heights])
        tiles = np.floor((projected-origin)/(STEPS[2]*SPAN)).astype('i4')
        for x,y in tiles.tolist():
            for dx in range(-radius,radius+1):
                for dy in range(-radius,radius+1):
                    ordered.setdefault((x+dx,y+dy),None)
    return list(ordered)


def bake(folder,workers):
    folder.mkdir(exist_ok=True,parents=True)
    bases = {k:axes(*light) for k,light in b.LIGHTS.items()}
    world,model,bounds = build_world(bases)
    items = list(plants())
    lights = {}
    index = dict(tile=TILE,border=BORDER,scale=SCALE,offset=OFFSET,lights=lights)
    tasks = {}
    used = 0
    for key,basis in bases.items():
        (folder/key).mkdir(exist_ok=True)
        lo,hi = bounds[key]
        origin = np.floor((lo-32)/STEPS[0])*STEPS[0]
        width,height = np.ceil((hi+32-origin)/STEPS[0]).astype(int).tolist()
        if width>4096 or height>2560:
            raise ValueError(f'{key} base too large: {width} x {height}')
        u,v,d = basis.tolist()
        base = dict(width=width,height=height,step=STEPS[0])
        levels = [dict(step=step,tiles=[]) for step in STEPS[1:]]
        lights[key] = dict(u=u,v=v,d=d,origin=origin.tolist(),base=base,levels=levels)
        tasks[key] = priorities(basis,origin)
        b.log(key,base,'origin',origin,'HD candidates',len(tasks[key]))
    with ThreadPoolExecutor(workers) as pool:
        medium = {}
        for key,basis in bases.items():
            info = lights[key]
            w,h = info['base']['width'],info['base']['height']
            origin = np.array(info['origin'])
            cards = foliage(items,basis,origin,STEPS[0])
            raster = np.zeros((h,w),'<u2')
            def render(xy):
                return xy,depth(world,basis,origin,xy,STEPS[0],cards)
            grid = [(x,y) for y in range(math.ceil(h/SPAN)) for x in range(math.ceil(w/SPAN))]
            for (x,y),image in pool.map(render,grid):
                patch = raster[y*SPAN:(y+1)*SPAN,x*SPAN:(x+1)*SPAN]
                patch[:] = image[BORDER:BORDER+patch.shape[0],BORDER:BORDER+patch.shape[1]]
            payload = encode(raster)
            (folder/key/'base.bin').write_bytes(payload)
            used += len(payload)
            medium[key] = [(x,y) for y in range(math.ceil(4*h/SPAN))
                           for x in range(math.ceil(4*w/SPAN))
                           if raster[max(0,y*127-1):y*127+128,max(0,x*127-1):x*127+128].any()]
            b.log(key,'base bytes',len(payload),'medium tiles',len(medium[key]))
        for level,by_key in enumerate((medium,tasks)):
            step = STEPS[level+1]
            layers = {}
            for key,basis in bases.items():
                layers[key] = foliage(items,basis,np.array(lights[key]['origin']),step)
            order = [(key,by_key[key][i]) for i in range(max(map(len,by_key.values())))
                     for key in bases if i<len(by_key[key])]
            def render_detail(job):
                key,xy = job
                image = depth(world,bases[key],np.array(lights[key]['origin']),xy,step,layers[key])
                return job, encode(image) if image.any() else None
            # Bake the same street for all three presets before moving on.
            # Only schedule small batches to respect a hard transfer budget.
            for start in range(0,len(order),workers*3):
                for (key,xy),payload in pool.map(render_detail,order[start:start+workers*3]):
                    if payload is None or used+len(payload)>BUDGET:
                        continue
                    (folder/key/f'{level}-{xy[0]}-{xy[1]}.bin').write_bytes(payload)
                    lights[key]['levels'][level]['tiles'].append(xy)
                    used += len(payload)
                if start%(workers*30)==0:
                    b.log('level',level,start,'of',len(order),used,'bytes')
                if BUDGET-used<200000:
                    break
            b.log('finished level',level,used,'bytes')
    (folder/'index.json').write_text(json.dumps(index,separators=(',',':')))
    b.log('baked',used,'bytes')


def verify(folder):
    meta = json.loads((folder/'index.json').read_bytes())
    total = (folder/'index.json').stat().st_size
    for name,info in meta['lights'].items():
        path = folder/name/'base.bin'
        base = decode(path,info['base']['width'])
        total += path.stat().st_size
        assert base.shape[0]==info['base']['height'] and base.any()
        assert np.allclose([info['u'],info['v'],info['d']],axes(*b.LIGHTS[name]))
        for level,entry in enumerate(info['levels']):
            edges = {}
            for x,y in sorted(entry['tiles'],key=lambda p:(p[1],p[0])):
                path = folder/name/f'{level}-{x}-{y}.bin'
                image = decode(path)
                total += path.stat().st_size
                assert image.shape==(TILE,TILE) and image.any()
                n = 2*BORDER
                if (x-1,y) in edges:
                    assert np.array_equal(image[:,:n],edges[x-1,y][0]),path
                if (x,y-1) in edges:
                    assert np.array_equal(image[:n],edges[x,y-1][1]),path
                edges[x,y] = (image[:,-n:].copy(),image[-n:].copy())
            b.log('Verified',name,entry['step'],len(edges),'tiles')
    if total > 180000000:
        raise ValueError(f'Atlas exceeds maximum size: {total}')
    b.log('Verified',total,'bytes')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    if not args.verify:
        bake(args.output,args.workers)
    verify(args.output)
