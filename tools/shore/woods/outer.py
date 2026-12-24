"""1 m heights of the page's own ground within 90 m outside the strip -> e/outer.npy (NaN elsewhere) and its kinds -> e/kind.npy (255 none), strip included."""
import numpy as np,os
from pathlib import Path
os.environ['OMP_NUM_THREADS']='4'
from scipy import ndimage as nd
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
SHORE=os.environ.get('SHORE') or str(Path(__file__).resolve().parents[4]); E=SHORE+'/../edge/beach/ground/'; OUT=SHORE+'/e/'
q=np.load(E+'S-all.npz'); ins=q['ins']; d=nd.distance_transform_edt(~ins); m=(d<90); j,i=np.nonzero(m)
o=np.load(E+'old.npz'); t=o['t'].reshape(-1,3).astype('f4'); k=o['k']; S=EmbreeScene(); TriangleMesh(S,t,np.arange(len(t),dtype='i4').reshape(-1,3)); x=i-1280.+.01; z=j-1536.+.01
r=S.run(np.c_[x,np.full(len(x),200.),z].astype('f4'),np.repeat(np.float32([[0,-1,0]]),len(x),0),output=1); hit=r['primID']>=0; y=np.where(hit,200-r['tfar'],np.nan)
h=np.full(ins.shape,np.nan,'f4'); h[j,i]=np.where(ins[j,i],np.nan,y); np.save(OUT+'outer.npy',h); g=np.full(ins.shape,255,'u1'); g[j,i]=np.where(hit,k[r['primID'].clip(0)],255); np.save(OUT+'kind.npy',g); print({int(a):int(b) for a,b in zip(*np.unique(g[j,i],return_counts=True))},'outside',{int(a):int(b) for a,b in zip(*np.unique(g[(d>0)&(d<45)],return_counts=True))})
