"""Plain parked cars: a small SUV, a saloon, a hatchback and a minivan. No make, no badge, a blank plate.

    near, far = car(x, z, yaw, form='suv', paint=(200,200,200), ground=ground, seed=1)      yaw 0: nose to +x; lean: a fifth fewer triangles, for the rows at the curb

One smooth skin from station to station. Windows, lamps, seams and wheel arches are cut out of that skin, so that nothing
lies on it: what is glass is glass right to the edge of the paint.
"""
import numpy as np
from shapely.geometry import Polygon, Point, LineString, MultiPolygon
from shapely import constrained_delaunay_triangles
from folders import THRIFT  # noqa: F401  finds the codec
from masonry import oc, K, shade
from foliage import normals
BLACK=(24,25,27); GLASS=(34,40,44); DUST=np.array((128,119,103.))
P=lambda *a: dict(x=[p[0] for p in a],y=[p[1] for p in a])
# x from the nose, y from the road: sill, shoulder, top; half width. Then windows and seams seen from the side.
FORMS={
 'suv':dict(L=4.58,r=.355,wheels=(.90,3.58),lean=.235,clad=.40,
   S=P((0,.34),(.25,.25),(.8,.22),(3.9,.23),(4.35,.30),(4.58,.40)),B=P((0,.74),(.10,.83),(.35,.92),(.8,.98),(1.25,1.03),(2.4,1.06),(3.6,1.10),(4.2,1.12),(4.58,1.02)),
   T=P((0,.80),(.10,.93),(.35,1.03),(.8,1.09),(1.22,1.13),(1.42,1.27),(1.66,1.43),(1.98,1.58),(2.5,1.66),(3.2,1.655),(3.75,1.61),(4.08,1.53),(4.24,1.36),(4.40,1.17),(4.52,1.10),(4.58,1.04)),
   W=P((0,.70),(.08,.80),(.25,.875),(.8,.92),(2.,.93),(3.7,.925),(4.2,.895),(4.45,.83),(4.58,.74)),
   X=(0,.08,.25,.52,.85,1.22,1.42,1.66,1.98,2.5,3.2,3.75,4.08,4.24,4.40,4.52,4.58),screen=(1.25,1.95),back=(4.10,4.385),
   windows=([(1.60,1.095),(1.63,1.125),(2.03,1.475),(2.12,1.52),(2.53,1.555),(2.53,1.115)],[(2.60,1.115),(2.60,1.557),(3.27,1.535),(3.42,1.15)],[(3.485,1.155),(3.345,1.53),(3.62,1.49),(3.84,1.37),(3.97,1.21),(3.95,1.17)]),
   doors=([(1.50,1.02),(1.44,.80),(1.46,.40)],[(2.56,1.05),(2.565,.40)],[(3.46,1.09),(3.44,.92),(3.10,.60),(3.05,.40)]),handles=(2.36,3.22),
   lamp=[(.36,.66),(.40,.755),(.74,.845),(.80,.80),(.74,.705)],grille=[(0,.56),(.34,.58),(.36,.73),(.30,.765),(0,.775)],air=[(0,.36),(.52,.37),(.60,.46),(.54,.50),(0,.49)],tail=[(.46,.93),(.46,1.05),(.80,1.05),(.80,.78),(.68,.80),(.64,.92)],bump=.60),
 'saloon':dict(L=4.74,r=.335,wheels=(.95,3.74),lean=.27,clad=.27,
   S=P((0,.28),(.25,.21),(.8,.18),(4.0,.19),(4.5,.27),(4.74,.36)),B=P((0,.62),(.10,.70),(.35,.78),(.8,.84),(1.35,.90),(2.4,.93),(3.6,.97),(4.3,.99),(4.74,.93)),
   T=P((0,.67),(.10,.77),(.35,.86),(.8,.93),(1.33,.985),(1.55,1.10),(1.82,1.24),(2.15,1.37),(2.6,1.435),(3.1,1.42),(3.45,1.35),(3.78,1.22),(4.08,1.085),(4.4,1.065),(4.66,1.045),(4.74,.98)),
   W=P((0,.68),(.08,.78),(.25,.86),(.8,.905),(2.,.915),(3.8,.91),(4.3,.88),(4.6,.80),(4.74,.70)),
   X=(0,.08,.25,.52,.92,1.33,1.55,1.82,2.15,2.6,3.1,3.45,3.78,4.08,4.4,4.66,4.74),screen=(1.36,2.12),back=(3.46,4.05),
   windows=([(1.74,.965),(1.78,.995),(2.18,1.275),(2.30,1.325),(2.66,1.345),(2.66,.985)],[(2.72,.985),(2.72,1.345),(3.10,1.325),(3.30,1.275),(3.56,1.12),(3.60,1.03),(3.56,1.01)]),
   doors=([(1.62,.90),(1.56,.70),(1.58,.27)],[(2.69,.94),(2.70,.27)],[(3.60,.965),(3.58,.82),(3.27,.52),(3.22,.27)]),handles=(2.48,3.36),
   lamp=[(.36,.56),(.40,.635),(.72,.715),(.78,.68),(.73,.605)],grille=[(0,.45),(.38,.47),(.42,.60),(.34,.645),(0,.655)],air=[(0,.29),(.55,.30),(.62,.37),(.56,.405),(0,.395)],tail=[(.36,.80),(.34,.90),(.78,.94),(.78,.78)],bump=.50),
 'hatch':dict(L=4.18,r=.325,wheels=(.84,3.42),lean=.25,clad=.27,
   S=P((0,.29),(.25,.21),(.8,.18),(3.6,.19),(4.0,.26),(4.18,.36)),B=P((0,.65),(.10,.74),(.35,.82),(.8,.89),(1.15,.93),(2.2,.96),(3.3,1.0),(3.9,1.0),(4.18,.93)),
   T=P((0,.71),(.10,.82),(.35,.92),(.75,.99),(1.10,1.04),(1.32,1.17),(1.58,1.32),(1.90,1.44),(2.35,1.50),(2.9,1.485),(3.4,1.42),(3.72,1.31),(3.90,1.15),(4.04,1.02),(4.12,.985),(4.18,.95)),
   W=P((0,.66),(.08,.75),(.25,.83),(.8,.88),(2.,.89),(3.4,.885),(3.8,.85),(4.05,.78),(4.18,.69)),
   X=(0,.08,.25,.50,.80,1.10,1.32,1.58,1.90,2.35,2.9,3.4,3.72,3.90,4.04,4.12,4.18),screen=(1.13,1.87),back=(3.73,4.015),
   windows=([(1.50,.995),(1.53,1.025),(1.95,1.35),(2.05,1.385),(2.42,1.405),(2.42,1.015)],[(2.48,1.015),(2.48,1.405),(3.02,1.375),(3.32,1.28),(3.42,1.12),(3.38,1.045)]),
   doors=([(1.40,.94),(1.34,.72),(1.36,.27)],[(2.45,.965),(2.455,.27)],[(3.38,.99),(3.34,.82),(2.97,.52),(2.92,.27)]),handles=(2.26,3.12),
   lamp=[(.33,.59),(.36,.70),(.66,.80),(.74,.74),(.70,.64)],grille=[(0,.50),(.32,.52),(.34,.62),(0,.64)],air=[(0,.30),(.50,.31),(.58,.42),(.50,.46),(0,.45)],tail=[(.56,.76),(.56,1.0),(.80,1.0),(.80,.74)],bump=.52),
 'mini':dict(L=5.02,r=.345,wheels=(.98,4.00),lean=.215,clad=.27,
   S=P((0,.30),(.25,.22),(.8,.19),(4.3,.20),(4.8,.28),(5.02,.38)),B=P((0,.68),(.10,.77),(.35,.86),(.8,.93),(1.15,.98),(2.4,1.02),(3.8,1.06),(4.6,1.07),(5.02,.98)),
   T=P((0,.74),(.10,.86),(.35,.97),(.75,1.05),(1.08,1.10),(1.35,1.28),(1.68,1.49),(2.06,1.66),(2.6,1.74),(3.6,1.735),(4.3,1.69),(4.62,1.60),(4.78,1.38),(4.90,1.12),(4.97,1.04),(5.02,.99)),
   W=P((0,.72),(.08,.83),(.25,.92),(.8,.97),(2.,.985),(4.1,.98),(4.6,.945),(4.88,.87),(5.02,.78)),
   X=(0,.08,.25,.50,.80,1.08,1.35,1.68,2.06,2.6,3.6,4.3,4.62,4.78,4.90,4.97,5.02),screen=(1.11,2.03),back=(4.63,4.885),
   windows=([(1.62,1.055),(1.66,1.09),(2.12,1.53),(2.24,1.585),(2.62,1.61),(2.62,1.075)],[(2.69,1.075),(2.69,1.61),(3.66,1.605),(3.66,1.10)],[(3.73,1.10),(3.73,1.60),(4.24,1.565),(4.46,1.42),(4.52,1.16),(4.48,1.115)]),
   doors=([(1.52,.98),(1.46,.78),(1.48,.27)],[(2.655,1.03),(2.66,.27)],[(3.695,1.055),(3.67,.86),(3.53,.62),(3.47,.27)]),handles=(2.46,2.86),
   lamp=[(.40,.61),(.44,.715),(.80,.835),(.88,.78),(.82,.67)],grille=[(0,.52),(.38,.54),(.42,.68),(0,.70)],air=[(0,.32),(.56,.33),(.64,.42),(.56,.46),(0,.45)],tail=[(.68,.80),(.70,1.24),(.90,1.24),(.90,.80)],bump=.55)}
