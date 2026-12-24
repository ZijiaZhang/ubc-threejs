"""Lays driftwood, boulders, cobbles, wrack and small things on the shore.
python place.py <web>/public/shore/things [--light] [--again] [--only trail6] [--nosmall] [--from west|north|masses|creek|stones|shallows|small]
--light traces the light (a few minutes, heavy.lock), else the light of the nearest earlier row is taken; --again keeps the places of the last run.
Heights: S/shore/a/height.npy. Writes rows.bin, walk.bin, S/shore/occ/c.npz and c/out/rows.npz (for plan.py and Blender).
Every trunk is rested on what lies under it: ground or other trunks, then pressed in. Nothing hangs in the air."""
import sys,os,json,numpy as np,subprocess
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
S=os.path.dirname(home()); C=S+'/shore/c'; sys.path[:0]=[S+'/shore/web/tools/shore/load',os.path.dirname(os.path.abspath(__file__))]
import codec
from forms import fbm,smooth,unit
from scipy.ndimage import map_coordinates,gaussian_filter
OUT=os.path.abspath(sys.argv[1]); LIGHT='--light' in sys.argv; ONLY=sys.argv[sys.argv.index('--only')+1] if '--only' in sys.argv else ''
G=np.load(S+'/shore/a/height.npy'); INSIDE=np.load(S+'/shore/a/inside.npy').astype('f4')
D={int(k):v for k,v in json.load(open(C+'/out/dims.json')).items()}; ST={k:np.array(v['stations']) for k,v in D.items() if 'stations' in v}
W=json.load(open(S+'/edge/beach/west/beach.json',encoding='utf8')); N=json.load(open(S+'/edge/beach/north/beach.json',encoding='utf8'))
def at(A,x,z):
    u=np.clip(np.asarray(x,float)+1280,0,A.shape[1]-1.001); v=np.clip(np.asarray(z,float)+1536,0,A.shape[0]-1.001); i=u.astype(int); j=v.astype(int); s=u-i; t=v-j
    return A[j,i]*(1-s)*(1-t)+A[j,i+1]*s*(1-t)+A[j+1,i]*(1-s)*t+A[j+1,i+1]*s*t
def H(x,z): return at(G,x,z)
SM=gaussian_filter(G,5); GZ,GX=np.gradient(SM)
STEEP=np.hypot(GX,GZ)
def _ways():
    from scipy.spatial import cKDTree
    q=[]
    for w in json.load(open(S+'/shore/web/tools/shore/load/trails.json')):
        w=np.array(w,float); d=np.r_[0,np.cumsum(np.hypot(*np.diff(w,axis=0).T))]; t=np.arange(0,d[-1]+.2,.2); q.append(np.stack([np.interp(t,d,w[:,k]) for k in(0,1)],1))
    return cKDTree(np.concatenate(q))
WAYS=_ways()
def way(x,z): return WAYS.query(np.stack([np.asarray(x,float),np.asarray(z,float)],-1))[0]      # metres to the nearest trail line
def _trees():
    from scipy.spatial import cKDTree
    f=S+'/shore/web/public/shore/woods/walk.bin'
    if not os.path.exists(f): return None,None
    import gzip
    b=open(f,'rb').read(); b=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b; t=[t for t in codec.read_walk(b) if t['type']==0]; A=np.array([(t['a'][0],t['a'][2],t['r']) for t in t]); return cKDTree(A[:,:2]),A
TREES,TRUNK=_trees()
def treed(P,r):
    """does a thing with points P and radii r run through a standing tree?"""
    if TREES is None: return False
    d,k=TREES.query(P,k=3); return bool((d<np.asarray(r).reshape(-1,1)+TRUNK[:,2][np.minimum(k,len(TRUNK)-1)]*.9).any())
def _belt():
    from scipy.spatial import cKDTree
    q=[]
    for w in ([(-603,-436),(-588,-450),(-575,-462),(-548,-480),(-520,-496),(-480,-515)],[(-575,570),(-580,610),(-586,650),(-590,690)],[(858,-1427),(880,-1427),(910,-1425),(950,-1421)],[(1702.6,-1289),(1702.2,-1296),(1702.7,-1300),(1703.8,-1308),(1706.9,-1315),(1711.9,-1322),(1717.5,-1326.7),(1723,-1332.4),(1727.8,-1339.3),(1729.7,-1346.8)]):
        for (a,b),(c,d) in zip(w[:-1],w[1:]): t=np.linspace(0,1,max(2,int(np.hypot(c-a,d-b)/.4))); q.append(np.stack([a+(c-a)*t,b+(d-b)*t],1))
    return cKDTree(np.concatenate(q))
BELT=_belt()
LANE,STEP=1.15,.32      # on the beach a trail runs between and over the logs: nothing higher than a step within this distance
def down(x,z): v=-np.array([float(at(GX,x,z)),float(at(GZ,x,z))]); return v/max(np.linalg.norm(v),1e-6)      # to the sea
def along(x,z): d=down(x,z); return np.arctan2(d[0],-d[1])      # heading along the shore: angle of (cos,sin) on (x,z)
def inpoly(P,x,z):
    P=np.asarray(P,float); x,z=np.asarray(x,float),np.asarray(z,float); r=np.zeros(np.broadcast(x,z).shape,bool); a=P; b=np.roll(P,-1,0)
    for (x0,z0),(x1,z1) in zip(a,b): c=(z0>z)!=(z1>z); r^=c&(x<(x1-x0)*(z-z0)/((z1-z0) or 1e-9)+x0)
    return r
def area(P): P=np.asarray(P); x,z=P.T; return abs((x*np.roll(z,-1)-np.roll(x,-1)*z).sum())/2
POSES=[(-578,530,3.1),(-575,570,2.0),(-580,610,2.5),(-586,650,2.0),(-590,690,2.0),(-603,-436,3.1),(834,-1443,3.1),(1520,-1366,3.1),(-566,509,2.6),(-588,-450,1.5),(858,-1427,1.5)]+[(x,z,1.2) for x,z in((-572,540),(-575,-462),(-548,-480),(-520,-496),(-480,-515),(880,-1427),(910,-1425),(950,-1421))]+[(x,z,1.35) for x,z in((-655,778),(-672,788),(-572,623),(-135,1228),(-766,150),(-672,-250),(-222,-766),(70,-975),(330,-1262),(480,-1378),(845,-1437),(2212,-1203),(1735,-1340),(-585,560))]
SOLID=[(-582,-446,5.2),(-198.5,-782,5.2),(-568,473,5.0),(-568,466,4.5),(-585,-452,.9)]       # towers, toilets, bin
LANES=[(-616,-571,514.3,520.7),(-616,-571,575.6,579.6),(-616,-571,623.8,630.6)]
# d's stairs, decks and blocks, so that nothing lies in them
def built():
    f=S+'/shore/web/public/shore/built/walk.bin'
    if not os.path.exists(f): return np.zeros((0,5))
    q=codec.read_walk(codec.load(f)); return np.array([[t['a'][0],t['a'][2],t['b'][0],t['b'][2],t['r']] for t in q if t['type'] in(1,2,3) and not (t['type']==3 and t['floor']==2)]).reshape(-1,5)
def _rocks():
    """d's rubble as domes: middle, top and radii, so that logs come to rest on the groynes and the breakwater"""
    from scipy.spatial import cKDTree
    f=S+'/shore/web/public/shore/built/rows.bin'
    if not os.path.exists(f): return None
    q=codec.read_rows(codec.load(f)); k=(q['part']>=24)&(q['part']<32); part=q['part'][k]; s=np.asarray(q['scale'])[k]; size=np.array([D[int(p)]['size'] for p in part])*s
    A=np.stack([np.asarray(q['x'])[k],np.asarray(q['y'])[k],np.asarray(q['z'])[k],(size[:,0]+size[:,2])/4,size[:,1]/2*.95],1).astype(float); return cKDTree(A[:,[0,2]]),A
ROCK=_rocks()
def rocktop(X):
    """height of the stone surface at points n x 2; far below where there is none"""
    if ROCK is None: return np.full(len(X),-1e9)
    d,k=ROCK[0].query(X,k=8,distance_upper_bound=1.3); ok=k<len(ROCK[1]); A=ROCK[1][np.minimum(k,len(ROCK[1])-1)]; t=np.where(ok&(d<A[...,3]),A[...,1]+A[...,4]*np.sqrt(np.maximum(1-(d/A[...,3])**2,0)),-1e9); return t.max(1)
B=built(); BC=(B[:,:2]+B[:,2:4])/2; BR=np.hypot(*(B[:,:2]-B[:,2:4]).T)/2+B[:,4]
def clear(P,r,trail=1.35,hard=True):
    """P n x 2 points along a thing with radius r: distance to trails, start points, towers, stairs"""
    x,z=P.T
    if not at(INSIDE,x,z).min()>.5: return False
    if trail and ((way(x,z)<trail+r)&(H(x,z)>3.45)).any(): return False
    for a,b,q in POSES+SOLID:
        if np.hypot(x-a,z-b).min()<q+r: return False
    if hard:
        c=P.mean(0); R=np.hypot(*(P-c).T).max()+r
        for k in np.flatnonzero(np.hypot(*(BC-c).T)<BR+R+.3):
            a,b,q=B[k,:2],B[k,2:4],B[k,4]; v=b-a; t=np.clip(((P-a)@v)/max(v@v,1e-9),0,1)
            if np.hypot(*(P-a-t[:,None]*v).T).min()<r+q+.15: return False
    return True

