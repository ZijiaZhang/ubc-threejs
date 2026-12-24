"""Height and kind of the page's own ground under points (rays from above). Built once by ground.mjs."""
import os, subprocess
import numpy as np
from folders import HERE, WORK as CACHE, CAMPUS, OUTER
_S=None
def _scene():
    global _S
    if _S is None:
        f=CACHE+'/ground.f32'
        if not os.path.exists(f): subprocess.run(['node',HERE+'/ground.mjs',CAMPUS+'/public',f,'-120','1700','-1420','620'],check=True)
        from embreex import rtcore_scene as rtcs
        from embreex.mesh_construction import TriangleMesh
        t=np.fromfile(f,'f4').reshape(-1,3,3); s=rtcs.EmbreeScene(); TriangleMesh(s,t.reshape(-1,3).copy(),np.arange(len(t)*3,dtype='i4').reshape(-1,3)); _S=(s,t,np.fromfile(f+'.kind','u1'))
    return _S
def ground(x,z,kind=False):
    "y of the ground; nan where there is none. kind=True gives (y, kind)"
    s,t,k=_scene(); x=np.asarray(x,'f8'); shape=x.shape; x=x.ravel(); z=np.asarray(z,'f8').ravel()
    o=np.stack([x,np.full(len(x),400.),z],1).astype('f4'); d=np.zeros_like(o); d[:,1]=-1
    h=s.run(o,d,query='INTERSECT'); y=np.full(len(x),np.nan); m=h>=0; a,b,c=[t[h[m],i].astype('f8') for i in range(3)]
    n=np.cross(b-a,c-a); y[m]=a[:,1]-(n[:,0]*(x[m]-a[:,0])+n[:,2]*(z[m]-a[:,2]))/n[:,1]
    if not kind: return y.reshape(shape)
    q=np.full(len(x),255,'u1'); q[m]=k[h[m]]; return y.reshape(shape),q.reshape(shape)
_T=None
def street(x,z):
    "y of the street as it is drawn: our own asphalt where there is some, else the page's ground"
    global _T
    if _T is None:
        from embreex import rtcore_scene as rtcs
        from embreex.mesh_construction import TriangleMesh
        q=np.load(OUTER+'/c/work/near.npz'); t=q['tri'][q['finish'][q['tri'][:,0],0]==30]; _T=rtcs.EmbreeScene(); TriangleMesh(_T,q['xyz'][t].astype('f4').reshape(-1,3).copy(),np.arange(3*len(t),dtype='i4').reshape(-1,3))
    y=ground(x,z); x=np.asarray(x,'f8'); z=np.asarray(z,'f8'); d=_T.run(np.stack([x.ravel(),np.full(x.size,400.),z.ravel()],1).astype('f4'),np.tile(np.float32([[0,-1,0]]),(x.size,1)),query='DISTANCE').reshape(x.shape); return np.fmax(y,np.where(d<1000,400-d,np.nan))
_D=[]
def drawn(x,z):
    "y of what one sees under a street thing: verge, walk or drive where we laid one, the lower of its two versions (phones see the far one everywhere), else the page's ground"
    if not _D:
        from embreex import rtcore_scene as rtcs
        from embreex.mesh_construction import TriangleMesh
        for n in('near','far'): q=np.load(os.environ.get('GROUND_WORK',OUTER+'/c/work')+f'/{n}.npz'); s=rtcs.EmbreeScene(); TriangleMesh(s,q['xyz'].astype('f4'),q['tri'].astype('i4')); _D.append(s)
    x=np.asarray(x,'f8'); z=np.asarray(z,'f8'); y=ground(x,z); o=np.stack([x.ravel(),np.full(x.size,400.),z.ravel()],1).astype('f4'); d=np.tile(np.float32([[0,-1,0]]),(x.size,1)); h=[400-s.run(o,d,query='DISTANCE').astype('f8').reshape(x.shape) for s in _D]
    h=[np.where(np.isfinite(v)&(v>-500),v,y) for v in h]; return np.fmax(y,np.minimum(*h))
_K=None
def paved(x,z,reach=0.):
    "asphalt, paving, courts within reach of the points: kinds 10 to 17, from a raster of 25 cm made once"
    global _K
    f=CACHE+'/paved.npy'; X0,Z0,W,H=0,-1420,5200,7360
    if _K is None:
        if not os.path.exists(f):
            K=np.zeros((H,W),bool); xs=X0+(np.arange(W)+.5)*.25
            for a in range(0,H,64):
                zs=Z0+(np.arange(a,min(H,a+64))+.5)*.25; X,Z=np.meshgrid(xs,zs); k=ground(X,Z,True)[1]; K[a:a+64]=(k>=10)&(k<=17)
            from scipy.ndimage import distance_transform_edt
            np.save(f,np.minimum(distance_transform_edt(~K)*.25,60).astype('f4'))
        _K=np.load(f,mmap_mode='r')
    c=np.clip(((np.asarray(x,float)-X0)*4).astype(int),0,W-1); r=np.clip(((np.asarray(z,float)-Z0)*4).astype(int),0,H-1); return _K[r,c]<=reach
if __name__=='__main__':
    print(ground([811,518,452,875],[-364,-1040,-306,0],True))