def _surface(F,x,v):
    "the skin at station x: v 0..1 from the sill to the shoulder, 1..2 on to the middle of the roof or the bonnet"
    x=np.asarray(x,float); v=np.asarray(v,float); S,B,T,W=[np.interp(x,F[k]['x'],F[k]['y']) for k in 'SBTW']; L=F['L']; k=np.clip(v,0,1); low=W*(1-.105*(1-k)**2.6-.030*k**3-.012*np.sin(np.pi*k)**6)
    y0=S+(B-S)*k; g=np.clip(v-1,0,1)*np.pi/2; h=T-B; cab=np.clip((h-.12)/.30,0,1); cab=cab*cab*(3-2*cab); n=2/(2.5+2.7*cab); up=np.sin(g)**n; z=W*.958*np.cos(g)**n*(1-F['lean']*cab*up); y=B+(h-.028*cab)*up+.028*cab*(1-(z/np.maximum(W,.1))**2)*up
    z=np.where(v<=1,low,z); y=np.where(v<=1,y0,y); z=np.where(v>=1.9999,0,z); f=np.abs(z)/np.maximum(W,.1)
    bend=.17*f**2.4*np.clip(1-x/.85,0,1)**1.3-.13*f**2.4*np.clip(1-(L-x)/.7,0,1)**1.3; lean=np.where(x<.3,.05*np.clip((y-.55)/.4,-1,1)*(1-x/.3),0)-np.where(L-x<.3,.03*np.clip((y-.6)/.4,-1,1)*(1-(L-x)/.3),0)
    # a windscreen is bowed: its middle stands ahead of its corners
    s0,s1=F['screen']; bow=.10*f**2*np.clip(1-np.abs(x-(s0+s1)/2)/.55,0,1)*np.clip(v-1,0,1); return np.stack([x+bend+lean+bow,y,z],-1)
