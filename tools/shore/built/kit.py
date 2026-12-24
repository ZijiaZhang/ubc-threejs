"""Shapes for built things, plain numpy, used by build.py in the .venv and by ShoreBuilt.py inside Blender.

Everything is collected as triangles with corner normals, a colour (sRGB 0..255), the code byte of section 3.1 (material, grain axis, moss) and uv
(metres along and across the grain where the grain runs in no main direction). Metres, y up. Nothing here is straight or clean: every shape takes a seed."""
import math,os,sys
import numpy as np
_here=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(_here,'..','load'))
import codec
M={n:i for i,n in enumerate(codec.MATERIALS)}
def rgb(h): return np.array([int(h[i:i+2],16) for i in (1,3,5)],float)
def unit(v):
    v=np.asarray(v,float); return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def noise(p,scale=1.,seed=0):
    """Smooth value noise, about -1..1. p (n,3)."""
    q=np.asarray(p,float)/scale; i=np.floor(q).astype(np.int64); f=q-i; f=f*f*(3-2*f); out=np.zeros(len(q))
    for c in range(8):
        o=np.array([c&1,c>>1&1,c>>2&1]); k=i+o; w=np.where(o,f,1-f).prod(1)
        h=(k[:,0]*73856093)^(k[:,1]*19349663)^(k[:,2]*83492791)^(seed*2654435761&0x7fffffff); h=(h^(h>>13))*1274126177&0x7fffffff; h^=h>>16
        out+=w*((h&0xffff)/32767.5-1)
    return out
def fbm(p,scale=1.,seed=0,n=3): return sum(noise(p,scale/2**k,seed+17*k)*.55**k for k in range(n))/1.7
def mix(a,b,t): t=np.clip(np.asarray(t,float),0,1); t=t[...,None] if np.ndim(t) else t; return np.asarray(a,float)*(1-t)+np.asarray(b,float)*t
def smooth(a,b,x): t=np.clip((np.asarray(x,float)-a)/(b-a),0,1); return t*t*(3-2*t)

class Soup:
    def __init__(s): s.P=[];s.N=[];s.C=[];s.K=[];s.U=[];s.T=[];s.n=0
    def add(s,p,n,c,mat,t,grain=0,moss=False,uv=None):
        p=np.asarray(p,float).reshape(-1,3); k=len(p); t=np.asarray(t,int).reshape(-1,3)
        if not len(t): return s
        s.P.append(p); s.N.append(np.broadcast_to(np.asarray(n,float),(k,3)).copy()); s.C.append(np.broadcast_to(np.asarray(c,float),(k,3)).copy())
        code=np.zeros(k,int)+(M[mat] if isinstance(mat,str) else np.asarray(mat,int))|(np.asarray(grain,int)<<5)|(np.asarray(moss).astype(int)<<7)
        s.K.append(np.broadcast_to(code,(k,)).copy()); s.U.append(np.zeros((k,2)) if uv is None else np.asarray(uv,float).reshape(k,2)); s.T.append(t+s.n); s.n+=k; return s
    def put(s,o,m=None,t=(0,0,0),tint=1.):
        """Another soup, turned by m (3x3, columns are the images of x, y, z) and moved by t."""
        p,n,c,k,u,f=o.arrays()
        if m is not None: p=p@np.asarray(m).T; n=unit(n@np.linalg.inv(np.asarray(m)))
        s.P.append(p+np.asarray(t,float)); s.N.append(n); s.C.append(np.clip(c*tint,0,255)); s.K.append(k); s.U.append(u); s.T.append(f+s.n); s.n+=len(p); return s
    def arrays(s):
        if not s.P: return np.zeros((0,3)),np.zeros((0,3)),np.zeros((0,3)),np.zeros(0,int),np.zeros((0,2)),np.zeros((0,3),int)
        a=[np.concatenate(q) for q in (s.P,s.N,s.C,s.K,s.U,s.T)]; s.P,s.N,s.C,s.K,s.U,s.T=[[q] for q in a]; return tuple(a)
    @property
    def tris(s): return sum(len(t) for t in s.T)
    def ink(s):
        p,n,c,k,u,t=s.arrays(); return np.concatenate([np.round(np.clip(c,0,255)),k[:,None]],1).astype(np.uint8)
    def record(s,light=None,units=None,picture=False):
        p,n,c,k,u,t=s.arrays(); uv=u if picture or ((k>>5&3)==3).any() else None
        if uv is not None: uv=np.clip(uv,0,63.9)
        return codec.mesh(**codec.tidy(p,unit(n),s.ink(),t.reshape(-1),light,uv,units))

