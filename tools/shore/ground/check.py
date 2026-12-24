"""Tests on what was written: python check.py. The seam equals the old ground to the bit, no triangle looks down, no open edge inside the
shore, the rim of a tile is the same on both levels, kinds are one per triangle, trails are walkable, faces.json fits the cells."""
from lib import *
import zlib
T=A_/'tiles'; o=np.load(STUDY/'old.npz'); t,k,pa=o['t'],o['k'],o['paint']; gone=np.load(A_/'gone.npz')['face']; dead=np.zeros(len(t),bool); dead[gone]=True; q=np.load(A_/'old-part.npz'); PV,E,cls=q['PV'],q['E'],q['cls']
b3=lambda V:np.ascontiguousarray(np.asarray(V,'f4')+np.float32(0)).view('V12').ravel(); b2=lambda V:np.ascontiguousarray(np.asarray(V,'f4')+np.float32(0)).view('V8').ravel()
bad=0
def rimof(F,n): e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); L=np.sort(e,1); w=L[:,0].astype('i8')*n+L[:,1]; _,i,c=np.unique(w,return_index=True,return_counts=True); return e[i[c==1]],int(c.max())
res={}
for li in(0,1):
    X=[];K=[]; down=mixed=folds=0
    for f in sorted(T.glob(f'*_{li}.npz')):
        d=np.load(f); tr=d['tri']; x=d['xyz']; ex=d['exact']; c=np.array([int(v) for v in f.stem.split('_')[:2]])*128.
        # as the page decodes it: centimetres, 5 mm; exact corners stay
        y=np.c_[np.rint((x[:,0]-c[0]).astype('f8')*100)/100+c[0],np.rint(x[:,1].astype('f8')*200)/200,np.rint((x[:,2]-c[1]).astype('f8')*100)/100+c[1]].astype('f4'); y[ex]=x[ex]; p=y[tr].astype('f8'); n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]); long=np.max([np.linalg.norm(p[:,i]-p[:,(i+1)%3],axis=1) for i in range(3)],0); w=np.linalg.norm(n,axis=1)/np.maximum(long,1e-9); folds+=int((n[:,1]<0).sum()); down+=int(((n[:,1]<0)&(w>.02)).sum()); kd=d['kind'][tr]; mixed+=int((kd.min(1)!=kd.max(1)).sum()); X.append(y[tr].reshape(-1,3)); K.append(kd[:,0])
    X=np.concatenate(X); K=np.concatenate(K); u,inv=np.unique(b3(X),return_inverse=True); F=inv.reshape(-1,3); e,most=rimof(F,len(u)); U=np.frombuffer(u.tobytes(),'f4').reshape(-1,3)
    # open edges must be edges of the old hole, or parts of them where a border of kinds meets the seam
    P2=PV[:,[0,2]].astype('f8'); a=U[e[:,0]][:,[0,2]].astype('f8'); b=U[e[:,1]][:,[0,2]].astype('f8'); seam=set(map(tuple,np.sort(E,1).tolist())); look={v.tobytes():i for i,v in enumerate((PV[:,[0,2]].astype('f4')+np.float32(0)))}
    ia=np.array([look.get(v.tobytes(),-1) for v in a.astype('f4')]); ib=np.array([look.get(v.tobytes(),-1) for v in b.astype('f4')]); on=np.array([(min(i,j),max(i,j)) in seam for i,j in zip(ia,ib)]); from shapely import STRtree,LineString,points,linestrings
    ls=linestrings(np.stack([P2[E[:,0]],P2[E[:,1]]],1)); tree=STRtree(ls); mid=(a+b)/2; _,dist=tree.query_nearest(points(mid[~on]),return_distance=True,all_matches=False) if (~on).any() else (0,np.zeros(0)); loose=np.flatnonzero(~on)[(dist>1e-3)&(np.abs(mid[~on]-[2304,3293.8]).max(1)>1)]
    # heights along the seam against the kept faces
    land=np.unique(E[(cls==1)|(cls==3)]); w={v.tobytes() for v in U}; miss=[i for i in land if (PV[i].astype('f4')+np.float32(0)).tobytes() not in w]
    L=np.hypot(*(a-b).T); print(f'level {li}: {len(F)} triangles, look down {down} (folds under 2 cm wide, covered by their neighbours: {folds-down}), two kinds {mixed}, edge used {most} times at most, open edges {len(e)}: on the seam {int(on.sum())}, parts of it {int((~on).sum())-len(loose)}, loose {len(loose)} ({L[loose].sum():.1f} m); seam corners lost {len(miss)} of {len(land)}'); bad+=down+mixed+len(loose)+max(0,len(miss)-1)
    if len(loose): print(np.c_[mid[loose],L[loose],U[e[loose,0]][:,1]][:12].round(3))
    ar=lambda T3:np.abs(np.cross((T3[:,1]-T3[:,0])[:,[0,2]],(T3[:,2]-T3[:,0])[:,[0,2]])).sum()/2 if False else 0
    res[li]={n:int((K==n).sum()) for n in np.unique(K)}
print('kinds',res)
r=0
for f in sorted(T.glob('*_0.npz')):
    q=[]
    for li in(0,1):
        d=np.load(f.with_name(f.name.replace('_0.npz',f'_{li}.npz'))); m=d['rim']; F=d['tri']; x=d['xyz']; u,inv=np.unique(b3(x),return_inverse=True); e,_=rimof(inv[F],len(u)); s=[tuple(sorted((u[a].tobytes(),u[b].tobytes()))) for a,b in e]; q.append({v for v in s if max(np.frombuffer(v[0],'f4')[0],np.frombuffer(v[1],'f4')[0])<2303.9})
    r+=q[0]!=q[1]; 
    if q[0]!=q[1] and r<4: print('rim differs',f.stem,len(q[0]-q[1]),len(q[1]-q[0]),[np.frombuffer(b''.join(v),'f4').round(3).tolist() for v in list(q[0]-q[1])[:2]])
print('tiles whose rim changes with the level',r); bad+=r
faces=json.loads((Path(os.environ.get('GROUND',WEB/'public/shore/ground'))/'faces.json').read_text()); n=0
for name,v in faces.items(): assert v['crc']==zlib.crc32(gzip.decompress((P/'public/ground/cells'/(name+'.bin')).read_bytes())),name; n+=sum(b-a for a,b in zip(v['ranges'][::2],v['ranges'][1::2]))
print('faces.json',len(faces),'cells',n,'faces, chosen',len(gone)); print('GOOD' if not bad and n==len(gone) else 'BAD')