class _Skin:
    "triangles with a label; cut() gives what lies in an outline of some two coordinates another label"
    def __init__(s): s.V=[]; s.N=[]; s.Q=[]; s.T=np.zeros((0,3),int); s.lab=[]
    def add(s,V,Q,T,label):
        n=sum(map(len,s.V)); s.V.append(V); s.Q.append(Q); s.T=np.vstack([s.T,np.asarray(T)+n]); s.lab+=[label]*len(T)
    def join(s): s.V=np.concatenate(s.V); s.Q=np.concatenate(s.Q); s.lab=np.array(s.lab,dtype=object)
    def cut(s,poly,label,axes,ok=None,only=None):
        "axes: function of the corners -> two coordinates; ok: function of the triangle -> may it be cut"
        if not poly.is_valid: poly=poly.buffer(0)
        U=axes(s.V,s.Q); x0,y0,x1,y1=poly.bounds; t=U[s.T]; hit=(t[...,0].min(1)<x1-1e-6)&(t[...,0].max(1)>x0+1e-6)&(t[...,1].min(1)<y1-1e-6)&(t[...,1].max(1)>y0+1e-6)
        if ok is not None: hit&=ok(s)
        if only is not None: hit&=np.isin(s.lab,only)
        keep=~hit; T=[s.T[keep]]; L=[s.lab[keep]]; V=[s.V]; Q=[s.Q]; n=len(s.V)
        for i in np.flatnonzero(hit):
            c=U[s.T[i]]; d=(c[1,0]-c[0,0])*(c[2,1]-c[0,1])-(c[2,0]-c[0,0])*(c[1,1]-c[0,1])
            if abs(d)<1e-9: T.append(s.T[i][None]); L.append(s.lab[i:i+1]); continue
            tri=Polygon(c)
            for part,lab in((tri.intersection(poly),label),(tri.difference(poly),s.lab[i])):
                if part.is_empty or part.area<2e-7: continue
                if part.equals_exact(tri,1e-9): T.append(s.T[i][None]); L.append(np.array([lab],object)); continue
                for g in getattr(part,'geoms',[part]):
                    if g.geom_type!='Polygon' or g.area<2e-7: continue
                    if not g.interiors and len(g.exterior.coords)==4: tris=[g]
                    else: tris=[q for q in constrained_delaunay_triangles(g).geoms]
                    for q in tris:
                        w=np.array(q.exterior.coords)[:3]; e=(w[1,0]-w[0,0])*(w[2,1]-w[0,1])-(w[2,0]-w[0,0])*(w[1,1]-w[0,1])
                        if abs(e)<1e-7: continue
                        if e*d<0: w=w[::-1]
                        b=((w[:,0]-c[0,0])*(c[2,1]-c[0,1])-(c[2,0]-c[0,0])*(w[:,1]-c[0,1]))/d; a=((c[1,0]-c[0,0])*(w[:,1]-c[0,1])-(w[:,0]-c[0,0])*(c[1,1]-c[0,1]))/d; M=np.stack([1-a-b,b,a],1); V.append(M@s.V[s.T[i]]); Q.append(M@s.Q[s.T[i]]); T.append(np.array([[n,n+1,n+2]])); L.append(np.array([lab],object)); n+=3
        s.V=np.concatenate(V); s.Q=np.concatenate(Q); s.T=np.concatenate(T); s.lab=np.concatenate(L)
        # the same corner once
        k=np.round(np.c_[s.V,s.Q]*2e4).astype(np.int64); _,f,inv=np.unique(k,axis=0,return_index=True,return_inverse=True); s.V=s.V[f]; s.Q=s.Q[f]; s.T=inv.reshape(-1)[s.T]; g=(s.T[:,0]!=s.T[:,1])&(s.T[:,1]!=s.T[:,2])&(s.T[:,0]!=s.T[:,2]); s.T=s.T[g]; s.lab=s.lab[g]
    def way(s): f=np.cross(s.V[s.T[:,1]]-s.V[s.T[:,0]],s.V[s.T[:,2]]-s.V[s.T[:,0]]); return f/np.maximum(np.linalg.norm(f,axis=1)[:,None],1e-12)
