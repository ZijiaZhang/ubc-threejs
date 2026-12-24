"""1 m heights and kinds of the page's own ground for the outer map: x 200..2304, z -1536..3328 -> b/ground.npz (h, kind; 255 none)."""
import os; os.environ['OMP_NUM_THREADS']='4'
import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from places import S,OUT,X0,Z0,NX,NZ
o=np.load(S+'edge/beach/ground/old.npz'); t=o['t'].reshape(-1,3).astype('f4'); k=o['k']; sc=EmbreeScene(); TriangleMesh(sc,t,np.arange(len(t),dtype='i4').reshape(-1,3))
h=np.full((NZ,NX),np.nan,'f4'); g=np.full((NZ,NX),255,'u1')
for a in range(0,NZ,256):
    j,i=np.mgrid[a:min(a+256,NZ),0:NX]; x,z=i.ravel()+X0+.01,j.ravel()+Z0+.01
    r=sc.run(np.c_[x,np.full(len(x),250.),z].astype('f4'),np.repeat(np.float32([[0,-1,0]]),len(x),0),output=1); hit=r['primID']>=0
    h[a:a+256]=np.where(hit,250-r['tfar'],np.nan).reshape(j.shape); g[a:a+256]=np.where(hit,k[r['primID'].clip(0)],255).reshape(j.shape)
np.savez_compressed(OUT+'ground.npz',h=h,kind=g); print(np.isfinite(h).mean(),dict(zip(*np.unique(g,return_counts=True))))
