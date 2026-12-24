"""Is a face of any piece inside out? WebGPU hides it, WebGL shows stripes of shadow. Each kind is built once with every look and either
side, thrown at the origin and looked at from far outside: a ray that first meets the back of a triangle has found one."""
import numpy as np
import folders  # noqa: F401  finds the codec
import outer_codec as oc
from foliage import hedge, shrub, wildbush
from masonry import wall, pillar, fence, rail, gate
from cars import car
flat=lambda x,z: np.zeros_like(np.asarray(x,float))+.03*np.asarray(x,float)
def looks(o,n=1500,seed=1):
    "share of rays from outside that meet a back first"
    x,t=o['xyz'].astype(float),o['tri']
    if not len(t): return 0.,0
    rng=np.random.default_rng(seed); a,b,c=x[t[:,0]],x[t[:,1]],x[t[:,2]]; q=np.cross(b-a,c-a); w=np.linalg.norm(q,axis=1); k=rng.choice(len(t),n,p=w/w.sum()); u=rng.random((n,2)); f=u.sum(1)>1; u[f]=1-u[f]
    P=a[k]+u[:,:1]*(b[k]-a[k])+u[:,1:]*(c[k]-a[k]); D=rng.normal(size=(n,3)); D[:,1]=np.abs(D[:,1])*.6+.05; D/=np.linalg.norm(D,axis=1)[:,None]; O=P+D*60; back=0; worst={}
    for o_,d,i in zip(O,-D,k):
        e1,e2=b-a,c-a; h=np.cross(d,e2); det=(e1*h).sum(1); ok=np.abs(det)>1e-12; inv=np.where(ok,1/np.where(ok,det,1),0); s=o_-a; uu=(s*h).sum(1)*inv; qv=np.cross(s,e1); vv=(d*qv).sum(1)*inv; tt=(e2*qv).sum(1)*inv; hit=ok&(uu>=-1e-9)&(vv>=-1e-9)&(uu+vv<=1+1e-9)&(tt>1e-6)
        if not hit.any(): continue
        j=np.flatnonzero(hit); j=j[np.argmin(tt[j])]
        if q[j]@d>0: back+=1; key=tuple(np.round(q[j]/w[j],1)+0.); worst[key]=worst.get(key,0)+1
    return back/n,[' '.join('%.1f'%c for c in k) for k,_ in sorted(worst.items(),key=lambda v:-v[1])[:3]]
L=[(0,0),(4.,.6),(9.,.8)]; T=[('car '+f,lambda f=f:car(0,0,.4,f,(150,154,158),flat,3)) for f in('suv','saloon','hatch','mini')]
for sd in(-1,1):
    T+=[(f'wall {k} {sd}',lambda k=k,sd=sd:wall(L,flat,.7,k,3,sd)) for k in('field','block','render')]+[(f'fence {k} {sd}',lambda k=k,sd=sd:fence(L,flat,1.8,k,3,sd)) for k in('new','old')]+[(f'gate {k} {sd}',lambda k=k,sd=sd:gate([(0,0),(4,.3)],flat,1.8,k,3,sd)) for k in('bars','panel','slats')]
T+=[('rail',lambda:rail(L,flat,1.1,3))]+[(f'pillar {k}',lambda k=k:pillar((0,0,0),.4,1.9,k,3,lamp=True)) for k in('field','block','render')]
T+=[(f'hedge {l} {f}',lambda l=l,f=f:hedge(L,flat,2.2,1.1,l,.3,3,face=f)[:2]) for l,f in(('cedar',-1),('laurel',1),('shaggy',0),('box',2))]+[('shrub',lambda:shrub(0,0,flat,.8,1.4,'rhodo',3)),('big shrub',lambda:shrub(0,0,flat,2.2,3.4,'thicket',3))]
T+=[(f'wild bush {r} {k}',lambda r=r,k=k:wildbush(0,0,flat,r,r*2.1,'thicket',k)) for r,k in((.7,3),(1.3,8),(1.9,21),(2.4,40))]
bad=0
for name,f in T:
    for lod,m in zip(('near','far'),f()):
        s,w=looks(m.arrays())
        if s>.02: bad+=1; print('INSIDE OUT %s %s: %.1f %% of the rays, normals %s'%(name,lod,100*s,w))
print(len(T),'kinds looked at,',bad,'with backs outside'); raise SystemExit(bad>0)