def _strip(p,w): return LineString(p).buffer(w/2,cap_style='flat',join_style='mitre')
def _half(F,fine):
    "one side of the car, z>0"
    X=np.array(F['X'],float); vs=np.array([0,.14,.40,.72,1.,1.20,1.42,1.62,2.]) if fine else np.array([.12,1.,1.5,2.])
    if not fine: X=X[[0,2,5,8,11,14,16]]
    s=_Skin(); n,m=len(X),len(vs); x,v=np.repeat(X,m),np.tile(vs,n); V=_surface(F,x,v); a=np.arange(n*m).reshape(n,m); T=[]
    for i in range(n-1):
        for j in range(m-1):
            q,r,t,u=a[i,j],a[i+1,j],a[i+1,j+1],a[i,j+1]; T+=[(q,r,t),(q,t,u)] if (i+j)%2 else [(q,r,u),(u,r,t)]
    s.add(V,np.stack([x,v],1),T,'paint')
    # nose and tail: rows of the last station, pulled in to the middle
    zf=np.array([1,.80,.45,0]) if fine else np.array([1,0.])
    for e,out in((0,-1),(n-1,1)):
        E=V[a[e]]; rows=[]
        for f in zf: q=E.copy(); q[:,2]*=f; q[:,0]+=(.17 if out<0 else -.13)*((E[:,2]/np.interp(X[e],F['W']['x'],F['W']['y'])*f)**2.4-(E[:,2]/np.interp(X[e],F['W']['x'],F['W']['y']))**2.4)*(1 if out<0 else 1); rows.append(q)
        G=np.concatenate(rows); b=np.arange(len(G)).reshape(len(zf),m); T=[]
        for i in range(len(zf)-1):
            for j in range(m-1):
                q,r,t,u=b[i,j],b[i+1,j],b[i+1,j+1],b[i,j+1]; T+=[(q,r,t),(q,t,u)] if out>0 else [(q,t,r),(q,u,t)]
        T=np.array(T); A=np.linalg.norm(np.cross(G[T[:,1]]-G[T[:,0]],G[T[:,2]]-G[T[:,0]]),axis=1); s.add(G,np.stack([np.full(len(G),-1. if out<0 else 9.),np.tile(vs,len(zf))],1),T[A>1e-7],'nose' if out<0 else 'tail')
    s.join(); return s
def _paint(paint,V):
    d=np.round(np.clip(1-(V[:,1]-.24)/.42,0,1)*4)[:,None]/4; c=np.asarray(paint,float); c=c*(1-.04*d); return c*(1-.36*d*d)+DUST*(.36*d*d)
def _thin(V,N,T,lab,tol=.0095,bend=.925):
    "takes corners out where the skin is flat enough or an outline runs straight on; outlines between two labels stay"
    T=[tuple(t) for t in T]; lab=list(lab); live=[True]*len(T); at=[set() for _ in V]
    for i,t in enumerate(T):
        for v in t: at[v].add(i)
    way=lambda t: np.cross(V[t[1]]-V[t[0]],V[t[2]]-V[t[0]])
    def ring(v):
        e={}
        for i in at[v]:
            t=T[i]; k=t.index(v); a,b=t[(k+1)%3],t[(k+2)%3]; e.setdefault(a,[]).append(lab[i]); e.setdefault(b,[]).append(lab[i])
        return e
    for sweep in range(5):
        gone=0
        for v in range(len(V)):
            if not at[v]: continue
            e=ring(v); rim=[u for u,l in e.items() if len(l)!=2 or l[0]!=l[1]]
            if len(rim) not in(0,2): continue
            if rim:
                a,b=V[rim[0]]-V[v],V[rim[1]]-V[v]; la,lb=np.linalg.norm(a),np.linalg.norm(b); c=np.cross(a,b); d=np.linalg.norm(V[rim[1]]-V[rim[0]])
                if d<1e-9 or np.linalg.norm(c)/d>tol or a@b>0: continue
                if len({l for u in rim for l in e[u]})>2: continue
                to=sorted(rim,key=lambda u: np.linalg.norm(V[u]-V[v]))
            else: to=sorted(e,key=lambda u: np.linalg.norm(V[u]-V[v]))
            for u in to:
                ok=True; new=[]; near=set(e)&{w for i in at[u] for w in T[i]}
                if len(near-{u,v})>(1 if any(len(l)==1 for l in e.values()) and u in rim and len(e[u])==1 else 2): continue
                for i in at[v]:
                    t=T[i]
                    if u in t: continue
                    q=tuple(u if w==v else w for w in t); f0,f1=way(t),way(q); l0,l1=np.linalg.norm(f0),np.linalg.norm(f1)
                    if l1<1e-8 or (l0>1e-8 and f0@f1<bend*l0*l1): ok=False; break
                    if abs((V[v]-V[u])@f1)/l1>tol*1.6: ok=False; break
                    s_=max(np.linalg.norm(V[q[k]]-V[q[(k+1)%3]]) for k in range(3))
                    if l1/s_/s_<.035: ok=False; break
                    new.append((i,q))
                if not ok: continue
                for i in [i for i in at[v] if u in T[i]]:
                    live[i]=False
                    for w in T[i]: at[w].discard(i)
                for i,q in new:
                    T[i]=q; at[u].add(i)
                at[v]=set(); gone+=1; break
        if not gone: break
    return np.array([t for t,l in zip(T,live) if l]),np.array([l for l,k in zip(lab,live) if k],object)
