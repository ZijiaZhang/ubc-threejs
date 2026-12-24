"""The ground as triangles.  python mesh.py [i,j ...]   -> A/tiles/{i}_{j}_{level}.npz, A/faces.npz, A/report.json
One piece per 128 m tile and level. The rim of a tile is the same at every level. Triangles are cut at y = 0 and at the borders of asphalt,
gravel, lawn and meadow, so each has one kind. Four processes."""
from surface import *
import cdt
from cdt import orient
TILE=128; OUT=A_/'tiles'; KINDS=((15,'sdA'),(10,'sdG'),(5,'sd5'),(2,'sdL'))
LEVELS=((1,1.),(2,3.)); WET=((-598,-466),(-222,-806),(-735,150),(1712,-1340))
P_=lambda i,P,add:P[i] if i<len(P) else add[i-len(P)][0]
def border(F,n):
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); L=np.sort(E,1); q=L[:,0].astype('i8')*n+L[:,1]; _,i,c=np.unique(q,return_index=True,return_counts=True); return E[i[c==1]]
def prepare():
    """Chosen old faces with corners joined in plan, the seam and what lies across it. Curbs along the seam stay."""
    o=np.load(STUDY/'old.npz'); t,k,pa=o['t'],o['k'],o['paint']; sel=np.load(A_/'sel.npz')['face']; pk=np.zeros(len(t),bool); pk[sel]=True; f=np.flatnonzero(pk&(k!=20)); T=t[f]
    V=T.reshape(-1,3)+0.; key=np.ascontiguousarray(V[:,[0,2]]).view('V8').ravel(); _,first,v=np.unique(key,return_index=True,return_inverse=True); PV=V[first].copy(); F=v.reshape(-1,3); E=border(F,len(PV)); rim=np.unique(E)
    look={PV[i,[0,2]].tobytes():i for i in rim}; y0,y1=PV[:,0],PV[:,2]
    nbf=np.flatnonzero(~pk&(pa==0)&(k!=20)); NV=t[nbf].reshape(-1,3)+0.; nk=np.ascontiguousarray(NV[:,[0,2]]).view('V8').ravel(); rk=np.ascontiguousarray(PV[rim][:,[0,2]]).view('V8').ravel(); hit=np.isin(nk,rk); ni=np.full(len(NV),-1); ni[hit]=[look[nk[i].tobytes()] for i in np.flatnonzero(hit)]; NF=ni.reshape(-1,3); side={}
    for q,kd in zip(NF,k[nbf]):
        for a,b in((0,1),(1,2),(2,0)):
            if q[a]>=0 and q[b]>=0: side[min(q[a],q[b]),max(q[a],q[b])]=2 if kd==19 else 1
    cls=np.array([side.get((min(a,b),max(a,b)),0) for a,b in E.tolist()]); own=np.zeros(len(PV),bool); own[F[k[f]==19].ravel()]=True; cls[(cls==0)&~own[E].all(1)]=3
    # heights on the seam: the kept neighbour's where it has the same corner to the bit, else (a curb between) the upper one of ours
    mine={}; 
    m=np.isin(v,rim); 
    for i,y in zip(v[m].tolist(),V[m,1].tolist()): mine.setdefault(i,set()).add(y)
    theirs={}; g=np.zeros((len(PV),3))
    for r in np.flatnonzero(hit):
        if k[nbf[r//3]]==19: continue
        i=ni[r]; theirs.setdefault(i,set()).add(float(NV[r,1])); q=t[nbf[r//3]].reshape(3,3).astype('f8'); n=np.cross(q[1]-q[0],q[2]-q[0]); g[i]+=n if n[1]>0 else -n
    two=0
    for i in rim.tolist():
        a=mine[i]; c=a&theirs.get(i,set()); PV[i,1]=max(c) if c else max(a); two+=len(a)>1
        if not c: g[i]=0
    l=np.linalg.norm(g,axis=1); on=np.where(l[:,None]>0,g/np.maximum(l,1e-30)[:,None],0)
    sea_only=np.ones(len(PV),bool); sea_only[E[(cls==1)|(cls==3)].ravel()]=False; wet=np.zeros(len(PV),bool); wet[E[(cls==2)|(cls==0)].ravel()]=True
    # curbs: only those go that do not stand on the seam
    c20=np.flatnonzero(pk&(k==20)); q=t[c20].reshape(-1,3)[:,[0,2]]+0.; onrim=np.isin(np.ascontiguousarray(q).view('V8').ravel(),rk).reshape(-1,3).all(1); gone=np.r_[f,c20[~onrim]]
    cx,cz=T[:,[0,3,6]].mean(1),T[:,[2,5,8]].mean(1); ti=np.floor(cx/TILE).astype('i4'); tj=np.floor(cz/TILE).astype('i4')
    np.savez(A_/'old-part.npz',PV=PV,F=F,E=E,cls=cls,on=on,sea_only=sea_only,wet=wet,ti=ti,tj=tj); np.savez(A_/'gone.npz',face=np.sort(gone).astype('i4'))
    log('seam',len(E),'edges: land',(cls==1).sum(),'sea',(cls==2).sum(),'map rim',(cls==0).sum(),'dry, no partner',(cls==3).sum(),'| corners with two heights',two,'| curbs kept',int(onrim.sum()),'of',len(c20)); return sorted(set(zip(ti.tolist(),tj.tolist())))
class Ground:
    def __init__(s):
        s.d,s.H=load(); q=np.load(A_/'old-part.npz'); s.__dict__.update({k:q[k] for k in q.files}); t=np.load(A_/'trails.npz'); s.TP=t['tp']; s.TT=cKDTree(s.TP); tl=t['tl']; s.lines=np.split(s.TP,np.flatnonzero(np.diff(tl))+1)
        s.st=[(every(np.array(q['points']))[:,[0,2]],q['half']) for q in L.STAIRS.values()]; s.SP=np.concatenate([p for p,h in s.st]); s.SH=np.concatenate([np.full(len(p),h) for p,h in s.st]); s.ST=cKDTree(s.SP); g=[]
        for q,(p,_) in zip(L.STAIRS.values(),s.st): u=np.array(q['points'])[:,[0,2]]; e=np.array(q.get('steps',[1]*len(u))); g.append(e[np.minimum(cKDTree(u).query(p)[1],len(e)-1)])
        s.SG=np.concatenate(g)>0          # wooden steps here, else a plain stretch
        s.fixed=set(map(tuple,np.sort(s.E,1).tolist())); s.outer=set(s.E.ravel().tolist()); s.lines_={}
    def f(s,n,x,z): return at(s.d[n],x,z).astype('f8')
    def trail(s,x,z):
        wob=.17*(np.sin(1.07*x+1.7*np.sin(.61*z))+np.sin(1.31*z+1.9*np.sin(.53*x+2)))+.12*np.sin(2.9*x+1.3*z)*np.sin(2.3*z-.7*x)      # nobody keeps to a line: the edge wanders by half a metre
        d=s.TT.query(np.c_[x,z])[0]+wob; w=np.clip(1-(d-.35)/1.5,0,1); d,j=s.ST.query(np.c_[x,z]); e=d-s.SH[j]+np.where(s.SG[j],0,wob); w=np.maximum(w,np.clip(1-(e+.45)/1.2,0,1))
        # nobody walks beside wooden steps: leaves and soil lie up to them, trodden ground is only between the beams
        w=np.where(s.SG[j]&(e>-.25)&(e<2),np.minimum(w,.26*np.clip(1-e/1.6,0,1)),w); w=np.maximum(w,s.f('way',x,z)); return w*smooth((s.f('forest',x,z)/255-.2)/.4)*(s.H(x,z)>2.3)
    def chan(s,x,z,li):
        """Values the triangles have to follow, each divided by what may be missed."""
        k=.36 if li==0 else .55; c=[s.f(n,x,z)/255/k for n in('forest','cobble','clay')]+[s.f('litter',x,z)/255/(.5 if li==0 else .8)]
        if li==0: c.append(s.trail(x,z)/.34)
        return np.stack(c,1)
    def tol(s,y,x,z):
        b=np.where(y>3.5,.165,.062); b=np.where(np.abs(y)<.35,.03,b); b=np.where((y>-.08)&(y<.13),.016,b); b=np.where(y<-.6,.16,b); b=np.where(y<-1.5,.35,b); c=s.f('rough',x,z); b=np.where((c>.25)&(y>2.5),.09*np.sqrt(1+np.minimum(s.f('grade',x,z),2.6)**2),b); q=s.f('creek',x,z); b=np.where(q>.06,.03,b); e=s.H.aside(x,z)[0]; d=np.minimum(s.TT.query(np.c_[x,z])[0],np.maximum(e,0)); b=np.where((y>4)&(c<.2)&(d>9)&(s.f('forest',x,z)>150),b+.07*np.clip((d-9)/8,0,1),b); b=np.where(d<2.2,np.minimum(b,.05),b); return np.where(e<2.6,np.minimum(b,.045),b)
    def chain(s,ax,c,a,b):
        """Points on a line between tiles, the same for both sides and for all levels."""
        key=(ax,c,round(a,3),round(b,3))
        if key in s.lines_: return s.lines_[key]
        st=.5 if s.fine_on(ax,c,a,b) else 1.; q=np.arange(math.ceil((a+.4)/st),math.floor((b-.4)/st)+1)*st; S_=np.r_[a,q,b]; X,Z=(np.full(len(S_),c),S_) if ax==0 else (S_,np.full(len(S_),c)); Y=s.H(X,Z); C=np.c_[Y/(2*s.tol(Y,X,Z)),s.chan(X,Z,1)]; keep=np.zeros(len(S_),bool); keep[[0,-1]]=True; keep|=s.H.aside(X,Z)[0]<.3      # every node under a stair
        for v in [Y]+[s.f(n,X,Z) for _,n in KINDS]: j=np.flatnonzero((v[:-1]>0)!=(v[1:]>0)); j=j[(np.abs(v[j])<4)&(np.abs(v[j+1])<4)] if len(j) else j; keep[j]=keep[j+1]=True
        while True:
            i=np.flatnonzero(keep); e=np.max([np.abs(np.interp(S_,S_[i],q[i])-q) for q in C.T],0); e[keep]=0
            for u,v in zip(i[:-1],i[1:]):
                if S_[v]-S_[u]>12 and v-u>1: e[(u+v)//2]=max(e[(u+v)//2],1.01)
            if e.max()<=1: break
            for u,v in zip(i[:-1],i[1:]):
                if v-u>1: j=u+1+int(np.argmax(e[u+1:v])); keep[j]|=e[j]>1
        s.lines_[key]=S_[keep][1:-1]; return s.lines_[key]
    def fine_on(s,ax,c,a,b):
        for x0,z0,d in s.H.fine:
            x1,z1=x0+(d.shape[1]-1)/2,z0+(d.shape[0]-1)/2
            if (x0<c<x1 and a<z1 and b>z0) if ax==0 else (z0<c<z1 and a<x1 and b>x0): return True
        return False
    def crossings(s,n,level,x0,z0,x1,z1,gap,off):
        """Points beside the line where field n passes level."""
        sl=np.s_[int(z0-Z0):int(z1-Z0)+1,int(x0-X0):int(x1-X0)+1]; v=np.asarray(s.d[n][sl],'f4')-level; out=[]
        a,b=v[:,:-1],v[:,1:]; m=((a>0)!=(b>0))&(abs(a)<200)&(abs(b)<200); j,i=np.nonzero(m); out.append(np.c_[i+a[m]/(a[m]-b[m]),j.astype('f8')]); a,b=v[:-1],v[1:]; m=((a>0)!=(b>0))&(abs(a)<200)&(abs(b)<200); j,i=np.nonzero(m); out.append(np.c_[i.astype('f8'),j+a[m]/(a[m]-b[m])]); p=np.concatenate(out)
        if not len(p): return p
        if n=='sdL':            # grass that ends in bare earth has a soft border: few points do
            soft=nd.map_coordinates(np.asarray(s.d['earth'][sl],'f4'),[p[:,1],p[:,0]],order=1)>170; g_=np.where(soft,gap*4,gap)[:,None]
        else: g_=gap
        _,k=np.unique(np.floor(p/g_)@[1,10007],return_index=True); p=p[k]; gz,gx=np.gradient(nd.gaussian_filter(np.clip(v,-9 if level==0 else -999,9 if level==0 else 999),.7)); u=np.c_[nd.map_coordinates(gx,[p[:,1],p[:,0]],order=1),nd.map_coordinates(gz,[p[:,1],p[:,0]],order=1)]; u/=np.hypot(*u.T)[:,None]+1e-9; p=p+[x0,z0]; return np.concatenate([p+u*off,p-u*off])
    def tile(s,a,b):
        m=(s.ti==a)&(s.tj==b); PV=s.PV; be=border(s.F[m],len(PV)); fx=np.array([tuple(sorted(e)) in s.fixed for e in be.tolist()]); vid={}; P=[]; Y=[]; src=[]; EE=[]
        def vert(i):
            if i not in vid: vid[i]=len(P); P.append(PV[i,[0,2]].astype('f8')); Y.append(np.nan if s.sea_only[i] else float(PV[i,1])); src.append(i)
            return vid[i]
        for u,w in be[fx]: EE.append((vert(u),vert(w)))
        runs={}
        for u,w in be[~fx]:
            p,q=PV[u],PV[w]; ax=0 if abs(p[0]-q[0])<1e-6 else 1; assert ax==0 or abs(p[2]-q[2])<1e-6,(p,q); c=float(p[0] if ax==0 else p[2]); assert abs(c/TILE-round(c/TILE))<1e-9,('off a tile line',p,q); runs.setdefault((ax,c),[]).append((u,w))
        for (ax,c),es in runs.items():
            ad={}
            for u,w in es: ad.setdefault(u,[]).append(w); ad.setdefault(w,[]).append(u)
            co=lambda i:float(PV[i,2] if ax==0 else PV[i,0]); stop={i for i in ad if len(ad[i])==1 or i in s.outer or abs(co(i)/TILE-round(co(i)/TILE))<1e-9}
            for u in stop:
                for w in ad[u]:
                    p,q=u,w
                    while q not in stop: p,q=q,next(x for x in ad[q] if x!=p)
                    if co(q)<=co(u): continue
                    ids=[vert(u)]
                    for x in s.chain(ax,c,co(u),co(q)): ids.append(len(P)); P.append(np.array([c,x] if ax==0 else [x,c])); Y.append(np.nan); src.append(-1)
                    ids.append(vert(q)); EE+=list(zip(ids[:-1],ids[1:]))
        P=np.array(P); Y=np.array(Y); src=np.array(src); EE=np.array(EE); fr=np.isnan(Y); Y[fr]=s.H(P[fr,0],P[fr,1]); so=(src>=0)&s.sea_only[src]&s.wet[src]; Y[so]=np.minimum(Y[so],-.05); Y=Y.astype('f4').astype('f8')
        Fm=s.F[m]; area=np.abs(orient(PV[Fm[:,0]][:,[0,2]],PV[Fm[:,1]][:,[0,2]],PV[Fm[:,2]][:,[0,2]])).sum()/2; x0,z0=np.floor(P.min(0)); x1,z1=np.ceil(P.max(0)); row=dict(tile=[a,b],old=int(m.sum()),n=[],v=[])
        zz,xx=np.mgrid[int(z0):int(z1)+1,int(x0):int(x1)+1]; g=np.c_[xx.ravel(),zz.ravel()].astype('f8'); half=[]
        for fx0,fz0,d in s.H.fine:
            u0,u1=max(fx0,x0),min(fx0+(d.shape[1]-1)/2,x1); w0,w1=max(fz0,z0),min(fz0+(d.shape[0]-1)/2,z1)
            if u1>u0 and w1>w0: q=np.stack(np.meshgrid(np.arange(u0,u1+.1,.5),np.arange(w0,w1+.1,.5)),-1).reshape(-1,2); q=q[(q%1!=0).any(1)]; half.append(q[s.f('half',q[:,0],q[:,1])>.2])
        half=np.unique(np.concatenate(half),axis=0) if half else np.zeros((0,2)); ins_=lambda q:q[cdt.inside(P,EE,q+[1e-7,1.3e-7])] if len(q) else q.reshape(-1,2); g,half=ins_(g),ins_(half); box=(max(x0,X0),max(z0,Z0),min(x1,X0+W-1),min(z1,Z0+H-1))
        tp=[]
        for l in s.lines:
            if l[:,0].max()<x0-3 or l[:,0].min()>x1+3 or l[:,1].max()<z0-3 or l[:,1].min()>z1+3: continue
            l=l[::5]; d=np.gradient(l,axis=0) if len(l)>1 else l*0; d/=np.hypot(d[:,0],d[:,1])[:,None]+1e-9; nrm=np.c_[-d[:,1],d[:,0]]; tp+=[l+nrm*o for o in(-2.2,-.7,.7,2.2)]
        for l,h in s.st:
            if l[:,0].max()<x0-3 or l[:,0].min()>x1+3 or l[:,1].max()<z0-3 or l[:,1].min()>z1+3: continue
            l=l[::3]; d=np.gradient(l,axis=0); d/=np.hypot(d[:,0],d[:,1])[:,None]+1e-9; nrm=np.c_[-d[:,1],d[:,0]]; tp+=[l+nrm*o for o in(-h-1.6,-h-.1,h+.1,h+1.6)]
        tp=np.round(np.concatenate(tp),2) if tp else np.zeros((0,2)); inb=lambda q:q[(q[:,0]>x0)&(q[:,0]<x1)&(q[:,1]>z0)&(q[:,1]<z1)] if len(q) else q.reshape(-1,2); tp=ins_(inb(tp)); tp=tp[s.H(tp[:,0],tp[:,1])>2.6] if len(tp) else tp; brook=ins_(inb(np.round(CREEK.rows(),2))); tread=ins_(inb(np.array(L.TREADS)))      # the water line of the creek and its banks
        for li,(step,fac) in enumerate(LEVELS):
            q=g if step==1 else g[(g%step==0).all(1)]; C=[q]; must=[np.flatnonzero((q%16==0).all(1))]; n=len(q)
            if li==0: C.append(half); n+=len(half)
            else: r=half[(half%1==0).all(1)]; r=g[s.f('rough',g[:,0],g[:,1])>.25]; r=r[(r%2!=0).any(1)]; C.append(r); n+=len(r)
            extra=[s.crossings(nm,0,*box,.9 if li==0 else 3.,.42 if li==0 else .9) for _,nm in KINDS]
            if len(brook): extra+=[brook if li==0 else brook[::3]]
            if li==0: extra+=[tread,tp,s.crossings('forest',115,*box,2.6,1.2)]
            extra=np.round(ins_(inb(np.concatenate([e.reshape(-1,2) for e in extra]))),2)
            if len(extra): _,u=np.unique(np.floor(extra/(.55 if li==0 else 1.6))@[1,10007],return_index=True); extra=extra[u]
            if li==0:          # where one looks closely along the wet edge no face is wider than a metre: the film of water ended in corners there
                w=np.flatnonzero(np.logical_or.reduce([np.hypot(q[:,0]-x_,q[:,1]-z_)<24 for x_,z_ in WET])); w=w[(lambda y:(y>-.14)&(y<.46))(s.H(q[w,0],q[w,1]))] if len(w) else w; must.append(w)
            C.append(extra); must.append(np.arange(n,n+len(extra))); C=np.concatenate(C); must=np.concatenate(must)
            keep=1. if li==0 else .75; yc=s.H(C[:,0],C[:,1],keep); tol=s.tol(yc,C[:,0],C[:,1])*fac; P2,y2,TT,miss,ids=mesh(P,EE,Y,must,C,yc,tol,s.chan(P[:,0],P[:,1],li),s.chan(C[:,0],C[:,1],li)); n=orient(P2[TT[:,0]],P2[TT[:,1]],P2[TT[:,2]]); assert abs(n.sum()/2-area)<.02,(a,b,li,n.sum()/2,area)
            row['n'].append(len(TT)); s.finish(a,b,li,P2,y2,TT,src,len(P),EE,box,row)
        return row
    def finish(s,a,b,li,P,y,T,src,nrim,EE,box,row):
        """Cut at the water line and at the borders of kinds, split corners by kind, weights and normals."""
        n0=len(P); org=np.r_[src,np.full(n0-len(src),-1)]; rim=np.zeros(n0,bool); rim[:nrim]=True; E=set(map(tuple,np.sort(EE,1).tolist()))
        lev=CREEK.level(P[:,0],P[:,1]); V=np.stack([y-lev]+[np.clip(s.f(nm,P[:,0],P[:,1]),-3,3) for _,nm in KINDS],1); V[y<.9,1:]=-np.abs(V[y<.9,1:]); V[np.abs(V)<1e-7]=1e-7; V=np.c_[V,lev]      # last: height of the water, 0 but for the creek
        def cut(c):
            """Split all triangles where column c of V changes sign. Both sides of an edge compute the same point."""
            nonlocal P,V,T,org,rim
            f=V[:,c]; v=f[T]; ti=np.flatnonzero((v.max(1)>0)&(v.min(1)<0))
            if not len(ti): return
            new={}; add=[]; out=[]; base=len(P); g=np.sign(f).astype(int).tolist()
            def mid(i,j):
                i,j=(i,j) if (P[i,0],P[i,1])<(P[j,0],P[j,1]) else (j,i)
                if (i,j) not in new:
                    r=f[i]/(f[i]-f[j]); w=new[i,j]=base+len(add); q=V[i]+(V[j]-V[i])*r; q[c]=0; e=(min(i,j),max(i,j)); on_=e in E; add.append((P[i]+(P[j]-P[i])*r,q,on_))
                    if on_: E.discard(e); E.add((min(i,w),max(i,w))); E.add((min(j,w),max(j,w)))
                return new[i,j]
            for t_ in T[ti].tolist():
                poly=[]
                for q in range(3):
                    i,j=t_[q],t_[(q+1)%3]; poly.append((i,g[i]))
                    if g[i]*g[j]<0: poly.append((mid(i,j),0))
                for sg in(1,-1):
                    q=[i for i,h in poly if h*sg>=0]
                    if len(q)==4 and np.hypot(*(P_(q[0],P,add)-P_(q[2],P,add)))>np.hypot(*(P_(q[1],P,add)-P_(q[3],P,add))): q=q[1:]+q[:1]
                    out+=[(q[0],q[k],q[k+1]) for k in range(1,len(q)-1)]
            keep=np.ones(len(T),bool); keep[ti]=False; P=np.concatenate([P,np.array([q for q,_,_ in add])]); q=np.array([q for _,q,_ in add]); q[np.abs(q)<1e-7]=0; V=np.concatenate([V,q]); r=np.array([q for _,_,q in add]); rim=np.r_[rim,r]; org=np.r_[org,np.where(r,-2,-1)]; T=np.concatenate([T[keep],np.array(out)])
        for c in range(1+len(KINDS)):
            if c==0 or V[:,c].max()>0: cut(c)
        lev=V[:,-1]; dep=V[:,0]; y=dep+lev; m=V[T].sum(1); kind=np.full(len(T),9)
        for c in range(len(KINDS),0,-1): kind[m[:,c]>0]=KINDS[c-1][0]
        kind[m[:,0]<0]=19
        ar=orient(P[T[:,0]],P[T[:,1]],P[T[:,2]]); T[ar<0]=T[ar<0][:,[0,2,1]]; ok=np.abs(ar)>1e-7; T,kind=T[ok],kind[ok]
        # corners per kind
        key=T.astype('i8')*32+kind[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True); vi=(u//32).astype(int); vk=(u%32).astype('u1'); T2=inv.reshape(-1,3)[:,[0,2,1]]; x,z=P[vi].T; yy=y[vi]; lv=lev[vi]; sea=vk==19
        w=np.s_[max(0,int(box[1]-Z0)-12):int(box[3]-Z0)+13,max(0,int(box[0]-X0)-12):int(box[2]-X0)+13]; S=np.asarray(s.d['S'][w]); oz,ox=w[0].start+Z0,w[1].start+X0
        def normal(sg,xx,zz_,keep):
            gz,gx=np.gradient(nd.gaussian_filter(S,sg)); l=lambda g:nd.map_coordinates(g,[zz_-oz,xx-ox],order=1,mode='nearest'); gx,gz=l(gx).astype('f8'),l(gz).astype('f8')
            for x0,z0,d in s.H.fine:
                m=(xx>=x0)&(zz_>=z0)&(xx<=x0+(d.shape[1]-1)/2)&(zz_<=z0+(d.shape[0]-1)/2)
                if m.any(): q=np.gradient(nd.gaussian_filter(d,(.7 if keep==1 else 1.1)*(.55 if d.shape[0]>300 else 1)),.5); i=[(zz_[m]-z0)*2,(xx[m]-x0)*2]; gz[m]+=keep*nd.map_coordinates(q[0],i,order=1); gx[m]+=keep*nd.map_coordinates(q[1],i,order=1)
            N=np.stack([-gx,np.ones_like(gx),-gz],1); return N/np.linalg.norm(N,axis=1,keepdims=True)
        N=normal(.6,x,z,1.); r=rim[vi]
        if li: N=np.where(r[:,None],N,normal(1.1,x,z,.75))
        o=org[vi]; have=(o>=0)&(np.abs(s.on[np.maximum(o,0)]).sum(1)>0)&~sea; N[have]=s.on[o[have]]; N[sea&((li>0)|(yy<-1.6))]=(0,1,0)      # near by the sheet carries the slope of its bed: the wavelets run up along it
        g=lambda n:np.clip(s.f(n,x,z),0,255); sh=np.stack([np.where(sea,255*np.clip(-dep[vi]/4,0,1),g('forest')),g('cobble'),g('clay'),g('litter')],1); lawn=np.isin(vk,(0,1,2,5)); made=lawn|np.isin(vk,(10,15)); sh[made]=0; sh[lawn,0]=g('wood')[lawn]
        # on the sheet of the creek finish.y says that no tide runs there
        fy=np.where(vk==9,np.maximum(255*s.trail(x,z),damp(x,z,yy)),np.where(lawn,np.maximum(g('earth'),255*s.trail(x,z)),np.where(sea,255*np.clip(lv/.12,0,1),0))); yy=np.where(sea,lv,yy); st=(o>=0)|((o==-2))
        # the file keeps centimetres in plan and 5 mm in height; triangles that shrink to a line go
        ex=st&r; c=(TILE*a,TILE*b); X=np.c_[np.rint((x-c[0])*100)/100+c[0],np.rint(yy*200)/200,np.rint((z-c[1])*100)/100+c[1]].astype('f4'); X[ex]=np.c_[x,yy,z].astype('f4')[ex]; same=np.unique(np.ascontiguousarray(X+np.float32(0)).view('V12').ravel(),return_inverse=True)[1][T2]; ok=(same[:,0]!=same[:,1])&(same[:,1]!=same[:,2])&(same[:,2]!=same[:,0]); T2=T2[ok]; kind=kind[ok]
        OUT.mkdir(exist_ok=True); np.savez(OUT/f'{a}_{b}_{li}.npz',xyz=X,ns=np.rint(N*127).astype('i1'),tri=T2.astype('i4'),kind=vk,fy=np.rint(worn(fy,vk,X)).astype('u1'),shore=np.rint(sh).astype('u1'),exact=ex,rim=r,bed=np.where(sea,y[vi],0).astype('f4')); row['v'].append(len(vi)); row.setdefault('final',[]).append(len(T2)); row.setdefault('kinds',[]).append({int(q):int((kind==q).sum()) for q in np.unique(kind)})
def damp(x,z,y):
    """The bank of the creek is wet for a hand or two above the water. finish.y without forest means that (b's shader reads it)."""
    e,j=CREEK.at(x,z); lv=CREEK.p[j,2]; near=CREEK.inside(x,z)&(np.abs(e)<5.5)&(lv>.03); return np.where(near,255*(1-smooth((y-lv-.05)/.24)),0)
def worn(fy,vk,X):
    """Grass that touches a path or asphalt is trodden there: b's material lays grit over it with a ragged edge."""
    k=np.rint(X[:,[0,2]].astype('f8')*200).astype('i8')@np.array([1<<32,1]); hard=np.isin(vk,(10,15)); return np.where(np.isin(vk,(2,5))&np.isin(k,k[hard]),255,fy)
def mesh(P0,E0,y0,seed,C,yC,tol,c0,cC,rounds=18):
    """cdt.mesh with more than one value to follow."""
    from scipy.spatial import Delaunay
    clear=np.ones(len(C),bool); a,b=P0[E0[:,0]],P0[E0[:,1]]; m=(a+b)/2; r2=((a-b)**2).sum(1)/4
    for s in range(0,len(C),8192): d=((C[s:s+8192,None]-m[None])**2).sum(2); clear[s:s+8192]=(d>r2*1.0001+.02).all(1)
    use=np.zeros(len(C),bool); use[seed]=True; use&=clear; left=clear&~use
    for k in range(rounds):
        ids=np.flatnonzero(use); P=np.concatenate([P0,C[ids]]); y=np.r_[y0,yC[ids]]; c=np.concatenate([c0,cC[ids]]); D=Delaunay(P); r=np.flatnonzero(left)
        if not len(r): break
        s=D.find_simplex(C[r]); ok=s>=0; r,s=r[ok],s[ok]; M=D.transform[s]; w=np.einsum('nij,nj->ni',M[:,:2],C[r]-M[:,2]); w=np.c_[w,1-w.sum(1)]; t=D.simplices[s]
        e=np.maximum(np.abs((y[t]*w).sum(1)-yC[r])/tol[r],np.abs((c[t]*w[:,:,None]).sum(1)-cC[r]).max(1)); bad=e>1
        if not bad.any(): break
        r,s,e=r[bad],s[bad],e[bad]; o=np.lexsort((-e,s)); first=np.r_[True,s[o][1:]!=s[o][:-1]]; new=r[o[first]]; use[new]=True; left[new]=False
    ids=np.flatnonzero(use); P=np.concatenate([P0,C[ids]]); y=np.r_[y0,yC[ids]]; T=Delaunay(P).simplices.astype('i4'); K=set(map(tuple,np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1).tolist())); miss=[(int(u),int(v)) for u,v in E0 if (min(u,v),max(u,v)) not in K]
    if miss: T=cdt.flip_in(P,T,miss)
    s=orient(P[T[:,0]],P[T[:,1]],P[T[:,2]]); T[s<0]=T[s<0][:,[0,2,1]]; T=T[abs(s)>1e-9]; T=T[cdt.inside(P0,E0,P[T].mean(1))]; return P,y,T,len(miss),ids
_g=None
def work(q):
    global _g
    _g=_g or Ground(); return _g.tile(*q)
if __name__=='__main__':
    a=[tuple(map(int,q.split(','))) for q in sys.argv[1:] if ',' in q]; tiles=prepare(); todo=[t for t in tiles if not a or t in a]; log('tiles',len(todo),'of',len(tiles)); rows=[]
    if len(todo)<4: rows=[work(t) for t in todo]
    else:
        from multiprocessing import Pool
        with Pool(4) as p:
            for i,r in enumerate(p.imap_unordered(work,sorted(todo,key=lambda t:(t[0]//4,t[1]//4)),chunksize=3)): rows.append(r); (i%40==39) and log(i+1)
    if len(todo)<8:
        for r in rows: print(r)
    if not a: json.dump(sorted(rows,key=lambda r:r['tile']),open(A_/'report.json','w'))
    n=np.array([r['final'] for r in rows]); v=np.array([r['v'] for r in rows]); log('triangles',n.sum(0).tolist(),'vertices',v.sum(0).tolist(),'most in a tile',n.max(0).tolist())
