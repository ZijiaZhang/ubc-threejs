"""Curbs, grass behind them and paint of the lanes along the big divided roads in the woods and by the golf course. Their
asphalt is the page's own (the shader makes it pale, src/ground.js); its edge is found with rays across the road.

    python highways.py          -> work/near_big.npz, work/far_big.npz, as mesh.py writes them; pack.py takes them in
"""
import os, subprocess, sys
import numpy as np, shapely
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../edges']
from plan import WORK, dice
from mesh import Out, direction, normals, log, PRO
from folders import CAMPUS
from streets import Line
from roads import BIG, big
# curb on both sides, or only along the median where the shoulder is gravel; dashes between two lanes; white line at the shoulder
SORT={'chancellor':(True,True,False),'loop':(True,False,False),'university':(True,True,False),'w16':(False,True,True),'marine':(False,False,False),'shore':((True,False),'yellow',True)}
START={'chancellor':(883,1e9),'loop':(883,1e9),'university':(1300,1e9),'w16':(1345,1e9),'marine':(480,1e9),'shore':(650,2296)}       # x: the homes and the village have curbs of their own
ROAD=(11,13,14,15); STEP=2.
def scene():
    from embreex import rtcore_scene as rtcs
    from embreex.mesh_construction import TriangleMesh
    f=WORK+'/far.f32'
    if not os.path.exists(f): subprocess.run(['node',HERE+'/../edges/ground.mjs',CAMPUS+'/public',f,'300','2330','-760','3000'],check=True)
    t=np.fromfile(f,'f4').reshape(-1,3,3); k=np.fromfile(f+'.kind','u1'); s=rtcs.EmbreeScene(); TriangleMesh(s,t.reshape(-1,3).copy(),np.arange(3*len(t),dtype='i4').reshape(-1,3)); return s,t,k
def soup(name,tool):
    "the ground round the road along the beaches, of the page and of the beaches"
    from embreex import rtcore_scene as rtcs
    from embreex.mesh_construction import TriangleMesh
    f=WORK+'/'+name+'.f32'
    if not os.path.exists(f): subprocess.run(['node',HERE+tool,CAMPUS+'/public',f,'560','2330','-1420','-1060'],check=True)
    t=np.fromfile(f,'f4').reshape(-1,3,3); k=np.fromfile(f+'.kind','u1'); s=rtcs.EmbreeScene(); TriangleMesh(s,t.reshape(-1,3).copy(),np.arange(3*len(t),dtype='i4').reshape(-1,3)); return s,t,k
class Ground:
    def __init__(g,made=None): g.s,g.t,g.k=made or scene()
    def __call__(g,x,z):
        x=np.asarray(x,'f8'); sh=x.shape; o=np.stack([x.ravel(),np.full(x.size,400.),np.asarray(z,'f8').ravel()],1).astype('f4'); d=np.zeros_like(o); d[:,1]=-1
        h=g.s.run(o,d,query='INTERSECT'); m=h>=0; k=np.full(len(h),255,'u1'); k[m]=g.k[h[m]]; y=np.full(len(h),np.nan); a,b,c=[g.t[h[m],i].astype('f8') for i in range(3)]; n=np.cross(b-a,c-a); y[m]=a[:,1]-(n[:,0]*(o[m,0]-a[:,0])+n[:,2]*(o[m,2]-a[:,2]))/n[:,1]
        return y.reshape(sh),k.reshape(sh)
class Beside:
    "where the beaches brought their own ground it counts, elsewhere that of the page"
    def __init__(g): g.a,g.b=Ground(soup('shoreside','/shore_soup.mjs')),Ground(soup('shoreland','/../edges/ground.mjs'))
    def __call__(g,x,z): y,k=g.a(x,z); v,j=g.b(x,z); own=np.isfinite(y); return np.where(own,y,v),np.where(own,k,j)
def painted():
    "where the page has paint of its own"
    f=WORK+'/paint.f32'
    if not os.path.exists(f): subprocess.run(['node',HERE+'/paint.mjs',CAMPUS+'/public',f,'300'],check=True)
    from scipy.spatial import cKDTree
    return cKDTree(np.fromfile(f,'f4').reshape(-1,3)[:,:2])
