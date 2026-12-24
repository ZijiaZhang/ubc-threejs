"""Shared readers: old ground cells, 1 m Lambert survey, GIS shapes. Web metres: x east, z south, y up."""
import gzip,json,math,os,struct,sys,time
for _q in('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ.setdefault(_q,'2')
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
# Work folders: SHORE (default: the folder that holds the working copy), PROJECT with public/ground and public/trees (default: this copy, or the one its node_modules belongs to), CAMPUS (default: the Blender project beside it).
WEB=HERE.parents[2] if (HERE.parents[2]/'src').exists() else HERE.parents[1]/'web'
SHORE=Path(os.environ.get('SHORE',WEB.parent)); STUDY=SHORE.parent/'edge/beach/ground'; A_=SHORE/'a'
P=Path(os.environ['PROJECT']) if 'PROJECT' in os.environ else WEB if (WEB/'public/ground/cells').exists() else Path(os.path.realpath(WEB/'node_modules')).parent
R=Path(os.environ.get('CAMPUS',P.parent/'ubc-blender/UBC_Campus'))/'References'
E0,N0=481536.,5457152.
T0=time.perf_counter()
def log(*a): print(f'{time.perf_counter()-T0:6.1f}s',*a,flush=True)
def planes(buf,off,n,w=4):
    c=np.frombuffer(buf,'u1',n*w,off).reshape(w,n); v=c[-1].astype('u4')
    for q in c[-2::-1]: v=(v<<np.uint32(8))|q
    return v
def cell(name):
    """xyz f4, faces i4, ns i1, finish u1 (n,2), paint triangle count, sources or None. Same order as src/terrain-codec.js."""
    b=gzip.decompress((P/'public/ground/cells'/(name+'.bin')).read_bytes())
    n,count,paint,used=struct.unpack_from('<4I',b)
    xyz=np.stack([np.bitwise_xor.accumulate(planes(b,16+4*n*i,n)).view('f4') for i in range(3)],1)
    ns=np.frombuffer(b,'i1',3*n,16+12*n).reshape(-1,3); s=16+15*n
    fin=np.stack([np.frombuffer(b,'u1',n,s),np.frombuffer(b,'u1',n,s+n)],1); s=16+17*n
    tags=np.frombuffer(b,'u1',count,s); ref=np.arange(count)-tags
    while True:
        q=ref[ref]
        if (q==ref).all(): break
        ref=q
    w=planes(b,s+count,used); d=((w>>np.uint32(1)).view('i4'))^-((w&np.uint32(1)).view('i4'))
    idx=np.zeros(count,'i4'); idx[tags==0]=np.cumsum(d,dtype='i4'); f=idx[ref].reshape(-1,3)
    at=s+count+4*used; src=None
    if at<len(b):
        q=np.frombuffer(b,'u1',len(b)-at,at); end=np.flatnonzero(q<128); v=[];p=0
        st=np.r_[0,end[:-1]+1]; L=end-st; val=np.zeros(len(end),'i8')
        for k in range(L.max()+1):
            m=L>=k; val[m]+=(q[st[m]+k].astype('i8')&127)<<(7*k)
        src=np.cumsum(val)
    return xyz,f,ns,fin,paint//3,src
def cells():
    for key,parts in json.loads((P/'public/ground/cells/index.json').read_bytes()):
        for k,p in enumerate(parts): yield f'{key}.{k}',p
# UTM 10N -> geographic -> EPSG:3979 (GRS80, lat1 49, lat2 77, lat0 49, lon0 -95). NAD83(CSRS) and WGS84 taken as equal, like GDAL did for dem.tif.
A=6378137.;F=1/298.257222101;E2=F*(2-F);e=math.sqrt(E2)
def geo(E,N):
    k=.9996;ep=E2/(1-E2);M=N/k;mu=M/(A*(1-E2/4-3*E2**2/64-5*E2**3/256));e1=(1-math.sqrt(1-E2))/(1+math.sqrt(1-E2))
    p=mu+(3*e1/2-27*e1**3/32)*np.sin(2*mu)+(21*e1**2/16-55*e1**4/32)*np.sin(4*mu)+151*e1**3/96*np.sin(6*mu)+1097*e1**4/512*np.sin(8*mu)
    C=ep*np.cos(p)**2;T=np.tan(p)**2;n=A/np.sqrt(1-E2*np.sin(p)**2);r=A*(1-E2)/(1-E2*np.sin(p)**2)**1.5;D=(E-500000)/(n*k)
    la=p-n*np.tan(p)/r*(D**2/2-(5+3*T+10*C-4*C**2-9*ep)*D**4/24+(61+90*T+298*C+45*T**2-252*ep-3*C**2)*D**6/720)
    lo=math.radians(-123)+(D-(1+2*T+C)*D**3/6+(5-2*C+28*T-3*C**2+8*ep+24*T**2)*D**5/120)/np.cos(p)
    return lo,la
def lcc(lo,la):
    t=lambda p:np.tan(np.pi/4-p/2)/((1-e*np.sin(p))/(1+e*np.sin(p)))**(e/2); m=lambda p:np.cos(p)/np.sqrt(1-E2*np.sin(p)**2)
    a,b,c=map(math.radians,(49,77,49)); n=(math.log(m(a))-math.log(m(b)))/(math.log(t(a))-math.log(t(b))); f=m(a)/(n*t(a)**n)
    r=A*f*t(la)**n; r0=A*f*t(c)**n; th=n*(lo-math.radians(-95)); return r*np.sin(th),r0-r*np.cos(th)
SHIFT=(1.12,.60) # GDAL moved NAD83(CSRS) to WGS84 when dem.tif was made: fitted to 5 cm rms (t1.py)
_s={}
def raster(name):
    if name not in _s:
        from PIL import Image; Image.MAX_IMAGE_PIXELS=None
        im=Image.open(R/'Terrain'/name); t=im.tag_v2; _s[name]=(np.array(im),t[33550],t[33922])
    return _s[name]
def native(x,z,name='2_3-mosaic-1m-dtm-crop.tif',order=1):
    """Survey height at web x,z straight from the 1 m Lambert raster. NaN without data."""
    a,sc,tp=raster(name); X,Y=lcc(*geo(E0+np.asarray(x,"f8")+SHIFT[0],N0-np.asarray(z,"f8")-SHIFT[1]))
    u=(X-tp[3])/sc[0]-.5; v=(tp[4]-Y)/sc[1]-.5; i=np.floor(u).astype(int); j=np.floor(v).astype(int); s,t=u-i,v-j
    ok=(i>=0)&(j>=0)&(i<a.shape[1]-1)&(j<a.shape[0]-1); i,j=np.where(ok,i,0),np.where(ok,j,0)
    g=lambda di,dj:a[j+dj,i+di].astype('f8')
    q=np.stack([g(0,0),g(1,0),g(0,1),g(1,1)]); w=np.stack([(1-s)*(1-t),s*(1-t),(1-s)*t,s*t])
    good=(q>-1000).all(0)&ok; return np.where(good,(q*w).sum(0),np.nan)
def dem2(x,z,name='dem.tif'):
    a,sc,tp=raster(name); u=(E0+x-tp[3])/sc[0]-.5; v=(tp[4]-(N0-z))/sc[1]-.5; i=np.floor(u).astype(int); j=np.floor(v).astype(int); s,t=u-i,v-j
    q=np.stack([a[j,i],a[j,i+1],a[j+1,i],a[j+1,i+1]]).astype('f8'); w=np.stack([(1-s)*(1-t),s*(1-t),(1-s)*t,s*t]); return np.where((q>-1000).all(0),(q*w).sum(0),np.nan)
