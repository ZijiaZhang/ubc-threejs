"""Resumable campus surface bake. Publish only closed, completely encoded meshes."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import shutil
import time
import traceback
import zlib

import numpy as np
from PIL import Image

import atlas_meshes as meshes
from atlas_charts import unwrap_batch
from atlas_layout import place, pages, vertex_map, SPAN, COLUMNS
from atlas_raster import rasterize, smooth, dilate
from atlas_trace import AtlasTracer
from bounce import log

WORK = meshes.ROOT / 'test-results/atlas'
OUT = WORK/'out'
KEYS = ('sky','sun','gold','night')
PART = 384*1024
SIZE = 642
SAMPLES = 6


def atomic(file, data):
    tmp = file.with_suffix(file.suffix+'.tmp')
    tmp.write_bytes(data)
    # Windows refuses to replace a file while the progress page or a virus
    # scanner has it open. Wait for the reader instead of ending the bake.
    for attempt in range(80):
        try:
            tmp.replace(file)
            return
        except PermissionError:
            if attempt == 79:
                raise
            time.sleep(min(.5, .005*2**attempt))


def save(file, data):
    atomic(file, json.dumps(data, separators=(',',':'), allow_nan=False).encode())


def parts(folder, name, data):
    count = 0
    for i in range(0, len(data), PART):
        atomic(folder/f'{name}-{count}.bin', data[i:i+PART])
        count += 1
    return count


def webp(pixels, mask, sky):
    buf = BytesIO()
    image = Image.fromarray(pixels)
    # Keep the original 5 cm lattice. Do not resize the sky to a coarser layer.
    image.save(buf,format='WEBP',quality=88 if sky else 84,method=4)
    data = buf.getvalue()
    with Image.open(BytesIO(data)) as src:
        decoded = np.asarray(src.convert(image.mode))
    err = (decoded[mask].astype('f4')-pixels[mask])
    rms = float(np.mean(err*err)**.5)
    return data, round(rms,3)


def encode(folder, page, box, values, labels, pool):
    mask = labels>0
    filtered = dilate(smooth(values,labels),labels)
    np.clip(filtered,0,1,out=filtered)
    np.sqrt(filtered[:,:,1:],out=filtered[:,:,1:])
    encoded = np.rint(filtered*255).astype('u1')
    planes = [encoded[:,:,0]]+[encoded[:,:,i:i+3] for i in (1,4,7)]
    jobs = [pool.submit(webp,p,mask,i==0) for i,p in enumerate(planes)]
    counts, errors, sizes = [], [], []
    for key,job in zip(KEYS,jobs):
        data, rms = job.result()
        counts.append(parts(folder,f'{page}-{key}',data))
        errors.append(rms)
        sizes.append(len(data))
    return [page,*box,*counts],sizes,errors


def bake(row, base, tracer, pool):
    folder = OUT/str(base)
    folder.mkdir(exist_ok=True)
    if (folder/'done.json').exists():
        if json.loads((folder/'done.json').read_bytes())[0] != row['id']:
            raise ValueError('Immutable mesh ID mismatch')
        return 'done'
    meta = WORK/'state'/str(base)
    meta.mkdir(parents=True,exist_ok=True)
    if (meta/'empty').exists():
        return 'empty'
    xyz, faces, mask = meshes.read_mesh(row)
    charts = unwrap_batch(xyz,faces,mask)
    if len(charts.faces)==0:
        atomic(meta/'empty',row['id'].encode())
        return 'empty'
    uv = place(charts)
    mapping = vertex_map(len(xyz),charts,uv)
    uvparts = parts(folder,'uv',mapping)
    check = zlib.crc32(mapping)
    log(row['id'],base,len(charts.faces),'faces',len(charts.vertex_offsets)-1,'charts',len(mapping),'UV bytes')
    index, total, samples = [], len(mapping), 0
    borders = {}
    for page,ids,labels in pages(charts,uv):
        if (WORK/'STOP').exists():
            return 'stop'
        if shutil.disk_usage(WORK).free < 9_000_000_000:
            raise SystemExit('Low disk space. Check free space before resuming.')
        x,y = page%COLUMNS, page//COLUMNS
        path = meta/f'{page}.json'
        prior = json.loads(path.read_bytes()) if path.exists() else None
        if prior and prior['signature']==check:
            saved = prior
            with np.load(meta/f'{page}.npz') as seam:
                borders[page]=(seam['right'],seam['bottom'])
        else:
            points,normals,chart = rasterize(charts.xyz,uv,ids,labels,x,y)
            live = chart>0
            if not live.any():
                continue
            p = points[live]
            box = [round(float(v),3) for v in np.r_[p.min(axis=0),p.max(axis=0)]]
            # Adjacent pages share two sample lines before spatial filtering.
            light = np.zeros((SIZE,SIZE,10),'f4')
            light[live] = tracer.sample(p,normals[live],base+page,samples=SAMPLES)
            if x and page-1 in borders:
                light[:,:2] = borders[page-1][0]
            if page-COLUMNS in borders:
                light[:2] = borders[page-COLUMNS][1]
            right,bottom = light[:,-2:].copy(),light[-2:].copy()
            borders[page] = (right,bottom)
            entry,sizes,errors = encode(folder,page,box,light,chart,pool)
            np.savez(meta/f'{page}.npz',right=right,bottom=bottom)
            saved = dict(entry=entry,sizes=sizes,rms=errors,samples=len(p),signature=check)
            save(path,saved)
            log('Page',base,page,len(p),'points',sum(sizes),'WebP bytes',errors)
        borders.pop(page-COLUMNS,None)
        index.append(saved['entry'])
        samples += saved['samples']
        total += sum(saved['sizes'])
    if not index:
        raise ValueError('Mesh generated no atlas pages')
    save(meta/'summary.json',dict(id=row['id'],base=base,triangles=len(charts.faces),
         charts=len(charts.vertex_offsets)-1,points=samples,bytes=total,pages=len(index)))
    save(folder/'done.json',[row['id'],base,uvparts,index])
    log('Finished',row['id'],len(index),'pages',samples,'points',total,'bytes')
    return 'done'


def queue():
    first = ['props/cells/0_0_-1_0','ground/cells/SEC_005_013.25','buildings/VBL10376',
             'props/cells/1_0_-1_0','props/cells/1_0_-2_2','ground/cells/SEC_004_013.34',
             'ground/cells/SEC_005_013.27','ground/cells/SEC_004_013.36']
    def rank(item):
        _,row = item
        if row['id'] in first:
            return -1000+first.index(row['id'])
        x,z,r,b = row['box']
        dx,dz = (x+r)*.5,(z+b)*.5
        d = min(np.hypot(dx-a,dz-bz) for a,bz in ((4,-48),(43,-49),(-87,-70),(193,413),(224,523)))
        return float(d)+{'prop':0,'ground':1,'building':16,'museum':7}[row['kind']]
    return sorted([(1+i*SPAN,r) for i,r in enumerate(sorted(meshes.list_meshes(),key=lambda row:row['id']))],key=rank)


def run(tracer):
    OUT.mkdir(parents=True,exist_ok=True)
    rows = queue()
    progress = dict(total=len(rows),done=0,empty=0,errors=[])
    save(WORK/'queue.json',rows)
    with ThreadPoolExecutor(4) as pool:
        for base,row in rows:
            if (WORK/'STOP').exists():
                break
            try:
                state = bake(row,base,tracer,pool)
                if state=='stop':
                    break
                progress[state]+=1
            except Exception as e:
                traceback.print_exc()
                progress['errors'].append([base,row['id'],str(e)])
                if len(progress['errors'])>=8:
                    save(WORK/'progress.json',progress)
                    raise
            progress['time']=int(time.time())
            save(WORK/'progress.json',progress)
    log('Stopped' if (WORK/'STOP').exists() else 'Complete',progress)


if __name__ == '__main__':
    with AtlasTracer(workers=10) as worker:
        run(worker)
