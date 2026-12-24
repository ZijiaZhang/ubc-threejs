"""python checklogs.py: how deep trunks stand in each other and how far they hang above ground or wood"""
import os,sys,pickle,numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
H=home(); G=np.load(H+'/a/height.npy'); R=[r for r in pickle.load(open(H+'/c/out/rows.pkl','rb'))[0] if r['kind']=='log']
def ground(x,z): u,v=x+1280,z+1536; a,b=u.astype(int),v.astype(int); s,t=u-a,v-b; return G[b,a]*(1-s)*(1-t)+G[b,a+1]*s*(1-t)+G[b+1,a]*(1-s)*t+G[b+1,a+1]*s*t
f=np.linspace(0,24,97); P=[];Q=[];I=[]
for i,r in enumerate(R): P.append(np.stack([np.interp(f,np.arange(25),r['pts'][:,k]) for k in range(3)],1)); Q.append(np.interp(f,np.arange(25),r['rad'])); I.append(np.full(97,i))
P=np.concatenate(P);Q=np.concatenate(Q);I=np.concatenate(I); T=cKDTree(P); deep=np.zeros(len(R)); under=P[:,1]-Q-ground(P[:,0],P[:,2])
q=T.query_pairs(1.0,output_type='ndarray'); q=q[I[q[:,0]]!=I[q[:,1]]]; d=Q[q[:,0]]+Q[q[:,1]]-np.linalg.norm(P[q[:,0]]-P[q[:,1]],axis=1); np.maximum.at(deep,I[q[:,0]],d); np.maximum.at(deep,I[q[:,1]],d)
low=np.array([under[I==i].min() for i in range(len(R))]); held=(low<.02)|(deep>-.03); print(len(R),'trunks; deeper than 15 cm in another:',int((deep>.15).sum()),'deepest',deep.max().round(2),'; neither on sand nor on wood:',int((~held).sum()))
r=np.array([r['r'] for r in R]); sink=-low/(2*r); print('sunk, share of the thickness (those on sand): median',np.median(sink[low<.02]).round(2),'10-90 %',np.percentile(sink[low<.02],[10,90]).round(2))
o=np.argsort(-deep)[:6]; print([(R[i]['field'],R[i]['p'].round(1).tolist(),deep[i].round(2)) for i in o])