_SHAPES={}
def _shape(name,fine,lean=False):
    if (name,fine,lean) in _SHAPES: return _SHAPES[name,fine,lean]
    F=FORMS[name]; s=_half(F,fine); side=lambda V,Q: V[:,:2]; plan=lambda V,Q: Q; front=lambda V,Q: V[:,[2,1]]; L=F['L']; r=F['r']
    lateral=lambda s: (np.abs(s.way()[:,2])>.30)&(s.V[s.T][...,2].max(1)>.3); above=lambda s: s.Q[s.T][...,1].min(1)>.99
    s0,s1=F['screen']; b0,b1=F['back']; g0=.030
    if fine:
        # arches and what is black round them, sill, windows, seams
        for xw in F['wheels']:
            if F['clad']>.3: s.cut(Point(xw,r).buffer(r+.115,quad_segs=4),'trim',side,lateral)
            s.cut(Point(xw,r).buffer(r+.062,quad_segs=4),'hole',side,lambda s: (np.abs(s.way()[:,2])>.30)&(s.V[s.T][...,1].max(1)<1.4))
        s.cut(Polygon([(.30,0),(.30,F['clad']),(L-.30,F['clad']),(L-.30,0)]),'trim',side,lateral,('paint',))
        dlo=Polygon(LineString([p for w in F['windows'] for p in w]).convex_hull.buffer(.022,join_style='mitre').exterior); hull=dlo
        for w in F['windows']: hull=hull  # one black frame round all side windows
        s.cut(hull,'black',side,lambda s: lateral(s)&above(s),('paint',))
        for w in F['windows']: s.cut(Polygon(w),'glass',side,lambda s: lateral(s)&above(s),('black','paint'))
        for d in F['doors']: s.cut(_strip(d,.011),'seam',side,lateral,('paint',))
        a,b=F['doors'][0][-1],F['doors'][2][-1]; s.cut(_strip([(a[0],a[1]+.05),(b[0]-.02,b[1]+.05)],.010),'seam',side,lateral,('paint',)) if F['clad']<.3 else None
        # windscreen, rear window, bonnet
        s.cut(Polygon([(s0-.045,1.10),(s0-.045,2.01),(s0,2.01),(s0,1.10)]),'black',plan,None,('paint',))
        s.cut(Polygon([(s0,1.33),(s1-.05,1.47),(s1,1.54),(s1,2.01),(s0,2.01)]),'glass',plan,None,('paint','black')); s.cut(Polygon([(b0,1.56),(b0,2.01),(b1,2.01),(b1,1.45)]),'glass',plan,None,('paint',))
        s.cut(_strip([(.20,2.01),(.20,1.36),(s0-.05,1.30)],.011),'seam',plan,None,('paint',))
        # lamps, grille, plate, seen from the front and from behind
        ahead=lambda s: s.way()[:,0]<-.22; aft=lambda s: s.way()[:,0]>.22
        s.cut(Polygon([(0,0),(0,F['bump']-.24),(.95,F['bump']-.24),(.95,0)]),'trim',front,lambda s: ahead(s)&(s.V[s.T][...,0].max(1)<.4),('paint','nose')); s.cut(Polygon(F['air']),'black',front,ahead,('paint','nose')); s.cut(Polygon(F['grille']),'black',front,ahead,('paint','nose'))
        lamp=Polygon(F['lamp']); s.cut(lamp.buffer(.014),'black',front,lambda s: ahead(s)&(s.V[s.T][...,0].max(1)<.75),('paint','nose','black','seam')); s.cut(lamp,'lens',front,lambda s: ahead(s)&(s.V[s.T][...,0].max(1)<.75),('black',));
        gy=np.mean([p[1] for p in F['air']][:1]+[F['grille'][0][1]]); s.cut(Polygon([(0,gy-.055),(.165,gy-.055),(.165,gy+.055),(0,gy+.055)]),'plate',front,ahead,('paint','nose','black','trim'))
        s.cut(Polygon([(0,0),(0,F['bump']-.12),(.95,F['bump']-.12),(.95,0)]),'trim',front,lambda s: aft(s)&(s.V[s.T][...,0].min(1)>L-.45),('paint','tail')); s.cut(_strip([(0,F['bump']+.05),(.60,F['bump']+.05),(.66,F['bump']+.10),(.70,F['tail'][0][1])],.010),'seam',front,aft,('tail','paint'))
        s.cut(Polygon(F['tail']),'red',front,lambda s: (s.way()[:,0]>.03)&(s.V[s.T][...,0].min(1)>L-.9),('paint','tail','seam')); y=F['bump']+(.17 if F['L']!=4.74 else .20); s.cut(Polygon([(0,y),(.165,y),(.165,y+.11),(0,y+.11)]),'plate',front,aft,('tail','paint'))
    else:
        c=s.V[s.T].mean(1); q=s.Q[s.T].mean(1); g=np.zeros(len(c),bool); g|=(q[:,0]>s0-.02)&(q[:,0]<s1+.02)&(q[:,1]>1.4)|(q[:,0]>b0)&(q[:,0]<b1+.05)&(q[:,1]>1.4)
        w=Polygon([p for k in F['windows'] for p in k]).convex_hull; g|=np.array([w.contains(Point(a[0],a[1])) for a in c])&(q[:,1]>1)&(q[:,1]<1.55); s.lab[g&(s.lab=='paint')]='glass'; s.lab[(c[:,1]<F['clad']+.02)&(q[:,0]>.2)&(q[:,0]<L-.2)]='trim'
    # normals over the whole car, both halves together
    k=np.round(s.V*5000).astype(np.int64); _,f,inv=np.unique(k,axis=0,return_index=True,return_inverse=True); s.V=s.V[f]; s.T=inv.reshape(-1)[s.T]; g=(s.T[:,0]!=s.T[:,1])&(s.T[:,1]!=s.T[:,2])&(s.T[:,0]!=s.T[:,2])&(s.lab!='hole'); s.T=s.T[g]; s.lab=s.lab[g]
    V=np.vstack([s.V,s.V*[1,1,-1]]); n=len(s.V); T=np.vstack([s.T,s.T[:,[0,2,1]]+n]); lab=np.concatenate([s.lab,s.lab]); k=np.round(V*2000).astype(np.int64); _,inv=np.unique(k,axis=0,return_inverse=True); inv=inv.reshape(-1); f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); N=np.zeros((inv.max()+1,3))
    for j in range(3): np.add.at(N,inv[T[:,j]],f)
    N=N[inv]; N[np.linalg.norm(N,axis=1)<1e-12]=[0,1,0]; N/=np.maximum(np.linalg.norm(N,axis=1)[:,None],1e-12); n=len(s.V); body={'nose':'paint','tail':'paint'}; lab=np.array([body.get(l,l) for l in lab],object)
    if True: t,l=_thin(s.V,N[:n],s.T,lab[:len(s.T)],*((.017,.875) if fine and lean else () if fine else (.045,.76))); T=np.vstack([t,t[:,[0,2,1]]+n]); lab=np.concatenate([l,l])
    _SHAPES[name,fine,lean]=(V,N,T,lab); return _SHAPES[name,fine,lean]
