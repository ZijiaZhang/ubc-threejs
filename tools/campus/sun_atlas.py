"""Offline, orthographic first-hit maps of UBC for all direct-light keys.

From the repository root: python -B tools/campus/sun_atlas.py
Run with --verify to check an existing atlas, including its tile overlaps.
Use --patch X Y Z R to update a changed region in an existing offline bake.
Coordinates and radius are expressed in world metres. Enclose both meshes,
including any removed parts, within the sphere. Run a full bake if the
map extent, lighting directions, or levels of detail have changed.
"""
from concurrent.futures import ThreadPoolExecutor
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
# Quantizing height to 2 cm keeps error below the 14 mm receiver bias.
OFFSET, SCALE = 16, 50
STEPS = (1.28, .32, .10, .05)
CEILING = 230.
BUDGET = 209_000_000


def axes(azimuth, elevation):
    az, el = np.deg2rad([azimuth, elevation])
    u = np.array([-np.sin(az), 0., np.cos(az)])
    d = np.array([np.cos(az)*np.cos(el), np.sin(el), np.sin(az)*np.cos(el)])
    return np.stack((u, np.cross(u, d), d))


def solid(visible=None):
    """Opaque geometry, optionally restricted to objects intersecting a patch."""
    if __package__:
        from .oak_occluders import mall_meshes, planting
    else:
        from oak_occluders import mall_meshes, planting
    for v,f,_ in b.terrain():
        if visible is None or visible(v.min(axis=0),v.max(axis=0)):
            yield v,f
    # All detailed facades, using the same clear-glazing exclusions as GI.
    for row in json.loads((b.RAW/'buildings/index.json').read_bytes()):
        origin = np.float32(row['origin'])
        if visible:
            lo,hi = np.array(row['bounds']).reshape(2,3)+origin
            if not visible(lo,hi):
                continue
        v,f,_ = b.opaque_building(row,True)
        yield v+origin,f
    props = json.loads((b.RAW/'props/index.json').read_bytes())
    for tier,i,j,left,top,right,bottom,*_ in props:
        if visible and not visible([left,-OFFSET,top],[right,CEILING,bottom]):
            continue
        yield b.unpack(b.RAW/'props'/f'{tier}_{i}_{j}.bin', props=True)[:2]
    # Use actual triangles for mall oaks. Other foliage is sampled from its
    # alpha cards in leaf_depth, without the indirect bake's ellipsoids.
    sites, roots, _ = planting(b.RAW/'trees')
    if visible:
        sites = [site for site in sites if visible(roots[site[0]]-max(site[1:3])*2,
                                                   roots[site[0]]+max(site[1:3])*2)]
    if sites:
        for v,f,_ in mall_meshes(sites,roots):
            if visible is None or visible(v.min(axis=0),v.max(axis=0)):
                yield v,f


def build_world(bases,visible=None):
    bounds = {k: np.array([[np.inf, np.inf], [-np.inf, -np.inf]]) for k in bases}
    def objects():
        for v,f in solid(visible):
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
        # A few large mature trees span more than one detail tile.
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
    """Keep all original starting locations and both rows of Main Mall oaks."""
    if __package__:
        from .oak_occluders import planting
    else:
        from oak_occluders import planting
    sites, roots, _ = planting(b.RAW/'trees')
    oaks = roots[[site[0] for site in sites]]
    # Use the surveyed planting extent, not the whole north-south map.
    z = np.arange(oaks[:,2].min()-90, oaks[:,2].max()+8, 8.)
    mall = np.column_stack((z*.532-50, np.full(len(z),90.), z))
    data = json.loads((b.ROOT/'public/places.json').read_bytes())
    # Menu shortcuts are separate from the list of areas receiving light.
    places = np.float64([[p['x'], 86., p['z']] for p in data['places']])
    kaiser = np.array([[268.64, 92., 498.91]])
    return np.vstack((kaiser, mall, oaks, places))


def priorities(points,basis,origin,step):
    """Rank light-space squares by distance to the nearest central walkway."""
    # Include nearby upper facades and tree crowns, not just the ground.
    uv = (points @ basis[:2].T-origin) / (step*SPAN)
    tops = uv + 18*basis[:2,1]/(step*SPAN)
    anchors = np.vstack((uv,tops))
    # One extra cell accounts for the far corner crossing a tile boundary.
    radius = 100
    n = math.ceil(radius/(step*SPAN))+1
    candidates = {}
    cells = np.floor(anchors).astype('i4')
    for i in range(-n,n+1):
        for j in range(-n,n+1):
            xy = cells + [i,j]
            gap = np.maximum(0,np.abs(xy+.5-anchors)-.5)
            distance = np.linalg.norm(gap,axis=1)*(step*SPAN)
            for (x,y),d in zip(xy.tolist(),distance):
                if d<=radius and d<candidates.get((x,y),math.inf):
                    candidates[x,y] = d
    return candidates


