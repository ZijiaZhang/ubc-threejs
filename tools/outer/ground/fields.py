"""Heights of the streets: road with its crown, raised verge and walk, drives that rise from the gutter to the walk.

Everything lies at least a centimetre above the page's own ground, which stays below it as it is.
"""
import os, subprocess
import numpy as np, shapely
from scipy.ndimage import gaussian_filter1d
from terrain import ground as soil
from roads import lines, MALL
KERB=.11; WORK=os.environ.get('GROUND_WORK',os.path.dirname(os.path.abspath(__file__))+'/../../../../c/work'); _SLABS=[]
def slabs():
    "flat faces of the page's own furniture (slabs of its paths, curbs), some centimetres over its ground: two scenes, all of them and the low ones"
    if not _SLABS:
        from folders import HERE, CAMPUS
        from embreex import rtcore_scene as rtcs
        from embreex.mesh_construction import TriangleMesh
        f=WORK+'/slabs.f32'
        if not os.path.exists(f): subprocess.run(['node',os.path.dirname(os.path.abspath(__file__))+'/slabs.mjs',CAMPUS+'/public',f,'360','1320','-470','420'],check=True)
        t=np.fromfile(f,'f4').reshape(-1,3,3); m=t.mean(1); h=m[:,1]-soil(m[:,0],m[:,2])
        for top in(.14,.035): q=t[(h>-.02)&(h<top)]; s=rtcs.EmbreeScene(); TriangleMesh(s,q.reshape(-1,3).copy(),np.arange(3*len(q),dtype='i4').reshape(-1,3)); _SLABS.append(s)
    return _SLABS
def ground(x,z,low=False):
    y=soil(x,z); x=np.asarray(x,'f8'); o=np.stack([x.ravel(),np.full(x.size,300.),np.asarray(z,'f8').ravel()],1).astype('f4'); d=np.zeros_like(o); d[:,1]=-1
    h=300-slabs()[int(low)].run(o,d,query='DISTANCE').astype('f8').reshape(x.shape); return np.where((h>y)&(h<y+.2),h,y)
def ease(a,b,x): t=np.clip((np.asarray(x,float)-a)/(b-a),0,1); return t*t*(3-2*t)
class Fields:
    def __init__(s,plan):
        s.plan=plan; s.L=lines(); s.names=list(s.L); s.C={}
        for n,l in s.L.items():
            q=np.arange(0,l.length+1,1.); P,_=l.at(q); y=ground(P[:,0],P[:,1],True); ok=np.isfinite(y); y=np.interp(q,q[ok],y[ok])
            s.C[n]=(q,np.maximum(gaussian_filter1d(y,4,mode='nearest'),gaussian_filter1d(y,1.5,mode='nearest')-.02))
        # curb line of the carriageways without the drives
        self=s; b=plan['carriage'].boundary; s.edge=[g for g in getattr(b,'geoms',[b])]; cuts=[]
        for g in s.edge:
            c=np.asarray(g.coords); cuts+= [shapely.linestrings(c[i:i+9]) for i in range(0,len(c)-1,8) if len(c[i:i+9])>1]
        s.tree=shapely.STRtree(cuts); s.cuts=np.array(cuts,object)
    def T(s,x,z,low=False):
        y=ground(x,z,low); bad=~np.isfinite(y)
        if bad.any():
            for dx,dz in((.05,0),(-.05,0),(0,.05),(0,-.05),(.4,0),(-.4,0),(0,.4),(0,-.4)):
                if not bad.any(): break
                y[bad]=ground(x[bad]+dx,z[bad]+dz,low); bad=~np.isfinite(y)
            y[bad]=np.nanmedian(y) if np.isfinite(y).any() else 0
        return y
    def streets(s,x,z):
        "nearest street of every point: number, arc length, signed offset"
        best=np.full(len(x),1e9); k=np.zeros(len(x),int); q=np.zeros(len(x)); o=np.zeros(len(x)); every=[]
        for i,n in enumerate(s.names):
            qs,off=s.L[n].near(x,z); h=s.plan['streets'][n]['h']; d=np.abs(off)-h; m=d<best; best[m]=d[m]; k[m]=i; q[m]=qs[m]; o[m]=off[m]; every.append((qs,np.abs(off),h))
        return k,q,o,best,every
    def road(s,x,z,T=None):
        T=s.T(x,z,True) if T is None else T; k,q,o,best,every=s.streets(x,z); num=np.zeros(len(x)); den=np.full(len(x),1e-12)
        for n,(qs,a,h) in zip(s.names,every):
            m=a<h+9
            if n==MALL: continue                                   # its road is the page's own
            if not m.any(): continue
            w=1/(a[m]**2+.4)**2; num[m]+=w*(np.interp(qs[m],*s.C[n])+.02-.02*np.minimum(a[m],h+1)); den[m]+=w
        low=T+.014; y=np.where(den>1e-9,num/den,low); return low+np.maximum(0,y-low)*(1-ease(.6,7,best))
    def near_edge(s,x,z):
        "closest point of the curb line and the distance to it"
        p=shapely.points(x,z); i=s.tree.nearest(p); g=s.cuts[i]; f=shapely.line_interpolate_point(g,shapely.line_locate_point(g,p)); return shapely.get_x(f),shapely.get_y(f),shapely.distance(p,f)
    def verge(s,x,z,T=None,want=False):
        "height of the grass and the walk behind the curb"
        T=s.T(x,z) if T is None else T; ex,ez,d=s.near_edge(x,z); R=s.road(ex,ez); k,q,o,best,_=s.streets(x,z); a=np.abs(o)
        lo=np.empty(len(x)); hi=np.empty(len(x))
        for i,n in enumerate(s.names):
            S=s.plan['streets'][n]
            for sg in(1,-1):
                m=(k==i)&((o>0)==(sg>0)); f=S['face'][sg]
                if f is None: a0,b0=S['h']+1.2,S['h']+3.
                elif sg in S['walk'] or f<S['h']+5: a0,b0=f-.1,f+.85
                else: a0,b0=S['h']+2,S['h']+5.5
                lo[m]=a0; hi[m]=b0
        t=np.clip((a-lo)/(hi-lo),0,1); fade=1-t*t*(3-2*t); low=T+.02; y=low+np.maximum(0,R+KERB+.022*np.minimum(d,5)-low)*fade
        y=np.where(d<.4,np.maximum(y,R+.07),y)
        return (y,R,d,fade) if want else y
    def apron(s,x,z,T=None):
        T=s.T(x,z) if T is None else T; V,R,d,_=s.verge(x,z,T,True); k,q,o,best,_=s.streets(x,z); w=np.empty(len(x))
        for i,n in enumerate(s.names):
            S=s.plan['streets'][n]
            for sg in(1,-1):
                m=(k==i)&((o>0)==(sg>0)); w[m]=(S['walk'][sg][0] if sg in S['walk'] else min(S['face'][sg] or S['h']+2.4,S['h']+4))-S['h']
        return np.maximum(T+.014,R+.012+(V+.012-R)*ease(.02,1,d/np.maximum(w,.6)))
