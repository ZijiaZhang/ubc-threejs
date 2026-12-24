"""Light at every corner of the new ground.  python light.py [samples] [--fast]  -> A/light/{i}_{j}_{level}.npz
light u1 (n,10) as in trace.py; shade u1 (n,4): sun day, sun evening, moon at night (share that passes the ground itself, no trees), hollow (128 = flat).
Writes A/scene/ground.npz first, which trace.py uses for everybody."""
import sys; from surface import *
import trace as TR
OUT=A_/'light'; T=A_/'tiles'; SAMPLES=int(next((a for a in sys.argv[1:] if a.isdigit()),256))
def scene():
    V=[];F=[];C=[];n=0
    for q in sorted(T.glob('*_0.npz')):
        d=np.load(q); t=d['tri']; k=d['kind'][t[:,0]]; s=d['shore'][t].astype('f4').mean(1)/255; g=np.float32(TR.GREY); c=g+(np.float32(TR.BROWN)-g)*s[:,:1]; c=c+(np.float32((190,172,146))-c)*s[:,2:3]; c=c+(np.float32((92,90,84))-c)*.6*s[:,1:2]; c[k==19]=TR.WET; c[k==15]=TR.ROAD; c[np.isin(k,(0,1,2,5))]=TR.GREEN
        V.append(d['xyz']); F.append(t.astype('i4')+n); C.append(np.uint8(c)); n+=len(d['xyz'])
    f=A_/'scene/ground.npz'; f.parent.mkdir(exist_ok=True); np.savez(f,xyz=np.concatenate(V),tri=np.concatenate(F),rgb=np.concatenate(C)); return np.load(f)
def both(a,w):
    """a: with logs, stairs and stones, w: without. A corner under a log would darken the whole triangle beside it, so it keeps over half."""
    a,w=a.astype('f4'),w.astype('f4'); return np.rint(np.maximum(a,.55*w+.45*np.minimum(a,w))).astype('u1')
def calm(L,p,n,inv,idx):
    """The rays leave a grain of some percent on every corner. Take half from the neighbours that face the same way; both levels and all tiles together, so rims stay equal."""
    from scipy.sparse import coo_matrix
    E=[]
    for a,b,f in idx: t=inv[np.load(f)['tri']+a]; E+=[t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]
    E=np.unique(np.sort(np.concatenate(E),1),axis=0); E=E[E[:,0]!=E[:,1]]; d=np.linalg.norm(p[E[:,0]]-p[E[:,1]],axis=1); w=np.clip(((n[E[:,0]]*n[E[:,1]]).sum(1)-.75)/.2,0,1)/(1+(d/5)**2); m=len(p)
    A=coo_matrix((np.r_[w,w],(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(m,m)).tocsr(); s=np.asarray(A.sum(1)).ravel(); q=L.astype('f4'); k=np.minimum(.6,s/2.5)[:,None]
    for _ in range(2): q=(1-k)*q+k*(A@q)/np.maximum(s,1e-6)[:,None]
    return np.rint(q).astype('u1')
def main():
    g=scene(); log('ground',len(g['tri']),'triangles'); files=sorted(T.glob('*_?.npz')); d_,Hh=load(); soft=nd.gaussian_filter(np.asarray(d_['S']),3.)
    P_=[];N_=[];idx=[];n=0
    for f in files:
        d=np.load(f); P_.append(d['xyz']); N_.append(np.where((d['kind']==19)[:,None],np.float32([0,1,0]),d['ns'].astype('f4')/127)); idx.append((n,n+len(d['xyz']),f)); n+=len(d['xyz'])
    P=np.concatenate(P_); N=np.concatenate(N_); q=np.ascontiguousarray(np.c_[np.rint(P*200),np.rint(N*127)].astype('i4')).view('V24').ravel(); _,one,inv=np.unique(q,return_index=True,return_inverse=True); p,nn=P[one].copy(),N[one]; log('corners',n,'different',len(one))
    x,xt,xc=TR._around(); crown=int(np.flatnonzero((xc==np.uint8((83,110,47))).all(1))[0])
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    w=EmbreeScene(); TriangleMesh(w,g['xyz'][g['tri']].astype('f4')); TriangleMesh(w,x[xt[:crown]].astype('f4')); log('ground scene')
    # corners of level 1 lie a little under or over level 0, which is what blocks: lift them on it
    up=w.run(np.c_[p[:,0],p[:,1]+1.5,p[:,2]].astype('f4'),np.repeat(np.float32([[0,-1,0]]),len(p),0),output=1); h=p[:,1]+1.5-up['tfar']; p[:,1]=np.where((up['primID']>=0)&(abs(h-p[:,1])<1.4),np.maximum(h,p[:,1]),p[:,1])
    sun=np.zeros((len(p),4),'u1'); 
    with TR.Heavy('--nolock' not in sys.argv):
        t=TR.Tracer(); u=TR.Tracer(('c','d')); log('scene'); rng=np.random.default_rng(3); o=(p+nn*.06+[0,.02,0]).astype('f4')
        for k,s in enumerate(t.suns):
            v=np.zeros(len(p),'f4')
            for _ in range(24): e=s+rng.normal(0,.014,(len(p),3)).astype('f4'); v+=w.run(o,(e/np.linalg.norm(e,axis=1,keepdims=True)).astype('f4'),query='OCCLUDED')<0
            sun[:,k]=np.rint(255*v/24)
        log('sun'); L=np.empty((len(p),10),'u1'); step=60000
        for a in range(0,len(p),step): L[a:a+step]=both(t(p[a:a+step],nn[a:a+step],SAMPLES,.03,False,False,1+a//step),u(p[a:a+step],nn[a:a+step],SAMPLES//2,.03,False,False,1+a//step))
        log('light')
    L=calm(L,p,nn,inv,idx); log('calm')
    sun[:,3]=np.rint(255*np.clip(.5+.5*np.tanh((Hh(p[:,0],p[:,2])-at(soft,p[:,0],p[:,2]))/.55),0,1)); sun[p[:,1]<.02,3]=128
    L[:,0]=np.minimum(255,(L[:,0].astype(int)+1)//3*3); L[:,1:]=np.minimum(255,(L[:,1:].astype(int)+2)//4*4); sun[:,:3]=np.minimum(255,(sun[:,:3].astype(int)+4)//8*8+0); sun[:,:3][sun[:,:3]>246]=255; sun[:,3]=np.minimum(255,(sun[:,3].astype(int)+2)//4*4); OUT.mkdir(exist_ok=True); L=L[inv]; sun=sun[inv]
    for a,b,f in idx: np.savez(OUT/f.name,light=L[a:b],shade=sun[a:b])
    log('saved',len(idx),'pieces; sky mean',L[:,0].mean().round(1),'sun share',(sun[:,:3]/255).mean(0).round(2))
if __name__=='__main__': main()
