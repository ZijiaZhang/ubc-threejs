"""Meshes of the streets from plan.pkl: near and far, one list of triangles per kind.

    python mesh.py [x0 z0 x1 z1]      -> work/near.npz, work/far.npz   (xyz, n, finish, way, tri)

finish = (kind, edge): 5 lawn, 30 road, 31 curb, 32 slab walk, 33 asphalt walk or drive, 34 brick, 35 pebble, 36 flags,
37 bark or trodden soil, 38 concrete drive, 39 stepping stones in grass, 40 iron cover. edge 255 at the rim, 0 a hand inside.
way = metres along and across, for joints, slabs and cracks.
"""
import os, pickle, sys, time
import numpy as np, shapely
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../edges']
from plan import WORK, CURB, polys, dice, ribbon
from fields import Fields, ease
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely import STRtree
from streets import Line
from roads import MALL, VILLAGE
KIND=dict(lawn=5,road=30,curb=31,slab=32,tar=33,brick=34,pebble=35,flag=36,bark=37,dirt=37,concrete=38,steps=39,iron=40,paver=34)
T0=time.perf_counter()
def log(*a): print('%6.1fs'%(time.perf_counter()-T0),*a,flush=True)
class Out:
    def __init__(s): s.v=[];s.n=[];s.q=[];s.f=[];s.w=[];s.t=[];s.k=0;s.count={};s.runs=[];s.walk=[];s.walking=False
    def add(s,xyz,n,kind,edge,way,tri,state=(.5,.3,.3)):
        if not len(tri): return
        s.walk.append(np.full(len(xyz),s.walking)); q=np.empty((len(xyz),3)); q[:]=np.stack([np.broadcast_to(v,len(xyz)) for v in state],1); s.q.append(np.round(np.clip(q,0,1)*255).astype('u1'))
        s.v.append(np.asarray(xyz,float)); s.n.append(np.asarray(n,float)); s.f.append(np.stack([np.full(len(xyz),kind),np.round(np.clip(edge,0,1)*255)],1).astype('u1')); s.w.append(np.asarray(way,float)); s.t.append(np.asarray(tri)+s.k); s.k+=len(xyz); s.count[kind]=s.count.get(kind,0)+len(tri)
    def save(s,f):
        o=dict(runs=np.concatenate([np.c_[r,np.full(len(r),i)] for i,r in enumerate(s.runs)]) if s.runs else np.zeros((0,6)),xyz=np.concatenate(s.v).astype('f8'),n=np.concatenate(s.n).astype('f4'),finish=np.concatenate(s.f),way=np.concatenate(s.w).astype('f4'),state=np.concatenate(s.q),walk=np.concatenate(s.walk),tri=np.concatenate(s.t).astype('i4')); np.savez(f,**o); return o
def bands(line,step,reach,lo=0,hi=None):
    "cells across a line, one after the other"
    hi=line.length if hi is None else hi; n=max(1,int(np.ceil((hi-lo)/step))); q=np.linspace(lo,hi,n+1); P,t=line.at(q); N=np.stack([-t[:,1],t[:,0]],1); a=P-N*reach; b=P+N*reach
    a[0]-=t[0]*.6; b[0]-=t[0]*.6; a[-1]+=t[-1]*.6; b[-1]+=t[-1]*.6
    return [Polygon([a[i],a[i+1],b[i+1],b[i]]) for i in range(n)]
def fitted(line,F,step,reach,half,gap=.008,tol=.02,least=3.5):
    """cells across a road seen from afar, short where the ground is not flat: clear() lifts a long face with all of its
    corners as soon as one spot of the ground looks through, and the next piece of road is left behind by a step"""
    n=max(1,int(np.ceil(line.length/step))); cuts=list(np.linspace(0,line.length,n+1)); out=[cuts[0]]; off=np.array([-half,-half/2,0,half/2,half])
    def lack(a,b):
        q=np.linspace(a,b,max(3,int((b-a)/1.)+1)); P,t=line.at(q); N=np.stack([-t[:,1],t[:,0]],1); p=(P[:,None]+N[:,None]*off[None,:,None]).reshape(-1,2)
        T=F.T(p[:,0],p[:,1],True).reshape(-1,5); R=F.road(p[:,0],p[:,1]).reshape(-1,5); k=((q-a)/(b-a))[:,None]; e=R[:1]*(1-k)+R[-1:]*k; e[:,1]=(e[:,0]+e[:,2])/2; e[:,3]=(e[:,2]+e[:,4])/2
        return max((T+gap-e).max(),np.abs(e-R).max()-.02)
    def cut(a,b):
        if b-a>2*least and lack(a,b)>tol: m=(a+b)/2; cut(a,m); cut(m,b)
        else: out.append(b)
    for a,b in zip(cuts[:-1],cuts[1:]): cut(a,b)
    q=np.array(out); P,t=line.at(q); N=np.stack([-t[:,1],t[:,0]],1); a=P-N*reach; b=P+N*reach; a[0]-=t[0]*.6; b[0]-=t[0]*.6; a[-1]+=t[-1]*.6; b[-1]+=t[-1]*.6
    return [Polygon([a[i],a[i+1],b[i+1],b[i]]) for i in range(len(q)-1)]
def parted(g,cells):
    "cells round the corners of a path: none over another, and one more for what they leave"
    out=[]; done=None
    for c in cells:
        c=c if c.is_valid else c.buffer(0); q=c.intersection(g.buffer(.05)); q=q if done is None else q.difference(done); done=c if done is None else done.union(c); out+=polys(q,1e-3)
    return out+polys(g.buffer(.05).difference(done) if done is not None else g,1e-3)
