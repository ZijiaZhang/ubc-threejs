import sys,gzip,pickle,numpy as np,collections
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
H=home(); sys.path.insert(0,H+'/web/tools/shore/load'); import codec
b=open(H+'/web/public/shore/woods/walk.bin','rb').read(); b=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b; w=codec.read_walk(b); w=w if isinstance(w,list) else list(w)
A=np.array([[t['a'][0],t['a'][2],t['r'],t['a'][1],t['b'][1]] for t in w if t['type']==0]); print(len(w),len(A),np.percentile(A[:,2],[5,50,95]),(A[:,3]<4.6).sum())
R=[r for r in pickle.load(open(H+'/c/out/rows.pkl','rb'))[0] if r['kind']=='log']; ex=[]
for r in R:
    P=r['pts'][:,[0,2]]; k=np.abs(A[:,:2]-P[12]).max(1)<14
    if not k.any(): continue
    d=np.linalg.norm(P[:,None]-A[k][None,:,:2],axis=2)-A[k][None,:,2]*.8-r['rad'][:,None]
    if (np.where(r['pts'][:,1][:,None]>A[k][None,:,3]-.5,d,9)<0).any(): ex.append((r['field'],r['p'].round(0).tolist(),round(r['r'],2)))
print('through a tree',len(ex),'of',len(R),collections.Counter(e[0] for e in ex).most_common(14)); print(ex[:5])