class Shore:
    def __init__(s): s.rows=[]; s.logs=[]; s.cell={}; s.walk=[]; s.stats={}
    def near(s,x0,z0,x1,z1):
        ids=set()
        for i in range(int(x0//6),int(x1//6)+1):
            for j in range(int(z0//6),int(z1//6)+1): ids.update(s.cell.get((i,j),()))
        return ids
    def pose(s,part,x,z,h,roll,sx,sr):
        q=ST[part]; g=np.interp(np.linspace(0,1,25),np.linspace(0,1,11),np.arange(11)); f=lambda k:np.interp(g,np.arange(11),q[:,k])
        a,y,w,r=f(0)*sx,f(1)*sr,f(2)*sr,f(3)*sr; c,o=np.cos(roll),np.sin(roll); up=y*c-w*o; side=y*o+w*c      # y up, w = +z of the model
        d=np.array([np.cos(h),np.sin(h)]); n=np.array([-np.sin(h),np.cos(h)]); return a,up,side,r,np.array([x,z])+a[:,None]*d+side[:,None]*n,d,n
    def log(s,rng,part,x,z,h,sx,sr,roll=None,sink=None,lift=.0,trail=1.35,tint=None,field='',tries=None,hard=True,top=1.5,flags=0,gap=.05,tilt=.27,bend=.12,air=(.12,.45),rocks=False,over=.42):
        """lift: how high the trunk may rest above the ground on others, 0 = on the ground only; tilt, bend: steepest slope and largest angle to the ground;
        air (a,b): on others at least the share b of the trunk lies closer than a to what is under it; rocks: may rest on the stones of a groyne; over: no point higher than this above what lies under it"""
        roll=(rng.choice([0,np.pi])+rng.normal(0,.16) if part==49 else rng.uniform(-3.14,3.14)) if roll is None else roll; a,up,side,r,P,d,n=s.pose(part,x,z,h,roll,sx,sr); R=r.max()
        s.why='way'
        if not clear(P,R*.8,trail,hard): return None
        s.why='tree'
        if treed(P,r): return None
        s.why='wood'
        lat=np.array([-.85,-.5,0,.5,.85]); X=P[:,None]+n*(r[:,None]*lat)[...,None]; hang=r[:,None]*np.sqrt(1-lat**2); earth=H(X[...,0],X[...,1]); stone=rocktop(X.reshape(-1,2)).reshape(X.shape[:2]) if rocks else None; s.onrock=rocks and (stone>earth+.1).any()
        if s.onrock: earth=np.maximum(earth,stone)
        need=(earth+hang).max(1)-up; ground=need.copy()
        wood=np.full(need.shape,-1e9)
        for k in s.near(P[:,0].min()-1,P[:,1].min()-1,P[:,0].max()+1,P[:,1].max()+1):
            o=s.logs[k]; A,E=o['p'][:-1],o['p'][1:]; v=E-A; q=X.reshape(-1,1,2)-A[None]; t=np.clip((q*v).sum(-1)/np.maximum((v*v).sum(-1),1e-9),0,1); e=np.linalg.norm(q-t[...,None]*v,axis=-1); j=e.argmin(1); e=e[np.arange(len(j)),j]; t=t[np.arange(len(j)),j]
            rr=o['r'][j]*(1-t)+o['r'][j+1]*t; yy=o['y'][j]*(1-t)+o['y'][j+1]*t; topy=np.where(e<rr,yy+np.sqrt(np.maximum(rr*rr-e*e,0)),-1e9).reshape(X.shape[:2]); wood=np.maximum(wood,(topy+hang).max(1)-up)
        rise=(wood-ground).max()
        if lift<=0 and rise>-.02: return None
        need=np.maximum(ground,wood); s.why='bed'
        # the hull edge over the middle of the trunk carries it
        m=float((a*r*r).sum()/(r*r).sum()); best=None; L=np.flatnonzero(a<=m); Q=np.flatnonzero(a>m); sl=(need[Q][None]-need[L][:,None])/(a[Q][None]-a[L][:,None]); y=need[L][:,None]+sl*(m-a[L][:,None]); i,j=np.unravel_index(y.argmax(),y.shape); i,j=L[i],Q[j]
        k=sink if sink is not None else rng.uniform(.08,.25); press=lambda e:(k*2*r[e]*(1 if ground[e]>=wood[e]-.03 else .12)); yi,yj=need[i]-press(i),need[j]-press(j); slope=(yj-yi)/(a[j]-a[i]); y0=yi-slope*a[i]
        lay=float((earth[-1].mean()-earth[0].mean())/(a[-1]-a[0]))
        if abs(slope)>tilt or abs(slope-lay)>bend+(.05 if lift>0 else 0)+(.10 if s.onrock else 0): return None      # driftwood lies, it does not stand
        if a[j]-a[i]<.42*(a[-1]-a[0]) and (lift>0 or s.onrock): s.why='rocking'; return None      # two supports, far apart
        line=y0+slope*a; under=line-np.maximum(ground,wood)
        if lift<=0 and not s.onrock and under.max()>gap: e=under.max()-gap; y0-=e; line=line-e; under=under-e      # sanded in where the ground hollows
        high=(line-ground).max()
        if lift<=0 and (under.min()<-1.15*R or under.mean()<-.95*R): return None       # buried or hanging: another place
        if lift>0 and (high>lift or under.min()<-1.1*R): return None
        if (lift>0 or s.onrock) and under.max()>over: s.why='hang'; return None
        if (lift>0 or s.onrock) and (under<air[0]+(.15 if s.onrock else 0)).mean()<air[1]: s.why='air'; return None
        s.why='lane'
        if trail and ((np.minimum(way(P[:,0],P[:,1]),BELT.query(P)[0]+.35)<LANE+r)&(line+up+r-H(P[:,0],P[:,1])>STEP)).any(): return None
        # finer than the stations: no trunk stands in another
        f=np.linspace(0,24,73); mine=np.stack([np.interp(f,np.arange(25),v) for v in(P[:,0],line+up,P[:,1],r)],1); s.why='cross'
        for k in s.near(P[:,0].min()-1,P[:,1].min()-1,P[:,0].max()+1,P[:,1].max()+1):
            o=s.logs[k]; q=np.stack([np.interp(f,np.arange(25),v) for v in(o['p'][:,0],o['y'],o['p'][:,1],o['r'])],1)
            if (mine[:,3][:,None]+q[:,3][None]-np.linalg.norm(mine[:,None,:3]-q[None,:,:3],axis=2)).max()>.12: return None
        g=len(s.logs); p=slope/np.hypot(1,slope); cp=1/np.hypot(1,slope); ex=np.array([d[0]*cp,p,d[1]*cp]); ey=unit(np.array([0,1.,0])-ex*ex[1]); ez=np.cross(ex,ey); co,si=np.cos(roll),np.sin(roll); M=np.stack([ex,co*ey+si*ez,-si*ey+co*ez],1)
        s.logs.append(dict(p=P,y=line+up,r=r,part=part,h=h)); t=s.logs[-1]
        for c in {(int(u//6),int(v//6)) for u,v in P}: s.cell.setdefault(c,[]).append(g)
        yc=y0; tint=np.asarray(tint if tint is not None else hue(rng,P[12],float(line[12])),float)
        if part in(8,9,48): tint=(.28*tint+.72*tint.mean())*np.array([1.,.98,.95])*.92      # a root plate has lain in soil and holds dirt: never bright red
        s.row(part,(x,yc,z),M,(sx,sr,sr),tint,flags,r=R,ends=(P[1],P[-2]),lift=max(0,high),pts=np.stack([P[:,0],line+up,P[:,1]],1),rad=r,kind='log',field=field)
        return len(s.rows)-1
    def row(s,part,p,M,scale,tint,flags=0,r=0,ends=None,lift=0,pts=None,rad=None,kind='',field=''):
        s.rows.append(dict(part=part,p=np.asarray(p,float),M=M,s=scale,tint=np.asarray(tint,float),flags=flags,r=r,a=ends[0] if ends else (p[0],p[2]),b=ends[1] if ends else (p[0],p[2]),lift=lift,pts=pts,rad=rad,kind=kind,field=field)); s.stats[field]=s.stats.get(field,0)+1
def lin(c): return np.asarray(c,float)
STATE=[np.array(v) for v in((.98,.965,.945),(.72,.72,.715),(.80,.655,.52),(.42,.355,.31),(.735,.535,.41),(.97,.82,.635))]        # bleached, grey, brown, black-brown, red-brown (cedar), tan; times the model's own colour
def hue(rng,at_,y,mix=(.42,.42,.11,.05)):
    # mix: bleached, grey, brown, black-brown as the place is; from the first two a part goes to red cedar, tan and dark wood: a storm brings all kinds
    m=np.array([mix[0]*.56,mix[1]*.80,mix[2]*1.15,mix[3]*(2.2 if y<1.9 else 1)+.07,(mix[0]+mix[1])*.11,(mix[0]+mix[1])*.11]); k=rng.choice(6,p=m/m.sum()); return STATE[k]*rng.uniform(.84,1.14)*(1+rng.normal(0,.018,3))
def quat(M):
    from scipy.spatial.transform import Rotation as R; return R.from_matrix(M).as_quat()
def turn(yaw,up=(0,1,0),roll=0.):
    up=unit(np.asarray(up,float)); f=np.array([np.cos(yaw),0,np.sin(yaw)]); x=unit(f-up*(f@up)); z=np.cross(x,up); return np.stack([x,up,z],1)
def slope(x,z): return unit(np.array([-float(at(GXF,x,z)),1,-float(at(GZF,x,z))]))
GF=gaussian_filter(G,.8); GZF,GXF=np.gradient(GF)

LOGS=dict(saw=[0,1,2,3,4],broken=[5,6,7,49],root=[8,9]); LOGS['short']=[50,51]; LONG=[*range(16),48,49,50,51]; LEN={k:D[k]['size'][0] for k in LONG}; LEN[49]=7.6; RAD={k:float(np.median(ST[k][:,3])) for k in LONG}
def _bend(q): a,b=q[1,:3],q[-2,:3]; d=(b-a)/np.linalg.norm(b-a); v=q[1:-1,:3]-a; return float(np.linalg.norm(v-(v@d)[:,None]*d,axis=1).max()/np.linalg.norm(b-a))
BEND={k:_bend(np.asarray(ST[k],float)) for k in LONG}; print('bend',{k:round(v,3) for k,v in BEND.items()})
def fit(rng,length,diam,kinds,at=None,h=0.):
    """the trunk whose own length and girth come nearest, so that nothing is stretched much; not one that lies near by already"""
    if kinds==['stump']: return 48,length/LEN[48],diam/2/RAD[48]
    c=[p for k in kinds for p in LOGS[k]]+(LOGS['short'] if length<5.5 and 'root' not in kinds else [])+(list(range(10,16)) if diam<.42 and 'root' not in kinds else []) if kinds!='pole' else list(range(10,16)); own=set(c)
    if kinds!='pole' and 'root' not in kinds: c=c+[p for p in range(8) if p not in own]      # another end rather than a trunk pulled long
    if 'root' in kinds: c=c+[p for p in(8,9) if p not in own]
    e=np.array([abs(np.log(length/LEN[p]))+.7*abs(np.log(diam/2/RAD[p]))+1.6*max(abs(np.log(length/LEN[p]*RAD[p]/diam*2))-.25,0)+(0 if p in own else .55)+rng.uniform(0,.5)+14*max(BEND[p]*(diam/2/RAD[p])/(length/LEN[p])-.045,0) for p in c])
    e[[p in(3,49) for p in c]]+=.3
    if at is not None:
        near=[sh.logs[k] for k in sh.near(at[0]-9,at[1]-9,at[0]+9,at[1]+9)]
        for o in near:
            if np.hypot(*(o['p'][12]-np.asarray(at)))<9: e=e+np.array([(.45 if np.cos(o['h']-h)>-.2 else .15) if o['part']==p else 0. for p in c])
    p=c[int(e.argmin())]; return p,length/LEN[p],diam/2/RAD[p]
def ends(rng,saw=.5,root=.15): v=rng.random(); return ['saw'] if v<saw else ['root'] if v<saw+root else ['broken']
def thick(rng,lo,hi,a=1.3): return lo+(hi-lo)*rng.beta(a,2.2)

def boulder(sh,rng,x,z,size,sink=.25,part=None,tint=(1,1,1),field='',rubble=False,trail=1.2,solid=True):
    a,b,c=size; part=part if part is not None else int(rng.integers(24,32) if rubble else rng.integers(16,23)); h=rng.uniform(0,6.28)
    if not clear(np.array([[x,z]]),max(a,b)/2,trail) or treed(np.array([[x,z]]),[max(a,b)*.42]): return False
    for q in sh.near(x-1,z-1,x+1,z+1):
        o=sh.logs[q]; e=np.hypot(o['p'][:,0]-x,o['p'][:,1]-z); i=int(e.argmin())
        if e[i]<o['r'][i]+max(a,b)*.34 and o['y'][i]-o['r'][i]<H(x,z)+c*.8: return False
    d=D[part]; sx,sy,sz=a/d['size'][0],c/d['size'][1],b/d['size'][2]
    if trail and c*(1-sink)>STEP and way(x,z)<LANE+max(a,b)/2: return False
    M=turn(h,slope(x,z)*.6+np.array([0,.4,0])+rng.normal(0,.06,3)); u=np.array([[.35*a*np.cos(h+k*1.57),.35*b*np.sin(h+k*1.57)] for k in range(4)]); g=float(np.min(np.r_[H(x+u[:,0],z+u[:,1]),H(x,z)])); y=g-d['low']*sy-sink*c
    sh.row(part,(x,y,z),M,(sx,sy,sz),np.asarray(tint)*rng.uniform(.88,1.1),16 if max(a,b)<.4 else 8 if max(a,b)<.95 else 0,r=max(a,b)/2,kind='boulder' if solid else 'stone',field=field,pts=np.array([[x,y+c*.42,z]]),rad=np.array([min(a,b)/2])); return True
def tone(hexa,part,rng,k=.66):
    """tint that brings a stone to the given colour"""
    from boulders_base import MEAN; c=np.array([int(hexa.lstrip('#')[i:i+2],16) for i in(0,2,4)])/255; return np.clip((c/MEAN[part])**2.2*k,.15,1.95)

# ------------------------------------------------------------------ places
sh=Shore()
def named(rng,a,b,diam,field,kinds=None,tint=None,flex=(0,1.2,-1.2,2.4,-2.4,3.6,-3.6,5,-5),**kw):
    """a trunk with both ends known; slides along itself where a trail needs the gap"""
    a,b=np.array(a,float),np.array(b,float); d=b-a; L=np.hypot(*d); h=np.arctan2(d[1],d[0])+(np.pi if rng.random()<.5 else 0); p,sx,sr=fit(rng,L,diam,kinds or ends(rng,.62,.05),(a+b)/2,h); u=d/L
    w=np.array([-u[1],u[0]]); why={}
    for cut in (1,.92,.82):
        for f,v in sorted(((f,v) for f in flex for v in(0,.45,-.45,.9,-.9,1.4,-1.4,2.,-2.)),key=lambda q:abs(q[0])*.55+abs(q[1])):
            for g in range(2):
                c=(a+b)/2+u*f+w*v+rng.normal(0,.10*g,2); i=sh.log(rng,p,c[0],c[1],h+rng.normal(0,.01*g),sx*cut,sr,field=field,tint=tint,**{**dict(gap=.05+(1-cut)*.5),**kw})
                why[sh.why]=why.get(sh.why,0)+1
                if i is not None: return i
    print('  no room for',field,a.round(),b.round(),why); return None
def characters():
    """single trunks that people remember, laid down first: where one end lies, where the trunk points to, the shape, its colour"""
    rng=np.random.default_rng(5)
    for (x,z),(u,v),part,L,dm,tint,what in (
      ((-579.6,507.2),(-.30,-.95),9,9.4,.92,(.60,.47,.38),'the dark root trunk in the view from the stairs'),
      ((-577.6,618.2),(-.93,-.36),3,8.2,.86,(.72,.66,.60),'the hollow trunk'),
      ((-579.4,621.3),(-.96,-.28),0,9.0,.70,(.80,.55,.40),'red cedar beside it'),
      ((-586.5,526.2),(-.62,.78),49,7.8,.70,(.90,.87,.83),'the forked trunk'),
      ((-229.5,-786.5),(.55,.83),8,10.5,.80,(.66,.55,.46),'root trunk at Tower Two')):
        h=np.arctan2(v,u); ok=None
        for g in range(60):
            c=np.array([x+u*L/2,z+v*L/2])+rng.normal(0,.07*g,2); ok=sh.log(rng,part,c[0],c[1],h+rng.normal(0,.006*g),L/LEN[part],dm/2/RAD[part],field='characters',tint=np.array(tint),gap=.12,bend=.16)
            if ok is not None: break
        print(what,'lies' if ok is not None else 'NO ROOM: '+sh.why,flush=True)
def last_row():
    """logs across the beach where the map ends, x 2292 to 2299: one goes round or turns back here"""
    rng=np.random.default_rng(41)
    for a,b,d in (((2293.5,-1247),(2292.2,-1238.6),.52),((2295.4,-1237),(2296.6,-1227.2),.64),((2293.0,-1226),(2293.8,-1217.4),.58),((2296.2,-1216),(2295.0,-1206.6),.62),((2293.4,-1205),(2294.6,-1196.4),.55),((2296.0,-1195),(2296.4,-1186.2),.60)): named(rng,a,b,d,'last row',flex=(0,.5,-.5,1,-1))
def pens():
    rng=np.random.default_rng(6); f=W['driftwood']; F='trail6'; characters()
    for q in f['single_logs']:
        a,b,L=np.array(q['a']),np.array(q['b']),q['length']; dm=q['diameter']*rng.uniform(.80,1.02)
        if L>16.5:      # two trunks end to end
            t=rng.uniform(.42,.58); u=(b-a)/L; m=a+u*L*t; g=rng.uniform(.25,.7); s=np.array([-u[1],u[0]])*rng.normal(0,.22); named(rng,a,m-u*g,dm,F,lift=.0); named(rng,m+u*g+s,b+s,dm*rng.uniform(.82,1.05),F)
        else: named(rng,a,b,dm,F)
    # the long dark trunk with roots
    q=f['dark_root_log']['at']; named(rng,(q[0]-3.9,q[1]-1),(q[0]+3.9,q[1]+1.2),.72,F,kinds=['root'],tint=np.array([.62,.50,.42]))
    for a,b,dm in (((-606.4,474),(-606,486.5),.78),((-606,489.5),(-605.4,501),.72),((-607.4,524),(-607.2,536.5),.76),((-612,587.2),(-612.8,599),.74),((-577.4,588.6),(-577.9,600.6),.78),((-622.2,634),(-623.8,646),.74),((-624.2,649),(-625.4,661.5),.70),((-625.6,664.5),(-626.1,676),.66),((-588.8,645),(-590,656.8),.74),((-590.3,659),(-591,667.4),.66),((-600,690.2),(-588.6,689.6),.72),((-604.6,505),(-604,513),.70)): named(rng,a,b,dm,F)
    # the vendors' trunks: seats laid along the rows of poles
    for a,b,dm in (((-567.6,533.2),(-567.5,538.4),.46),((-567.6,540.6),(-567.7,545.4),.42),((-566.8,556),(-566.6,561.6),.50),((-562.2,548.8),(-562.8,552.8),.44),((-559.3,549.4),(-559.1,554.8),.40),((-561.6,560),(-561.9,564),.38),((-556.2,551.2),(-556.5,555.2),.42),((-556.7,561.6),(-552.4,562),.38),((-556.8,545.6),(-552.6,547.3),.36)): named(rng,a,b,dm,F,kinds=['saw'],gap=.12)
    # second rows, corners and gaps of the four pens; everything keeps to the sides
    sides=[]
    for k,p in enumerate(f['pens']):
        (x0,x1),(z0,z1)=p['x'],p['z']; w=.55 if p.get('loose') else 1.
        sides+= [(w*1.0,(x1,z0+1),(x1-1,z1-1)),(w*.55,(x0+1,z0),(x1,z0)),(w*.55,(x0+1,z1),(x1,z1)),(w*.7,(x0,z0+2),(x0,z1-2))]
        if k in(1,2,3): sides.append((w*.45,((x0+x1)/2+2,z0+4),((x0+x1)/2-1,z1-4)))
    n=0; P=np.array([s[0]*np.hypot(s[2][0]-s[1][0],s[2][1]-s[1][1]) for s in sides]); P/=P.sum()
    for _ in range(1500):
        if n>=50: break
        s=sides[rng.choice(len(sides),p=P)]; a,b=np.array(s[1]),np.array(s[2]); d=b-a; T=np.hypot(*d); L=rng.uniform(6,13.5); t=rng.uniform(L/2,max(T-L/2,L/2+.1))/T; o=np.array([-d[1],d[0]])/T; c=a+d*t+o*rng.normal(0,.75); h=np.arctan2(d[1],d[0])+rng.normal(0,.05)+(np.pi if rng.random()<.5 else 0)
        z=np.array([c[1]-abs(np.sin(h))*L/2,c[1]+abs(np.sin(h))*L/2])
        if any(z[1]>q[2]-.3 and z[0]<q[3]+.3 for q in LANES): continue
        kp,sx,sr=fit(rng,L,rng.uniform(.52,.86),ends(rng,.66,.07),c,h)
        if sh.log(rng,kp,c[0],c[1],h,sx,sr,field=F,lift=0 if rng.random()<.85 else .75,tilt=.13) is not None: n+=1      # they lie level, none looks over the horizon
    # a few loose ones inside, most of them square to the beach
    m=0
    for _ in range(600):
        if m>=16: break
        c=np.array([rng.uniform(-622,-574),rng.uniform(464,700)]); L=rng.uniform(5,11); h=(np.pi/2 if rng.random()<.6 else 0)+rng.normal(0,.12 if rng.random()<.8 else .6)
        if any(c[1]+abs(np.sin(h))*L/2>q[2]-.3 and c[1]-abs(np.sin(h))*L/2<q[3]+.3 for q in LANES): continue
        kp,sx,sr=fit(rng,L,rng.uniform(.45,.8),ends(rng,.6,.12),c,h)
        if sh.log(rng,kp,c[0],c[1],h,sx,sr,field=F,tilt=.13) is not None: m+=1
    # windbreaks: trunks stacked two and three high on five sides
    for q in f['shelters']:
        (x,z),(w,l)=q['at'],q['size']; five=w>=8 and l==8; stack=q['what'] in('stack','dark pile','small pile')
        if five: s=[((x+4*np.cos(a),z+4*np.sin(a)),(x+4*np.cos(a+1.256),z+4*np.sin(a+1.256))) for a in np.arange(5)*1.256+.3][:-1]
        elif stack: s=[((x-w/2,z+o),(x+w/2,z+o+.2)) for o in np.linspace(-l/3,l/3,3)]
        else: s=[((x-w/2,z-l/2),(x-w/2+.5,z+l/2)),((x-w/2,z+l/2),(x+w/2,z+l/2+.5)),((x-w/2+.5,z-l/2),(x+w/3,z-l/2-1))]
        for a,b in s:
            a,b=np.array(a),np.array(b); L=np.hypot(*(b-a)); h=np.arctan2(*(b-a)[::-1]); c=(a+b)/2
            for layer in range(3 if five else 2):
                for g in range(24):
                    r=rng.uniform(.13,.24)*(1.15-.2*layer); kp,sx,sr=fit(rng,L*rng.uniform(.95,1.25),2*r,ends(rng,.6,0) if r>.17 else 'pole'); e=c+rng.normal(0,.05+.02*g,2)
                    if sh.log(rng,kp,e[0],e[1],h+rng.normal(0,.03+.01*g),sx,sr,field='shelter',lift=0 if layer==0 else 1.35,sink=.10) is not None: break
def scatter(F,poly,num,length,diam,angle,rng,kinds=(.5,.12),lift=.8,mix=(.42,.42,.11,.05),band=None,free=None,tries=60,pole=False,trail=1.35,off=0.,low_=1.25,stumps=.035,steep=.27,**kw):
    """num trunks in a polygon: the first two thirds on the ground, the rest on top of them"""
    P=np.asarray(poly,float); lo,hi=P.min(0),P.max(0); n=0; low=0
    C_=rng.uniform(lo,hi,(int(num*tries*(4 if steep<.3 else 14)*np.prod(hi-lo)/max(area(P),1))+200,2)); C_=C_[inpoly(P,*C_.T)]
    y=H(*C_.T); C_=C_[(at(STEEP,*C_.T)<steep)&(y>low_)&(y<4.5)]
    C_=C_[rng.random(len(C_))<np.clip((steep+.03-at(STEEP,*C_.T))/.12,.15,1)]      # the sea leaves wood where it is flat
    if band is not None: C_=C_[rng.random(len(C_))<np.exp(-((H(*C_.T)-band[0])/band[1])**2/2)]
    C_=iter(C_)
    why={}
    for i in range(num):
        ok=False
        for g in range(tries):
            c=next(C_,None)
            if c is None: break
            L=length[0]+(length[1]-length[0])*rng.beta(1.5,2.4)*(1-.35*g/tries); dm=2*(rng.uniform(*diam)/2) if pole else thick(rng,*diam); h=(along(*c) if off is not None else 0)+(off or 0)+angle(rng)+(np.pi if rng.random()<.5 else 0)
            stump=not pole and rng.random()<stumps
            if stump: L=rng.uniform(1.6,3.); dm=rng.uniform(.5,.95); h=rng.uniform(0,6.28)
            kp,sx,sr=fit(rng,L,dm,'pole' if pole else ['stump'] if stump else ends(rng,*kinds),c,h); y=float(H(*c)); up=0 if (i<num*.62 and g<tries*.6) else lift
            if sh.log(rng,kp,c[0],c[1],h,sx,sr,field=F,lift=up,tint=np.array([1.13,.80,.60])*rng.uniform(.85,1.1) if F=='below Cecil Green' and rng.random()<.067 else hue(rng,c,y,mix),trail=trail,flags=8 if pole and dm<.13 else 0,**kw) is not None: ok=True; break
            why[sh.why]=why.get(sh.why,0)+1
        n+=ok
    print(f'{F}: {n} of {num} {why}',flush=True); return n
shore=lambda dev,cross=.125,wide=.9:(lambda r:r.normal(0,dev) if r.random()>cross else r.uniform(.5,wide+.5)*r.choice([-1,1]))
def west():
    rng=np.random.default_rng(61); f={q['id']:q for q in W['driftwood']['fields']}; pens(); print('trail6',sh.stats)
    A=f['trail6_pens']['area']; r6=np.random.default_rng(62)
    # poles lie along the trunks, lean on them or stick out of the sand between them
    n=0
    for _ in range(4000):
        if n>=130: break
        k=r6.integers(len(sh.logs)); o=sh.logs[k]; e=r6.integers(2,23); c=o['p'][e]+r6.normal(0,1.3,2); d=o['p'][-1]-o['p'][0]
        if c[1]>712 or any(c[1]>q[2] and c[1]<q[3] for q in LANES): continue
        h=np.arctan2(d[1],d[0])+(r6.normal(0,.12) if r6.random()<.7 else r6.uniform(-1.5,1.5)); L=r6.uniform(2,7.5); dm=r6.uniform(.09,.25); kp,sx,sr=fit(r6,L,dm,'pole')
        if sh.log(r6,kp,c[0],c[1],h,sx,sr,field='trail6 poles',lift=0 if r6.random()<.6 else 1.0,flags=8 if dm<.12 else 0) is not None: n+=1
    if ONLY=='trail6': return
    q=f['south_arcs']; a=area(q['area'])/100; scatter('south arcs',q['area'],int(a*.5*2.0),(6,20),(.45,.8),shore(.13,.1),rng,lift=.9); scatter('south arcs poles',q['area'],int(a*1.2*1.5),(3,10),(.1,.3),shore(.3),rng,pole=True,lift=1.)
    q=f['oasis_row']; a=area(q['area'])/100; scatter('oasis',q['area'],int(a*1.8)+4,(8,18),(.4,.7),shore(.10,.05),rng,off=None,lift=.6) if 0 else scatter('oasis',q['area'],int(a*1.8)+4,(7,16),(.4,.7),lambda r:r.normal(0,.12),rng,off=0.) ; scatter('oasis poles',q['area'],int(a*2),(3,8),(.1,.25),shore(.3),rng,pole=True)
    for k,c in enumerate(f['river_bank_fans']['centres']):
        m=rng.integers(7,14); base=np.arctan2(*down(*c)[::-1])
        for i in range(m):
            for g in range(30):
                h=base+(i-m/2)/m*1.6+rng.normal(0,.08); L=rng.uniform(6,13); e=np.array(c)+np.array([np.cos(h),np.sin(h)])*rng.uniform(1,4+g*.1)+rng.normal(0,1+g*.08,2); kp,sx,sr=fit(rng,L,rng.uniform(.3,.7),ends(rng,.4,.2))
                if sh.log(rng,kp,e[0],e[1],h,sx,sr,field='river fans',lift=0 if g<12 else .7) is not None: break
    q=f['meadow_strays']; a=area(q['area'])/100; scatter('meadow',q['area'],int(a*.12)+2,(5,14),(.4,.7),lambda r:r.uniform(-1.6,1.6),rng,kinds=(.2,.2),lift=0); scatter('meadow poles',q['area'],int(a*.3),(2,8),(.1,.2),lambda r:r.uniform(-1.6,1.6),rng,pole=True,lift=0)

MID=np.load(S+'/edge/beach/north/line.npy')      # x, z, s along the 2 m line of the north shore
GROYNES=[]
def onshore(s): i=np.searchsorted(MID[:,2],s); i=min(max(i,1),len(MID)-1); return MID[i,:2]
def north():
    rng=np.random.default_rng(71)
    for q in N['single_logs']:
        a,b=q['ends']; root=q.get('root_plate_m'); t=None
        if q.get('colour'): t=np.array([1.30,.62,.36])
        if q['name'].startswith('sand row'): t=STATE[0]*rng.uniform(.9,1.02)
        if 'white' in q['name']: t=STATE[0]*1.12
        e=dict(gap=.05)
        if 'double' in q['name']: e=dict(gap=.35,bend=.2,steep_ok=True); named(rng,(a[0]-1.0,a[2]+1.5),(b[0]-1.2,b[2]-2.),.62,'single north',kinds=['saw'],gap=.35,bend=.2)      # the thinner one beside it
        if 'across the shingle' in q['name']: a,b=(-614.4,0,-401.6),(-622.6,0,-408.8); e=dict(gap=.25,bend=.22,flex=(0,1.2,-1.2,2.4,-2.4,3.6,-3.6,5,-5,7,-7))
        if 'groyne log' in q['name'] or 'long white' in q['name']: e=dict(gap=.25,bend=.2,rocks=True,lift=1.1,air=(.3,.3))
        e.pop('steep_ok',0); named(rng,(a[0],a[2]),(b[0],b[2]),q['diameter_m'],'single north',**e,kinds=['root'] if root else ['saw'] if 'sand' in q['name'] else None,tint=t,sink=.36 if q['name'].startswith('sand row') else None)
    for q in N['driftwood_fields']:
        s0,s1=q['s']; num=int(round(q['logs_per_100m_of_shore']*(s1-s0)/100)); lo,hi=q['length_m']; d0,d1=q['diameter_m']; name=q['name']; ends_=(.35,.13); dev,cross=.14,.125; mix=(.45,.40,.10,.05)
        if 'root plates on about one in four' in q['ends']: ends_=(.2,.25)
        if 'few root plates' in q['ends']: ends_=(.15,.04)
        if name=='Tower Two field': dev,cross=.24,.20; ends_=(.5,.10); lo,hi=4,13; d0,d1=.20,.58; num=int(num*1.15)
        if name=='east of Acadia': dev,cross=.06,.03; ends_=(.62,.03)
        if name in('Tower Beach, west half',): ends_=(.33,.16)
        if 'pile' in name or 'beside' in name: ends_=(.66,.0)
        if name=='below Cecil Green': dev,cross=.08,.05
        ang=shore(dev,cross)
        if 'jam' in name: ang=lambda r:r.uniform(.35,.9)
        if 'west half' in name and 'pile' in name: ang=lambda r:r.uniform(.5,1.05)
        band=None if 'Two' in name or 'pile' in name or 'beside' in name or 'jam' in name else (2.35,.6) if name=='below Cecil Green' else (2.6,.8)
        scatter(name,q['poly'],num,(lo,hi),(d0,d1),ang,rng,kinds=ends_,mix=mix,band=band,lift=1.0 if q['logs_per_100m_of_shore']>=50 else .7,over=.55 if 'jam' in name or 'Two' in name else .42,steep=.38 if name in('below Cecil Green','foot of the bare cliff') else .27)
        if name=='below Cecil Green':      # the loose white heap at the end of the trail, one trunk of fresh wood on it
            e=np.array([330,-1262.]); u,v=np.array([-.79,.615]),np.array([.615,.79]); box=lambda a,b,c,d:[tuple(e+u*p+v*w) for p,w in((a,c),(b,c),(b,d),(a,d))]
            scatter('heap below Cecil Green',box(3.5,17,-8,-1),13,(3.5,9),(.24,.52),shore(.45,.25),rng,kinds=(.3,.2),mix=(.7,.25,.05,.0),lift=1.1); scatter('heap below Cecil Green',box(4,16,1,6),9,(3.5,8),(.22,.5),shore(.3,.2),rng,kinds=(.3,.2),mix=(.7,.25,.05,.0),lift=1.1)
            for g in range(40):
                p=e+u*rng.uniform(5,11)-v*rng.uniform(1.5,5); kp,sx,sr=fit(rng,6.,.34,['saw']); 
                if sh.log(rng,kp,p[0],p[1],along(*p)+rng.normal(.4,.3),sx,sr,field='heap below Cecil Green',lift=1.2,tint=np.array([1.45,.78,.46])) is not None: print('orange trunk',p.round(1)); break
        scatter(name+' poles',q['poly'],int(num*(2.3 if name=='below Cecil Green' else 1.1 if band is not None or 'Two' in name else .5)),(1.6,7),(.08,.2),shore(.3,.2),rng,pole=True,lift=1.0,band=band,steep=.38 if name in('below Cecil Green','foot of the bare cliff') else .27)
    # stretches nobody counted: a thinner belt on the 2 m line
    for s0,s1,per,name in ((0,105,9,'cove'),(260,380,30,'west strip north'),(1320,1500,42,'below the Museum west'),(1500,1650,34,'below the Museum'),(1650,1840,30,'gravel below Cecil Green'),(3010,3190,14,'bay')):
        n=0; want=int(per*(s1-s0)/100); r=np.random.default_rng(int(s0)+900)
        for i in range(want*2):
            pole=i%2==1
            for g in range(50):
                c=onshore(r.uniform(s0,s1)); d=down(*c); c=c-d*r.normal(1.6,1.7); y=float(H(*c))
                if not 1.55<y<4.1 or float(at(STEEP,*c))>.27: continue
                L=r.uniform(1.6,6) if pole else 4+11*r.beta(1.4,2.6); dm=r.uniform(.08,.2) if pole else thick(r,.2,.62); kp,sx,sr=fit(r,L,dm,'pole' if pole else ends(r,.35,.10),c); h=along(*c)+(r.normal(0,.13) if r.random()<.86 else r.uniform(.5,1.4)*r.choice([-1,1]))
                if sh.log(r,kp,c[0],c[1],h,sx,sr,field=name+(' poles' if pole else ''),lift=0 if g<25 else .7,flags=8 if pole and dm<.13 else 0) is not None: n+=1; break
        print(f'{name}: {n} of {want*2}',flush=True)
def S_(x,z): return float(MID[np.hypot(MID[:,0]-x,MID[:,1]-z).argmin(),2])      # place along the shore
def level(s,y):
    """the point of the shore at s whose ground lies y high"""
    c=onshore(s).astype(float)
    for _ in range(12):
        d=down(*c); g=max(float(np.hypot(at(GX,*c),at(GZ,*c))),.03); c=c+d*np.clip((float(H(*c))-y)/g,-2.5,2.5)*.7
    return c
def rowsof(F,a,b,levels,num,length,diam,rng,mix=(.5,.4,.08,.02),gap=(.3,2.4),dev=.05,kinds=(.5,.08),**kw):
    """trunks end to end along height lines between two places of the shore: what the last storm laid down"""
    s0,s1=sorted((S_(*a),S_(*b))); done=0
    for y in levels:
        n=0; s=s0+rng.uniform(0,2)
        while s<s1 and n<num:
            L=rng.uniform(*length); ok=False
            for g in range(16):
                c=level(s+L/2,y+rng.normal(0,.06+.012*g)); h=along(*c)+rng.normal(0,dev*(1+.1*g))+(np.pi if rng.random()<.5 else 0); kp,sx,sr=fit(rng,L*(1-.02*g),rng.uniform(*diam),ends(rng,*kinds),c,h)
                if sh.log(rng,kp,c[0],c[1],h,sx,sr,field=F,tint=hue(rng,c,3,mix),lift=0 if g<11 else .7,**kw) is not None: ok=True; break
            n+=ok; s+=L*(1 if ok else .4)+rng.uniform(*gap)
        done+=n
    print(f'{F}: {done} in {len(levels)} rows',flush=True); return done
def masses():
    """the places that are known for their wood: heaps before the tower, trunks across the groynes, rows along the foot of Acadia"""
    rng=np.random.default_rng(77)
    scatter('Tower Two heap',[(-226,-778),(-215,-764),(-206,-774),(-206,-786),(-196,-790),(-196,-801),(-210,-804),(-221,-792)],64,(4.5,12),(.20,.50),shore(.22,.20),rng,kinds=(.5,.08),mix=(.42,.42,.10,.06),lift=2.0,air=(.30,.32),tries=150,low_=1.0,rocks=True,over=.50)
    for q in N['built']:
        if q.get('type')!='rubble groyne' or 'line' not in q: continue
        name=q['name']; m=dict((('groyne at Trail 4',13),('groyne 2',12),('groyne at tower One',14),('groyne 4',11),('groyne 5',11),('groyne 6',11),('groyne 7',10),('stone scatter at tower Two',7),('viewpoint groyne',6),('anchor groyne',5),('low fan',3),('point stones',4),('pocket groyne',5))).get(name)
        if not m: continue
        a,b=np.array(q['line'][0])[[0,2]],np.array(q['line'][-1])[[0,2]]; T=np.hypot(*(b-a)); u=(b-a)/T; w=np.array([-u[1],u[0]]); n=0; why={}
        for g in range(1800):
            if n>=m: break
            c=a+u*T*rng.uniform(-.35,.62)+w*rng.normal(0,.30*q['width_m']); y=max(float(H(*c)),float(rocktop(c[None])[0]))
            if y<.95: continue
            L=rng.uniform(8,15) if g<900 else rng.uniform(5,10); h=np.arctan2(w[1],w[0])+(rng.normal(0,.30) if rng.random()<.76 else rng.uniform(.6,1.5)*rng.choice([-1,1]))+(np.pi if rng.random()<.5 else 0); kp,sx,sr=fit(rng,L,rng.uniform(.38,.78),ends(rng,.38,.16),c,h)
            if sh.log(rng,kp,c[0],c[1],h,sx,sr,field='on the groynes',rocks=True,lift=.0 if g<500 else 1.5,air=(.30,.30),bend=.2,over=.50 if g<900 else .64,tint=hue(rng,c,y,(.46,.40,.09,.05))) is not None: n+=1
            else: why[sh.why]=why.get(sh.why,0)+1
        print(name,n,'of',m,why,flush=True)
    A=(448,-1366),(520,-1372)
    rowsof('rows at the ships',*A,(.26,),8,(5,10),(.40,.66),rng); rowsof('rows at the ships',*A,(1.25,),9,(5,12),(.42,.72),rng)
    rowsof('rows west of Acadia',(760,-1428),(842,-1432),(1.38,),9,(5.5,11),(.42,.70),rng); rowsof('rows west of Acadia',(760,-1428),(842,-1432),(1.95,),9,(6,12),(.48,.80),rng)
    rowsof('rows at the foot of Acadia',(862,-1432),(934,-1424),(1.42,1.85,2.3),8,(6,13),(.50,.90),rng,dev=.04)
    n=0
    for g in range(1600):      # short pieces far apart on the wide sand
        if n>=34: break
        s=rng.uniform(S_(2214,-1200),S_(2330,-1190)) if n<14 else rng.uniform(S_(1950,-1262),S_(2214,-1200)); c=level(s,rng.uniform(1.7,3.05))
        if any(np.hypot(*(o['p'][12]-c))<6.5 for o in (sh.logs[k] for k in sh.near(c[0]-7,c[1]-7,c[0]+7,c[1]+7))): continue
        L=rng.uniform(2,6); h=along(*c)+(rng.normal(0,.35) if rng.random()<.6 else rng.uniform(-1.6,1.6)); kp,sx,sr=fit(rng,L,rng.uniform(.24,.52),ends(rng,.45,.0),c,h); n+=sh.log(rng,kp,c[0],c[1],h,sx,sr,field='short logs on the sand',tint=hue(rng,c,3,(.55,.38,.07,0))) is not None
    print('short logs',n,flush=True)
def group(rng,F,c,num,lo,hi,cols,spread=1.6,water=False,**kw):
    """a few stones that lie together: one large, others against it"""
    n=0
    for i in range(num*12):
        if n>=num: break
        s=hi*rng.uniform(.75,1) if n==0 else lo+(hi-lo)*rng.beta(1,2.6); q=np.asarray(c)+rng.normal(0,spread*(.25+.10*n),2); p=int(rng.integers(16,23)) if rng.random()<.75 else int(rng.integers(28,32)); tall=s*rng.uniform(.5,.78); sink=rng.uniform(.18,.42); g=float(H(*q))
        if water and g<0: tall=max(tall,(rng.uniform(.05,.40)-g)/(1-sink)); s=max(s,tall*1.25)
        if s>1.9: continue
        col=cols[rng.integers(len(cols))]; t=tone(col,p,rng,.8) if p<24 else np.clip((np.array([int(col[i:i+2],16) for i in(1,3,5)])/255/.66)**2.2,.15,1.7); n+=boulder(sh,rng,q[0],q[1],(s,s*rng.uniform(.68,.95),tall),sink,p,t,F,trail=.9,solid=s>.4,**kw)
    return n
CREEK=np.array([(1702.6,-1288.6),(1702.2,-1296),(1702.7,-1300),(1703.8,-1308),(1706.9,-1315),(1711.9,-1322),(1717.5,-1326.7),(1723,-1332.4),(1727.8,-1339.3),(1729.7,-1346.8)])      # middle of the water, 2.5 m wide (gate/heights6.md)
def creek():
    """pale stones and short logs on both banks of the creek at Spanish Banks, broken rock below the bridge; the bed stays open to walk in"""
    last_row()
    rng=np.random.default_rng(88); d=np.r_[0,np.cumsum(np.hypot(*np.diff(CREEK,axis=0).T))]; t=np.arange(0,d[-1],.25); C_=np.stack([np.interp(t,d,CREEK[:,k]) for k in(0,1)],1); C_=gaussian_filter(C_,(6,0),mode='nearest'); u=np.gradient(C_,axis=0); u/=np.hypot(*u.T)[:,None]; w=np.stack([-u[:,1],u[:,0]],1)
    from scipy.spatial import cKDTree
    line=cKDTree(C_); mid=lambda c:float(line.query(np.asarray(c))[0]); PALE_=('#b5b1a8','#c2beb4','#cfcac0','#a9a79f','#b8b3a6','#8f9492','#9d9a92'); gap=[(.45,.50),(.78,.83)]      # two places where one walks down and through
    laid=[]
    for side in(-1,1):
        n=0; m=0; wet=0
        for g in range(2600):      # logs first: stones lie against them
            if m>=16: break
            i=int(rng.integers(14,len(C_)-1)); f=i/len(C_)
            if any(a-.02<f<b+.02 for a,b in gap): continue
            dip=wet<4 and rng.random()<.3; down_=rng.random()<.55; L=rng.uniform(2.4,4.6) if dip else rng.uniform(2,4.5) if rng.random()<.55 else rng.uniform(4.5,8); a=rng.uniform(1.9,3.) if dip else rng.uniform(1.8,7.5); c=C_[i]+w[i]*side*a+rng.normal(0,.2,2)
            h=np.arctan2(*w[i][::-1])+rng.normal(0,.35) if dip else np.arctan2(*u[i][::-1])+(rng.normal(0,.22) if down_ else rng.uniform(.6,1.3)*rng.choice([-1,1])); kp,sx,sr=fit(rng,L,rng.uniform(.22,.40) if L<4.5 else rng.uniform(.30,.55),ends(rng,.35,.08),c,h)
            if sh.log(rng,kp,c[0],c[1],h,sx,sr,field='creek banks',lift=0 if g<1300 else .8,bend=.24,tilt=.5 if dip else .32,tint=hue(rng,c,3,(.52,.38,.08,.02)),rocks=True,over=.45) is not None: m+=1; wet+=dip
        for g in range(16000):
            if n>=185: break
            i=int(rng.integers(8,len(C_))); f=i/len(C_); s=.24+.80*rng.beta(1.1,2.2)*(1 if g<5000 else .55); a=1.15+3.9*rng.beta(.9,2.3); c=C_[i]+w[i]*side*a; tall=s*rng.uniform(.5,.75); sink=rng.uniform(.18,.42); e=mid(c)-s/2
            if e<.62 and tall*(1-sink)>.27 or s>.36 and any(a_<f<b for a_,b in gap): continue
            if any((c[0]-u_)**2+(c[1]-v_)**2<(.40*(s+w_))**2 for u_,v_,w_ in laid): continue      # side by side, not in each other
            col=PALE_[rng.integers(len(PALE_))]; p=int(rng.integers(16,23)); ok=boulder(sh,rng,c[0],c[1],(s,s*rng.uniform(.68,.95),tall),sink,p,tone(col,p,rng,.95),'creek stones',trail=1.0,solid=s>.42); n+=ok
            if ok: laid.append((c[0],c[1],s))
        print('creek bank',side,'logs',m,'of them into the water',wet,'stones',n,flush=True)
    n=0
    for g in range(3000):      # broken rock below the bridge
        if n>=46: break
        c=np.array([rng.uniform(1696.8,1708.6),rng.uniform(-1291.4,-1286.9)]); s=.3+.5*rng.beta(1.2,1.8); tall=s*rng.uniform(.6,.85); sink=rng.uniform(.2,.4)
        if mid(c)-s/2<.62 and (tall*(1-sink)>.27 or c[1]>-1288.4): continue
        n+=boulder(sh,rng,c[0],c[1],(s,s*rng.uniform(.7,.95),tall),sink,int(rng.integers(28,32)),np.array([1.,1.,1.])*rng.uniform(.9,1.2),'rock below the bridge',trail=.6,solid=s>.42)
    m=0
    for g in range(400):      # cobbles between them
        if m>=70: break
        i=int(rng.integers(10,len(C_))); a=rng.uniform(.9,5.2)*rng.choice([-1,1]); c=C_[i]+w[i]*a
        if at(INSIDE,*c)<.5: continue
        q=rng.uniform(.55,1.); sh.row(int(rng.integers(32,36)),(c[0],float(H(*c))-.014*q,c[1]),turn(rng.uniform(0,6.28),slope(*c)),(q,q,q),np.array([1.08,1.06,1.02])*rng.uniform(.9,1.2),0,r=.4,kind='small',field='creek cobbles'); m+=1
    print('rock below the bridge',n,'patches of cobbles',m,flush=True)
SEA=('#8a8a82','#6f7472','#7d7568','#565c62','#9a988e')
def stones():
    rng=np.random.default_rng(81); q=W['driftwood']; b=[k for k in W['boulders'] if k['id']=='runnel_boulder'][0]; boulder(sh,rng,*b['at'],b['size'],.12,23,(.62,.62,.55),'boulder',trail=0)
    root=np.array([k for k in W['boulders'] if k['id']=='root_stones'][0]['along'],float); n=0
    for _ in range(3000):
        if n>=150: break
        t=rng.uniform(0,3); i=min(int(t),2); c=root[i]*(1-t+i)+root[i+1]*(t-i); d=root[i+1]-root[i]; d/=np.hypot(*d); c=c+np.array([-d[1],d[0]])*rng.normal(0,3.4); s=.45+1.6*rng.beta(1.2,2.4)
        n+=boulder(sh,rng,c[0],c[1],(s,s*rng.uniform(.65,.95),s*rng.uniform(.5,.8)),rng.uniform(.3,.6),tint=np.array([.86,.86,.82]),field='root stones',rubble=rng.random()<.8)
    for k in N['boulders']:
        x,_,z=k['pos']; a=k['size_m']; angular='angular' in k.get('note','') or 'square' in k.get('note','') or 'slab' in k['name']; p=int(rng.integers(24,32) if angular else rng.integers(16,23)); boulder(sh,rng,x,z,a,.18,p,tone(k['colour'],p,rng),'single stones',trail=0)
    for k in N['boulder_fields']:
        if 'line' not in k: continue
        a,b=np.array(k['line'],float); L=np.hypot(*(b-a)); u=(b-a)/L; m=k.get('count') or int(k['cover']*L*k['width_m']/.10); lo,hi=k['size_m']; n=0; hues=k['colour']+(['#4a5058','#565c5e','#7a6a5c','#a29d92'] if 'bare cliff' in k['name'] else [])
        for _ in range(m*25):
            if n>=m: break
            c=a+u*rng.uniform(-1,L+1)+np.array([-u[1],u[0]])*rng.normal(0,k['width_m']*.36); s=lo+(hi-lo)*rng.beta(1.1,2.8); col=hues[rng.integers(len(hues))]; p=int(rng.integers(16,23)); n+=boulder(sh,rng,c[0],c[1],(s,s*rng.uniform(.7,.95),s*rng.uniform(.5,.75)),rng.uniform(.15,.45),p,tone(col,p,rng),k['name'],trail=.8,solid=s>.4)
        print(k['name'],n,'of',m,flush=True)
    r=np.random.default_rng(86); n=0
    for g in range(2600):      # clay and rock that fell out of the great cliff, lying where the sand cones end
        if n>=150: break
        z=r.uniform(58,204); x0=-747.+r.normal(0,1.2); c=np.array([x0+r.exponential(3.2)*r.choice([-.5,1]),z]); y=float(H(*c))
        if not 2.2<y<7.5 or fbm(np.array([[z*.11,3.,0]]),7,2)[0]<-.12 and r.random()<.8: continue
        s=.16+1.15*r.beta(1.,4.6); col=np.array([(.98,.93,.84),(.80,.77,.72),(.62,.60,.58),(1.05,.98,.88)][r.integers(4)]); n+=boulder(sh,r,c[0],c[1],(s,s*r.uniform(.6,.95),s*r.uniform(.45,.8)),r.uniform(.2,.5),int(r.integers(24,32)),col,'fallen from the cliff',trail=.8,solid=s>.5)
    print('fallen from the cliff',n,flush=True)
    r=np.random.default_rng(85); n=0
    for i in range(60):      # by the big boulder of Tower Beach
        if n>=38: break
        c=np.array([-672.,-250.])+r.uniform(3.5,28)*np.array([np.cos(a:=r.uniform(2.3,4.9)),np.sin(a)])
        if -1.1<float(H(*c))<1.2: n+=group(r,'groups by the boulder',c,int(r.integers(3,8)),.3,1.2,SEA,water=True)
    m=0
    for i in range(80):      # Acadia, in groups between the water and the logs
        if m>=70: break
        c=level(r.uniform(S_(846,-1434),S_(960,-1414)),r.uniform(.15,1.35)); m+=group(r,'groups at Acadia',c,int(r.integers(3,9)),.35,1.2,SEA)
    print('groups by the boulder',n,'at Acadia',m,flush=True)
def shallows():
    """stones of the low tide that stand out of the page's water: Tower Beach and the strip west of it"""
    rng=np.random.default_rng(83); n=0; col=('#8a7658','#5f5442','#75644f','#7f7a6c')
    for (x0,x1,z0,z1),m in (((-760,-600,-420,-120),260),((-600,-330,-660,-420),120),((-330,-60,-880,-640),80),((190,420,-1330,-1190),50)):
        X=rng.uniform((x0,z0),(x1,z1),(120000,2)); y=H(*X.T); k=(y>-1.15)&(y<.45)&(at(INSIDE,*X.T)>.5); X=X[k]; y=y[k]; f=fbm(np.stack([X[:,0]*.045,X[:,1]*.045,y*2],-1),84,3); keep=f>.0; X=X[keep]; y=y[keep]; c=0
        for (x,z),g in zip(X,y):
            if c>=m: break
            sink=rng.uniform(.12,.35)
            if g<.02:      # from the bed to a hand or two above the water
                h=(rng.uniform(.04,.42)*(1.5 if rng.random()<.12 else 1)-g)/(1-sink)
                if rng.random()>1.25-h*.75: continue
            else: h=.16+.5*rng.beta(1.2,3)
            s=h*rng.uniform(1.35,2.1); p=23 if rng.random()<.4 else int(rng.integers(16,23)); c+=boulder(sh,rng,x,z,(s,s*rng.uniform(.65,.95),h),sink,p,np.array([.66,.64,.56]) if p==23 else tone(col[rng.integers(4)],p,rng,.9),'stones in the shallows',trail=.8,solid=s>.4)
        n+=c
    print('shallows',n,flush=True)
def seaside(x,z): return at(INSIDE,x,z)>.5
def small():
    rng=np.random.default_rng(91); up=np.array([0,1.,0])
    zone=[(np.array(k['poly']),k['kind']) for k in N['zones']]+[(np.array(k['polygon']),k['kind']) for k in W['zones'] if 'polygon' in k]
    stony=[p for p,k in zone if any(w in k for w in('cobble','shingle','gravel'))]; sandy=[p for p,k in zone if any(w in k for w in('sand','shingle','cobble','gravel'))]
    def put(part,x,z,yaw,scale,tint,field,flags=0,drop=.0,trail=.0):
        P=np.array([[x,z]])
        if at(INSIDE,x,z)<.5 or (trail and way(x,z)<trail): return False
        for a,b,q in SOLID:
            if np.hypot(x-a,z-b)<q: return False
        sh.row(part,(x,float(H(x,z))-drop,z),turn(yaw,slope(x,z)),(scale[0],scale[1],scale[2]) if np.ndim(scale) else (scale,)*3,tint,flags,r=.4,kind='small',field=field); return True
    def line(level,wob,gap,field,parts,rise,seed,keep,box=None):
        '''things along a height line: walk over cells of the grid, move each point onto the line, keep a distance'''
        r=np.random.default_rng(seed); M=(np.abs(G-level)<.30)&(INSIDE>.5); K=np.zeros(G.shape,bool)
        for p in sandy:
            x0,z0=np.floor(p.min(0)).astype(int)-1; x1,z1=np.ceil(p.max(0)).astype(int)+1; X,Z=np.meshgrid(np.arange(x0,x1),np.arange(z0,z1)); K[z0+1536:z1+1536,x0+1280:x1+1280]|=inpoly(p,X,Z)
        j,i=np.nonzero(M&K); o=r.permutation(len(j)); i,j=i[o],j[o]; x=i-1280+r.uniform(0,1,len(i)); z=j-1536+r.uniform(0,1,len(i))
        if box: k=(x>box[0])&(x<box[1])&(z>box[2])&(z<box[3]); x,z=x[k],z[k]
        k=fbm(np.stack([x*.055,z*.055,np.full(len(x),level*3)],-1),8,2)>=keep; x,z=x[k],z[k]; goal=level+wob*fbm(np.stack([x*.11,z*.11,np.full(len(x),level)],-1),5,2)+r.normal(0,.025,len(x))
        for _ in range(4): gx,gz=at(GXF,x,z),at(GZF,x,z); g=np.maximum(gx*gx+gz*gz,.0009); e=goal-H(x,z); x=x+gx*e/g*.8; z=z+gz*e/g*.8
        k=(np.abs(H(x,z)-goal)<.03)&(np.hypot(gx,gz)>.03); cell={}; n=0; turn_=np.arctan2(gx,-gz)
        for x,z,t in zip(x[k],z[k],turn_[k]):
            c=(int(x//gap),int(z//gap)); m=gap*r.uniform(.6,1)
            if any((x-a)**2+(z-b)**2<m*m for u in(-1,0,1) for v in(-1,0,1) for a,b in cell.get((c[0]+u,c[1]+v),())): continue
            cell.setdefault(c,[]).append((x,z)); p=int(r.choice(parts)); yaw=t+r.normal(0,.22)+(np.pi if r.random()<.5 else 0); q=r.uniform(.6,1.15)
            n+=put(p,x,z,yaw,(q*r.uniform(.8,1.3),q,q*r.uniform(.7,1.1)),rise(r),field)
        print(field,n,flush=True)
    line(1.42,.16,1.15,'wrack fresh',[36,37,37,38,38,39,46],lambda r:np.array([1.,1.,.95])*r.uniform(.75,1.2),1,-.10)
    line(2.05,.14,1.7,'wrack old',[37,38,40,41,42,43,46,46],lambda r:np.array([1.12,1.04,.92])*r.uniform(.8,1.15),2,-.02)
    for y,w,e in((.38,.16,3.2),(.66,.18,2.6),(.98,.14,2.3)): line(y,w,e,'weed on the wet sand',[36,37,38,38,39,37],lambda r:np.array([.94,.98,.92])*r.uniform(.7,1.1),int(y*100),-.4,(-720,-560,640,860))
    # sticks and bark swept against the trunks, on the side of the sea or in the corner of two
    n=0
    for k,o in enumerate(sh.logs):
        if o['r'].max()<.15: continue
        close=min(np.hypot(o['p'][12,0]-a,o['p'][12,1]-b) for a,b,_ in POSES)<38
        for _ in range(9 if close else 3):
            if rng.random()>(.62 if close else .42): continue
            e=rng.integers(2,23); d=o['p'][-1]-o['p'][0]; d=d/np.hypot(*d); w=np.array([-d[1],d[0]])*rng.choice([-1,1]); c=o['p'][e]+w*(o['r'][e]+rng.uniform(.05,.35)); p=int(rng.choice([40,41,42,43,46,46,46,46])); q=rng.uniform(.55,1.05)*(.75 if close else 1); n+=put(p,c[0],c[1],np.arctan2(d[1],d[0])+rng.normal(0,.15),(q,q,q*.8),np.array([.90,.82,.73])*rng.uniform(.68,1.12),'heaps at trunks',0,0,1.)
    print('heaps',n)
    # stones that stand out of the shingle, and a few on the sand below y 1.6
    n=0
    for p in stony:
        A=area(p); lo,hi=p.min(0),p.max(0); m=int(A/6); c=rng.uniform(lo,hi,(int(m*3*np.prod(hi-lo)/max(A,1))+20,2)); c=c[inpoly(p,*c.T)][:m]; y=H(*c.T); c=c[(y>-.35)&(y<3.6)]; c=c[fbm(np.stack([c[:,0]*.09,c[:,1]*.09,c[:,0]*0],-1),92,3)>-.02]
        for x,z in c: q=rng.uniform(.5,1.05); n+=put(int(rng.integers(32,36)),x,z,rng.uniform(0,6.28),q,np.array([1,.98,.95])*rng.uniform(.80,1.12),'cobbles',0,.014*q,.9)
    print('cobble patches',n)
    n=0
    x,z=rng.uniform(-690,2300,60000),rng.uniform(-1440,760,60000); y=H(x,z); k=(y>.25)&(y<2)&(at(INSIDE,x,z)>.5); x,z=x[k],z[k]; k=np.any([inpoly(p,x,z) for p in sandy],0)
    for x,z in zip(x[k][:520],z[k][:520]):
        n+=put(int(rng.choice([44,45,45,47,47,46])),x,z,rng.uniform(0,6.28),rng.uniform(.8,1.3),np.ones(3)*rng.uniform(.85,1.1),'shells')
    print('shells',n)

# ------------------------------------------------------------------ out
def save():
    R=sh.rows; n=len(R); part=np.array([r['part'] for r in R]); p=np.array([r['p'] for r in R]); q=quat(np.array([r['M'] for r in R])); s=np.array([r['s'] for r in R]).clip(.021,5.08); tint=np.array([r['tint'] for r in R]).clip(.05,1.98); flags=np.array([r['flags'] for r in R])
    light=np.tile(np.array([225]+[70]*9),(n,1))
    f=C+'/out/light.npz'
    if LIGHT:
        occluders(); P=[];Nn=[];own=[]
        for i,r in enumerate(R):
            if r['kind']=='log': k=[3,9,15,21]; pts=r['pts'][k]; rad=r['rad'][k]; side=np.array([[-np.sin(1),0,np.cos(1)]]); d=np.array([r['b'][0]-r['a'][0],0,r['b'][1]-r['a'][1]]); o=unit(np.array([-d[2],0,d[0]])); dirs=[unit(np.array([0,1.,0])+o*w) for w in(-1.1,.35,1.1,-.35)]
            elif r['kind']=='boulder': pts=np.repeat(r['pts'],4,0); rad=np.repeat(r['rad'],4); dirs=[unit(np.array([np.cos(a),1.1,np.sin(a)])) for a in(.4,1.97,3.54,5.11)]
            else: pts=np.array([[r['p'][0],r['p'][1]+.06,r['p'][2]]]); rad=np.array([.02]); dirs=[np.array([0,1.,0])]
            for u,e,d in zip(pts,rad,dirs): P.append(u+d*(e+.07)); Nn.append(d); own.append(i)
        np.savez(C+'/out/points.npz',p=np.array(P,'f4'),n=np.array(Nn,'f4')); subprocess.run([sys.executable,S+'/shore/web/tools/shore/ground/trace.py',C+'/out/points.npz',f],check=True); l=np.load(f)['light'].astype(float); own=np.array(own); w=np.bincount(own,minlength=n)
        sky=lambda b:.08+.92*b/255; bo=lambda b:.25*(b/255)**2; light=np.zeros((n,10)); light[:,0]=(np.bincount(own,sky(l[:,0]),n)/w-.08)/.92*255
        for k in range(1,10): light[:,k]=255*np.sqrt(np.bincount(own,bo(l[:,k]),n)/w/.25)
        light=np.round(light).clip(0,255).astype(np.uint8); dead=(light[:,1:]==0).all(1)      # its points lie in a stone: the light of the next piece
        if dead.any(): from scipy.spatial import cKDTree; light[dead]=light[~dead][cKDTree(p[~dead]).query(p[dead])[1]]; print('rows with no light',int(dead.sum()),'took that of the next piece')
        np.savez(C+'/out/rowlight.npz',light=light,p=p)
    elif os.path.exists(C+'/out/rowlight.npz'):
        from scipy.spatial import cKDTree
        o=np.load(C+'/out/rowlight.npz'); k=(o['light'][:,1:]>0).any(1); e,i=cKDTree(o['p'][k]).query(p); light=np.where((e<3)[:,None],o['light'][k][i],light)
    size=codec.write_rows(OUT+'/rows.bin',x=p[:,0],y=p[:,1],z=p[:,2],quaternion=q,scale=s,part=part,tint=tint,flags=flags,light=light)
    walk=[]
    for r in R:
        if r['kind']=='log' and r['r']>(.10 if r['part'] not in range(10,16) else .125):
            a=r['pts']
            for u,v in ((1,12),(12,23)) if np.hypot(*(a[1]-a[23])[[0,2]])>7 else ((1,23),): walk.append(dict(type=1,floor=0,a=tuple(a[u]),b=tuple(a[v]),r=float(np.mean(r['rad'][u:v+1])*.96)))
        if r['kind']=='boulder':
            top=float(r['pts'][0][1]+r['rad'][0]*.35)
            if r['r']>.2 and top-float(H(r['p'][0],r['p'][2]))>.12: walk.append(dict(type=0,floor=2,a=(r['p'][0],float(H(r['p'][0],r['p'][2]))-.1,r['p'][2]),b=(0,top,0),r=min(5,r['r']*.8)))
    walk=no_traps(walk); w=codec.write_walk(OUT+'/walk.bin',walk)
    np.savez(C+'/out/rows.npz',part=part,p=p,q=q,s=s,tint=tint,a=np.array([r['a'] for r in R]),b=np.array([r['b'] for r in R]),r=np.array([r['r'] for r in R]),lift=np.array([r['lift'] for r in R]))
    print('rows',n,'logs',int(((part<10)|(part>47)).sum()),'poles',int(((part>9)&(part<16)).sum()),'rows.bin',size,'walk',len(walk),w); print(sh.stats)
def no_traps(walk,cell=.15,foot=.27,step=.36):
    """One can jump down from a log, so no pocket between logs may be closed: the thinnest of its walls lets one through."""
    from scipy.ndimage import label,binary_dilation
    T=64.; mid=np.array([[(t['a'][0]+(t['b'][0] if t['type']==1 else t['a'][0]))/2,(t['a'][2]+(t['b'][2] if t['type']==1 else t['a'][2]))/2] for t in walk]); drop=set(); tiles={(int(x//T),int(z//T)) for x,z in mid}; out=0
    for i,j in sorted(tiles):
        x0,z0=i*T-12,j*T-12; n=int((T+24)/cell); near=[k for k in np.flatnonzero((np.abs(mid-[(i+.5)*T,(j+.5)*T])<T/2+20).all(1))]
        for _ in range(6):
            own=np.full((n,n),-1,int); thin=np.full((n,n),99.)
            for k in near:
                if k in drop: continue
                t=walk[k]; a=np.array([t['a'][0],t['a'][2]]); b=np.array([t['b'][0],t['b'][2]]) if t['type']==1 else a; r=t['r']+foot; u0=max(int((min(a[0],b[0])-r-x0)/cell),0); u1=min(int((max(a[0],b[0])+r-x0)/cell)+2,n); v0=max(int((min(a[1],b[1])-r-z0)/cell),0); v1=min(int((max(a[1],b[1])+r-z0)/cell)+2,n)
                if u0>=u1 or v0>=v1: continue
                X,Z=np.meshgrid(x0+(np.arange(u0,u1)+.5)*cell,z0+(np.arange(v0,v1)+.5)*cell); d=b-a; f=np.clip(((X-a[0])*d[0]+(Z-a[1])*d[1])/max(d@d,1e-9),0,1); e=np.hypot(X-a[0]-f*d[0],Z-a[1]-f*d[1]); top=(t['a'][1]+(t['b'][1]-t['a'][1])*f+t['r']) if t['type']==1 else t['b'][1]
                m=(e<r)&(top>H(X,Z)+step); m&=t['r']<thin[v0:v1,u0:u1]; own[v0:v1,u0:u1][m]=k; thin[v0:v1,u0:u1][m]=t['r']
            lab,c=label(own<0); 
            if c<2: break
            size=np.bincount(lab.ravel()); edge=set(np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]])); bad=[q for q in range(1,c+1) if size[q]*cell**2>.12 and size[q]*cell**2<40 and q not in edge]
            if not bad: break
            for q in bad:
                ring=binary_dilation(lab==q,iterations=2)&(lab!=q); w=np.unique(own[ring]); w=w[w>=0]
                if len(w): k=min(w,key=lambda k:walk[k]['r']); drop.add(int(k)); out+=1
    print('walls opened for pockets',len(drop)); return [t for k,t in enumerate(walk) if k not in drop]
def occluders():
    X=[];T=[];n=0; a=np.arange(6)/6*2*np.pi
    for r in sh.rows:
        if r['kind']=='log' and r['r']>.07:
            k=[0,6,12,18,24]; c=r['pts'][k]; e=r['rad'][k]*.93; d=c[-1]-c[0]; o=unit(np.array([-d[2],0,d[0]])); ring=c[:,None]+(np.cos(a)[None,:,None]*np.array([0,1.,0])+np.sin(a)[None,:,None]*o)*e[:,None,None]; X.append(ring.reshape(-1,3)); m=np.arange(4)[:,None]*6; j=np.arange(6)[None]; h=(j+1)%6; q=np.stack([m+j,m+h,m+6+j],-1).reshape(-1,3); u=np.stack([m+h,m+6+h,m+6+j],-1).reshape(-1,3); cap=np.array([(0,1,2),(0,2,3),(0,3,4),(0,4,5)]); t=np.concatenate([q,u,cap,cap+24]); T.append(t+n); n+=30
        if r['kind']=='boulder':
            c=r['pts'][0]; e=r['rad'][0]*.85; X.append(c+np.array([[1,0,0],[0,0,1],[-1,0,0],[0,0,-1],[0,.8,0],[0,-1,0]])*e); T.append(np.array([(0,1,4),(1,2,4),(2,3,4),(3,0,4),(1,0,5),(2,1,5),(3,2,5),(0,3,5)])+n); n+=6
    np.savez(S+'/shore/occ/c.tmp.npz',xyz=np.concatenate(X).astype('f4'),tri=np.concatenate(T).astype('i4'),rgb=np.array([132,122,110],np.uint8)); os.replace(S+'/shore/occ/c.tmp.npz',S+'/shore/occ/c.npz'); print('occluders',sum(len(t) for t in T))
# Trunks on the beach may be stepped on and walked round. Where walk.mjs still stops at one that rests high on others, its place stands here and it is left out.
SHUT=[(888.8,-1427.6)]
def openway():
    for x,z in SHUT:
        near=[(np.hypot(r['p'][0]-x,r['p'][2]-z),n) for n,r in enumerate(sh.rows) if r['kind']=='log' and r['lift']>.3]; d,n=min(near)
        if d>.6: print('  nothing in the way at',x,z); continue
        r=sh.rows.pop(n); print('  left out, it shut the way: part',r['part'],np.round(r['p'],1).tolist(),'lift',round(float(r['lift']),2),r['field'])
        for o in sh.rows:
            if o['kind']=='log' and o['lift']>.12 and (np.linalg.norm(o['pts'][:,None]-r['pts'][None],axis=2)-o['rad'][:,None]-r['rad'][None]).min()<.06: print('  LOOK: it carried',o['part'],np.round(o['p'],1).tolist(),'lift',round(float(o['lift']),2))
if __name__=='__main__':
    import pickle; keep=C+'/out/rows.pkl'
    if '--again' in sys.argv: sh.rows,sh.stats=pickle.load(open(keep,'rb')); save(); sys.exit()
    STAGES=[('west',west)]+([] if ONLY=='trail6' else [('north',north),('masses',masses),('creek',creek),('stones',stones),('shallows',shallows)]); start=sys.argv[sys.argv.index('--from')+1] if '--from' in sys.argv else 'west'; names=[n for n,_ in STAGES]
    first=names.index(start) if start in names else len(names)
    if first: sh.__dict__.update(pickle.load(open(f'{C}/out/stage-{names[first-1]}.pkl','rb')))      # --from masses: keep what the stages before it laid down
    for n,f in STAGES[first:]:
        f(); pickle.dump(sh.__dict__,open(f'{C}/out/stage-{n}.pkl','wb')) if not ONLY else None
    if '--nosmall' not in sys.argv: small()
    if ONLY!='trail6': openway()
    if ONLY!='trail6': pickle.dump((sh.rows,sh.stats),open(keep,'wb'))
    save()