def grid(g,step):
    x0,z0,x1,z1=g.bounds; return [box(i*step,j*step,(i+1)*step,(j+1)*step) for i in range(int(np.floor(x0/step)),int(np.ceil(x1/step))) for j in range(int(np.floor(z0/step)),int(np.ceil(z1/step)))]
def triangles(parts,cells):
    "plan triangles of polygons cut by cells; (n,3,2)"
    parts=[p for g in parts for p in polys(g,1e-3)]
    if not parts: return np.zeros((0,3,2))
    if cells:
        cells=[c if c.is_valid else c.buffer(0) for c in cells]; parts=[p if p.is_valid else p.buffer(0) for p in parts]; tr=STRtree(cells); i,j=tr.query(parts,predicate='intersects'); c=np.array(cells,object); g=shapely.intersection(np.array(parts,object)[i],c[j]); parts=[p for q in g for p in polys(q,2e-3)]
    if not parts: return np.zeros((0,3,2))
    q=shapely.get_parts(shapely.constrained_delaunay_triangles(np.array(parts,object))); c=shapely.get_coordinates(q).reshape(-1,4,2)[:,:3]
    a=(c[:,1,0]-c[:,0,0])*(c[:,2,1]-c[:,0,1])-(c[:,1,1]-c[:,0,1])*(c[:,2,0]-c[:,0,0]); c=c[np.abs(a)>4e-4]; a=a[np.abs(a)>4e-4]
    c[a>0]=c[a>0][:,::-1]                                    # up is counter-clockwise from above with z south
    return c
def weld(c):
    q=np.round(c.reshape(-1,2)*1000).astype(np.int64); u,i,k=np.unique(q,axis=0,return_index=True,return_inverse=True); return u/1000.,k.reshape(-1,3)
def net(pieces):
    """plan triangles of several pieces at once, each a pair (parts, cells) and none over another: corners on a common edge
    belong to both sides of it, so one height for every corner leaves no step between two streets. (n,3,2) and the piece of each"""
    own=[]; of=[]
    for k,(parts,cells) in enumerate(pieces):
        parts=np.array([p if p.is_valid else p.buffer(0) for g in parts for p in polys(g,1e-3)],object)
        if not len(parts): continue
        if cells: c=np.array([c if c.is_valid else c.buffer(0) for c in cells],object); i,j=STRtree(c).query(parts,predicate='intersects'); parts=np.array([p for q in shapely.intersection(parts[i],c[j]) for p in polys(q,1e-3)],object)
        own.append(parts); of.append(np.full(len(parts),k))
    if not own: return np.zeros((0,3,2)),np.zeros(0,int)
    own=np.concatenate(own); of=np.concatenate(of); faces=np.array(polys(shapely.polygonize([shapely.union_all(shapely.boundary(own),grid_size=.002)]),1e-4),object)
    i,j=STRtree(own).query(shapely.point_on_surface(faces),predicate='intersects'); first=np.full(len(faces),len(own)); np.minimum.at(first,i,j); m=first<len(own); faces,of=faces[m],of[first[m]]
    q=shapely.constrained_delaunay_triangles(faces); n=shapely.get_num_geometries(q); c=shapely.get_coordinates(shapely.get_parts(q)).reshape(-1,4,2)[:,:3]; of=np.repeat(of,n)
    a=(c[:,1,0]-c[:,0,0])*(c[:,2,1]-c[:,0,1])-(c[:,1,1]-c[:,0,1])*(c[:,2,0]-c[:,0,0]); c[a>0]=c[a>0][:,::-1]; m=np.abs(a)>2e-5; return c[m],of[m]
def along(l,p):
    "metres along a line and signed offset; beyond its ends it goes straight on, or slabs and cracks would be drawn out of one point"
    p=np.asarray(p,float); q,f=l.near(p[:,0],p[:,1])
    for m,e,t,last in((q<1e-6,l.p[0],-l.t[0],False),(q>l.length-1e-6,l.p[-1],l.t[-1],True)):
        v=p-e; s=v@t; m=m&(s>0); r=t if last else -t; q=np.where(m,q+(s if last else -s),q); f=np.where(m,r[0]*v[:,1]-r[1]*v[:,0],f)
    return np.stack([q,f],1)
BARY=np.array([[1/3,1/3,1/3],[.5,.5,0],[0,.5,.5],[.5,0,.5],[.7,.15,.15],[.15,.7,.15],[.15,.15,.7]])
FINE=np.concatenate([BARY,np.array([[i,j,7-i-j] for i in range(8) for j in range(8-i)])/7.])
def clear(F,p,y,t,gap,low=False,at=BARY):
    "lift corners until no face dips under the page's ground"
    q=np.einsum('ij,tjk->tik',at,p[t]); g=F.T(q[...,0].ravel(),q[...,1].ravel(),low).reshape(q.shape[:2])+gap; big=np.max(np.abs(p[t]-p[t].mean(1,keepdims=True)),(1,2))>.12
    for _ in range(4 if at is BARY else 7):
        lack=(g-np.einsum('ij,tj->ti',at,y[t])).max(1); lack[~big]=0; m=lack>.001
        if not m.any(): break
        up=np.zeros(len(y)); np.maximum.at(up,t[m].ravel(),np.repeat(lack[m],3)); y=y+up
    return y
