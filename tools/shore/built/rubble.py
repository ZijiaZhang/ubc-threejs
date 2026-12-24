"""Heaps of broken rock: the breakwater, the groynes and the stone banks of Spanish Banks.

Big stones first, smaller ones into the gaps, each one laid on what is already there; clutches of small ones (parts 95, 96) close what is left open.
Parts 24-27 are quarried blocks with broken edges, 28-31 are worn round: half of all, and every stone the sea reaches. Under the breakwater lies a closed dark
core; the groynes and the banks lie on the beach itself. Far away a raised skin of coarse facets keeps the look of blocks where the stones end."""
from world import *
from lines import W,N,west,north
from scipy import ndimage as nd
from scipy.spatial import cKDTree
CELL=.25
STONE=['#A9AFAE','#9A9688','#8D9194','#B8B4A6']; BASE=rgb('#A9A79F'); SEA=.6        # below this height every stone is worn
TINTS=[(rgb(c)/BASE) for c in STONE]
class Heap:
    def __init__(s,x0,z0,x1,z1,seed):
        s.x0,s.z0=math.floor(x0)-3,math.floor(z0)-3; s.nx=int((x1-s.x0+3)/CELL)+1; s.nz=int((z1-s.z0+3)/CELL)+1; s.X,s.Z=np.meshgrid(s.x0+np.arange(s.nx)*CELL,s.z0+np.arange(s.nz)*CELL); s.G=live(s.X,s.Z); s.top=s.G.copy(); s.rng=np.random.default_rng(seed); s.stones=[]; s.small=[]; s.cells={}
        for x,z in next(q['list'] for q in N['built'] if q['name']=='dome-lid bins'): s.cells.setdefault((int(x//2.5),int(z//2.5)),[]).append((x,z,.95))       # no stone on a bin
    def at(s,A,x,z): return nd.map_coordinates(A,[(np.asarray(z)-s.z0)/CELL,(np.asarray(x)-s.x0)/CELL],order=1,mode='nearest')
    def free(s,x,z,r,k):
        i,j=int(x//2.5),int(z//2.5)
        for a in(i-1,i,i+1):
            for b in(j-1,j,j+1):
                for q in s.cells.get((a,b),()):
                    if (q[0]-x)**2+(q[1]-z)**2<(k*(q[2]+r))**2: return False
        return True
    def lay(s,density,n,size,k,sink,limit=None,tint=1.,rank=0,worn=.5):
        """n tries; density (raster 0..1) says where, size (from, to) metres, k how close two stones may come."""
        rng=s.rng; done=0; w=np.clip(density,0,1); idx=np.flatnonzero(w.ravel()>0); p=w.ravel()[idx]; p=p/p.sum(); pick=rng.choice(idx,n,p=p)
        for c in pick:
            z,x=s.z0+(c//s.nx+rng.random()-.5)*CELL,s.x0+(c%s.nx+rng.random()-.5)*CELL; L=rng.uniform(*size)*rng.uniform(.9,1.1); sy,sz=L*rng.uniform(.6,.88),L*rng.uniform(.68,1.); r=.36*(L+sz)/2+.12*L
            if not s.free(x,z,r,k): continue
            u=np.arange(8)*math.pi/4; f=np.sort(s.at(s.top,x+np.r_[0,.6*r*np.cos(u)],z+np.r_[0,.6*r*np.sin(u)])); q=rng.uniform(*sink); y=f[4]+sy*.40*(1-2*q)
            if limit is not None:
                m=float(s.at(limit,[x],[z])[0])
                if y+sy*.40>m: y=m-sy*.40-rng.uniform(0,.16)
            s.stones.append((x,y,z,L,sy,sz,(28 if y<SEA or rng.random()<worn else 24)+rng.integers(0,4),rng.uniform(0,6.28),rng.normal(0,.22),rng.normal(0,.22),rng.random()<.5,TINTS[rng.integers(0,4)]*(rng.uniform(.62,1.06) if rng.random()<.8 else rng.uniform(.42,.62))*tint,rank)); s.cells.setdefault((int(x//2.5),int(z//2.5)),[]).append((x,z,r)); done+=1
            a,b=int((x-r-s.x0)/CELL),int((x+r-s.x0)/CELL)+2; c0,d0=int((z-r-s.z0)/CELL),int((z+r-s.z0)/CELL)+2; a,c0=max(a,0),max(c0,0); d2=((s.X[c0:d0,a:b]-x)**2+(s.Z[c0:d0,a:b]-z)**2)/r**2; s.top[c0:d0,a:b]=np.where(d2<1,np.maximum(s.top[c0:d0,a:b],y+sy*.40*np.sqrt(np.clip(1-d2*d2,0,1))),s.top[c0:d0,a:b])
        return done
    def fill(s,density,n,size,k,limit=None,tint=1.,rank=0):
        """Clutches of small stones where the ground still shows: size is the width of a clutch, k how close two may come."""
        rng=s.rng; bare=np.clip(density,0,1)*smooth(.20,.06,nd.gaussian_filter(s.top-s.G,.2/CELL)); w=bare.ravel(); idx=np.flatnonzero(w>.02); done=0
        if not len(idx): return 0
        low=nd.gaussian_filter(nd.minimum_filter(s.top,3),.35/CELL); gz,gx=np.gradient(low,CELL); cells={}
        for x,z in next(q['list'] for q in N['built'] if q['name']=='dome-lid bins'): cells.setdefault((int(x//2),int(z//2)),[]).append((x,z,1.2))
        for c in rng.choice(idx,n,p=w[idx]/w[idx].sum()):
            z,x=s.z0+(c//s.nx+rng.random()-.5)*CELL,s.x0+(c%s.nx+rng.random()-.5)*CELL; L=rng.uniform(*size); i,j=int(x//2),int(z//2)
            if any((q[0]-x)**2+(q[1]-z)**2<(k*(q[2]+L)/2)**2 for a in(i-1,i,i+1) for b in(j-1,j,j+1) for q in cells.get((a,b),())): continue
            y=float(s.at(low,[x],[z])[0]); up=unit([-float(s.at(gx,[x],[z])[0]),1,-float(s.at(gz,[x],[z])[0])]); up=unit(np.clip(up,[-.45,.1,-.45],[.45,1,.45])); cells.setdefault((i,j),[]).append((x,z,L)); done+=1
            if limit is not None: y=min(y,float(s.at(limit,[x],[z])[0])-.2*L)
            s.small.append((x,y-.03,z,L,95+rng.integers(0,2),up,rng.uniform(0,6.28),TINTS[rng.integers(0,4)]*rng.uniform(.66,1.04)*tint,rank))
            a,b=int((x-.42*L-s.x0)/CELL),int((x+.42*L-s.x0)/CELL)+2; c0,d0=int((z-.42*L-s.z0)/CELL),int((z+.42*L-s.z0)/CELL)+2; a,c0=max(a,0),max(c0,0); d2=((s.X[c0:d0,a:b]-x)**2+(s.Z[c0:d0,a:b]-z)**2)/(.42*L)**2; s.top[c0:d0,a:b]=np.where(d2<1,np.maximum(s.top[c0:d0,a:b],y+.13*L),s.top[c0:d0,a:b])
        return done
    def rows(s,w):
        for x,y,z,L,part,up,yaw,t,rank in s.small: w.rows.add(int(part),(x,y,z),tilt(up,yaw),(L,L*1.05,L),np.minimum(t,1.),rank=rank)
        for x,y,z,L,sy,sz,part,yaw,a,b,flip,t,rank in s.stones:
            if math.hypot(x+652.84,z-779.74)<.2: part,a,b=25,0.,0.      # stood up like a tooth in front of a place where people start
            # A big pale face shows little grain and glares in the sun: large blocks are darker, now and then stained by iron or algae.
            v=(math.sin(x*12.9898+z*78.233)*43758.5453)%1; t=np.minimum(t,1.0)*(1-.26*min(1,max(0,(L-1.0)/.8)))*(np.array([1.03,.97,.86]) if v<.17 else np.array([.90,.95,.84]) if v<.30 else 1.)
            m=turn(yaw)@np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])@np.array([[math.cos(b),-math.sin(b),0],[math.sin(b),math.cos(b),0],[0,0,1]]); m=m@np.diag([1,-1,-1]) if flip else m; w.rows.add(int(part),(x,y,z),m,(L,sy/.72,sz/.8),t,rank=rank)
    def core(s,mask,cell,far,sand=None,seed=1):
        """Closed skin over the raster mask, its edge buried. Near: dark, between the stones. Far: raised, facets."""
        st=int(round(cell/CELL)); d=nd.distance_transform_edt(mask)*CELL; out=nd.distance_transform_edt(~mask)*CELL; rng=np.random.default_rng(seed); smoothed=nd.gaussian_filter(s.top,(1.0 if not far else .6)/CELL); hi=nd.maximum_filter(s.top,int(1.2/CELL)) if far else None
        H=np.maximum(np.minimum(smoothed-.70,nd.gaussian_filter(nd.minimum_filter(s.top,int(1.1/CELL)),.5/CELL)-.17),s.G+.04) if not far else np.maximum(.55*nd.gaussian_filter(hi,.5/CELL)+.45*smoothed-.18,s.G+.08); e=np.clip(d/1.1,0,1); H=s.G+(H-s.G)*e-.35*np.clip(out/cell,0,1)-np.where(d<=0,.12,0)
        r=slice(0,s.nz,st),slice(0,s.nx,st); X,Z,Y,O=s.X[r],s.Z[r],H[r],out[r]; J=np.where(O<=0,1.,.0)*.36*cell; X=X+rng.uniform(-1,1,X.shape)*J; Z=Z+rng.uniform(-1,1,X.shape)*J; Y=np.where(O<=0,s.at(H,X,Z)+(rng.uniform(-.45,.34,X.shape)*np.clip(d[r]/1.5,0,1) if far else rng.uniform(-.04,.16,X.shape)*np.clip(d[r]/1.2,0,1)),Y); keep=O<cell*1.05
        nz,nx=X.shape; i=np.arange(nz*nx).reshape(nz,nx); a,b,c_,d_=i[:-1,:-1].ravel(),i[:-1,1:].ravel(),i[1:,:-1].ravel(),i[1:,1:].ravel(); T=np.concatenate([np.stack([a,c_,b],1),np.stack([b,c_,d_],1)]); K=keep.ravel(); T=T[K[T].all(1)]; T=T[(O.ravel()[T]<=0).any(1)]; V=np.stack([X.ravel(),Y.ravel(),Z.ravel()],1); so=Soup()
        if not len(T): return so
        if far:
            q=V[T]; n=unit(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])); up=n[:,1]; P=q.reshape(-1,3); NN=np.repeat(n,3,0); g=mix(np.array(TINTS)[rng.integers(0,4,len(T))]*BASE,rgb('#8F918D'),.6)*rng.uniform(.50,.84,(len(T),1)); g=np.where((rng.random(len(T))<.20)[:,None],g*.42,g); C=np.repeat(g,3,0)      # dark: the gaps between the blocks
            low=(s.at(smoothed,P[:,0],P[:,2])-P[:,1]); C=C*(1-.55*smooth(-.05,.45,low))[:,None]
            if sand is not None: C=mix(C,rgb('#A89B8A'),s.at(sand.astype(float),P[:,0],P[:,2])*.7)
            return so.add(P,NN,C,'rubble',np.arange(len(P)).reshape(-1,3))
        used,back=np.unique(T,return_inverse=True); T=back.reshape(-1,3); V=V[used]; q=V[T]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); NN=np.zeros_like(V); np.add.at(NN,T.reshape(-1),np.repeat(fn,3,0)); C=np.array(TINTS)[rng.integers(0,4,len(V))]*BASE*rng.uniform(.27,.62,(len(V),1)); k=np.zeros(len(V))
        # Towards the land earth and grit are washed in between the blocks.
        if sand is not None: k=s.at(sand.astype(float),V[:,0],V[:,2])*.75
        C=mix(C,rgb('#6F6759')*rng.uniform(.75,1.1,(len(V),1)),k); return so.add(V,unit(NN),C,np.where(k>.55,M['grit'],M['rubble']),T)
def climb(w,line,top,half=1.5,step=.8,rise=.33,most=12,seg=5.,floor=2):
    """Walking strips along a heap: a 3 m wide crest and terraces of at most one step each on both flanks, so that one can climb it anywhere."""
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(line,axis=0).T))]; n=max(1,int(d[-1]/seg)); s=np.linspace(0,d[-1],n+1); P=np.stack([np.interp(s,d,line[:,k]) for k in (0,1)],1); t=np.gradient(P,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); R=np.stack([-t[:,1],t[:,0]],1)
    tops,G,H=top; f=lambda A,q:tops.at(A,q[:,0],q[:,1]); crest=np.mean([f(H,P+R*u) for u in (-1,0,1)],0); crest=nd.gaussian_filter1d(crest,1.2,mode='nearest')
    def ramp(q,y,r,ok):
        for i in range(n):
            if ok[i] and ok[i+1]: w.walk.append(dict(type=3,floor=floor,a=(q[i,0],y[i],q[i,1]),b=(q[i+1,0],y[i+1],q[i+1,1]),r=r))
    ramp(P,crest,half,np.ones(n+1,bool))
    for sg in (-1,1):
        y=crest.copy(); ok=np.ones(n+1,bool)
        for k in range(most):
            u=half+step*(k+.5); q=P+R*sg*u; y=np.minimum(y,np.maximum(f(H,q),y-rise)); g=f(G,q); ok=ok&(y>g+.10); 
            if not ok.any(): break
            ramp(q,y,step/2+.06,ok)
    return P,crest
def breakwater(w):
    b=west['breakwater'] if 'breakwater' in west else W['breakwater']; line=np.array(b['centreline'],float); q=resample2(line,1.); s_=q[1]; q=q[0]; h=Heap(q[:,0].min()-26,q[:,1].min()-26,q[:,0].max()+26,q[:,1].max()+26,41); tree=cKDTree(q); D,I=tree.query(np.stack([h.X.ravel(),h.Z.ravel()],1)); D=D.reshape(h.X.shape); A=s_[I].reshape(h.X.shape)
    t=np.gradient(q,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); side=((h.X.ravel()-q[I,0])*-t[I,1]+(h.Z.ravel()-q[I,1])*t[I,0]).reshape(h.X.shape)       # + = west, the side of the open sea
    wide=np.where((A>715)&(A<800),19.,11.5); reach=smooth(wide+1.5,wide-1.,D); high=smooth(-.75,-.2,h.G); root=smooth(150,95,A); body=reach*high*(1-root); land=root*smooth(8,4.5,np.abs(side+1.5))*smooth(-2,6,A)*(.42+.3*smooth(20,80,A)); den=np.maximum(body,land)
    # One can walk along the top: no stone stands far above the crest line there.
    crest=nd.gaussian_filter1d(np.array([h.G[np.abs(h.Z[:,0]-z)<1.8][:,np.abs(h.X[0]-x)<1.8].max() for x,z in q]),4)+.62-.5*smooth(120,40,s_); limit=np.where(D<1.75,crest[I].reshape(D.shape)+.12,9.)
    r=[h.lay(np.maximum(body,land*.7),3400,(1.7,2.4),.74,(.18,.36),limit,worn=.3), h.lay(den,7600,(1.15,1.7),.72,(.2,.4),limit,worn=.4), h.lay(den,11500,(.75,1.15),.68,(.18,.38),limit,rank=1)]
    # Low along the walking line the blocks are sunk: middle sized stones close the bare middle.
    r.append(h.lay(np.clip(den*1.4,0,1)*smooth(.24,.08,nd.gaussian_filter(h.top-h.G,.2/CELL))*(1-.5*smooth(60,20,A))*(.25+.75*smooth(420,250,A)),3000,(.75,1.2),.60,(.12,.3),limit,tint=.9,rank=1,worn=.5))
    # Where the ground still lies open between the blocks, broken pieces fill it.
    r.append(h.fill(den*(1-.25*root),6200,(1.2,1.9),.60,limit,rank=1))
    print('breakwater stones',r); h.rows(w); sand=np.clip(root*1.1+smooth(3,11,side)*smooth(190,120,A)*.8,0,1); mask=nd.binary_opening((den>.32)&(D<21)&(sand<.93),iterations=2)      # where sand lies between the stones the beach itself shows
    key=lambda p:s_[tree.query(p[:,[0,2]])[1]]//60; w.split('breakwater','breakwater',h.core(mask,1.7,False,sand,3),h.core(mask,2.4,True,sand*.8,4),key,near_to=(75,45),far_to=(790,585),lift=.25)
    P,c=climb(w,line_from(q,s_,25,s_[-1]-2),(h,h.G,nd.gaussian_filter(h.top,.55/CELL)),seg=5.); return h
def resample2(p,step): d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; s=np.linspace(0,d[-1],int(d[-1]/step)+1); q=np.stack([np.interp(s,d,p[:,k]) for k in (0,1)],1); q=nd.gaussian_filter1d(q,3/step,axis=0,mode='nearest'); return q,s
def line_from(q,s,a,b): m=(s>=a)&(s<=b); return q[m][::3]
def groynes(w):
    n=0
    for k,g in enumerate(q for q in N['built'] if q.get('type')=='rubble groyne'):
        a,b=(np.array(p,float)[[0,2]] for p in g['line']); t=(b-a)/np.hypot(*(b-a)); L=np.hypot(*(b-a)); hw=g['width_m']/2; lo,hi=np.minimum(a,b)-hw-4,np.maximum(a,b)+hw+4; h=Heap(*lo,*hi,60+k); u=(h.X-a[0])*t[0]+(h.Z-a[1])*t[1]; v=-(h.X-a[0])*t[1]+(h.Z-a[1])*t[0]; wob=1.4*noise(np.stack([h.X.ravel(),0*h.X.ravel(),h.Z.ravel()],1),4.,k).reshape(h.X.shape)
        e=np.maximum(np.abs(v)/hw,np.where(u<0,-u/3.2+.3,np.where(u>L,(u-L)/4.+.3,0)))+wob*.12; den=smooth(1.05,.72,e); s0,s1=g['stone_m']; area=float((den>.5).sum())*CELL**2
        # The survey holds part of the heap already; the stones bring it up by about half a metre more in the middle.
        # Towards the sea the heap has come apart: more and smaller stones, over its edge and single ones up to four metres further out.
        end=smooth(L*.40,L*.85,u); out=np.maximum(np.maximum(np.abs(v)/hw,.3),np.where(u>L,(u-L)/6.5+.3,np.where(u<0,-u/3.2+.3,0)))+wob*.10
        r=[h.lay(den,int(area*.7),(max(s0,.72*s1),s1),.74,(.12,.34),worn=.4),h.lay(den,int(area*1.1),(.45*s0+.45*s1,.72*s1),.70,(.14,.36)),h.lay(np.clip(den*1.2,0,1),int(area*1.0),(s0*.8,.48*(s0+s1)),.68,(.12,.38),rank=1),
           h.lay(smooth(1.22,.95,out)*end,int(area*1.5),(.3,.7),.70,(.15,.42),rank=1),h.lay(smooth(1.75,1.05,out)*(.30+.70*end)*.7,int(area*.55),(.28,.62),1.1,(.2,.5),rank=1),h.fill(smooth(1.12,.86,out)*(.35+.65*end),int(area*.8),(.85,1.35),.70,rank=1)]
        n+=sum(r); h.rows(w); sand=smooth(.5,-4,u)*.9+.45*smooth(L*.5,0,u); mask=nd.distance_transform_edt(den>.70)*CELL>.6
        # Between the stones lies the beach; only from far away a skin of facets stands for them.
        w.piece('groynes',g['name'],None,h.core(mask,2.0,True,np.clip(sand,0,1)*.8,k+1),far_to=(450,240),lift=.25,start=(75,40))
        climb(w,np.stack([a,a+(b-a)*.45]),(h,h.G,nd.gaussian_filter(h.top,.5/CELL)),half=1.4,step=.8,seg=3.,most=6)
    print('groyne stones',n)
CREEK=np.array([(1702.6,-1288.6),(1702.2,-1296),(1702.7,-1300),(1703.8,-1308),(1706.9,-1315),(1711.9,-1322),(1717.5,-1326.7),(1723,-1332.4),(1727.8,-1339.3),(1729.7,-1346.8),(1731.5,-1356)])      # the middle of the water, gate/heights6.md
def creek(x,z):
    out=np.full(np.shape(x),99.)
    for a,b in zip(CREEK[:-1],CREEK[1:]): d=b-a; t=np.clip(((x-a[0])*d[0]+(z-a[1])*d[1])/(d@d),0,1); out=np.minimum(out,np.hypot(x-a[0]-t*d[0],z-a[1]-t*d[1]))
    return out
def band(line,half):
    p=resample2(np.array(line,float),1.)[0]; t=np.gradient(p,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); n=np.stack([-t[:,1],t[:,0]],1); return np.concatenate([p+n*half,(p-n*half)[::-1]]).tolist()
def banks(w):
    from shapely.geometry import Polygon; from shapely import contains_xy
    n=0
    # The walls turn in at the mouth of the creek; its bed stays free of them.
    turned=[dict(name=n_,poly=band(l,1.7)) for n_,l in (('creek mouth, west side',[(1704.,-1333.),(1703.3,-1329.),(1702.5,-1325.5)]),('creek mouth, east side',[(1732.,-1329.3),(1727.,-1324.),(1721.5,-1319.)]))]
    for k,g in enumerate([q for q in N['zones'] if q['kind']=='riprap']+turned):
        P=np.array(g['poly'],float); half=len(P)//2; pol=Polygon(P); m=P.mean(0); axis=resample2(np.array([(P[i]+P[len(P)-1-i])/2 for i in range(half)]),1.); at0=0; Lt=axis[1][-1]; parts_=max(1,int(round(Lt/110))); tree=cKDTree(axis[0])
        h=Heap(*(P.min(0)-3),*(P.max(0)+3),90+k); In=contains_xy(pol.buffer(-.2),h.X.ravel(),h.Z.ravel()).reshape(h.X.shape); d=nd.distance_transform_edt(In)*CELL-nd.distance_transform_edt(~In)*CELL; den=smooth(-.4,.7,d+.5*noise(np.stack([h.X.ravel(),0*h.X.ravel(),h.Z.ravel()],1),3.,k).reshape(h.X.shape))*(smooth(1.55,2.1,creek(h.X,h.Z)) if abs(m[0]-1700)<160 else 1); area=pol.area
        r=[h.lay(den,int(area*.7),(.65,.95),.70,(.2,.42),worn=.75),h.lay(den,int(area*3.2),(.42,.65),.64,(.2,.42),rank=1,worn=.8),h.fill(den,int(area*4.0),(.85,1.25),.62)]; print(g['name'],'area %d'%area,r); n+=sum(r); h.rows(w); key=lambda p:np.minimum(axis[1][tree.query(p[:,[0,2]])[1]]//(Lt/parts_+1e-6),parts_-1)
        w.split('spanish_banks',g['name'],None,h.core(den>.45,2.2,True,None,k+1),key,far_to=(450,240),lift=.25,start=(75,40))
    print('bank stones',n)
def build(w): breakwater(w); groynes(w); banks(w)