def frame(d,up=(0,1,0)):
    """Columns: along d, up as far as possible, to the right side (d x up)."""
    d=unit(d); u=np.asarray(up,float)
    if abs(d@u)>.985: u=np.array([1.,0,0]) if abs(d[0])<.9 else np.array([0,0,1.])
    w=unit(np.cross(d,u)); return np.stack([d,np.cross(w,d),w],1)
def turn(yaw):
    """Rotation about y: heading like the page's yaw (0 looks to -z)."""
    c,s=math.cos(yaw),math.sin(yaw); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def quat(m):
    m=np.asarray(m,float); t=np.trace(m)
    if t>0: r=math.sqrt(1+t)*2; q=[(m[2,1]-m[1,2])/r,(m[0,2]-m[2,0])/r,(m[1,0]-m[0,1])/r,r/4]
    else:
        i=int(np.argmax(np.diag(m))); j,k=(i+1)%3,(i+2)%3; r=math.sqrt(max(1e-12,1+m[i,i]-m[j,j]-m[k,k]))*2; q=[0,0,0,0]
        q[i]=r/4; q[j]=(m[j,i]+m[i,j])/r; q[k]=(m[k,i]+m[i,k])/r; q[3]=(m[k,j]-m[j,k])/r
    return np.array(q)

def grid(nu,nv,close=False):
    """Triangles of a (nu, nv) vertex grid, row by row in u; normals point to du x dv."""
    i=np.arange(nu-1)[:,None]*nv; j=np.arange(nv if close else nv-1)[None]; k=(j+1)%nv
    a=(i+j).ravel(); b=(i+nv+j).ravel(); c=(i+k).ravel(); d=(i+nv+k).ravel()
    return np.stack([np.stack([a,b,c],1),np.stack([c,b,d],1)],1).reshape(-1,3)

WOOD=dict(rail=('#8A8070','#AFA899','#5C564C'),timber=('#8A7B67','#A79F92','#4E4840'),log=('#8A847C','#B5ADA3','#4B433B'),board=('#83796A','#A59D90','#534C42'))
def woodcolor(p,n,key,seed,amount=1.,strand=None):
    """Weathered: pale and grey where rain and hands reach, brown at the sides, dark below; streaks along the grain (strand = coordinate across it)."""
    base,pale,dark=(rgb(q) for q in WOOD[key]); up=n[:,1]
    c=mix(base,pale,smooth(.15,.95,up)*.85); c=mix(c,dark,smooth(-.1,-.9,up)*.7)
    v=.10*fbm(p,.35,seed)+.05*noise(p,.09,seed+5)
    if strand is not None: v=v+.09*noise(np.stack([strand*14,np.zeros(len(p)),np.zeros(len(p))],1)+p*.35,1.,seed+9)
    return np.clip(c*(1+amount*v[:,None]),12,235)