def even(p,y,r=.4,slope=.6):
    "corners close to each other keep nearly one height: no little walls across a drive or walk"
    from scipy.spatial import cKDTree
    k=cKDTree(p).query_pairs(r,output_type='ndarray')
    if not len(k): return y
    d=np.hypot(*(p[k[:,0]]-p[k[:,1]]).T)*slope; y=y.copy()
    for _ in range(6): a,b=y[k[:,0]],y[k[:,1]]; np.maximum.at(y,k[:,0],b-d); np.maximum.at(y,k[:,1],a-d)
    return y
def normals(p,y,t):
    v=np.stack([p[:,0],y,p[:,1]],1); a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]]; f=np.cross(b-a,c-a); f[f[:,1]<0]*=-1; n=np.zeros_like(v)
    for k in range(3): np.add.at(n,t[:,k],f)
    L=np.linalg.norm(n,axis=1,keepdims=True); return v,np.where(L>1e-9,n/np.maximum(L,1e-9),[0,1,0])
def hems(o):
    """the edge of a piece of road that ends above the next piece hangs down to it, or the grass below shows through the slit"""
    from embreex.rtcore_scene import EmbreeScene
    from embreex.mesh_construction import TriangleMesh
    base=np.cumsum([0]+[len(v) for v in o.v]); P=[[v,n,q,f,w,t-b,k] for v,n,q,f,w,t,k,b in zip(o.v,o.n,o.q,o.f,o.w,o.t,o.walk,base)]; more=0; deep=[]
    for i,(v,n,q,f,w,t,k) in enumerate(P):
        rest=[(p[0],p[5]) for j,p in enumerate(P) if j!=i]
        if not rest: continue
        at=np.cumsum([0]+[len(a) for a,_ in rest]); s=EmbreeScene(); TriangleMesh(s,np.concatenate([a for a,_ in rest]).astype('f4'),np.concatenate([b+c for (_,b),c in zip(rest,at)]).astype('i4'))
        e=np.concatenate([t[:,[0,1,2]],t[:,[1,2,0]],t[:,[2,0,1]]]); key=np.sort(e[:,:2],1); u,first,count=np.unique(key,axis=0,return_index=True,return_counts=True); e=e[first[count==1]]
        a,b,c=v[e[:,0]],v[e[:,1]],v[e[:,2]]; d=(b-a)[:,[0,2]]; L=np.hypot(*d.T); ok=L>.02; e,a,b,c,d,L=e[ok],a[ok],b[ok],c[ok],d[ok],L[ok]; out=np.stack([-d[:,1],d[:,0]],1)/L[:,None]; out*=np.where(np.einsum('ij,ij->i',out,(c-a)[:,[0,2]])>0,-1,1)[:,None]
        drop=np.zeros(len(e))
        for r in(.05,.275,.5,.725,.95):
            p=a+(b-a)*r; g=p[:,[0,2]]+out*.035; h=300-s.run(np.stack([g[:,0],np.full(len(g),300.),g[:,1]],1).astype('f4'),np.tile(np.float32([[0,-1,0]]),(len(g),1)),query='DISTANCE').astype(float); gap=p[:,1]-h; drop=np.maximum(drop,np.where((h>-1e3)&(gap<1.),gap,0))
        m=drop>.012
        if not m.any(): continue
        e=e[m]; drop=drop[m]+.03; j=len(v)+2*np.arange(len(e)); low=np.stack([e[:,0],e[:,1]],1).ravel(); foot=v[low].copy(); foot[:,1]-=np.repeat(drop,2)
        P[i]=[np.concatenate([v,foot])]+[np.concatenate([x,x[low]]) for x in(n,q,f,w)]+[np.concatenate([t,np.stack([e[:,1],e[:,0],j],1),np.stack([e[:,1],j,j+1],1)]),np.concatenate([k,k[low]])]; more+=2*len(e); deep.append(drop.max()-.03)
    new=Out()
    for v,n,q,f,w,t,k in P: new.add(v,n,int(f[0,0]),f[:,1]/255,w,t,tuple((q/255).T))
    log('hems',more,'faces, deepest %.3f m'%max(deep+[0])); return new
def curbline(plan):
    "curb pieces with the road on their left (seen from above, z south)"
    pave=shapely.prepare; g=unary_union([plan['carriage']]+[d['apron'] for d in plan['drives']]).buffer(.006); shapely.prepare(g); out=[]
    for c in plan['curbs']:
        p=np.asarray(c.coords); m=c.interpolate(.5,normalized=True); e=c.interpolate(min(c.length,c.length*.5+.05)); d=np.array([e.x-m.x,e.y-m.y]); d/=max(np.hypot(*d),1e-9); r=np.array([-d[1],d[0]])
        side=[g.contains(Point(m.x+s*r[0]*.05,m.y+s*r[1]*.05)) for s in(1,-1)]
        if side[0]==side[1]: continue
        out.append(p if side[1] else p[::-1])
    return out
def resample(p,far=3.,tight=None):
    "keep corners, cut long pieces; tight: drop points of short arcs"
    if tight: p=np.asarray(LineString(p).simplify(tight).coords)
    q=[p[0]]
    for a,b in zip(p[:-1],p[1:]):
        L=np.hypot(*(b-a))
        if L<.03: continue
        n=max(1,int(np.ceil(L/far))); q+= [a+(b-a)*k/n for k in range(1,n+1)]
    return np.array(q)