def _model(name,paint,seed,fine,lean=False):
    m=oc.Mesh(); F=FORMS[name]; L=F['L']; V,N,T,lab=_shape(name,fine,lean); LOOK=dict(glass=(GLASS,K['glass']),black=(BLACK,K['plaster']),trim=((38,38,39),K['plaster']),seam=((14,15,16),K['plaster']),lens=((172,180,188),K['glass']),shine=((236,238,240),K['plaster']),red=((186,16,20),K['paint']),plate=((206,206,200),K['plaster']))
    for name in sorted(set(lab)):
        t=T[lab==name]; u,j=np.unique(t,return_inverse=True); j=j.reshape(-1,3)
        if name=='paint': m.tris(V[u],j,_paint(paint,V[u]),K['paint'],N[u])
        else: c,kind=LOOK[name]; m.tris(V[u],j,np.repeat([c],len(u),0) if name!='trim' else np.array(c)*(.75+.25*np.clip(V[u][:,1:2]/.4,0,1))+DUST*.10,kind,N[u])
    # floor
    a=np.array([(.35,.25,-.62),(L-.35,.25,-.62),(L-.35,.25,.62),(.35,.25,.62)]); m.poly(a,(16,16,17),K['plaster'])
    return m
def _wheel(m,F,fine,seed,lean=False):
    r=F['r']; alloy=[(158,160,162),(118,120,123),(66,68,70),(150,150,148)][seed%4]; TY=(30,30,31)
    def skin(x,y): S=_surface(F,np.full(24,x),np.linspace(0,1.45,24)); return float(np.interp(y,S[:,1],S[:,2]))
    for x in F['wheels']:
        w=float(np.interp(x,F['W']['x'],F['W']['y'])); behind=lambda q,a: w-skin(x+q*np.cos(a),r+q*np.sin(a))+.006      # the lining of the arch starts right behind the skin, which curves in towards the bumper
        for sg in(1,-1):
            def rings(R,n,rgb,kind,a0=0.,a1=2*np.pi,inner=False,flat=.15):
                "R: radius and distance from the outside of the body; faces outward or, for the arch, to its axis"
                a=np.linspace(a0,a1,n+1); V=np.concatenate([np.stack([x+q*np.cos(a),r+q*np.sin(a),sg*(w-(np.array([d(q,b) for b in a]) if callable(d) else np.full(n+1,d)))],1) for q,d in R]); T=[]
                for i in range(len(R)-1):
                    for k in range(n): b=i*(n+1)+k; T+=[(b,b+n+1,b+n+2),(b,b+n+2,b+1)]
                T=np.array(T); f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); T=T[np.linalg.norm(f,axis=1)>1e-9]; f=f[np.linalg.norm(f,axis=1)>1e-9]; c=V[T].mean(1)-[x,r,0]; want=(-c[:,0]*f[:,0]-c[:,1]*f[:,1]+f[:,2]*sg*.05) if inner else (c[:,0]*f[:,0]+c[:,1]*f[:,1])*(flat<1)+f[:,2]*sg*flat
                T=np.where((want<0)[:,None],T[:,[0,2,1]],T); N_=normals(V,T); N_[np.linalg.norm(N_,axis=1)<.5]=[0,0,sg]; m.tris(V,T,rgb,kind,N_)
            if not fine:
                a=np.arange(6)*np.pi/3+np.pi/6; V=np.stack([x+r*np.cos(a),r+r*np.sin(a),np.full(6,sg*(w+.004))],1); m.poly(V if sg>0 else V[::-1],(44,45,47),K['plaster']); continue
            if lean:
                # tread only where it shows under the bumper, a shallow dish for the rim
                rings([(r+.070,behind),(r+.078,.25)],10,(15,15,16),K['plaster'],-np.pi/8,np.pi*9/8,inner=True); rings([(r+.078,.25),(0,.25)],5,(15,15,16),K['plaster'],-np.pi/8,np.pi*9/8,flat=1.)
                rings([(r,.20),(r,.040)],6,TY,K['plaster'],np.pi*.98,np.pi*2.02); rings([(r,.040),(r*.68,.026)],11,TY,K['plaster']); rings([(r*.70,.070),(0,.080)],8,shade(alloy,.40),K['metal'],flat=1.)
                for q in range(5):
                    a=q*2*np.pi/5+.3+seed*.7
                    p=[(r*.13,a-.95,.034),(r*.70,a-.17,.030),(r*.70,a+.17,.030),(r*.13,a+.95,.034)]; V=np.array([(x+c*np.cos(b),r+c*np.sin(b),sg*(w-d)) for c,b,d in p]); f=np.cross(V[1]-V[0],V[2]-V[0]); m.poly(V if f[2]*sg>0 else V[::-1],alloy,K['metal'])
                continue
            rings([(r+.070,behind),(r+.078,.25)],10,(15,15,16),K['plaster'],-np.pi/8,np.pi*9/8,inner=True); rings([(r+.078,.25),(0,.25)],5,(15,15,16),K['plaster'],-np.pi/8,np.pi*9/8,flat=1.)
            rings([(r,.20),(r-.004,.040),(r*.70,.026)],12,TY,K['plaster']); rings([(r*.70,.030),(r*.60,.080)],12,shade(alloy,.45),K['metal'],flat=1.); rings([(r*.60,.080),(0,.080)],6,shade(alloy,.40),K['metal'],flat=1.)
            for q in range(5):
                a=q*2*np.pi/5+.3+seed*.7
                for e in(-1,1):
                    p=[(.05,a+e*.05,.040),(r*.675,a+e*.12,.034),(r*.675,a+e*.30,.034),(.07,a+e*.62,.044)]; V=np.array([(x+c*np.cos(b),r+c*np.sin(b),sg*(w-d)) for c,b,d in p]); f=np.cross(V[1]-V[0],V[2]-V[0]); m.poly(V if f[2]*sg>0 else V[::-1],alloy,K['metal'])
            rings([(.060,.034),(0,.030)],5,shade(alloy,.8),K['metal'],flat=1.)