def kerbs(G):
    "where the page has curbs or islands of its own on or beside a road"
    f=WORK+'/slabs_big.f32'
    if not os.path.exists(f): subprocess.run(['node',HERE+'/slabs.mjs',CAMPUS+'/public',f,'480','2310','-760','3000'],check=True)
    t=np.fromfile(f,'f4').reshape(-1,3,3); m=t.mean(1); h=m[:,1]-G(m[:,0],m[:,2])[0]; from_=t[(h>.05)&(h<.35)]; w=np.array([[1/3,1/3,1/3],[1,0,0],[0,1,0],[0,0,1],[.5,.5,0],[0,.5,.5],[.5,0,.5]]); from scipy.spatial import cKDTree
    return cKDTree(np.einsum('ij,tjk->tik',w,from_[:,:,[0,2]]).reshape(-1,2))
def edges(G,l):
    "distance of the asphalt's two edges from the line at every station, nan where the road opens; is there another road behind?"
    q=np.arange(1,l.length-1,STEP); P,T=l.at(q); N=np.stack([-T[:,1],T[:,0]],1); a=np.arange(-34,34.01,.05); _,k=G(P[:,0,None]+N[:,0,None]*a,P[:,1,None]+N[:,1,None]*a); on=np.isin(k,ROAD); mid=len(a)//2
    out=np.full((len(q),2),np.nan); twin=np.zeros((len(q),2),bool)
    for i,r in enumerate(on):
        c=np.flatnonzero(r[mid-40:mid+41])
        if not len(c): continue
        c=mid-40+c[np.argmin(np.abs(c-40))]; off=np.flatnonzero(~r); lo=off[off<c]; hi=off[off>c]
        for e,j in((0,lo[-1] if len(lo) else None),(1,hi[0] if len(hi) else None)):
            if j is None: continue
            v=(a[j]+a[j+(1 if e==0 else -1)])/2
            if 1.2<abs(v)<9.5: out[i,e]=v; far=r[:max(0,j-20)][::-1] if e==0 else r[j+20:]; twin[i,e]=far[:480].any()
    return q,P,N,out,twin