def pole(path,r,sides=10,key='rail',mat='driftwood',seed=1,caps=(True,True),rough=.05,grain=None,color=None,flat=0.,split=0):
    """A round log or rail along a path. grain None: axis from the direction if it is a main one, else uv."""
    s=Soup(); p=np.asarray(path,float); k=len(p); r=np.broadcast_to(np.asarray(r,float),(k,)); d=np.zeros_like(p); d[1:-1]=p[2:]-p[:-2]; d[0]=p[1]-p[0]; d[-1]=p[-1]-p[-2]; d=unit(d)
    total=unit(p[-1]-p[0]); f=frame(total); u=f[:,1]
    if grain is None: a=np.abs(total); grain=int(np.argmax(a)) if a.max()>.9999 else 3
    rows=[];nrm=[];uvs=[]; at=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; a=np.arange(sides)/sides*2*math.pi
    for i in range(k):
        w=unit(np.cross(d[i],u)); v=np.cross(w,d[i]); dirs=np.cos(a)[:,None]*v+np.sin(a)[:,None]*w; q=p[i]+dirs*r[i]
        rr=1+rough*noise(np.stack([np.cos(a)*1.3,np.sin(a)*1.3,np.full(sides,at[i]/(6*r.max()+.3))],1),1.,seed)
        if split and sides>=8:       # one long drying crack
            g=(a-(2.1+.4*math.sin(at[i]*1.3+seed)))%(2*math.pi); g=np.minimum(g,2*math.pi-g); rr=rr-split*np.exp(-(g/(2.6/sides*1.6))**2)*(.55+.45*math.sin(at[i]*2.1+seed*1.7))
        rows.append(p[i]+dirs*(r[i]*rr)[:,None]); nrm.append(dirs); uvs.append(np.stack([np.full(sides,at[i]),a*r.mean()],1))
    P=np.concatenate(rows); N=np.concatenate(nrm); U=np.concatenate(uvs)
    slope=np.repeat(np.gradient(r,np.maximum(at,1e-9)) if k>1 and at[-1]>0 else 0,sides); N=unit(N-slope[:,None]*np.repeat(d,sides,0))
    C=woodcolor(P,N,key,seed,strand=np.tile(a*1.7,k)) if color is None else color(P,N)
    # u around runs from v to w = d x v: outward normals need rows then columns reversed
    s.add(P,N,C,mat,grid(k,sides,True)[:,::-1],grain,uv=U)
    for end,want in ((0,caps[0]),(-1,caps[1])):
        if not want: continue
        c=P[:sides] if end==0 else P[-sides:]; m=d[end]*(-1 if end==0 else 1); q=np.concatenate([c.mean(0)[None]+m*r[end]*.02,c]); t=np.stack([np.zeros(sides,int),1+np.arange(sides),1+(np.arange(sides)+1)%sides],1)
        if end==0: t=t[:,::-1]
        # rim order: cos v + sin w, so (centre, i, i+1) turns from v to w, normal v x w = d
        cc=np.repeat(mix(rgb('#9C8F7F'),rgb('#7B6E5E'),.5+.5*noise(c[:1],.7,seed+3))[None] if False else rgb('#94887A')[None],sides+1,0)*(1+.10*fbm(q,.12,seed+3))[:,None]; cc[0]*=.86
        s.add(q,m,cc,'cut',t,grain if grain!=3 else 3,uv=np.concatenate([[[0,0]],np.stack([np.cos(a),np.sin(a)],1)*r[end]])+1.)
    return s

