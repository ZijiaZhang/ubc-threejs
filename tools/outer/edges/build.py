"""Hedges, garden walls, fences, gates and shrubs of the outer map as object files.

    python build.py [--window x0 x1 z0 z1] [--out folder]     after layout.py

Writes <out>/<id>.npz (near, far) for every entry of work/layout.json, <out>/solid.json for the walker and,
for the whole map, the blockers of the light trace.
"""
import sys, os, json, time
import numpy as np
from multiprocessing import Pool
import layout as ly
from terrain import ground, street, CACHE
from foliage import hedge, shrub, wildbush, oc
from beds import mass
from gardens import shed
from masonry import wall, pillar, fence, rail, gate
from cars import car, FORMS
from shelter import shelter
OCC=''
def height_of(p): y=ground(np.array([p[0]]),np.array([p[1]]))[0]; return float(y)
def make(i):
    t=i['type']
    if t=='hedge': return hedge(i.get('whole') or i['line'],ground,i['height'],i['thick'],i['leaf'],i['loose'],i['seed'],0.,i['face'],holes=.05+.05*i['old'],hem=i['hem'],skirt=i['skirt'],old=i['old'],lobe=i.get('lobe',0.),cut=i.get('cut'),step=i.get('step') or (.68 if 'whole' in i or i.get('lobe') else .88))[:2]
    if t=='bed': return mass(i.get('whole') or i['line'],ground,i['width'],i['height'],i['mix'],i['seed'],i['plant'],i['loose'],i.get('wild',False),i.get('cut'),step=i.get('step'),rows=i.get('rows'))
    if t=='shelter': return shelter(*i['at'],i['yaw'],street,i['seed'])
    if t=='shed': return shed(*i['at'],i['yaw'],ground,i['size'],i['look'],i['seed'])
    if t=='car': return car(*i['at'],i['yaw'],i['form'],i['paint'],street if i.get('curb') else ground,i['seed'],lean=bool(i.get('curb')))
    if t=='shrub' and i.get('ball'): return shrub(*i['at'],ground,i['radius'],i['height'],i['leaf'],i['seed'],ball=True)
    if t=='shrub': return (wildbush if i.get('wild') else shrub)(*i['at'],ground,i['radius'],i['height'],i['leaf'],i['seed'])
    if t=='wall': return wall(i['line'],ground,i['height'],i['look'],i['seed'],i['side'])
    if t=='pillar':
        # both sides of the drive: turn with the lot line
        d=i['dir']; return pillar((i['at'][0],height_of(i['at']),i['at'][1]),np.arctan2(d[0],-d[1]),i['height'],i['look'],i['seed'],lamp=ly.R(i['seed'],91)<.25 and i['height']>1.6)
    if t=='fence': return fence(i['line'],ground,i['height'],i['look'],i['seed'],i['side'])
    if t=='rail': return rail(i['line'],ground,i['height'],i['seed'])
    if t=='gate': return gate(i['line'],ground,i['height'],i['look'],i['seed'],i['side'])