PRO={True:np.array([[-.004,-.035],[.004,-.020],[.020,-.002],[.135,0.],[.150,-.07]]),False:np.array([[-.004,-.035],[.02,-.0],[.15,0.]])}
TILT={True:np.array([[-1.,.05],[-.96,.28],[-.30,.95],[0,1],[.6,.8]]),False:np.array([[-1.,.12],[-.4,.9],[0,1]])}; RIM={True:[1,.6,.15,.35,1.],False:[1,.3,.3]}
def direction(q):
    "out of the road at every section of a run, longer in the corners"
    d=np.zeros_like(q); d[1:-1]=q[2:]-q[:-2]; d[0]=q[1]-q[0]; d[-1]=q[-1]-q[-2]; d/=np.maximum(np.hypot(*d.T),1e-9)[:,None]; u=q[1:]-q[:-1]; L=np.hypot(*u.T); u=u/L[:,None]; m=np.ones(len(q)); m[1:-1]=1/np.clip(np.einsum('ij,ij->i',d[1:-1],u[1:]),.6,1)
    return np.stack([-d[:,1],d[:,0]],1),m,L
def sweep(run,near):
    "curb along sections (x, z, foot, top, metres): the page does the same in outer-ground.js"
    q,A,top,s=run[:,:2],run[:,2],run[:,3],run[:,4]; out,miter,_=direction(q); pro=PRO[near]; P=np.empty((len(q),len(pro),3)); N=np.empty_like(P)
    for k,((a,b),(ny,ns)) in enumerate(zip(pro,TILT[near])):
        g=q+out*a*miter[:,None]; P[:,k,0]=g[:,0]; P[:,k,2]=g[:,1]; P[:,k,1]=A-.03 if k==0 else np.maximum(top+b,A-.03) if k==1 else top+b
        m=np.concatenate([out*ny,np.full((len(q),1),ns)],1); m/=np.linalg.norm(m,axis=1,keepdims=True); N[:,k]=m[:,[0,2,1]]
    w=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(pro,axis=0).T))]); w[1:]+=KERB_H-w[1]; way=np.stack([np.repeat(s,len(pro)),np.tile(w,len(q))],1); K=len(pro); i=(np.arange(len(q)-1)[:,None]*K+np.arange(K-1)[None]).ravel()
    return P.reshape(-1,3),N.reshape(-1,3),np.tile(RIM[near],len(q)),way,np.concatenate([np.stack([i,i+1,i+K],1),np.stack([i+1,i+K+1,i+K],1)])