def beam(a,b,w,h,up=(0,1,0),seg=4,bevel=.012,key='timber',mat='timber',seed=1,wear=0.,chip=0.,caps=(True,True),bottom=True,back=True,grain=None,color=None,crown=True,bend=0.):
    """Squared timber from a to b; a and b lie on the middle of the TOP face. w is the width (to both sides), h hangs down. wear: hollow of the top, chip: broken edges."""
    s=Soup(); a=np.asarray(a,float); b=np.asarray(b,float); L=np.linalg.norm(b-a); f=frame(b-a,up); d,u,v=f.T; g=min(bevel,.45*min(w,h)); H=w/2
    if grain is None: q=np.abs(d); grain=int(np.argmax(q)) if q.max()>.9999 else 3
    # profile in (v, u): top left, middle, right, right top/bottom, bottom, left; two corners per edge
    prof=[(-H+g,0,1),(0,0,1),(H-g,0,1),(H,-g,2),(H,-h+g,2)]
    if bottom: prof+=[(H-g,-h,3),(-H+g,-h,3)]
    prof+=[(-H,-h+g,4),(-H,-g,4)]
    if not crown: prof.pop(1)
    dirs={1:u,2:v,3:-u,4:-v}; k=len(prof); t=np.linspace(0,1,seg+1); pv=np.array([q[0] for q in prof]); pu=np.array([q[1] for q in prof]); pn=np.stack([dirs[q[2]] for q in prof])
    rng=np.random.default_rng(seed); P=[];U=[]
    for i,x in enumerate(t):
        cv,cu=pv.copy(),pu.copy(); mid=math.exp(-((x-.5)/.27)**2)
        if wear: cu=cu-np.where(pu==0,wear*mid*np.where(np.abs(pv)<H*.5,1.,.8),0)
        if chip:
            z=chip*(.35+.65*rng.random()); edge=(np.abs(pv)>H*.5)&(pu>-g*1.5); cu=cu-np.where(edge&(pv>0),z,0)*.8; cv=cv-np.where(edge&(pv>0),z,0)*.7; z=chip*rng.random()**2; cu=cu-np.where(edge&(pv<0),z,0)*.6
        c=a+(b-a)*x+u*(bend*math.sin(math.pi*x)); P.append(c+cv[:,None]*v+cu[:,None]*u); U.append(np.stack([np.full(k,x*L),(cv-cu)+w],1))
    P=np.concatenate(P); N=np.tile(pn,(seg+1,1)); U=np.concatenate(U)
    C=woodcolor(P,N,key,seed,strand=np.tile(pv*5-pu*7,seg+1)) if color is None else color(P,N)
    G=grid(seg+1,k,True)
    if not bottom:       # drop the strip that closes from the right foot to the left foot
        j=4 if crown else 3; keep=np.ones(len(G),bool); i=np.arange(seg)*k+j; keep[2*i]=keep[2*i+1]=False; G=G[keep]
    if not back: pass
    # profile order goes top left -> right -> down: (v, then -u), d x v = -u... outward test decides
    q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); sign=(fn*N[G].sum(1)).sum(1).sum()
    s.add(P,N,C,mat,G if sign>0 else G[:,::-1],grain,uv=U)
    for i,want in ((0,caps[0]),(seg,caps[1])):
        if not want: continue
        r=P[i*k:(i+1)*k]; m=-d if i==0 else d; q=np.concatenate([r.mean(0)[None],r]); t2=np.stack([np.zeros(k,int),1+np.arange(k),1+(np.arange(k)+1)%k],1)
        fn=np.cross(q[t2[:,1]]-q[0],q[t2[:,2]]-q[0]).sum(0)
        if fn@m<0: t2=t2[:,::-1]
        cc=np.repeat(rgb('#8F7E69')[None],k+1,0)*(1+.12*fbm(q,.1,seed+4))[:,None]
        if color is not None and mat not in ('timber','driftwood'): cc=color(q,np.repeat(np.asarray(m,float)[None],k+1,0))
        s.add(q,m,cc,'cut' if mat in('timber','driftwood') else mat,t2,grain,uv=np.concatenate([[[0,0]],np.stack([pv,pu+h/2],1)])+1.)
    return s