def _parts(m,F,paint,seed,lean=False):
    "mirrors, and door handles where one walks past close"
    z=lambda x,y: float(np.interp(y,*(lambda S: (S[:,1],S[:,2]))(_surface(F,np.full(24,x),np.linspace(0,1.45,24)))))
    w=F['windows'][0]; xm,ym=w[0][0]+.16,w[0][1]+.045
    for sg in(1,-1):
        zz=z(xm,ym); m.box((xm+.02,ym-.035,sg*(zz+.035)),(.035,.014,.06),0,BLACK,K['plaster'],skip='b')
        V=np.array([(-.075,-.055,0),(-.055,.075,.01),(-.045,.070,.205),(-.055,-.030,.215),(.055,-.050,.0),(.060,.075,.01),(.058,.070,.200),(.055,-.025,.205)]); V=V*[1,1,sg]+[xm,ym+.03,sg*(zz+.055)]
        for f,c,k in(((0,1,2,3),paint if seed%3 else BLACK,K['paint'] if seed%3 else K['plaster']),((5,4,7,6),(60,66,70),K['glass']),((1,5,6,2),paint if seed%3 else BLACK,K['paint'] if seed%3 else K['plaster']),((3,2,6,7),paint if seed%3 else BLACK,K['paint'] if seed%3 else K['plaster']),((0,3,7,4),BLACK,K['plaster']),((4,5,1,0),BLACK,K['plaster'])):
            p=V[list(f)]; q=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if q@(p.mean(0)-V.mean(0))>0 else p[::-1],c,k)
        for x in () if lean else F['handles']:
            y=float(np.interp(x,F['B']['x'],F['B']['y']))-.085; m.box((x,y,sg*(z(x,y)+.018)),(.095,.013,.012),0,shade(paint,.88),K['paint'],skip='s' if sg<0 else 'n')