def bake(folder,workers):
    folder.mkdir(exist_ok=True,parents=True)
    bases = {k:axes(*light) for k,light in b.LIGHTS.items()}
    world,model,bounds = build_world(bases)
    items = list(plants())
    lights = {}
    index = dict(tile=TILE,border=BORDER,scale=SCALE,offset=OFFSET,lights=lights)
    points = focus_points()
    tasks = {}
    streets = {}
    # Preserve the complete footprint of the first 10 cm release, including
    # outlying routes. Pin to its physical grid even if the base gets finer.
    previous = b.ROOT/'public/finishes/solar/index.json'
    old = json.loads(previous.read_bytes())['lights'] if previous.exists() else {}
    used = 0
    for key,basis in bases.items():
        (folder/key).mkdir(exist_ok=True)
        lo,hi = bounds[key]
        origin = np.floor((lo-32)/1.6)*1.6
        width,height = np.ceil((hi+32-origin)/STEPS[0]).astype(int).tolist()
        if width>5120 or height>3200:
            raise ValueError(f'{key} base too large: {width} x {height}')
        u,v,d = basis.tolist()
        base = dict(width=width,height=height,step=STEPS[0])
        levels = [dict(step=step,tiles=[]) for step in STEPS[1:]]
        lights[key] = dict(u=u,v=v,d=d,origin=origin.tolist(),base=base,levels=levels)
        tasks[key] = priorities(points,basis,origin,STEPS[3])
        prior = old.get(key)
        if prior and prior['origin']==origin.tolist() and prior['levels'][1]['step']==STEPS[2]:
            streets[key] = [tuple(tile) for tile in prior['levels'][1]['tiles']]
        else:
            rank = priorities(points,basis,origin,STEPS[2])
            streets[key] = sorted(rank,key=rank.get)[:540]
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
        for level,by_key in enumerate((medium,streets,tasks)):
            step = STEPS[level+1]
            layers = {}
            for key,basis in bases.items():
                layers[key] = foliage(items,basis,np.array(lights[key]['origin']),step)
            order = [(key,xy) for key in bases for xy in by_key[key]]
            # Rank the finest pages across all directions by distance.
            if level == 2:
                order.sort(key=lambda job: by_key[job[0]][job[1]])
            def render_detail(job):
                key,xy = job
                image = depth(world,bases[key],np.array(lights[key]['origin']),xy,step,layers[key])
                return job, encode(image) if image.any() else None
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


def patch(folder, region):
    """Recast a changed object's light-space footprint in an existing bake.

    Region is an enclosing sphere in metres containing both the old and new
    mesh. This includes distant receivers of long evening shadows and both
    copies of every tile overlap. All other pixels remain bit exact.
    """
    meta = json.loads((folder/'index.json').read_bytes())
    lights = meta['lights']
    center,radius = np.array(region[:3]),region[3]
    if not np.isfinite(region).all() or radius<=0 or meta['scale']!=SCALE or meta['offset']!=OFFSET:
        raise ValueError('Expected positive radius and a current bake')
    bases = {key:axes(*b.LIGHTS[key]) for key in lights}
    for key,info in lights.items():
        if not np.allclose([info['u'],info['v'],info['d']],bases[key]):
            raise ValueError('Lighting directions changed, run a full bake')
        if tuple(level['step'] for level in [info['base'],*info['levels']])!=STEPS:
            raise ValueError('Resolution changed, run a full bake')
    projection = np.stack([basis[:2] for basis in bases.values()])
    def visible(lo,hi):
        a,b = np.asarray(lo),np.asarray(hi)
        gap = np.abs(projection @ ((a+b)*.5-center))
        # Conservative AABB projection including partial coarse texels.
        extent = np.abs(projection) @ ((b-a)*.5)
        return np.any(np.all(gap<=extent+radius+STEPS[0],axis=1))
    world,model,_ = build_world(bases,visible)
    items = list(plants())
    for key,info in lights.items():
        basis = bases[key]
        origin = np.array(info['origin'])
        pos = basis[:2] @ center - origin
        for level,entry in enumerate([info['base'],*info['levels']],-1):
            step = entry['step']
            left,bottom = np.floor((pos-radius)/step).astype(int)
            right,top = np.ceil((pos+radius)/step).astype(int)
            if level<0:
                path = folder/key/'base.bin'
                raster = decode(path,entry['width'])
                left,bottom = max(0,left),max(0,bottom)
                right,top = min(entry['width'],right),min(entry['height'],top)
                grid = [(x,y) for x in range(left//SPAN,(right-1)//SPAN+1)
                              for y in range(bottom//SPAN,(top-1)//SPAN+1)]
            else:
                grid = entry['tiles']
            cards = None
            for x,y in grid:
                u,v = x*SPAN-BORDER,y*SPAN-BORDER
                x0,x1 = max(u,left),min(u+TILE,right)
                y0,y1 = max(v,bottom),min(v+TILE,top)
                if x0>=x1 or y0>=y1:
                    continue
                if cards is None:
                    cards = foliage(items,basis,origin,step)
                image = depth(world,basis,origin,(x,y),step,cards)
                section = np.s_[y0-v:y1-v,x0-u:x1-u]
                if level<0:
                    raster[y0:y1,x0:x1] = image[section]
                else:
                    path = folder/key/f'{level}-{x}-{y}.bin'
                    tile = decode(path)
                    tile[section] = image[section]
                    path.write_bytes(encode(tile))
                b.log('Patched',path)
            if level<0:
                path.write_bytes(encode(raster))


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
    if total > 210000000:
        raise ValueError(f'Atlas exceeds maximum size: {total}')
    b.log('Verified',total,'bytes')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--workers',type=int,default=6)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--verify',action='store_true')
    actions.add_argument('--patch',nargs=4,type=float,metavar=('X','Y','Z','R'),
                         help='Recast a modified region in an existing bake')
    args = parser.parse_args()
    if args.patch:
        patch(args.output,args.patch)
    elif not args.verify:
        bake(args.output,args.workers)
    verify(args.output)