def box(c,size,m=None,color=(128,128,128),mat='plain',grain=0,faces='xXyYzZ',seed=0,vary=.06,uvbox=False,bevel=0.):
    """Plain box by its centre. faces: which sides exist (small = minus side)."""
    s=Soup(); hx,hy,hz=np.asarray(size,float)/2; m=np.eye(3) if m is None else np.asarray(m,float)
    A=dict(x=((-1,0,0),(0,0,1),(0,1,0)),X=((1,0,0),(0,0,-1),(0,1,0)),y=((0,-1,0),(1,0,0),(0,0,1)),Y=((0,1,0),(1,0,0),(0,0,-1)),z=((0,0,-1),(-1,0,0),(0,1,0)),Z=((0,0,1),(1,0,0),(0,1,0)))
    e=np.array([hx,hy,hz])
    for f in faces:
        n,u,v=(np.array(q,float) for q in A[f]); q=np.stack([n+(-1 if i in(0,3) else 1)*u+(-1 if i<2 else 1)*v for i in range(4)])*e; P=q@m.T+np.asarray(c,float)
        col=np.repeat(np.asarray(color,float)[None],4,0)*(1+vary*noise(P,.7,seed)[:,None]); s.add(P,m@n,col,mat,[[0,1,2],[0,2,3]],grain,uv=np.stack([q@np.abs(u)+e@np.abs(u),q@np.abs(v)+e@np.abs(v)],1))
    return s
def plate(points,n,color,mat,grain=0,seed=0,vary=.05,uv=None):
    """Flat convex polygon."""
    p=np.asarray(points,float); k=len(p); t=np.stack([np.zeros(k-2,int),np.arange(1,k-1),np.arange(2,k)],1); fn=np.cross(p[1]-p[0],p[2]-p[0])
    if fn@np.asarray(n,float)<0: t=t[:,::-1]
    return Soup().add(p,unit(n),np.repeat(np.asarray(color,float)[None],k,0)*(1+vary*noise(p,.5,seed)[:,None]),mat,t,grain,uv=uv)
def dome(prof,sides,lid,mouth=None,rim=None,sink=.012):
    """The pressed lid of a bin, smooth from edge to top. mouth=(angle,half width in rad,y0,y1): an opening with a turned rim and a dark flap that follow the curve."""
    s=Soup(); q=np.array(prof,float); t=np.gradient(q,axis=0); n=unit(np.stack([t[:,1],-t[:,0]],1)); a=np.linspace(0,2*math.pi,sides+1); ca,sa=np.cos(a),np.sin(a); k=len(q)
    P=np.concatenate([np.stack([ca*r,np.full(sides+1,y),sa*r],1) for r,y in q]); N=np.concatenate([np.stack([ca*u,np.full(sides+1,v),sa*u],1) for u,v in n]); G=grid(k,sides+1); w=P[G]; fn=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0]); G=G[np.linalg.norm(fn,axis=1)>1e-9]; w=P[G]; fn=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0]); G=np.where(((fn*N[G].sum(1)).sum(1)<0)[:,None],G[:,::-1],G); s.add(P,N,lid(P,N),'metal',G,1)
    if mouth:
        m,h,y0,y1=mouth; o=np.argsort(q[:,1]); R=lambda y:np.interp(y,q[o,1],q[o,0]); NR=lambda y:np.interp(y,q[o,1],n[o,0]); NY=lambda y:np.interp(y,q[o,1],n[o,1])
        def patch(u0,u1,v0,v1,off,col,mat,nu=8,nv=4):
            U,V=np.meshgrid(np.linspace(u0,u1,nu),np.linspace(v0,v1,nv)); U,V=U.ravel(),V.ravel(); d=np.stack([np.cos(m+U)*NR(V),NY(V),np.sin(m+U)*NR(V)],1); p=np.stack([np.cos(m+U)*R(V),V,np.sin(m+U)*R(V)],1)+d*(off(U,V) if callable(off) else off)[...,None] if callable(off) else np.stack([np.cos(m+U)*R(V),V,np.sin(m+U)*R(V)],1)+d*off
            g=grid(nv,nu); w=p[g]; f=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0]); g=np.where(((f*d[g].sum(1)).sum(1)<0)[:,None],g[:,::-1],g); s.add(p,d,np.broadcast_to(col,(len(p),3)) if not callable(col) else col(p),mat,g,1)
        lip=.022; e=lip/.28
        # the lip stands off the dome and falls back to it outside; the flap hangs a little behind it, darker where it goes in
        for u0,u1,v0,v1 in ((-h,h,y1-lip,y1),(-h,h,y0,y0+lip),(-h,-h+e,y0+lip,y1-lip),(h-e,h,y0+lip,y1-lip)): patch(u0,u1,v0,v1,sink,rim,'metal',8 if u1-u0>h else 2,2 if v1-v0<2*lip else 4)
        for u0,u1,v0,v1,f in ((-h-.02,h+.02,y1,y1+.010,lambda U,V:sink*(1-(V-y1)/.010)),(-h-.02,h+.02,y0-.010,y0,lambda U,V:sink*(1-(y0-V)/.010)),(-h-.03,-h,y0,y1,lambda U,V:sink*(1+(U+h)/.03)),(h,h+.03,y0,y1,lambda U,V:sink*(1-(U-h)/.03))): patch(u0,u1,v0,v1,f,rim*.8,'metal',8 if u1-u0>h else 2,2 if v1-v0<2*lip else 4)
        patch(-h+e,h-e,y0+lip,y1-lip,.004,lambda p:rgb('#1D2A22')*(1.15-.75*smooth(y0+lip+.02,y1-lip,p[:,1]))[:,None],'metal',8,5)
    return s