def build(plan,F,near=True,area=None):
    o=Out(); ok=(lambda g: g.intersects(area)) if area is not None else (lambda g: True); clip=(lambda g: g.intersection(area)) if area is not None else (lambda g:g)
    step=3. if near else 11.; curbs=curbline(plan); curbset=unary_union([LineString(c) for c in curbs]) if curbs else LineString([(0,0),(1,1)]); shapely.prepare(curbset)
    def surface(parts,cells,kind,height,gap,way,edge=None,lift=0.,state=None,sunk=None):
        c=triangles(parts,cells)
        if not len(c): return
        p,t=weld(c); y=height(p[:,0],p[:,1])+lift; y=clear(F,p,y,t,gap,kind==30,BARY if kind==5 else FINE) if gap is not None else y; y=even(p,y) if kind!=5 else y; v,n=normals(p,y,t)
        if sunk: k=sunk(p); v[k,1]=np.minimum(y[k],F.T(p[k,0],p[k,1])-.05)          # the rim goes into the ground of the page, no sheet of grass in the air
        o.add(v,n,kind,edge(p) if edge else np.zeros(len(p)),way(p),t,(state(p) if callable(state) else state) if state is not None else (.5,.3,.3))
    # ---- roads: greyed with age, as dark as the campus where its own asphalt goes on
    from roads import pale
    ends=plan['mine'].boundary.intersection(plan['asphalt'].buffer(-.5)); grey=pale().buffer(9.); seam=ends.difference(grey); on=ends.intersection(grey); shapely.prepare(seam); shapely.prepare(on)      # where the page's road is grey as well nothing changes
    young=lambda p: old if on.is_empty else old+max(0,.90-old)*(1-ease(1.,32,shapely.distance(on,shapely.points(p))))      # and younger asphalt grows old towards it
    inner=plan['carriage'].buffer(-.55).simplify(.05)                           # the gutter keeps its width where the road changes its own
    old=.92; age=lambda p: (young(p)*ease(.3,13,shapely.distance(seam,shapely.points(p))) if not seam.is_empty else young(p),.45,.30)
    curbed=lambda p: (young(p)*ease(.3,13,shapely.distance(seam,shapely.points(p))),.45,.62)          # over .5: a gutter of concrete beside the curb
    done=None; pieces=[]; looks=[]
    for name,l in F.L.items():
        if name==MALL: continue
        S=plan['streets'][name]; mine=clip(l_band(l,S['h']+.6).intersection(plan['mine']))
        if done is not None: mine=mine.difference(done)
        done=l_band(l,S['h']+.6) if done is None else done.union(l_band(l,S['h']+.6))
        if mine.is_empty: continue
        rim=[inner if name in VILLAGE else l_band(l,S['h']-.55),l_band(l,1.6)] if near else [LineString(l.p).simplify(.06).buffer(40,single_sided=True)]; parts=[mine]      # from afar only the crown
        for r in rim: last=parts.pop(); parts+= [last.difference(r),last.intersection(r)]
        pieces.append((parts,bands(l,step*1.34*(1.7 if name in VILLAGE else 1.),S['h']+4) if near else fitted(l,F,step*1.6*(1.7 if name in VILLAGE else 1.),S['h']+4,S['h'])))
        looks.append((lambda p,l=l: along(l,p),OLD.get(name,.92),curbed if name in VILLAGE else age))
    rest=clip(plan['mine'].difference(done).difference(l_band(F.L[MALL],1.1)))
    for g in polys(rest,1e-3):      # every corner keeps to one street
        k=F.streets(*np.array([shapely.point_on_surface(g).coords[0]]).T)[0][0]; pieces.append(([g],grid(g,step if near else 5.5))); looks.append((lambda p,l=F.L[F.names[k]]: along(l,p),.9,age))
    c,of=net(pieces)
    if len(c):
        p,t=weld(c); y=clear(F,p,F.road(p[:,0],p[:,1]),t,.008,True,FINE); v,n=normals(p,y,t); edge=1-ease(.03,.5,shapely.distance(curbset,shapely.points(p))) if near else np.zeros(len(p))
        for k,(way,old,look) in enumerate(looks):
            u,q=np.unique(t[of==k],return_inverse=True)
            if len(u): o.add(v[u],n[u],30,edge[u],way(p[u]),q.reshape(-1,3),look(p[u]))
    o=hems(o); log('road',o.count)
    # ---- curbs
    free=[tuple(np.round(c[i],2)) for c in curbs for i in(0,-1)]
    for j,c in enumerate(curbs):
        if not ok(LineString(c)): continue
        q=resample(c,2.4 if near else 8.,None if near else .12)
        if not LineString(c).is_closed:
            for _ in(0,1):      # a corner 1.1 m from either end, where it begins to go down
                d=np.hypot(*(q[1]-q[0])); q=np.vstack([q[:1],q[:1]+(q[1]-q[0])*1.1/d,q[1:]]) if d>1.5 else q; q=q[::-1]
        out,miter,L=direction(q); s_=np.concatenate([[0],np.cumsum(L)])+round(200*dice(j,'curb'))/8
        e=q+out*.15*miter[:,None]; low=q-out*.03; R=F.road(low[:,0],low[:,1]); inside=shapely.distance(plan['carriage'],shapely.points(q))
        A=np.where(inside<.02,R,F.apron(q[:,0],q[:,1])); top=np.maximum(F.verge(e[:,0],e[:,1]),A+.006)
        for i,on in((0,1),(-1,-1)):
            if LineString(c).is_closed or free.count(tuple(np.round(q[i],2)))>1: continue
            top=np.minimum(top,A+.012+(top-A)*ease(0,1.1,np.hypot(*(q-q[i]).T)))
        top=np.where(inside<.02,np.minimum(top,np.maximum(R+.16,F.T(e[:,0],e[:,1])+.01)),top); o.runs.append(np.c_[q,A,top,s_]); o.count[31]=o.count.get(31,0)+2*(len(q)-1)*(len(PRO[near])-1)
    log('curbs',o.count)
    # the gutter of the Mall is cast concrete, its curb and road are not the village's
    l=F.L[MALL]; g=clip(l_band(l,1.).difference(l_band(l,.52)).intersection(LineString(l.p).buffer(3.,single_sided=True)))
    if not g.is_empty: surface([g],bands(l,2.9 if near else 9.,3),38,F.T,.012,lambda p,l=l: along(l,p),None,.015,(.55,.22,.20))
    # beside the page's own walks, which lie lower than ours, grass and new pieces of walk come down to them
    pave=plan['paving']; shapely.prepare(pave)
    def bank(x,z): V=F.verge(x,z); T=F.T(x,z)+.02; return np.where(V>T,T+(V-T)*ease(.05,1.7,shapely.distance(pave,shapely.points(x,z))),V)
    # ---- walks
    o.walking=True
    for w in plan['walks']:
        g=clip(w['poly'])
        if g.is_empty: continue
        l=F.L[w['street']] if w['street'] else Line(w['line']); inn=g.buffer(-.2,join_style='mitre') if near else None; parts=[g] if inn is None or inn.is_empty else [g.difference(inn),inn]; b=w['poly'].boundary
        surface(parts,bands(l,step,16) if w['street'] else parted(g,bands(l,step*1.6 if w['b']>1 else .5 if near else 2.,3.6)),KIND[w['mat']],F.verge if w['b']>1 else (lambda x,z: np.maximum(bank(x,z),F.T(x,z)+.035)),.02,lambda p,l=l,w=w:(lambda v:np.stack([v[:,0],np.abs(v[:,1])-w['a'] if w['street'] else v[:,1]],1))(along(l,p)),(lambda p,b=b:(shapely.distance(b,shapely.points(p))<.02).astype(float)) if near else None,.014,(.25+.5*dice(w['street'] or w['n'],w['side'],'tone') if w['mat'] not in('bark','dirt') else .8,.45,.25+.3*dice(w['street'] or w['n'],w['side'],'moss')))
    o.walking=False; log('walks',o.count)
    for i,w in enumerate(plan['plazas']):
        g=clip(w['poly'])
        if g.is_empty or (w['mat']=='bark' and not near): continue
        b=g.boundary; h=F.verge if w['raised'] else (lambda x,z: F.T(x,z)+.022)
        surface([g],grid(g,(4. if w['raised'] or w['mat']!='concrete' else 1.6) if near else 11.),KIND['paver' if w['mat']=='tar' else w['mat']],h,.02,(lambda p,l=F.L[w['street']] if w['street'] else None: along(l,p) if l else np.zeros((len(p),2)) if w['mat']=='bark' else (p-[1245,160])@np.array([[.473,-.882],[.882,.473]]) if w['mat']=='paver' else (p-[600,60])@np.array([[.9455,.3256],[-.3256,.9455]])),(lambda p,b=b:(shapely.distance(b,shapely.points(p))<.02).astype(float)*.6) if near else None,.014,dict(brick=(.62,.12,.22),concrete=(.55,.12,.12),tar=(.16,.16,.38),paver=(0.,.10,.14),bark=(.2,.8,.4))[w['mat']])
    log('plazas',o.count)
    # ---- drives and their aprons
    for d in plan['drives']:
        for part,mat in((d['apron'],d['apron_mat']),(d['poly'],d['mat'])):
            if part is None or not ok(part): continue
            c=np.asarray(d['line']); l=LineString(c); isap=part is d['apron']; S=plan['streets'][d['street']]; sl=F.L[d['street']]
            if isap:
                P,t=sl.at(d['q']); n=np.array([-t[0][1],t[0][0]])*d['side']; start=P[0]+n*(S['h']-.2); full=LineString([start-n*2,start+n*8]); shift=-2.
                g=part.buffer(.035)
            else: full=longer(l); shift=-4.+float((S['walk'][d['side']][1] if d['side'] in S['walk'] else (S['face'][d['side']] or S['h']))-S['h']); g=part.buffer(.02).simplify(.015)
            def way(p,full=full,shift=shift):
                q=shapely.points(p); s=shapely.line_locate_point(full,q); f=shapely.get_coordinates(shapely.line_interpolate_point(full,s)); h=shapely.get_coordinates(shapely.line_interpolate_point(full,np.minimum(s+.1,full.length)))-shapely.get_coordinates(shapely.line_interpolate_point(full,np.maximum(s-.1,0)))
                r=p-f; return np.stack([s+shift+500,np.sign(h[:,0]*r[:,1]-h[:,1]*r[:,0])*np.hypot(*r.T)],1)
            inn=g.buffer(-.25,join_style='mitre') if near else None; parts=[g] if inn is None or inn.is_empty else [g.difference(inn),inn]
            cells=bands(Line(np.asarray(full.coords)),(.9 if isap else 1.5) if near else 2.4 if isap else 6.,7) if len(c)>1 else grid(g,step)
            b=g.boundary
            h=F.apron if isap else (lambda x,z: np.maximum(F.verge(x,z)+.0,F.T(x,z)+.022))
            surface(parts,cells,KIND[mat],h,.006 if isap else .016,way,(lambda p,b=b:((shapely.distance(b,shapely.points(p))<.02)&(shapely.distance(curbset,shapely.points(p))<.06 if isap else True)).astype(float)) if near else None,.0 if isap else .012,tone(d['house'],'a' if isap else 'd',mat))
    log('drives',o.count)
    from embreex.rtcore_scene import EmbreeScene
    from embreex.mesh_construction import TriangleMesh
    laid=EmbreeScene(); have=[(v,t) for v,f,t in zip(o.v,o.f,o.t) if f[0,0]==30]; V=np.concatenate(o.v).astype('f4') if o.v else np.zeros((0,3),'f4')
    if have: TriangleMesh(laid,V,np.concatenate([t for _,t in have]).astype('i4'))
    def built(p,height):
        "height of the road faces themselves under points, the field where there are none"
        y=height(p[:,0],p[:,1])
        if not have: return y
        d=laid.run(np.stack([p[:,0],np.full(len(p),300.),p[:,1]],1).astype('f4'),np.tile(np.float32([[0,-1,0]]),(len(p),1)),query='DISTANCE'); return np.where(d<1000,300-d,y)
    # ---- paint: bars where walks cross, dashes between the lanes of the boulevard
    def slab(c,t,size,kind,height,state,lift):
        long=max(1,int(np.ceil(size[0]/1.1))) if kind==43 and near else 1; u=np.linspace(-1,1,long+1); w=np.concatenate([np.stack([u,-np.ones(long+1)],1),np.stack([u,np.ones(long+1)],1)])*np.array(size)/2; n=np.array([-t[1],t[0]]); p=c+w[:,:1]*t+w[:,1:]*n
        i=np.arange(long); k=long+1; tri=np.concatenate([np.stack([i,i+k,i+1],1),np.stack([i+1,i+k,i+k+1],1)]); y=built(p,height) if kind==43 else height(p[:,0],p[:,1]); v,nn=normals(p,y+lift,tri)
        o.add(v,nn,kind,np.zeros(len(p)),w,tri,state)
    for a,b,t in plan['zebra']:
        L_=np.hypot(*(b-a)); u=(b-a)/L_; n=int((L_-.9)//1.2)
        for k in range(n):
            c=(a+b)/2+u*(k-(n-1)/2)*1.2
            if ok(Point(c)) and plan['carriage'].contains(Point(c).buffer(.3)): slab(c,t,(2.9,.62),43,F.road,(.25+.55*dice(a[0],k,'zebra'),.05,.1),.012)
    for i,(c,t,s) in enumerate(plan['marks']):
        if ok(Point(c)): slab(c,t,s,43,F.road,(.2+.6*dice(i,'bar'),.05,.1),.012)
    for name in('university_n','university_s','chancellor_w','chancellor_e'):
        l=F.L[name]
        for i in range(1,int(l.length/9.)):
            P,t=l.at(i*9.); c=P[0]
            if ok(Point(c)) and plan['carriage'].contains(Point(c).buffer(2.)) and min([99.]+[np.hypot(*(c-(a+b)/2)) for a,b,_ in plan['zebra']]+[np.hypot(*(c-m)) for m,_,_ in plan['marks']])>7: slab(c,t[0],(2.8,.13),43,F.road,(.30+.5*dice(name,i,'dash'),.05,.1),.010)
    # ---- iron covers in the road
    if near:
        a=np.linspace(0,2*np.pi,15)[:-1]; disc=np.stack([np.cos(a),np.sin(a)],1)*.335
        for name,l in F.L.items():
            for i in range(int(l.length//58) if name!=MALL else 0):
                q=(i+.25+.5*dice(name,i,'iron'))*58; P,t=l.at(q); n=np.array([-t[0][1],t[0][0]]); c=P[0]+n*(-1.75 if dice(name,i,'at')<.5 else .55+.6*dice(name,i,'off'))
                if not ok(Point(c)) or not plan['mine'].contains(Point(c).buffer(.5)): continue
                p=np.vstack([c,c+disc]); tri=np.array([[0,k+1,(k+1)%14+1] for k in range(14)]); tri=tri[:,[0,2,1]]; y=F.road(p[:,0],p[:,1]); y=np.full(len(p),0.)+np.dot(p-c,np.linalg.lstsq(np.c_[p-c],y-y.mean(),rcond=None)[0])+y.mean()+.012
                v,nn=normals(p,y,tri); o.add(v,nn,40,np.zeros(len(p)),np.vstack([[0,0],disc]),tri,(.5,.05,.1))
        # grates at the gutter, lids of the water meters in the grass, and the bars where a side street ends
        for name,l in F.L.items():
            S=plan['streets'][name]
            for i in range(int(l.length//46)):
                q=(i+.2+.6*dice(name,i,'grate'))*46; P,t=l.at(q); n=np.array([-t[0][1],t[0][0]])*(1 if dice(name,i,'side')<.5 else -1); c=P[0]+n*(S['h']-.27)
                if ok(Point(c)) and plan['mine'].contains(Point(c).buffer(.24)) and curbset.distance(Point(c))<.45: slab(c,t[0],(.62,.40),41,F.road,(.5,.12,.2),.006)
        # white teeth before the humps of Allison Road, one in each lane
        for name,at in HUMPS:
            l=F.L[name]; P,t=l.at(at*l.length); t=t[0]; n=np.array([-t[1],t[0]]); h=plan['streets'][name]['h']
            for sg in(1,-1):
                c=P[0]+n*sg*h*.5-t*sg*.9; p=np.array([c+t*sg*.9+n*.5,c+t*sg*.9-n*.5,c-t*sg*.9])[[0,1,2] if sg>0 else [1,0,2]]; tri=np.array([[0,1,2]]); g=np.cross(np.r_[p[1]-p[0],0],np.r_[p[2]-p[0],0])[2]; tri=tri if g<0 else tri[:,[0,2,1]]
                if ok(Point(c)) and plan['carriage'].contains(Point(c).buffer(.9)): y=built(p,F.road); v,nn=normals(p,y+.012,tri); o.add(v,nn,43,np.zeros(3),p-c,tri,(.62,.05,.1))
        for d in plan['drives']:
            S=plan['streets'][d['street']]; P,t=F.L[d['street']].at(d['q']+(3.4+1.8*dice(d['house'],'lid'))*(1 if dice(d['house'],'lid2')<.5 else -1)); c=P[0]+np.array([-t[0][1],t[0][0]])*d['side']*(S['h']+.55+.5*dice(d['house'],'lid3'))
            if dice(d['house'],'lid4')<.75 and ok(Point(c)) and any(v['poly'].contains(Point(c).buffer(.26)) for v in plan['verge'] if v['street']==d['street'] and v['side']==d['side']): slab(c,t[0],(.46,.30),42,F.verge,(.2+.6*dice(d['house'],'lid5'),.12,.5),.006)
        for x,z,name in BARS:
            l=F.L[name]; q=l.near(np.array([x]),np.array([z]))[0][0]; P,t=l.at(q); t=t[0]; r=np.array([-t[1],t[0]]); h=plan['streets'][name]['h']; c=P[0]
            if ok(Point(c)): slab(c,r,(2*h-.9,.45),43,F.road,(.62,.05,.1),.009)
        for name,end in STOPS:
            l=F.L[name]; q=6.1 if end==0 else l.length-6.1; P,t=l.at(q); t=-t[0] if end==0 else t[0]; r=np.array([-t[1],t[0]]); h=plan['streets'][name]['h']; c=P[0]+r*(h/2+.05)
            if ok(Point(c)) and plan['carriage'].contains(Point(c).buffer(.6)): slab(c,r,(h-.75,.42),43,F.road,(.35+.4*dice(name,end,'bar'),.05,.1),.009)
        log('covers',o.count)
    # ---- garden paths
    for q in plan['paths']:
        for part in(q['poly'],q.get('across')):
            if part is None or not ok(part): continue
            c=np.asarray(q['line']); from_=LineString(c) if part is q['poly'] else None
            if from_ is None: e=np.asarray(part.minimum_rotated_rectangle.exterior.coords); a=np.hypot(*(e[1]-e[0])); b_=np.hypot(*(e[2]-e[1])); from_=LineString([(e[0]+e[3])/2,(e[1]+e[2])/2]) if a>b_ else LineString([(e[0]+e[1])/2,(e[2]+e[3])/2])
            def way(p,full=longer(from_)):
                r=shapely.points(p); s=shapely.line_locate_point(full,r); f=shapely.get_coordinates(shapely.line_interpolate_point(full,s)); h=shapely.get_coordinates(shapely.line_interpolate_point(full,np.minimum(s+.1,full.length)))-shapely.get_coordinates(shapely.line_interpolate_point(full,np.maximum(s-.1,0)))
                u=p-f; return np.stack([s+496,np.sign(h[:,0]*u[:,1]-h[:,1]*u[:,0])*np.hypot(*u.T)],1)
            surface([part],bands(Line(np.asarray(from_.coords)),1.6 if near else 6.,3),KIND[q['mat']],lambda x,z: np.maximum(F.verge(x,z)+.004,F.T(x,z)+.03),.02,way,(lambda p,b=part.boundary:(shapely.distance(b,shapely.points(p))<.02).astype(float)) if near else None,.014,tone(q['house'],'p',q['mat']))
    log('paths',o.count)
    # ---- verge
    bare=plan.get('bare',Polygon()); hard=unary_union([plan['carriage'].buffer(.12).difference(bare),plan['carriage'].buffer(.05)]+[d['apron'].buffer(.12) for d in plan['drives']]+[w['poly'].buffer(-.1) for w in plan['walks']]+[d['poly'].buffer(-.1) for d in plan['drives'] if d['poly'] is not None]+[q[k].buffer(-.08) for q in plan['paths'] if q['mat']!='steps' for k in('poly','across') if q.get(k) is not None])
    sharp=unary_union([curbset]+[w['poly'].boundary for w in plan['walks']]+[d['apron'].boundary for d in plan['drives']]); shapely.prepare(sharp)
    slabs=unary_union([w['poly'].buffer(.008) for w in plan['walks']]+[w['poly'].buffer(.008) for w in plan['plazas']])
    hold=unary_union([hard,slabs]); shapely.prepare(hold)                       # where grass ends at a curb, a walk or a drive
    for v in plan['verge']:
        fringe=near and v['street'] not in VILLAGE; g=clip(v['poly'].buffer(.14).intersection(l_band(F.L[v['street']],40))).difference(hard)
        if v['street'] in VILLAGE: g=g.difference(slabs)
        g=unary_union([p for p in polys(g,.05)]) if not g.is_empty else g
        if g.is_empty: continue
        g=g.simplify(.02 if fringe else .04 if near else .12); l=F.L[v['street']]; rim=g.boundary; shapely.prepare(rim); inn=g.buffer(-.3 if fringe else -.45,join_style='mitre').simplify(.02) if near else None; parts=[g] if inn is None or inn.is_empty else [g.difference(inn),inn]
        surface(parts,bands(l,step*(2.4 if v['street'] in VILLAGE else 1.5),18),5,F.verge if v['street'] in VILLAGE else bank,.012,lambda p: np.zeros((len(p),2)),(lambda p: np.where(shapely.distance(sharp,shapely.points(p))<.17,.9,0.)) if fringe else None,-.004,None,lambda p: (shapely.distance(rim,shapely.points(p))<.02)&(shapely.distance(hold,shapely.points(p))>.2)&(shapely.distance(pave,shapely.points(p))>.35))
    log('verge',o.count); return o
KERB_H=.11
# asphalt that is younger than the rest, seen in street view
OLD=dict(chancellor_w=.38,chancellor_e=.46,university_n=.80,university_s=.80,toronto=.72,western_pkwy=.84,western_pkwy_s=.78,kings=.86,acadia_north=.86)
BARS=((836.2,-11.9,'university_n'),(814.5,13.,'university_s'))         # stop lines of the boulevard at Allison Road, across the carriageway: the first as in Street View, the second guessed
HUMPS=(('allison',.30),('allison',.62),('allison',.84),('toronto',.42),('acadia_south',.55))
# ends of streets with a stop sign, as in tools/outer/edges/layout.py
STOPS=(('allison',0),('knox',1),('knox',0),('mcmaster',0),('mcmaster',1),('campus',0),('campus',1),('wycliffe',0),('wycliffe',1),('newton',0),('kingston',0),('western_crescent',0),('western_crescent',1),('college_highroad',0))
def longer(l,by=4.):
    "a line that goes straight on for some metres at both ends"
    c=np.asarray(l.coords); r=min(1.2,l.length*.4); a=c[0]-np.array(l.interpolate(r).coords[0]); b=c[-1]-np.array(l.interpolate(l.length-r).coords[0]); return LineString(np.vstack([c[:1]+a/max(np.hypot(*a),1e-9)*by,c,c[-1:]+b/max(np.hypot(*b),1e-9)*by]))
def tone(house,what,mat):
    "age or colour, litter, moss of one drive"
    a,b,c=[dice(house,what,k) for k in range(3)]; return (.25+.75*a if mat=='tar' else a,.15+.4*b,.08+.55*c*c)
def l_band(l,r):
    "band of a street from end to end"
    return LineString(l.p).simplify(.02).buffer(r,cap_style='flat',quad_segs=6)
if __name__=='__main__':
    plan=pickle.load(open(WORK+'/plan.pkl','rb')); F=Fields(plan); log('fields')
    ours=unary_union([l_band(l,plan['streets'][n]['h']+.6) for n,l in F.L.items() if n!=MALL])
    both=Polygon(np.vstack([F.L['university_n'].p,F.L['university_s'].p])).buffer(0); ours=unary_union([ours,both]); fil=plan['carriage'].difference(plan['asphalt']).buffer(-.08).buffer(.08); plan['mine']=plan['carriage'].intersection(unary_union([ours,fil.buffer(.3)])).buffer(.03).buffer(0)
    area=box(*map(float,sys.argv[1:5])) if len(sys.argv)>4 else None
    for name,near in(('near',True),('far',False)):
        o=build(plan,F,near,area).save(WORK+f'/{name}.npz'); log(name,len(o['xyz']),'corners',len(o['tri']),'triangles, curb sections',len(o['runs']))
