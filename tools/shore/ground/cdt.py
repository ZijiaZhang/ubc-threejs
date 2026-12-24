"""Error-driven Delaunay mesh inside a fixed boundary. Boundary edges are forced by flips, never split."""
import numpy as np
from scipy.spatial import Delaunay
orient=lambda p,q,r:(q[...,0]-p[...,0])*(r[...,1]-p[...,1])-(q[...,1]-p[...,1])*(r[...,0]-p[...,0])
def flip_in(P,T,missing):
    """Force edges into the triangulation T by flipping the diagonals that cross them (Sloan)."""
    T=[tuple(map(int,t)) for t in T]; edge={}
    def add(i):
        a,b,c=T[i]
        for u,v in((a,b),(b,c),(c,a)): edge[u,v]=i
    for i in range(len(T)):
        a,b,c=T[i]
        if orient(P[a],P[b],P[c])<0: T[i]=(a,c,b)
        add(i)
    around={}
    for i,t in enumerate(T):
        for v in t: around.setdefault(v,set()).add(i)
    X=[(float(x),float(y)) for x,y in P]
    def o(a,b,c): (ax,ay),(bx,by),(cx,cy)=X[a],X[b],X[c]; return (bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
    cross=lambda a,b,u,v:o(a,b,u)*o(a,b,v)<-1e-15 and o(u,v,a)*o(u,v,b)<-1e-15
    for a,b in missing:
        if (a,b) in edge or (b,a) in edge: continue
        todo=[]
        for i in around[a]:
            t=T[i]; k=t.index(a); u,v=t[(k+1)%3],t[(k+2)%3]
            if cross(a,b,u,v): todo=[(u,v)]; break
        if not todo: raise ValueError(f'vertex on a fixed edge {X[a]} {X[b]}')
        while True:                                       # walk to b
            u,v=todo[-1]; j=edge[v,u]; w=next(x for x in T[j] if x not in(u,v))
            if w==b: break
            todo.append((u,w) if cross(a,b,u,w) else (w,v))
        guard=0
        while todo:
            guard+=1
            if guard>20000: raise ValueError('flip loop')
            u,v=todo.pop(0); i,j=edge.get((u,v)),edge.get((v,u))
            if i is None or j is None: continue
            p=next(x for x in T[i] if x not in(u,v)); q=next(x for x in T[j] if x not in(u,v))
            if o(p,q,u)*o(p,q,v)>=0 or abs(o(p,q,u))<1e-12 or abs(o(p,q,v))<1e-12: todo.append((u,v)); continue
            for e in((u,v),(v,u)): del edge[e]
            T[i]=(p,u,q); T[j]=(q,v,p); add(i); add(j)
            around[u].discard(j); around[v].discard(i); around[p].add(j); around[q].add(i)
            if {p,q}!={a,b} and cross(a,b,p,q): todo.append((p,q))
    return np.array(T,'i4')
def inside(P,E,Q):
    """Even-odd test of points Q against boundary edges E."""
    a,b=P[E[:,0]],P[E[:,1]]; hit=np.zeros(len(Q),bool)
    for s in range(0,len(Q),4096):
        q=Q[s:s+4096,None]; c=(a[None,:,1]>q[...,1])!=(b[None,:,1]>q[...,1])
        with np.errstate(divide='ignore',invalid='ignore'): x=a[None,:,0]+(q[...,1]-a[None,:,1])*(b[:,0]-a[:,0])/(b[:,1]-a[:,1])
        hit[s:s+4096]=((c&(q[...,0]<x)).sum(1)&1)>0
    return hit
def mesh(P0,E0,y0,seed,C,yC,tol,rounds=18,cap=None):
    """P0,y0 fixed vertices, E0 fixed edges, seed indices into candidates C with heights yC and tolerances tol."""
    clear=np.ones(len(C),bool); n0=len(P0)
    # keep candidates out of the circles over the fixed edges, so that those edges stay Delaunay
    a,b=P0[E0[:,0]],P0[E0[:,1]]; m=(a+b)/2; r2=((a-b)**2).sum(1)/4
    for s in range(0,len(C),8192): d=((C[s:s+8192,None]-m[None])**2).sum(2); clear[s:s+8192]=(d>r2*1.0001+.02).all(1)
    use=np.zeros(len(C),bool); use[seed]=True; use&=clear; left=clear&~use
    for k in range(rounds):
        ids=np.flatnonzero(use); P=np.concatenate([P0,C[ids]]); y=np.r_[y0,yC[ids]]; D=Delaunay(P)
        r=np.flatnonzero(left); 
        if not len(r): break
        s=D.find_simplex(C[r]); ok=s>=0; r,s=r[ok],s[ok]; M=D.transform[s]; w=np.einsum('nij,nj->ni',M[:,:2],C[r]-M[:,2]); w=np.c_[w,1-w.sum(1)]
        e=np.abs((y[D.simplices[s]]*w).sum(1)-yC[r])/tol[r]; bad=e>1
        if not bad.any(): break
        r,s,e=r[bad],s[bad],e[bad]; o=np.lexsort((-e,s)); first=np.r_[True,s[o][1:]!=s[o][:-1]]; new=r[o[first]]
        use[new]=True; left[new]=False
        if cap and use.sum()>cap: break
    ids=np.flatnonzero(use); P=np.concatenate([P0,C[ids]]); y=np.r_[y0,yC[ids]]; T=Delaunay(P).simplices.astype('i4')
    K=set(map(tuple,np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1).tolist())); miss=[(int(u),int(v)) for u,v in E0 if (min(u,v),max(u,v)) not in K]
    if miss: T=flip_in(P,T,miss)
    s=orient(P[T[:,0]],P[T[:,1]],P[T[:,2]]); T[s<0]=T[s<0][:,[0,2,1]]; T=T[abs(s)>1e-9]
    T=T[inside(P0,E0,P[T].mean(1))]; return P,y,T,len(miss),ids