_MADE={}
def _made(form,paint,seed,lean=False):
    k=(form,tuple(paint),seed%12,lean)
    if k not in _MADE:
        F=FORMS[form]; near=_model(form,paint,seed,True,lean); _wheel(near,F,True,seed,lean); _parts(near,F,paint,seed,lean); far=_model(form,paint,seed,False); _wheel(far,F,False,seed); _MADE[k]=(near.arrays(),far.arrays())
    return _MADE[k]
def car(x,z,yaw,form,paint,ground,seed=1,lean=False):
    F=FORMS[form]; L=F['L']; a,b=F['wheels']; mid=(a+b)/2
    # stand on four wheels
    u=np.array([np.cos(yaw),np.sin(yaw)]); w=np.array([-u[1],u[0]]); c=np.array([x,z],float); W=.8; h=(b-a)/2; q=np.array([c+u*p+w*s for p in(-h,h) for s in(-W,W)]); g=np.asarray(ground(q[:,0],q[:,1]),float); g=np.where(np.isfinite(g),g,np.nanmedian(g)); y=g.mean(); sl=((g[2]+g[3])-(g[0]+g[1]))/2/(2*h); ro=((g[1]+g[3])-(g[0]+g[2]))/2/(2*W)
    X=np.array([u[0],sl,u[1]]); X/=np.linalg.norm(X); Z=np.array([w[0],ro,w[1]]); Y=np.cross(Z,X); Y/=np.linalg.norm(Y); Z=np.cross(X,Y); M=np.stack([X,Y,Z]); out=[]
    size=np.array([1+((seed*37)%13/6-1)*.028,1+((seed*61)%11/5-1)*.022,1.])       # no two of a form are quite the same
    for o in _made(form,paint,seed,lean):
        o=dict(o); p=(o['xyz'].astype(float)-[mid,0,0])*size; o['xyz']=(p*[-1,1,-1]@M+[x,y+.004,z]).astype('f4'); o['n']=(o['n'].astype(float)*[-1,1,-1]@M).astype('f4'); q=oc.Mesh(); q.add(o); out.append(q)
    # the road under it: the light on the streets is known every two metres only, and a car without its dark foot floats
    wide=float(np.max(F['W']['y'])); P=[]
    for inn in(.24,.50): lx,lz,cut=L/2-.10-inn,wide-inn*.8,.50-.4*inn; P+=[(sx*(lx-e*cut),sz*(lz-(1-e)*cut)) for sx,sz,es in((1,1,(0,1)),(-1,1,(1,0)),(-1,-1,(0,1)),(1,-1,(1,0))) for e in es]
    P=np.array(P); shift=mid-L/2; f=c+(P[:,:1]+shift)*u+P[:,1:]*w; y_=np.asarray(ground(f[:,0],f[:,1]),float); y_=np.where(np.isfinite(y_),y_,y); V=np.stack([f[:,0],y_+.022,f[:,1]],1); T=np.array([t for k in range(8) for t in((k,(k+1)%8,8+(k+1)%8),(k,8+(k+1)%8,8+k))]+[(8,8+k,9+k) for k in range(1,7)]); g_=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); T=np.where((g_[:,1]<0)[:,None],T[:,[0,2,1]],T); out[0].tris(V,T,np.array([(92,90,87)]*8+[(30,30,31)]*8),K['plaster'],np.repeat([[0,1.,0]],16,0))
    return out
if __name__=='__main__':
    from terrain import ground
    for f in FORMS: a,b=car(815,-350,.4,f,(200,202,204),ground); print(f,a.triangles,b.triangles,oc.check(a.arrays()),oc.check(b.arrays()))
