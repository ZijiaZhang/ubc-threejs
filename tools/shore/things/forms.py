"""Numpy shapes and noise for ShoreThings.py. No Blender in here."""
import numpy as np

def unit(v): return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def srgb(h):
    h=h.lstrip('#'); return np.array([int(h[i:i+2],16) for i in (0,2,4)])/255
def linear(c): c=np.asarray(c,float); return np.where(c<=.04045,c/12.92,((np.maximum(c,0)+.055)/1.055)**2.4)
def coded(c): c=np.clip(c,0,1); return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)

def _hash(i,seed):
    i=i.astype(np.int64)
    n=(i[...,0]*73856093)^(i[...,1]*19349663)^(i[...,2]*83492791)^(seed*2654435761&0x7fffffff)
    n=n&0xffffffff
    n=(n^(n>>13))*1274126177&0xffffffff; n=(n^(n>>16))*2246822519&0xffffffff; n=n^(n>>13)
    return n&0xffffffff
def _grad(i,seed):
    h=_hash(i,seed)
    a=(h&0xffff)/65536*2*np.pi; z=((h>>16)&0xffff)/32768-1
    r=np.sqrt(np.maximum(0,1-z*z)); return np.stack([r*np.cos(a),r*np.sin(a),z],-1)
def noise(p,seed=0):
    """Gradient noise, about -.7 .. .7"""
    p=np.asarray(p,float); f=np.floor(p); t=p-f; i=f.astype(np.int64); w=t*t*t*(t*(t*6-15)+10); out=0
    for c in range(8):
        o=np.array([c&1,c>>1&1,c>>2&1])
        g=_grad(i+o,seed); d=(g*(t-o)).sum(-1)
        out=out+d*np.prod(np.where(o,w,1-w),-1)
    return out
def fbm(p,seed=0,octaves=4,gain=.5,lac=2.03):
    a=1; s=0; p=np.asarray(p,float)
    for k in range(octaves): s=s+a*noise(p,seed+17*k); a*=gain; p=p*lac+11.3
    return s
def cells(p,seed=0):
    """Nearest jittered cell: distance, second distance, cell key, vector from its centre"""
    p=np.asarray(p,float); i=np.floor(p).astype(np.int64)
    d1=np.full(p.shape[:-1],9.); d2=d1.copy(); key=np.zeros(p.shape[:-1],np.int64); off=np.zeros(p.shape)
    for x in (-1,0,1):
        for y in (-1,0,1):
            for z in (-1,0,1):
                j=i+np.array([x,y,z]); h=_hash(j,seed)
                c=j+np.stack([(h&1023)/1023,(h>>10&1023)/1023,(h>>20&1023)/1023],-1)*.8+.1
                v=p-c; d=np.linalg.norm(v,axis=-1); m=d<d1
                d2=np.where(m,d1,np.minimum(d2,d)); d1=np.where(m,d,d1); key=np.where(m,h,key); off=np.where(m[...,None],v,off)
    return d1,d2,key,off
def facets(p,seed,tilt):
    """Broken faces: every cell is a small plane with a tilt of its own"""
    d1,d2,key,off=cells(p,seed); r=np.random.default_rng(seed)
    a=(key&1023)/1023*2*np.pi; b=(key>>10&1023)/1023; z=(key>>20&1023)/1023*2-1
    s=np.stack([np.cos(a)*np.sqrt(1-z*z),np.sin(a)*np.sqrt(1-z*z),z],-1)
    return (s*off).sum(-1)*tilt+(b-.5)*tilt*.45

def icosphere(n):
    t=(1+5**.5)/2
    v=np.array([[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],[0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]],float)
    f=np.array([[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]])
    v=unit(v)
    for _ in range(n):
        e=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),1); u,inv=np.unique(e,axis=0,return_inverse=True); inv=inv.reshape(3,-1)
        m=unit(v[u].mean(1)); k=len(v); v=np.concatenate([v,m]); a,b,c=inv+k
        f=np.concatenate([np.stack([f[:,0],a,c],1),np.stack([f[:,1],b,a],1),np.stack([f[:,2],c,b],1),np.stack([a,b,c],1)])
    return v,f

# ------------------------------------------------------------------ stones
def rubble(seed,size,cuts,steps,sharp=42,rough=1.):
    """One blasted block, long side 1 m. Returns dense vertices, faces, and per vertex which split face it lies on."""
    r=np.random.default_rng(seed); u,f=icosphere(6)
    half=np.array(size)/2; n=[]; d=[]
    for k in range(3):
        for s in (-1,1):
            v=np.zeros(3); v[k]=s; v=v+r.normal(0,.15,3); v/=np.linalg.norm(v); n.append(v); d.append(half[k]*r.uniform(.88,1.06))
    for _ in range(cuts):
        v=unit(r.choice([-1,1],3)*r.uniform(.25,1,3)*np.array([1,1,1])); reach=(np.abs(v)*half).sum(); n.append(v); d.append(reach*r.uniform(.60,.84))
    n=np.array(n); d=np.array(d)
    def radius(dist):
        q=np.maximum(u@n.T,0)/dist
        return (q**sharp).sum(1)**(-1/sharp), q.argmax(1)
    rad,face=radius(d[None])
    p=u*rad[:,None]
    # some faces broke in two levels
    D=np.repeat(d[None],len(u),0)
    for k in range(steps):
        i=r.integers(0,6); t=unit(np.cross(n[i],r.normal(size=3))); line=p@t+.05*fbm(p*4,seed+k+90,3)
        at=r.uniform(-.18,.22)*size[0]; D[:,i]-=r.uniform(.035,.09)*smooth(at-.012,at+.012,line)
    rad,face=radius(D); p=u*rad[:,None]
    q=p+.05*np.stack([fbm(p*3,seed+s,2) for s in (1,2,3)],-1)
    h=.030*facets(q*np.array([3.1,3.6,4.2]),seed+5,1.)+.013*facets(q*8.5,seed+6,1.)+.010*fbm(p*9,seed+7,4)
    # chipped edges: where two planes meet, bits are missing
    s=np.sort(np.maximum(u@n.T,0)/D,1); edge=smooth(.93,1.,s[:,-2]/s[:,-1]); chip=np.maximum(0,fbm(p*6,seed+8,3)-.05)
    h=h*rough-.055*edge*chip-.006*edge
    p=p+u*h[:,None]
    return p,f,face,edge