def runs(q,e):
    "stretches without an opening, their wobble taken out"
    ok=np.isfinite(e); w=np.where(ok,e,0); d=np.abs(np.diff(w))>.55; cut=np.flatnonzero(~(ok[1:]&ok[:-1])|d)+1
    for g in np.split(np.arange(len(e)),cut):
        if len(g)*STEP<14 or not ok[g].all(): continue
        v=e[g]; n=min(9,len(v)//2*2-1); pad=np.pad(v,n//2,mode='edge'); v=np.array([np.median(pad[i:i+n]) for i in range(len(v))]); pad=np.pad(v,n//2,mode='edge'); yield g,np.convolve(pad,np.ones(n)/n,'valid')
def taper(E):
    """Where the page's asphalt gets wider or narrower from one metre to the next the new edge runs over in a slant of 1 : 14. Gives the
    edges for curbs and lines and how far they lie outside the old ones."""
    N=E.copy(); i=np.arange(len(E))*STEP; slant=np.abs(i[:,None]-i[None])/14.
    for side,sg in((0,-1),(1,1)):
        w=E[:,side]*sg; ok=np.isfinite(w); cut=np.flatnonzero(np.diff(ok.astype(int)))+1
        for g in np.split(np.arange(len(w)),cut):
            if len(g)<7 or not ok[g[0]]: continue
            v=w[g]; p=np.pad(v,2,mode='edge'); v=np.median(np.stack([p[k:k+len(v)] for k in range(5)]),0); j=np.diff(v); m=7; p=np.pad(v,m//2,mode='edge'); lo=np.array([p[k:k+m].min() for k in range(len(v))]); p=np.pad(lo,m//2,mode='edge'); lasting=np.array([p[k:k+m].max() for k in range(len(v))])      # a mouth that opens for less than 14 m is no wider road
            r=np.clip((lasting[None]-slant[np.ix_(g,g)]).max(1),v,v+4.); more=r-v
            for k in np.split(np.arange(len(g)),np.flatnonzero(np.diff((more>.015).astype(int)))+1):
                if more[k].max()>.35: N[g[k],side]=sg*r[k]
    return N,np.nan_to_num(np.abs(N)-np.abs(E))
def ribbon(o,G,c,n,half,s,state):
    "a painted line along points"
    V=np.stack([c-n*half,c+n*half],1).reshape(-1,2); y=G(V[:,0],V[:,1])[0]+.014
    if not np.isfinite(y).all(): return
    i=2*np.arange(len(c)-1); tri=np.concatenate([np.stack([i,i+1,i+2],1),np.stack([i+1,i+3,i+2],1)]); f=np.cross(np.c_[V[tri[:,1]]-V[tri[:,0]],np.zeros(len(tri))],np.c_[V[tri[:,2]]-V[tri[:,0]],np.zeros(len(tri))])[:,2]; tri=np.where(f[:,None]>0,tri[:,[0,2,1]],tri); v,nn=normals(V,y,tri); o.add(v,nn,43,np.zeros(len(v)),np.stack([np.repeat(np.mod(s-s[0],900.),2),np.tile([-half,half],len(s))],1),tri,state)
def soft(o,G,c,out,near,key):
    "grass that grows over the edge of the asphalt, no curb: two metres wide, sometimes less, and gone where the wood begins"
    if not near: c,out=c[::4],out[::4]
    if len(c)<3: return
    w=np.array([1.5+1.3*dice(*key,'w',i) for i in range(len(c))]); w[[0,-1]]=.25; f=np.array([0,.3,.65,1.]) if near else np.array([0,1.]); a0=np.array([-.10+.14*dice(*key,'a',i) for i in range(len(c))])
    V=c[:,None]+out[:,None]*(a0[:,None]*(1-f)+w[:,None]*f)[:,:,None]; y=G(V[...,0],V[...,1])[0]; y=np.where(np.isfinite(y),y,np.nanmean(y)); y=y+np.where(f==0,.016,np.where(f==1,-.05,.055*(1-f)+.012)); K=len(f); V=V.reshape(-1,2); y=y.ravel()
    i=(np.arange(len(c)-1)[:,None]*K+np.arange(K-1)[None]).ravel(); tri=np.concatenate([np.stack([i,i+1,i+K],1),np.stack([i+1,i+K+1,i+K],1)]); g=np.cross(np.c_[V[tri[:,1]]-V[tri[:,0]],np.zeros(len(tri))],np.c_[V[tri[:,2]]-V[tri[:,0]],np.zeros(len(tri))])[:,2]; tri=np.where(g[:,None]>0,tri[:,[0,2,1]],tri); v,n=normals(V,y,tri); o.add(v,n,5,np.tile([.9]+[0]*(K-1),len(c)),np.zeros((len(v),2)),tri)
def build(G,near,own,theirs,beach):
    o=Out(); total=0; inland=G
    for name in BIG:
        G=beach if name=='shore' else inland
        both,dash,line=SORT[name]; x0,x1=START[name]
        for j,p in enumerate(big(name)):
            l=Line(p); q,P,N,E,twin=edges(G,l); inside=(P[:,0]>x0)&(P[:,0]<x1); E[~inside]=np.nan
            for side in(0,1): c=P+N*np.nan_to_num(E[:,side])[:,None]; hit=theirs.query(c)[0]<2.2; E[np.convolve(hit,np.ones(3),'same')>0,side]=np.nan
            E0=E; E,more=taper(E)
            for side in(0,1):
                sg=1 if side else -1; wide=more[:,side]>.03
                for g in np.split(np.arange(len(q)),np.flatnonzero(np.diff(wide.astype(int)))+1):
                    if not wide[g[0]] or more[g,side].max()<.3: continue
                    g=np.r_[max(0,g[0]-1),g,min(len(q)-1,g[-1]+1)]; at=np.linspace(q[g[0]],q[g[-1]],2*len(g)-1 if near else len(g)); a0=np.interp(at,q[g],np.where(np.isfinite(E0[g,side]),E0[g,side],E[g,side]))-.25*sg; a1=np.interp(at,q[g],np.where(np.isfinite(E[g,side]),E[g,side],E0[g,side])); PP,TT=l.at(at); NN=np.stack([-TT[:,1],TT[:,0]],1); K=6 if near else 3; f=np.linspace(0,1,K)
                    V=PP[:,None]+NN[:,None]*(a0[:,None]*(1-f)+a1[:,None]*f)[:,:,None]; y=G(V[...,0],V[...,1])[0]; y=np.where(np.isfinite(y),y,np.nanmean(y)); r0=G(*(PP+NN*(a0-.3*sg)[:,None]).T)[0]; r0=np.where(np.isfinite(r0),r0,y[:,0]); y=np.maximum(y+.03,(r0[:,None]+.012)*(1-f)+(y[:,-1:]+.03)*f); y[:,0]=np.maximum(y[:,0]-.024,r0+.004)
                    i=(np.arange(len(at)-1)[:,None]*K+np.arange(K-1)[None]).ravel(); tri=np.concatenate([np.stack([i,i+1,i+K],1),np.stack([i+1,i+K+1,i+K],1)]); V=V.reshape(-1,2); y=y.ravel(); c3=np.cross(np.c_[V[tri[:,1]]-V[tri[:,0]],np.zeros(len(tri))],np.c_[V[tri[:,2]]-V[tri[:,0]],np.zeros(len(tri))])[:,2]; tri=np.where(c3[:,None]>0,tri[:,[0,2,1]],tri)[np.abs(c3)>1e-3]
                    v,n=normals(V,y,tri); o.add(v,n,30,np.tile(f**6,len(at)),np.stack([np.repeat(at-at[0],K),(a0[:,None]*(1-f)+a1[:,None]*f).ravel()],1),tri,(.88,.15,.10)); 
                    if near: log('  taper',name,j,side,'at',np.round(PP[len(at)//2]),'%.0f m, %.1f wide'%(at[-1]-at[0],more[g,side].max()))
            for side in(0,1):
                med=twin[np.isfinite(E[:,side]),side].mean()>.5 if np.isfinite(E[:,side]).any() else False
                for g,e in runs(q,E[:,side]):
                    c=P[g]+N[g]*(e-(.07 if side else -.07))[:,None]; c=c if side else c[::-1]; line3=shapely.LineString(np.c_[c,G(c[:,0],c[:,1])[0]]) if len(c)>1 else None
                    curb=both[side] if isinstance(both,tuple) else both or med
                    if name=='shore' and not curb: soft(o,G,P[g]+N[g]*e[:,None],N[g]*(1 if side else -1),near,(name,j,side,int(g[0])))
                    if curb:
                        r=np.asarray(shapely.LineString(c).simplify(.05 if near else .16).coords); r=np.vstack([r[:1]]+[a+(b-a)*np.arange(1,n+1)[:,None]/n for a,b in zip(r[:-1],r[1:]) for n in[max(1,int(np.ceil(np.hypot(*(b-a))/(12. if near else 26.))))]])
                        ends=[r[0]+(r[1]-r[0])/np.hypot(*(r[1]-r[0]))*.7,r[-1]+(r[-2]-r[-1])/np.hypot(*(r[-2]-r[-1]))*.7]; r=np.vstack([r[:1],ends[:1],r[1:-1],ends[1:],r[-1:]]) if near else r
                        out,miter,L=direction(r); s=np.concatenate([[0],np.cumsum(L)])+round(200*dice(name,j,side,int(g[0])))/8; foot=r-out*.12; A=G(foot[:,0],foot[:,1])[0]; ok=np.isfinite(A)
                        if not ok.all(): A=np.interp(s,s[ok],A[ok])
                        h=.125+.02*np.array([dice(name,j,side,int(v/9)) for v in s]); top=A+h
                        if near: top[[0,-1]]=A[[0,-1]]+.02
                        o.runs.append(np.c_[r,A,top,s]); total+=L.sum()
                        # grass from the top of the curb down to the page's own
                        rows=(.13,.75,1.7,2.8) if near else (.13,2.2); X=[]; back=[]
                        for a in rows:
                            v=r+out*a*miter[:,None]; y,_=G(v[:,0],v[:,1]); y=np.where(np.isfinite(y),y,A); t=(a-rows[0])/(rows[-1]-rows[0]); y=np.where(t==0,top-.012,np.maximum(y+.014,A+(top-A)*(1-t)**1.5) if t<1 else y-.05); X.append(np.c_[v[:,0],y,v[:,1]])
                        V=np.stack(X,1).reshape(-1,3); K=len(rows); i=(np.arange(len(r)-1)[:,None]*K+np.arange(K-1)[None]).ravel(); tri=np.concatenate([np.stack([i,i+1,i+K],1),np.stack([i+1,i+K+1,i+K],1)]); v,n=normals(V[:,[0,2]],V[:,1],tri)
                        f=np.cross(V[tri[:,1]]-V[tri[:,0]],V[tri[:,2]]-V[tri[:,0]])[:,1]; tri=np.where(f[:,None]<0,tri[:,[0,2,1]],tri); o.add(v,n,5,np.tile([.9]+[0]*(K-1),len(r)),np.zeros((len(v),2)),tri)
                    if line and near and (name=='shore' or not curb):
                        c2=np.asarray(shapely.LineString(c).simplify(.04).coords); c2=np.vstack([c2[:1]]+[a+(b-a)*np.arange(1,n+1)[:,None]/n for a,b in zip(c2[:-1],c2[1:]) for n in[max(1,int(np.ceil(np.hypot(*(b-a))/7.)))]])
                        out,miter,L=direction(c2); s=np.concatenate([[0],np.cumsum(L)]); W=[]
                        for a in(-.62,-.51): v=c2+out*a*miter[:,None]; W.append(np.c_[v[:,0],G(v[:,0],v[:,1])[0]+.013,v[:,1]])
                        V=np.stack(W,1).reshape(-1,3)
                        if not np.isfinite(V).all(): continue
                        i=2*np.flatnonzero(own.query((c2[1:]+c2[:-1])/2)[0]>2.5)
                        if not len(i): continue
                        tri=np.concatenate([np.stack([i,i+1,i+2],1),np.stack([i+1,i+3,i+2],1)]); f=np.cross(V[tri[:,1]]-V[tri[:,0]],V[tri[:,2]]-V[tri[:,0]])[:,1]; tri=np.where(f[:,None]<0,tri[:,[0,2,1]],tri); v,n=normals(V[:,[0,2]],V[:,1],tri)
                        o.add(v,n,43,np.zeros(len(v)),np.stack([np.repeat(np.mod(s,900.),2),np.tile([-.055,.055],len(s))],1),tri,(.45,0,.1))
            if dash=='yellow' and near:
                m=np.isfinite(E).all(1)&(E[:,1]-E[:,0]<9.); mid=np.where(m,E.mean(1),0.)
                for g in np.split(np.arange(len(q)),np.flatnonzero(np.diff(m.astype(int)))+1):
                    if not m[g[0]] or len(g)<8: continue
                    v=np.convolve(np.pad(mid[g],3,mode='edge'),np.ones(7)/7,'valid'); c=P[g]+N[g]*v[:,None]; ribbon(o,G,c,N[g],.055,q[g],(.55,0,.9))
            elif dash and near:
                m=np.isfinite(E).all(1); mid=np.where(m,E.mean(1),np.nan)
                for i in range(int(q[-1]//12)):
                    a=int(round((i*12+4)/STEP)); b=a+1
                    if b>=len(q) or not m[max(0,a-4):b+4].all(): continue
                    c=[P[k]+N[k]*mid[k] for k in(a,b)]; t=c[1]-c[0]; t/=np.hypot(*t); n=np.array([-t[1],t[0]]); c=(c[0]+c[1])/2; w=np.array([[-1.5,-.055],[-1.5,.055],[1.5,-.055],[1.5,.055]]); V=c+w[:,:1]*t+w[:,1:]*n; y=G(V[:,0],V[:,1])[0]+.013; tri=np.array([[0,1,2],[1,3,2]]); f=np.cross(np.r_[V[1]-V[0],0],np.r_[V[2]-V[0],0])[2]; tri=tri if f<0 else tri[:,[0,2,1]]
                    if np.isfinite(y).all() and own.query(c)[0]>2.5: v,nn=normals(V,y,tri); o.add(v,nn,43,np.zeros(4),w,tri,(.25+.55*dice(name,j,i),0,.1))
    log('near' if near else 'far',round(total),'m of curb',sum(len(r) for r in o.runs),'sections',o.k,'corners',o.count); return o
if __name__=='__main__':
    G=Ground(); beach=Beside(); own=painted(); theirs=kerbs(G); log('ground',theirs.n//7,'pieces of curb of the page')
    for name,near in(('near',True),('far',False)): build(G,near,own,theirs,beach).save(WORK+f'/{name}_big.npz')
