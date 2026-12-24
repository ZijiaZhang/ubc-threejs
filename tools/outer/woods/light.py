"""Traces the light of all rows and of the undergrowth: b/rows.npz, b/flora.npz -> b/light-rows.npy (3,n,13), b/stage/light.bin.
Scene: the page's ground, houses and things, the new homes, village and hedges, the beach's wood and this wood as leaf clumps.
python light.py [--samples 48]      about five minutes and one turn at heavy.lock"""
import os,sys,struct,time
for q in('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ.setdefault(q,'2')
import numpy as np
from places import *
from rows import KINDS,K,BROAD,Dm,height,cell,cKDTree
sys.path.insert(0,WEB+'tools/outer/load'); import trace as tr
from files import pack
SAMPLES=int(sys.argv[sys.argv.index('--samples')+1]) if '--samples' in sys.argv else 48
def blockers(R):
    "leaf clumps, about 40 % closed from below, and trunks -> occ/b.npz"
    rng=np.random.default_rng(41); V=[];T=[];C=[];n=0; gold=2.399963; k=R['kind']; dark=np.isin(k,[K[a] for a in('spruce','spruce_blue','column','cedar_a','cedar_b','fir_a','fir_b','fir_c')]); red=np.isin(k,[K[a] for a in('plum','maple_red','young_red','azalea_red')]); low={'plum':.28,'cherry':.30,'magnolia':.30,'maple_s':.18,'maple_red':.18,'young':.32,'young_red':.32,'birch':.16,'spruce':.03,'spruce_blue':.03,'column':.02,'maple_a':.30,'maple_b':.06,'alder':.30,'bush':.04,'cedar_a':.18,'cedar_b':.03,'fir_a':.36,'fir_b':.12,'fir_c':.44,'snag':.4,'rhodo':.05,'laurel':.05,'azalea':.05,'azalea_red':.05,'heap':0}; tall=(R['h']>2.4)&(k!=K['heap'])|(R['src']==9)
    for x,z,y,h,r,kk,a,b,free,dk,rd in zip(*(R[q][tall] for q in('x','z','y','h','r','kind','lx','lz','clear')),dark[tall],red[tall]):
        c0=max(low[KINDS[kk]],min(free/h+.06,.7)); cnt=5 if r<1.8 else 9 if r<4 else 14; i=np.arange(cnt)+.5; u=rng.random((cnt,3)); f=i/cnt; hy=c0+(1-c0)*f; prof=np.clip(1.06-f,.05,1)**.8 if dk else np.sqrt(np.clip(1-((f-.42)/.60)**2,.04,1))
        rr=r*prof*np.sqrt(u[:,0]); th=gold*i+u[:,1]*2; p=np.c_[x+a*hy*h+rr*np.cos(th),y+hy*h,z+b*hy*h+rr*np.sin(th)]; side=r*(.50 if dk else .62)*prof**.5*(.8+.5*u[:,2]); w=rng.normal(size=(cnt,3)); w[:,1]*=.45; w/=np.linalg.norm(w,axis=1,keepdims=True); nr=np.c_[w[:,0]*.7,np.abs(w[:,1])+.75,w[:,2]*.7]; nr/=np.linalg.norm(nr,axis=1,keepdims=True); t1=np.cross(nr,w[:,[2,0,1]]+.01); t1/=np.linalg.norm(t1,axis=1,keepdims=True); t2=np.cross(nr,t1); tri=np.stack([p+side[:,None]*(t1*np.cos(q)+t2*np.sin(q)) for q in(0,2.094,4.189)],1)
        V.append(tri.reshape(-1,3)); T.append(np.arange(3*cnt).reshape(-1,3)+n); C.append(np.repeat(np.uint8([[62,84,42]] if dk else [[84,38,46]] if rd else [[100,124,56]]),cnt,0)); n+=3*cnt; rt=.05+.011*h; q=np.array([0,2.094,4.189]); ring=np.c_[np.cos(q),np.zeros(3),np.sin(q)]*rt; top=ring*.4+[a*.7*h,.7*h,b*.7*h]; V.append(np.r_[ring+[x,y-.3,z],top+[x,y,z]]); T.append(np.array([[0,1,3],[1,4,3],[1,2,4],[2,5,4],[2,0,5],[0,3,5]])+n); C.append(np.repeat(np.uint8([[92,80,66]]),6,0)); n+=6
    V,T,C=np.concatenate(V).astype('f4'),np.concatenate(T).astype('i4'),np.concatenate(C); np.savez_compressed(S+'outer/occ/b.tmp.npz',xyz=V,tri=T,rgb=C); os.replace(S+'outer/occ/b.tmp.npz',S+'outer/occ/b.npz'); print('blockers',int(tall.sum()),'trees',len(T),'triangles')
def world(points):
    import atlas_trace as AT, oak_occluders as OK, bounce as B
    zone=tr.Zone(points); plant=OK.planting; gone=cKDTree(np.load(OUT+'hidden.npz')['x'][:,None]*[1,0]+np.load(OUT+'hidden.npz')['z'][:,None]*[0,1])
    def planting(*a): s,r,prox=plant(*a); return s,r,prox[gone.query(prox[:,[0,2]])[0]>.6]
    OK.planting=planting; cache=OUT+'base.npz'
    if os.path.exists(cache) and np.load(cache)['zone'].tobytes()==zone.used.tobytes(): d=np.load(cache); page=[(d['xyz'],d['tri'],d['rgb'])]
    else:
        page=list(tr.base(zone)); at=np.cumsum([0]+[len(v) for v,_,_ in page]); c=[np.c_[q,np.zeros(len(q),'u1')] if q.shape[1]==3 else q[:,:4] for _,_,q in page]; page=[(np.concatenate([v for v,_,_ in page]).astype('f4'),np.concatenate([f.astype('i4')+o for(_,f,_),o in zip(page,at)]),np.concatenate(c).astype('u1'))]; np.savez(cache,xyz=page[0][0],tri=page[0][1],rgb=page[0][2],zone=zone.used)
    rgb=page[0][2]; rgb[(rgb[:,:3]==tr.LISTED).all(1),:3]=tr.LAWN; base=page+list(tr.ours()); make=lambda open_: AT.AtlasTracer(workers=4,meshes=base+list(tr.blockers(zone,('b',),crowns=False) if open_ else tr.blockers(zone))); return make,[np.float32(B.sunlight(*B.LIGHTS[k])[0]) for k in('sun','gold','night')]
THROUGH=.40; GLOW=np.float32([.22,.33,.085,.12,.15,.045,.018,.027,.012])
def through(q,w):
    "the clumps are closed bodies, a real crown is not: part of the light comes through, green"
    q=q.copy(); hid=np.clip(w[:,:1]-q[:,:1],0,1); q[:,1:]+=GLOW*hid; q[:,:1]+=THROUGH*hid; q[:,1:]+=THROUGH*np.float32([.75,1.,.45]*3)*np.maximum(0,w[:,1:]+GLOW*hid-q[:,1:]); return q
def suns(t,p,n,D):
    out=np.zeros((len(p),3),'f4'); rng=np.random.default_rng(2)
    for k,d in enumerate(D):
        for _ in range(5): v=d+rng.normal(0,.03,(len(p),3)); v/=np.linalg.norm(v,axis=1,keepdims=True); out[:,k]+=(t.world.run((p+.05*v).astype('f4'),v.astype('f4'),query='DISTANCE')>=300.)/5
    return out
def main():
    R=dict(np.load(OUT+'rows.npz')); blockers(R); X,Y,Z,H,A=(R[k].astype(float) for k in('x','y','z','h','r')); n=len(X); P=[];N=[]; part=(.3,.62,.92)
    for f in part:
        for a in range(4): an=a*np.pi/2+.7; w=.80*(1. if f<.9 else .35); P.append(np.c_[X+R['lx']*f*H+np.cos(an)*A*w,Y+f*H,Z+R['lz']*f*H+np.sin(an)*A*w]); N.append(np.broadcast_to([np.cos(an)*.55,.83,np.sin(an)*.55],(n,3)))
    for f in part:
        for a in range(2): an=a*np.pi+.2; w=.6 if f<.9 else .3; P.append(np.c_[X+R['lx']*f*H+np.cos(an)*A*w,Y+f*H-.05*H,Z+R['lz']*f*H+np.sin(an)*A*w]); N.append(np.broadcast_to([np.cos(an)*.4,-.92,np.sin(an)*.4],(n,3)))
    F=np.load(OUT+'flora.npz'); Q=F['K'].copy(); Q[F['deep']]=0; gh,gw=Q.shape[0]//4,Q.shape[1]//4+1; q=np.zeros((gh*4,gw*4),'u1'); q[:,:Q.shape[1]]=Q; G=(q.reshape(gh,4,gw,4)>0).any((1,3)); j,i=np.nonzero(G); m=len(j); r=np.random.default_rng(8)
    for _ in range(3): gx,gz=float(F['x0'])+8*i+r.uniform(1,7,m),float(F['z0'])+8*j+r.uniform(1,7,m); P.append(np.c_[gx,height(gx,gz)+.55,gz]); N.append(np.broadcast_to([0,1.,0],(m,3)))
    p=np.concatenate(P).astype('f4'); nn=np.concatenate(N).astype('f4').copy(); nn/=np.linalg.norm(nn,axis=1,keepdims=True); p[:,1]=np.maximum(p[:,1],height(p[:,0],p[:,2])+.05); print('points',len(p),flush=True); t0=time.time()
    # one scene after the other: each takes two gigabytes
    with tr.Heavy(True):
        make,D=world(p[::5]); t=make(False); print(f'scene {time.time()-t0:.0f}s',flush=True); L=t.sample(p,nn,1,SAMPLES); add=np.zeros_like(L); tr.add_lamps(t.world,p,nn,add,tr.lanterns()); U=suns(t,p[:12*n],nn[:12*n],D); t.close(); del t
        o=make(True); L=through(L,o.sample(p,nn,1,max(24,SAMPLES//2)))+add; o.close()
    print(f'traced {time.time()-t0:.0f}s',flush=True); L=np.c_[255*np.clip(L[:,0],0,1),255*np.sqrt(np.clip(L[:,1:],0,1))]; T=L[:12*n].reshape(3,4,n,10); B=L[12*n:18*n].reshape(3,2,n,10); s=T[...,0].mean(1); T=np.sqrt(.7*(T**2).mean(1)+.6*(B**2).mean(1)).clip(0,255); T[...,0]=s; T=np.concatenate([T,U.reshape(3,4,n,3).mean(1)*255],2)
    # a crown inside the clumps of its neighbour would come out black: never far below those round it
    nb=cKDTree(np.c_[X,Z]).query(np.c_[X,Z],k=12,workers=4)[1]; lift=np.array([.80]*10+[.72]*3); same=np.isin(R['src'],(3,4))
    for a in range(3):
        o=T[a].copy()
        for k in range(13): T[a,:,k]=np.where(same,np.maximum(o[:,k],lift[k]*np.percentile(o[nb,k],60,axis=1)),o[:,k])
    np.save(OUT+'light-rows.npy',np.round(T).astype('u1')); g=L[18*n:].reshape(3,m,10).mean(0); from scipy import ndimage as nd
    grid=np.zeros((10,gh,gw)); near=tuple(nd.distance_transform_edt(~G,return_distances=False,return_indices=True)); w=nd.binary_dilation(G,np.ones((3,3)))
    for k in range(10): a=np.zeros((gh,gw)); a[G]=g[:,k]; grid[k]=np.where(w,np.maximum(a[near],1),0)
    np.savez_compressed(OUT+'light-grid.npz',grid=grid.astype('u1'),x0=F['x0'],z0=F['z0']); print('sky low/mid/top',T[...,0].mean(1).round(),'ground',g[:,0].mean().round(),'sun',T[...,10:].mean(1).round())
if __name__=='__main__': main()
