"""Collects what the places build, traces its light and writes public/shore/built/*."""
import json,subprocess,time
from kit import *
from stairs import Rows,Course,stair,S
from lines import ground
WEB=os.path.abspath(os.path.join(_here:=os.path.dirname(os.path.abspath(__file__)),'..','..','..')); OUT=WEB+'/public/shore/built'; SCR=S+'/d'
NEAR,FAR=(95,42),(790,585)
class World:
    def __init__(s): s.rows=Rows(); s.walk=[]; s.pieces=[]
    # sky: the only one it is shown in. start: metres from which a piece shows at all, where loose stones stand for it nearer by.
    def piece(s,file,name,near,far=None,near_to=NEAR,far_to=FAR,cast=True,lift=0.,kind=None,start=None,sky=None): s.pieces.append(dict(start=start,sky=sky,file=file,name=name,near=near,far=far,near_to=near_to,far_to=far_to,cast=cast,lift=lift,kind=kind))
    def split(s,file,name,soup,far,key,**kw):
        """Cut a long thing into lengths. key(centres (n,3)) gives the number of the length of each triangle."""
        def cut(q):
            if q is None or not q.tris: return {}
            p,n,c,k,u,t=q.arrays(); g=np.asarray(key(p[t].mean(1))).astype(int); out={}
            for v in np.unique(g):
                f=t[g==v]; ids,back=np.unique(f,return_inverse=True); o=Soup(); o.P,o.N,o.C,o.K,o.U,o.T,o.n=[p[ids]],[n[ids]],[c[ids]],[k[ids]],[u[ids]],[back.reshape(-1,3)],len(ids); out[v]=o
            return out
        a,b=cut(soup),cut(far)
        for v in sorted(set(a)|set(b)): s.piece(file,f'{name} {v}',a.get(v),b.get(v),**kw)
def rotmats(q):
    x,y,z,w=np.asarray(q,float).T; return np.stack([np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],-1),np.stack([2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],-1),np.stack([2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1)],-2)
def rowarrays(rows):
    r=rows.r; return dict(part=np.array([q[0] for q in r]),p=np.array([q[1] for q in r],float).reshape(-1,3),q=np.array([q[2] for q in r],float).reshape(-1,4),s=np.array([q[3] for q in r],float).reshape(-1,3),tint=np.array([q[4] for q in r],float).reshape(-1,3),flags=np.array([q[5] for q in r]))
def blockers(w,parts,rubble,path):
    """Coarse stand-ins of everything for the light: the middle or last level of each part, near meshes of the pieces."""
    A=rowarrays(w.rows); X=[];T=[];C=[];n=0
    for id in np.unique(A['part']):
        if id in(70,82,83,78,77,94): continue
        if id in parts: L=parts[id]; m=L[-1] if len(L)>2 else L[min(1,len(L)-1)]; p,_,c,_,_,t=m.arrays()
        elif id in rubble: r=rubble[id][-1]; p,c,t=r['position'],r['ink'][:,:3].astype(float),r['index'].reshape(-1,3)
        else: continue
        i=np.flatnonzero(A['part']==id); R=rotmats(A['q'][i]); v=np.einsum('nij,nkj->nki',R,p[None]*A['s'][i][:,None])+A['p'][i][:,None]; X.append(v.reshape(-1,3)); T.append((t[None]+np.arange(len(i))[:,None,None]*len(p)).reshape(-1,3)+n); C.append(np.tile(c[t].mean(1),(len(i),1))); n+=v.shape[0]*v.shape[1]
    for q in w.pieces:
        if q['near'] is None or q['kind'] in('ship',): continue
        p,_,c,_,_,t=q['near'].arrays(); X.append(p); T.append(t+n); C.append(c[t].mean(1)); n+=len(p)
    np.savez(path+'.tmp.npz',xyz=np.concatenate(X).astype('f4'),tri=np.concatenate(T).astype('i4'),rgb=np.clip(np.concatenate(C),0,255).astype('u1')); os.replace(path+'.tmp.npz',path); print('blockers',sum(len(t) for t in T),'triangles',os.path.getsize(path),'bytes')
def trace(points,normals,extra=(),reuse=False):
    """Light of trace.py. reuse: points that were there last time keep their light, only new ones are traced."""
    P=np.asarray(points,'f4'); N=np.asarray(normals,'f4'); key=np.ascontiguousarray(np.concatenate([np.round(P*200),np.round(N*20)],1).astype('i4')); view=lambda k:k.view([('',k.dtype)]*k.shape[1]).ravel(); out=np.zeros((len(P),10),np.uint8); todo=np.ones(len(P),bool); f=SCR+'/lit.npz'
    if reuse and os.path.exists(f):
        
        with np.load(f) as z: old={k:z[k] for k in ('key','light')}
        a=view(old['key']); o=np.argsort(a); q=view(key); at=np.searchsorted(a[o],q).clip(0,len(a)-1); same=a[o][at]==q; out[same]=old['light'][o[at[same]]]; todo=~same; print('light kept for',int(same.sum()),'new',int(todo.sum()))
    # Corners at one place with one normal get one light: fewer rays, and no noise between them.
    if todo.any(): _,first,back=np.unique(view(key[todo]),return_index=True,return_inverse=True); print('traced',len(first),'of',int(todo.sum())); np.savez(SCR+'/points.npz',p=P[todo][first],n=N[todo][first]); subprocess.run([sys.executable,WEB+'/tools/shore/ground/trace.py',SCR+'/points.npz',SCR+'/light.npz',*extra],check=True); out[todo]=np.load(SCR+'/light.npz')['light'][back.reshape(-1)]
    np.savez(f+'.tmp.npz',key=key,light=out); os.replace(f+'.tmp.npz',f); return out
_H=None
def live(x,z):
    """The ground as package a has it now."""
    global _H
    if _H is None: _H=np.load(S+'/a/height.npy')
    return ground(x,z,_H)
def seat(x,z,sink=0.): return np.array([x,float(live(x,z))-sink,z])
def tilt(up,yaw=0.):
    """Upright thing with its axis a little off plumb, turned by yaw."""
    up=unit(up); x=unit(np.cross(up,(0,0,1))) if abs(up[2])<.9 else unit(np.cross((1,0,0),up)); z=np.cross(x,up); return np.stack([x,up,z],1)@turn(yaw)
def sunk(p,n,seed=0): pass