def solid(i):
    t=i['type']; out=[]
    if t=='car': x,z=i['at']; y=height_of((x,z)); h=FORMS[i['form']]['L']/2-.35; c,s=np.cos(i['yaw'])*h,np.sin(i['yaw'])*h; return [dict(a=[x-c,y,z-s],b=[x+c,y,z+s],r=.77,h=1.5)]
    if t=='shelter':                                                        # the wall behind, the closed end, the pole
        x,z=i['at']; y=height_of((x,z)); u=np.array([np.cos(i['yaw']),np.sin(i['yaw'])]); v=np.array([-u[1],u[0]]); p=np.array([x,z]); at=lambda a,e: [round(float((p+u*a+v*e)[0]),3),round(y,3),round(float((p+u*a+v*e)[1]),3)]
        return [dict(a=at(-1.8,-.62),b=at(1.8,-.62),r=.06,h=2.5),dict(a=at(-1.8,-.6),b=at(-1.8,.6),r=.07,h=2.5),dict(a=at(-.7,-.3),b=at(1.4,-.3),r=.2,h=.5),dict(a=at(1.8,.60),b=at(1.8,.64),r=.05,h=2.5),dict(a=at(2.85,1.0),b=at(2.85,1.05),r=.05,h=2.7)]
    if t=='shrub':
        if i['radius']<.75 or i['height']<1.: return out
        x,z=i['at']; y=height_of((x,z)); r=i['radius']*.55; return [dict(a=[x-r*.4,y,z],b=[x+r*.4,y,z],r=round(r,3),h=round(i['height']*.8,3))]
    if t=='pillar': x,z=i['at']; y=height_of((x,z)); return [dict(a=[x-.05,y,z],b=[x+.05,y,z],r=.27,h=i['height']+.1)]
    if t=='shed': x,z=i['at']; y=height_of((x,z)); w,b,h=i['size']; c,s=np.cos(i['yaw'])*(w-b)/2,np.sin(i['yaw'])*(w-b)/2; return [dict(a=[round(x-c,3),round(y,3),round(z-s,3)],b=[round(x+c,3),round(y,3),round(z+s,3)],r=round(b/2,3),h=round(h+.3,3))]
    H=i['height'] if np.isscalar(i['height']) else float(np.mean(i['height']))
    if t=='bed' and H<1.: return out                                          # low plants: one steps through them
    r={'hedge':i.get('thick',1)/2-.04,'bed':max(.1,i.get('thick',1)/2-.25),'wall':.21,'fence':.07,'rail':.06,'gate':.07}[t]; p=np.array(i['line'])[[0,-1] if i.get('rows') else slice(None)]; q=[p[0]]
    for a,b in zip(p[:-1],p[1:]):                                            # short pieces follow the ground
        n=max(1,int(np.ceil(np.hypot(*(b-a))/6))); q+=[a+(b-a)*k/n for k in range(1,n+1)]
    q=np.array(q); y=ground(q[:,0],q[:,1]); y=np.where(np.isfinite(y),y,np.nanmedian(y))
    for a,b,u,v in zip(q[:-1],q[1:],y[:-1],y[1:]): out.append(dict(a=[round(float(a[0]),3),round(float(u),3),round(float(a[1]),3)],b=[round(float(b[0]),3),round(float(v),3),round(float(b[1]),3)],r=round(r,3),h=round(H,3)))
    return out
def behind(i):
    "thin rails, small shrubs, and what stands low in the back gardens: nobody sees it from where the far tiles begin"
    return i['type'] in('shed','rail') or i['type']=='shrub' and i['radius']<1.1 or i['id'].startswith(('rear','side')) and (i['type']=='fence' or float(np.max(i['height']))<2.3)
def one(a):
    i,out=a
    try:
        near,far=make(i); far=oc.Mesh() if behind(i) else far; oc.write_object('%s/%s.npz'%(out,i['id']),near,far,quiet=True); f=far.arrays(); return i['id'],near.triangles,far.triangles,oc.check(near.arrays())+oc.check(f),solid(i),(f['xyz'],f['tri'],f['finish'][:,:3])
    except Exception as e: return i['id'],0,0,['FAILED %r'%e],[],None
if __name__=='__main__':
    a=sys.argv[1:]; out=ly.OUT; items=json.load(open(CACHE+'/layout.json')); win=None
    if '--out' in a: out=a[a.index('--out')+1]
    if '--window' in a: win=[float(v) for v in a[a.index('--window')+1:][:4]]; items=[i for i in items if win[0]<(i.get('at') or i['line'][0])[0]<win[1] and win[2]<(i.get('at') or i['line'][0])[1]<win[3]]
    os.makedirs(out,exist_ok=True); assert len({i['id'] for i in items})==len(items),'two pieces with one name'; keep={i['id']+'.npz' for i in items}
    for f in os.listdir(out):
        if f.endswith('.npz') and f not in keep: os.remove(out+'/'+f)
    ground([500.],[-500.]); t=time.time(); S=[]; X=[];T=[];C=[];k=0; n=f_=odd=0; types={}
    with Pool(3) as p:
        for (id_,a_,b_,doubt,so,occ),i in zip(p.imap(one,[(i,out) for i in items],chunksize=8),items):
            small=[d for d in doubt if d.split()[1:2]==['triangles'] and int(d.split()[0])<=12]; odd+=len(small)      # a leaf or two at a hollow of a hedge
            if len(doubt)>len(small): print(id_,doubt)
            n+=a_; f_+=b_; S+=so; q=types.setdefault(i['type']+(' %s'%i['look'] if 'look' in i else ''),[0,0,0]); q[0]+=1; q[1]+=a_; q[2]+=b_
            if occ: X.append(occ[0]); T.append(occ[1]+k); C.append(occ[2]); k+=len(occ[0])
    oc.write_solid(out+'/solid.json',outlines=[],walls=S,ramps=[])
    if OCC: np.savez_compressed(OCC,xyz=np.concatenate(X).astype('f4'),tri=np.concatenate(T).astype('i4'),rgb=np.concatenate(C).astype('u1'))
    print(f'{len(items)} pieces, near {n} and far {f_} triangles, {len(S)} blocks, {odd} pieces with a few triangles against their normals, {time.time()-t:.0f} s'); 
    for q in sorted(types.items()): print('  ',*q)