def lathe(prof,sides,color,mat,grain=1,seed=0,arc=(0,2*math.pi),flat=False,vary=.06,uv=None):
    """Turned shape round the y axis: prof [(r, y), ...] from below to above, outside to the outside. Each piece gets its own normals."""
    s=Soup(); whole=abs(arc[1]-arc[0]-2*math.pi)<1e-6; a=np.linspace(arc[0],arc[1],sides+1); prof=[tuple(q) for q in prof]
    for (r0,y0),(r1,y1) in zip(prof[:-1],prof[1:]):
        n=unit([y1-y0,r0-r1]); ca,sa=np.cos(a),np.sin(a); P=np.concatenate([np.stack([ca*r,np.full(sides+1,y),sa*r],1) for r,y in((r0,y0),(r1,y1))]); N=np.tile(np.stack([ca*n[0],np.full(sides+1,n[1]),sa*n[0]],1),(2,1))
        G=grid(2,sides+1); q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
        if (fn*N[G].sum(1)).sum()<0: G=G[:,::-1]
        col=color(P,N) if callable(color) else np.repeat(np.asarray(color,float)[None],len(P),0)*(1+vary*noise(P,.5,seed)[:,None])
        s.add(P,N,col,mat,G,grain)
    return s
def merge(*parts):
    s=Soup()
    for q in parts: s.put(q)
    return s
def scrawl(at,rng,u,v,size,color,width=.022,turns=None):
    """A line of a spray can or a marker on a surface: loops that say nothing. at(u, v) gives points and normals (metres along and up the surface)."""
    s=Soup(); n=22; t=np.linspace(0,1,n); f=rng.uniform(1.8,2.9) if turns is None else turns; a=rng.uniform(0,6.3,3)
    U=u+size*(t*1.5+.20*np.sin(f*6.28*t+a[0])); V=v+size*(.34*np.sin(f*6.28*t+a[1])*(1-.45*t)+.12*np.sin(1.7*6.28*t+a[2])); d=np.gradient(np.stack([U,V],1),axis=0); d/=np.maximum(np.linalg.norm(d,axis=1,keepdims=True),1e-6); w=width*.5*rng.uniform(.7,1.3,n)[:,None]; q=np.stack([-d[:,1],d[:,0]],1)*w
    A,N=at(U+q[:,0],V+q[:,1]); B,_=at(U-q[:,0],V-q[:,1]); P=np.concatenate([A,B]); NN=np.concatenate([N,N]); i=np.arange(n-1); T=np.concatenate([np.stack([i,i+1,i+n],1),np.stack([i+1,i+1+n,i+n],1)]); k=P[T]; fn=np.cross(k[:,1]-k[:,0],k[:,2]-k[:,0]); T=np.where(((fn*NN[T].sum(1)).sum(1)<0)[:,None],T[:,::-1],T); return s.add(P,NN,color,'plain',T)