def block(seed,size,cuts=5,worn=0.,steps=3,tilt=.16):
    """A quarried block that has lain in the surf, long side 1 m. worn 0 = corners broken off, 1 = nearly a boulder.
    Edges are round by 5 to 12 % of the size and here and there still sharp; large faces break in low steps. Returns like rubble()."""
    r=np.random.default_rng(seed); u,f=icosphere(6); half=np.array(size)/2; n=[]; d=[]
    for k in range(3):
        for s in (-1,1): v=np.zeros(3); v[k]=s; v=unit(v+r.normal(0,tilt,3)); n.append(v); d.append(half[k]*r.uniform(.86,1.06))
    for _ in range(cuts): v=unit(r.choice([-1,1],3)*r.uniform(.15,1,3)); reach=(np.abs(v)*half).sum(); n.append(v); d.append(reach*r.uniform(.56,.80))
    n=np.array(n); D=np.repeat(np.array(d)[None],len(u),0); c=np.maximum(u@n.T,0)
    soft=lambda D,s:((c/D)**s).sum(1)**(-1/s)
    p=u*soft(D,30)[:,None]
    for k in range(6):      # main faces: a low step where a slab came off
        if r.random()>.35*steps: continue
        t=unit(np.cross(n[k],r.normal(size=3))); line=p@t+.09*fbm(p*2.2,seed+90+7*k,2)+.02*fbm(p*9,seed+97+7*k,2); at=r.uniform(-.20,.24)*size[0]; D[:,k]-=r.uniform(.022,.052)*smooth(at-.008-.02*worn,at+.008+.02*worn,line)
    crisp=smooth(-.02,.28,fbm(p*2.2+4,seed+61,2))*(1-worn); rad=soft(D,9+4*(1-worn))*(1-crisp)+soft(D,20)*crisp; face=(c/D).argmax(1); p=u*rad[:,None]
    q=p+.06*np.stack([fbm(p*3,seed+s,2) for s in (1,2,3)],-1)
    h=(.020-.010*worn)*facets(q*np.array([2.2,2.6,3.0]),seed+5,1.)+(.011-.006*worn)*facets(q*6.5,seed+6,1.)+(.016+.030*worn)*fbm(p*1.5,seed+9,2)+(.012-.004*worn)*fbm(p*6,seed+7,3)
    s=np.sort(c/D,1); edge=smooth(.86,1.,s[:,-2]/s[:,-1]); chip=np.maximum(0,fbm(p*4.2,seed+8,3)-.02); p=p+u*(h-(.085-.055*worn)*edge*chip-.008*edge)[:,None]
    return p,f,face,edge
def relax(p,f,turns=3):
    e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); k=len(p); c=np.bincount(e[:,0],minlength=k)+np.bincount(e[:,1],minlength=k); q=p.copy()
    for _ in range(turns): q=np.stack([np.bincount(e[:,0],q[e[:,1],i],k)+np.bincount(e[:,1],q[e[:,0],i],k) for i in range(3)],-1)/c[:,None]
    return q

def boulder(seed,size,flat=.35,lumps=.05,sharp=3.2,pits=0.):
    """A stone rolled round: soft block, a few worn flats"""
    r=np.random.default_rng(seed); u,f=icosphere(6); half=np.array(size)/2
    q=np.abs(u)/half; rad=(q**sharp).sum(1)**(-1/sharp)
    for _ in range(5):
        v=unit(r.normal(size=3)); reach=np.sqrt(((v*half)**2).sum())*r.uniform(.82,.97)
        c=u@v; lim=np.where(c>.05,reach/np.maximum(c,.05),9); k=60*flat
        rad=np.minimum(rad,lim)*(1-flat*.0)+0*k if flat>.6 else -np.log(np.exp(-rad*22)+np.exp(-np.minimum(lim,3)*22))/22
    p=u*rad[:,None]
    h=lumps*fbm(p*1.9,seed+1,3)+lumps*.32*fbm(p*6,seed+2,4)
    if pits: h-=pits*np.maximum(0,.30-cells(p*11,seed+3)[0])
    p=p+u*h[:,None]
    return p,f,np.zeros(len(u),int),np.zeros(len(u))

def occlusion(p,f,n,rays=24,reach=.35,seed=0):
    """Cavity shade from curvature of the dense body: 0 deep .. 1 free"""
    e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); k=len(p)
    q=p.copy(); c=np.bincount(e[:,0],minlength=k)+np.bincount(e[:,1],minlength=k)
    for _ in range(rays):
        s=np.stack([np.bincount(e[:,0],q[e[:,1],i],k)+np.bincount(e[:,1],q[e[:,0],i],k) for i in range(3)],-1); q=s/c[:,None]
    return ((p-q)*n).sum(1)   # + sticks out, - lies in a hollow
def normals(p,f):
    a=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]); n=np.stack([sum(np.bincount(f[:,k],a[:,i],len(p)) for k in range(3)) for i in range(3)],-1); return unit(n)
