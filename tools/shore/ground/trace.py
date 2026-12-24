"""Light for anything on the shore: sky access and bounce light (day, evening, night) at given points.

    python tools/shore/ground/trace.py points.npz light.npz [options]

points.npz   p f4 (n,3) web metres, n f4 (n,3) outward normals
light.npz    light u1 (n,10): sky, day rgb, evening rgb, night rgb. Coded for `bakedLight`: the page reads sky as .08+.92*b and
             bounce as .25*b*b (b = byte/255), so the attribute is (light[1:4] or [4:7] or [7:10], light[0]).
             With --sun also sun u1 (n,3): share of the sun that reaches the point past ground, crowns and things (day, evening, night key).

Options: --samples 256   --push .02 (metres the start is moved along the normal; more if your points lie inside your own simplified blocker)
         --skip c        leave out S/shore/occ/c.npz (several: --skip c,d)
         --nolift        do not raise points that lie under the ground (default: raised to 3 cm above it, so sunk ends of logs are not black)
         --sun           sun visibility too

Scene: the new shore ground, the old ground around it, crown stand-ins of the trees the page already has, buildings within 60 m of the strip,
and every S/shore/occ/*.npz: xyz f4 (v,3), tri i4 (f,3), rgb u1 (3,) or (f,3) sRGB colour of the surface.
Crowns of e let 40 % of the sky light through and glow with the sun behind them (traced a second time without them).
Four workers. Takes S/shore/heavy.lock by itself and gives it back."""
import os,sys,time,argparse,json,zlib
for q in('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ.setdefault(q,'2')
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent; WEB=HERE.parents[2] if (HERE.parents[2]/'src').exists() else HERE.parents[1]/'web'      # paths as in lib.py
SHORE=Path(os.environ.get('SHORE',WEB.parent))
P=Path(os.environ['PROJECT']) if 'PROJECT' in os.environ else WEB if (WEB/'public/ground/cells').exists() else Path(os.path.realpath(WEB/'node_modules')).parent; STUDY=SHORE.parent/'edge/beach/ground'; A=SHORE/'a'
os.environ.setdefault('CAMPUS_RAW',str(P/'test-results/modular/raw')); sys.path.insert(0,str(P/'tools/campus')); sys.dont_write_bytecode=True
X0,Z0=-1280,-1536
T0=time.perf_counter()
def log(*a): print(f'{time.perf_counter()-T0:6.1f}s',*a,flush=True)
class Heavy:
    """S/shore/heavy.lock: traces and Blender renders take turns."""
    def __init__(s,on=True): s.d=SHORE/'heavy.lock'; s.on=on
    def __enter__(s):
        if not s.on: return s
        told=False
        while True:
            try: s.d.mkdir(); return s
            except FileExistsError:
                try:
                    if time.time()-s.d.stat().st_mtime>2400: s.d.rmdir(); continue
                except OSError: pass
                if not told: log('waiting for heavy.lock'); told=True
                time.sleep(2)
    def __exit__(s,*e):
        if s.on:
            try: s.d.rmdir()
            except OSError: pass
def heights():
    f=A/'height.npy'
    if f.exists(): return np.load(f,mmap_mode='r')
    return np.load(STUDY/'S-all.npz')['S']
def height_at(H,x,z):
    u=np.clip(np.asarray(x,'f8')-X0,0,H.shape[1]-1.001); v=np.clip(np.asarray(z,'f8')-Z0,0,H.shape[0]-1.001); i=u.astype(int); j=v.astype(int); s,t=u-i,v-j
    return H[j,i]*(1-s)*(1-t)+H[j,i+1]*s*(1-t)+H[j+1,i]*(1-s)*t+H[j+1,i+1]*s*t
LEAVES,THROUGH='e',.40     # occluder file with the crowns, share of the light that finds a gap in them; more than in nature, because the page does not open its eye in the shade
# Sun that comes through the leaves: what the crowns hide of the sky glows green yellow. A leaf lets a tenth through, the sun on level ground is about 3 in the units of the tracer by day.
GLOW=np.float32([.22,.33,.085, .12,.15,.045, .018,.027,.012])
GREY,GREEN,WET,ROAD,BROWN=(149,137,126),(102,125,64),(48,68,72),(84,82,81),(92,78,58)
def _around():
    """Old ground that stays near the strip, crowns of the page's trees, buildings within 60 m. The cache is named after its inputs: the faces that the strip replaces (gone.npz) and the firs that e has replaced."""
    gone=np.load(A/'gone.npz')['face']; c_=SHORE/'e/crowns.npz'; felled=np.load(c_)['replaced'] if c_.exists() else np.zeros(0,'i8'); mark=np.uint32([zlib.crc32(gone.tobytes()),len(gone),zlib.crc32(np.sort(felled).astype('i8').tobytes()),len(felled)]); f=A/f'scene/around-{zlib.crc32(mark.tobytes()):08x}.npz'
    if f.exists():
        with np.load(f) as d: return d['xyz'],d['tri'],d['rgb']
    import bounce as B,oak_occluders as OK
    from scipy import ndimage as nd
    from scipy.spatial import ConvexHull
    D=nd.distance_transform_edt(~np.load(STUDY/'S-all.npz')['ins']); H,W=D.shape
    def far(x,z):
        i=np.rint(np.asarray(x)-X0).astype(int); j=np.rint(np.asarray(z)-Z0).astype(int); ok=(i>=0)&(j>=0)&(i<W)&(j<H); r=np.full(len(i),999.); r[ok]=D[j[ok],i[ok]]; return r
    V=[];F=[];C=[]; n=0
    def add(v,f_,c):
        nonlocal n
        V.append(np.asarray(v,'f4')); F.append(np.asarray(f_,'i4')+n); C.append(np.asarray(c,'u1')); n+=len(v)
    o=np.load(STUDY/'old.npz'); t,k=o['t'],o['k']; dead=np.zeros(len(t),bool); dead[gone]=True
    m=~dead&(o['paint']==0)&(far(t[:,[0,3,6]].mean(1),t[:,[2,5,8]].mean(1))<140)
    tab=np.full((256,3),GREY,'u1'); tab[[0,2,3,4,5,7,8]]=GREEN; tab[[1,6]]=BROWN; tab[[11,13,14,15]]=ROAD; tab[[18,19]]=WET; add(t[m].reshape(-1,3),np.arange(3*m.sum()).reshape(-1,3),tab[k[m]]); log('old ground',int(m.sum()))
    sites,roots,prox=OK.planting(B.RAW/'trees'); prox=prox[far(prox[:,0],prox[:,2])<140]
    if len(felled):                 # firs of the page that e's wood has replaced: they stand in occ/e.npz already
        import gzip; from scipy.spatial import cKDTree
        b=np.frombuffer(gzip.decompress((P/'public/trees/cells/trunks.bin').read_bytes()),'u1').reshape(35,-1); r=b[5:17].T.copy().view('<f4'); w=np.cumsum((b[:4].astype('u4')*np.array([1,256,65536,1<<24],'u4')[:,None]).sum(0).astype('i4')); r=r[np.isin(w,felled)]
        keep=cKDTree(r[:,[0,2]]).query(prox[:,[0,2]])[0]>.05; log('replaced firs left out',int((~keep).sum())); prox=prox[keep]
    x,fl,z,h,w=prox.T
    # A crown in this wood starts low and leaves gaps. The stand-in keeps the lower third open for the sky that comes in from the side.
    c=np.stack([x,fl+h*.665,z],1); rad=np.stack([w*.405,h*.302,w*.405],1); i=np.arange(30); a,u=2.399963*i,(i+.5)/30*2-1; unit=np.stack([np.cos(a)*np.sqrt(1-u*u),u,np.sin(a)*np.sqrt(1-u*u)],1)
    q=ConvexHull(unit).simplices+np.arange(len(x))[:,None,None]*30; add((c[:,None]+rad[:,None]*unit).reshape(-1,3),q.reshape(-1,3),np.full((q.size//3,3),[83,110,47],'u1')); log('crowns',len(x))
    cnt=0
    for b in json.loads((B.RAW/'buildings/index.json').read_bytes()):
        ox,_,oz=b['origin']; l,_,tt,r,_,d_=b['bounds']; gx,gz=np.meshgrid(np.linspace(ox+l,ox+r,9),np.linspace(oz+tt,oz+d_,9))
        if far(gx.ravel(),gz.ravel()).min()>60: continue
        v,f_,c=B.opaque_building(b,False); add(v+np.float32(b['origin']),f_,c[:,:3]); cnt+=1
    log('buildings',cnt)
    v,f_,c=np.concatenate(V),np.concatenate(F),np.concatenate(C); f.parent.mkdir(parents=True,exist_ok=True); q=f.with_name(f'part-{os.getpid()}.npz'); np.savez(q,xyz=v,tri=f_,rgb=c,mark=mark); os.replace(q,f); return v,f_,c
def _ground():
    f=A/'scene/ground.npz'
    if f.exists(): d=np.load(f); return d['xyz'],d['tri'],d['rgb']
    V=[];F=[];C=[];n=0
    for q in sorted((STUDY/'out/all').glob('*_0.npz')):
        d=np.load(q); t=d['tri']; y=d['xyz'][t,1].mean(1); V.append(d['xyz']); F.append(t.astype('i4')+n); C.append(np.where(y[:,None]<-.2,np.uint8(WET),np.where(y[:,None]<3.2,np.uint8(GREY),np.uint8(BROWN)))); n+=len(d['xyz'])
    return np.concatenate(V),np.concatenate(F),np.concatenate(C)
def scene(skip=()):
    yield _ground(); yield _around()
    for f in sorted((SHORE/'occ').glob('*.npz')):
        if f.stem in skip: continue
        d=np.load(f); t=np.asarray(d['tri'],'i4').reshape(-1,3); c=np.asarray(d['rgb'],'u1'); c=np.broadcast_to(c.reshape(-1,3),(len(t),3)).copy() if c.size==3 else c.reshape(-1,3)
        if len(c)!=len(t): raise SystemExit(f'{f}: rgb needs one colour or one per triangle')
        log('occluders',f.stem,len(t),'triangles'); yield np.asarray(d['xyz'],'f4').reshape(-1,3),t,c
class Tracer:
    def __init__(s,skip=(),workers=4):
        import atlas_trace as AT,bounce as B
        s.t=AT.AtlasTracer(workers=workers,meshes=scene(skip)); s.open=None if LEAVES in skip or not (SHORE/'occ'/(LEAVES+'.npz')).exists() else AT.AtlasTracer(workers=workers,meshes=scene((*skip,LEAVES))); s.suns=[np.float32(B.sunlight(*B.LIGHTS[k])[0]).reshape(1,3) for k in('sun','gold','night')]; s.H=None
    def __call__(s,p,n,samples=256,push=.02,lift=True,sun=False,seed=1):
        p=np.array(p,'f4').reshape(-1,3); n=np.array(n,'f4').reshape(-1,3); l=np.linalg.norm(n,axis=1,keepdims=True); n=np.where(l>1e-6,n/np.maximum(l,1e-6),np.float32([0,1,0])).astype('f4')
        p+=n*push
        if lift:
            if s.H is None: s.H=np.asarray(heights())
            g=height_at(s.H,p[:,0],p[:,2]); g=np.maximum(g,0) if False else g; p[:,1]=np.maximum(p[:,1],g+.03)
        q=s.t.sample(p,n,seed,samples)
        if s.open:                                    # the clumps of e are closed bodies, a real crown is not: part of the light comes through, green
            w=s.open.sample(p,n,seed,max(64,samples//2)); q=q.copy(); hid=np.clip(w[:,:1]-q[:,:1],0,1); q[:,1:]+=GLOW*hid; q[:,:1]+=THROUGH*hid; q[:,1:]+=THROUGH*np.float32([.75,1.,.45]*3)*np.maximum(0,w[:,1:]+GLOW*hid-q[:,1:])
        out=np.empty((len(p),10),'u1'); out[:,0]=np.rint(255*np.clip(q[:,0],0,1)); out[:,1:]=np.rint(255*np.sqrt(np.clip(q[:,1:],0,1)))
        if not sun: return out
        # the sun is half a degree wide and leaves flutter: average over a small cone
        r=np.random.default_rng(seed); vis=np.zeros((len(p),3),'f4')
        for k,d in enumerate(s.suns):
            for _ in range(16):
                e=d+r.normal(0,.02,(len(p),3)).astype('f4'); e/=np.linalg.norm(e,axis=1,keepdims=True); vis[:,k]+=s.t.world.run(p+n*.02,e.astype('f4'),query='OCCLUDED')<0
        return out,np.rint(vis*255/16).astype('u1')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('points'); a.add_argument('light'); a.add_argument('--samples',type=int,default=256); a.add_argument('--push',type=float,default=.02); a.add_argument('--skip',default=''); a.add_argument('--nolift',action='store_true'); a.add_argument('--sun',action='store_true'); a.add_argument('--nolock',action='store_true'); a=a.parse_args()
    d=np.load(a.points); p,n=d['p'],d['n']; assert p.shape==n.shape and p.shape[1]==3,'p and n must be (n,3)'
    with Heavy(not a.nolock):
        t=Tracer([q for q in a.skip.split(',') if q]); log('scene ready,',len(p),'points'); r=t(p,n,a.samples,a.push,not a.nolift,a.sun)
    np.savez_compressed(a.light,**(dict(light=r[0],sun=r[1]) if a.sun else dict(light=r))); log('done')
