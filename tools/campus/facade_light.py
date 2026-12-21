"""Exterior facade irradiance charts in the campus street frame, with depth rejection."""
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import gzip
import json

from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
import numpy as np

if __package__:
    from .bounce import (W, H, RAW, LIGHTS, BOUNCES, radiance_range, log, mesh, sunlight, terrain,
                        occluders, detailed_facade, opaque_building)
    from .transport import DiffuseTransport
else:
    from bounce import (W, H, RAW, LIGHTS, BOUNCES, radiance_range, log, mesh, sunlight, terrain,
                        occluders, detailed_facade, opaque_building)
    from transport import DiffuseTransport

LAYERS, SAMPLES = 2, 96
AXES = np.float32([[.88294759,0,-.46947156],[.46947156,0,.88294759]])
OUT = RAW/'finishes'


def charts():
    entries, scenes = [], {}
    src = RAW/'buildings'
    for b in json.loads((src/'index.json').read_bytes()):
        if not detailed_facade(b):
            continue
        v, faces, _ = opaque_building(b)
        v = np.ascontiguousarray(v+np.float32(b['origin']))
        scene = EmbreeScene()
        tri = TriangleMesh(scene,v,faces.astype('i4'))
        scenes[b['uid']] = scene,tri
        for k in range(4):
            outward = AXES[k//2]*(1 if k%2==0 else -1)
            right = AXES[1-k//2]
            u = np.einsum('ij,j->i',v,right)
            depth = np.einsum('ij,j->i',v,outward)
            entries.append(dict(uid=b['uid'],k=k,axis=outward,right=right,depth=float(depth.max()+1),
                                u=float(u.min()),y=float(v[:,1].min()),du=float(np.ptp(u)),dy=float(np.ptp(v[:,1]))))
    # Pack whole building elevations on shelves. Preserve one texel of
    # padding on every edge. A small reserve accommodates building revisions.
    for step in [.18,.19,.2,.21,.22]:
        shelves, top = [], [0]*LAYERS
        for e in sorted(entries,key=lambda it:(-it['dy'],-it['du'])):
            w,h = [int(np.ceil(d/step))+2 for d in (e['du'],e['dy'])]
            if w>W or h>H:
                break
            row = next((r for r in reversed(shelves) if r[0]+w<=W and r[3]>=h),None)
            if row is None:
                layer = np.argmin(top).item()
                if top[layer]+h>H:
                    break
                row = [0,top[layer],layer,h]
                top[layer]+=h
                shelves.append(row)
            e.update(x0=row[0],y0=row[1],layer=row[2],w=w,h=h)
            row[0]+=w
        else:
            log(len(entries),'elevations',step,'m',top)
            return entries,scenes,step
    raise ValueError('Facade atlas is full')


def receivers(entry,scene,step):
    h,w = entry['h'],entry['w']
    axis,side = entry['axis'],entry['right']
    x = entry['u']+(np.arange(w,dtype='f4')-.5)*step
    y = entry['y']+(np.arange(h,dtype='f4')-.5)*step
    launch = np.empty((h,w,3),'f4')
    launch[:] = axis*entry['depth']+x[:,None]*side
    launch[:,:,1] = y[:,None]
    launch = launch.reshape(-1,3)
    hit = scene.run(launch,-axis[None,:],output=1)
    dist = hit['tfar']
    mask = np.flatnonzero((dist>0)&(dist<252))
    n = hit['Ng'][mask]
    n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
    facing = np.einsum('ij,j->i',n,axis)
    n[facing<0] *= -1
    visible = (np.abs(facing)>.54)&(np.abs(n[:,1])<.52)
    n,mask = n[visible],mask[visible]
    p = launch[mask]-dist[mask,None]*axis
    p += .003*n
    depth = np.full(h*w,255,'f4')
    depth[mask] = dist[mask]
    return mask, p, n, depth.reshape(h,w)


def denoise(image,depth):
    # Neighbours across a window reveal, roof line or alley must not
    # exchange illumination. Empty pixels are rejected again in the shader.
    result = np.zeros_like(image)
    weights = np.zeros_like(depth)
    for y in range(-2,3):
        for x in range(-2,3):
            z = np.roll(depth,(y,x),axis=(0,1))
            r = np.exp(-.52*(x*x+y*y)-np.square((z-depth)/.15))
            weights+=r
            result += np.roll(image,(y,x),axis=(0,1))*r[:,:,None]
    return result/weights[:,:,None]


def bake(bounces=BOUNCES,dest=OUT, *, gold_only=False):
    entries,scenes,step = charts()
    world = EmbreeScene()
    geom, colors = mesh(world,chain(terrain(),occluders()))
    world.run(np.float32([[0,200,0]]),np.float32([[0,-1,0]]))
    tracer = DiffuseTransport(world,colors,[sunlight(*v) for v in LIGHTS.values()],bounces,gold_only=gold_only)
    # UV offsets, orthographic depth origin, and array layer per projection.
    layout = {}
    depth = np.full((H,W,4),255,'u1')
    illumination = np.zeros((len(LIGHTS),LAYERS,H,W,4),'u1')
    all_samples, all_normals, records = [],[],[]
    count = 0
    for e in entries:
        mask,p,n,z = receivers(e,scenes[e['uid']][0],step)
        row = layout.setdefault(e['uid'],[None]*4)
        row[e['k']] = [e['x0']+1-e['u']/step,e['y0']+1-e['y']/step,e['depth'],e['layer']]
        all_samples.append(p)
        all_normals.append(n)
        records.append((e,slice(count,count+len(p)),mask,z))
        count+=len(p)
    positions = np.concatenate(all_samples)
    normals = np.concatenate(all_normals)
    log(count,'surface points')
    channels = 3*len(LIGHTS)
    result = np.empty((count,channels+1),'f4')
    phase = np.arange(SAMPLES,dtype='f4')*2.399963
    strata = np.arange(SAMPLES,dtype='f4')

    def trace(ids):
        rng = np.random.default_rng(int(ids[0])+1117)
        n = normals[ids]
        u = np.column_stack((n[:,2],np.zeros_like(n[:,0]),-n[:,0]))
        u /= np.linalg.norm(u,axis=1,keepdims=True)
        v = np.cross(n,u)
        radius2 = (strata+rng.random((len(ids),1),dtype='f4'))/SAMPLES
        radius = np.sqrt(radius2)
        az = phase+rng.random((len(ids),1),dtype='f4')*6.283185
        rays = (np.sqrt(1-radius2)[:,:,None]*n[:,None] +
                (radius*np.cos(az))[:,:,None]*u[:,None]+(radius*np.sin(az))[:,:,None]*v[:,None])
        d,light = tracer.trace(np.repeat(positions[ids],SAMPLES,axis=0),rays.reshape(-1,3),rng,far=135.)
        result[ids,:channels] = light.reshape(-1,SAMPLES,channels).mean(1)
        sky = rays[:,:,1]>0.
        result[ids,channels] = (sky & (d.reshape(-1,SAMPLES)>=135.)).sum(1)/np.maximum(1,sky.sum(1))
    batch = np.array_split(np.arange(count),count//2048+1)
    with ThreadPoolExecutor(8) as pool:
        for i,_ in enumerate(pool.map(trace,batch)):
            if i%100==0:
                log('facade',i,'/',len(batch))
    gains = [2./radiance_range(key) for key in LIGHTS]
    for e,span,mask,z in records:
        layer,x,y = e['layer'], e['x0'], e['y0']
        h,w = z.shape
        img = np.zeros((h*w,channels+1),'f4')
        img[mask] = result[span]
        smooth = denoise(img.reshape(h,w,channels+1),z)
        for k in range(len(LIGHTS))[tracer.active]:
            field = illumination[k,layer,y:y+h,x:x+w]
            field[:,:,:3] = np.round(255*np.sqrt(np.clip(smooth[:,:,3*k:3*k+3]*gains[k],0,1)))
            field[:,:,3] = np.round(255*np.clip(smooth[:,:,channels],0,1))
        # Integer metres plus a fractional byte. Bilinear filtering preserves
        # the combined depth, also when crossing an integer metre boundary.
        depth[y:y+h,x:x+w,layer*2] = np.floor(z).astype('u1')
        depth[y:y+h,x:x+w,layer*2+1] = np.round(255*(z%1)).astype('u1')
    outputs = [(key+'-wall',atlas) for key, atlas in zip(LIGHTS,illumination)]
    for name,atlas in [('wall-depth',depth), *outputs]:
        if gold_only and name != 'gold-wall':
            continue
        data = gzip.compress(atlas.tobytes(),compresslevel=4,mtime=0)
        (dest/(name+'.bin')).write_bytes(data)
        log(name,len(data),'bytes')
    info = dict(tiles=LAYERS,step=step,axes=AXES[:,[0,2]].tolist(),lights=LIGHTS,samples=SAMPLES,
                receivers=count,bounces=bounces,faces=layout)
    (dest/'walls.json').write_text(json.dumps(info,separators=(',',':'))+'\n')


if __name__=='__main__':
    bake()
