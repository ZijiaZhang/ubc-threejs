"""Which old faces the shore replaces: the study's strip plus the land between beach and NW Marine Drive at Acadia and Spanish Banks.
Writes A/sel.npz (face numbers into old.npz) and checks that the border closes in plan."""
from lib import *
from scipy import ndimage as nd
from places import HEADS
ST=STUDY
o=np.load(ST/'old.npz'); t,k,c,pa=o['t'],o['k'],o['c'],o['paint']; pick=np.zeros(len(t),bool); pick[np.load(ST/'strip.npz')['face']]=True
cx,cz=t[:,[0,3,6]].mean(1),t[:,[2,5,8]].mean(1)
# the road (kind 11) as a height-free function of x: its north edge
def widen(x0,x1,z0,z1):
    m=(cx>x0)&(cx<x1)&(cz>z0)&(cz<z1)&(pa==0); road=m&(k==11)
    # raster at .5 m: road, then flood from the beach
    s=2; w,h=int((x1-x0)*s),int((z1-z0)*s); from PIL import Image,ImageDraw
    im=Image.new('L',(w,h)); d=ImageDraw.Draw(im)
    for i in np.flatnonzero(road): q=t[i]; d.polygon([((q[j]-x0)*s,(q[j+2]-z0)*s) for j in(0,3,6)],fill=1,outline=1)
    r=np.array(im)>0; lab,_=nd.label(~r); u=((cx[m]-x0)*s).astype(int),((cz[m]-z0)*s).astype(int); f=np.flatnonzero(m); L=lab[np.clip(u[1],0,h-1),np.clip(u[0],0,w-1)]
    north=np.bincount(lab[0]).argmax() if True else 0
    # the component of the beach: the most frequent one among sand faces
    sand=k[f]==9; north=np.bincount(L[sand&(L>0)]).argmax(); g=(L==north)&(k[f]!=11); return f[g]
for box in ((668,1012,-1470,-1340),(1222,2262,-1420,-1140)):
    q=widen(*box); new=q[~pick[q]]; print(box,'added',len(new),{int(v):int((k[new]==v).sum()) for v in np.unique(k[new])}); pick[q]=True
# d's stairs and ramps partly leave the old strip: 5 m on both sides of every course belong to the new ground, so that it can lie exactly under the treads
from scipy.spatial import cKDTree
c_=[np.array(q['points'])[:,[0,2]] for q in json.load(open(SHORE/'d/stair-ground.json')).values()]; T_=cKDTree(np.concatenate(c_))
free=(pa==0)&~np.isin(k,(11,13,14,15,16,17,18,19,20))&~pick; b0,b1=T_.data.min(0)-60,T_.data.max(0)+60; free&=(cx>b0[0])&(cx<b1[0])&(cz>b0[1])&(cz<b1[1]); f=np.flatnonzero(free); f=f[T_.query(np.c_[cx[f],cz[f]],distance_upper_bound=60)[0]<60]; v=t[f].reshape(-1,3,3)[:,:,[0,2]].astype('f8'); near=np.zeros(len(f),bool)
for w in((1,0,0),(0,1,0),(0,0,1),(.5,.5,0),(0,.5,.5),(.5,0,.5),(1/3,1/3,1/3)): near|=T_.query(np.einsum('i,nij->nj',np.array(w),v))[0]<5
print('beside the stairs',near.sum(),{int(q):int((k[f[near]]==q).sum()) for q in np.unique(k[f[near]])}); pick[f[near]]=True
# the wood round the trail heads: what the campus had there was a park lawn with a paved path, or bare mulch. Roads, their pavements and everything beyond them stay.
before=pick.copy()
for name,(x,z,r,far,kinds) in HEADS.items():
    m=~pick&(pa==0)&np.isin(k,kinds); f=np.flatnonzero(m&(abs(cx-x)<r+4)&(abs(cz-z)<r+4)); a_=np.arctan2(cz[f]-z,cx[f]-x); w=np.hypot(cx[f]-x,cz[f]-z)<r*(1+.07*np.sin(3*a_+x)+.05*np.sin(7*a_+z)); f=f[w]
    if far: f=f[np.logical_and.reduce([(cx[f]-px)*nx+(cz[f]-pz)*nz<0 for px,pz,nx,nz in far])]
    pick[f]=True; print('head',name,len(f),{int(q):int((k[f]==q).sum()) for q in np.unique(k[f])})
np.savez(A_/'heads.npz',face=np.flatnonzero(pick&~before).astype('i4'))
# faces between that would be left alone among new ones
for _ in range(3):
    f=np.flatnonzero((pa==0)&(k!=20)&(cx>b0[0])&(cx<b1[0])&(cz>b0[1])&(cz<b1[1])); f=f[T_.query(np.c_[cx[f],cz[f]],distance_upper_bound=60)[0]<60]; n_=np.ascontiguousarray(t[f].reshape(-1,3)[:,[0,2]]+0.).view('V8').ravel(); _,n_=np.unique(n_,return_inverse=True); n_=n_.reshape(-1,3); e=np.sort(np.concatenate([n_[:,[0,1]],n_[:,[1,2]],n_[:,[2,0]]]),1); q=e[:,0].astype('i8')*(n_.max()+1)+e[:,1]; own=np.tile(np.arange(len(f)),3); o_=np.argsort(q,kind='stable'); q,own=q[o_],own[o_]; m=q[1:]==q[:-1]; a_,b_=own[:-1][m],own[1:][m]; p_=pick[f]; cnt=np.bincount(a_[p_[b_]],minlength=len(f))+np.bincount(b_[p_[a_]],minlength=len(f)); more=~p_&(cnt>=2)&(((T_.query(np.c_[cx[f],cz[f]])[0]<9)|np.logical_or.reduce([np.hypot(cx[f]-h[0],cz[f]-h[1])<h[2]-3 for h in HEADS.values()])))&~np.isin(k[f],(3,11,12,13,14,15,16,17,18,19)); print('filled',more.sum()); pick[f[more]]=True
    if not more.any(): break
# closed in plan? vertices by x,z only
f=np.flatnonzero(pick&(k!=20)); V=t[f].reshape(-1,3)[:,[0,2]]+0.; key=np.ascontiguousarray(V).view('V8').ravel(); _,first,v=np.unique(key,return_index=True,return_inverse=True); PV=V[first]; F=v.reshape(-1,3)
a=np.abs((PV[F[:,1],0]-PV[F[:,0],0])*(PV[F[:,2],1]-PV[F[:,0],1])-(PV[F[:,2],0]-PV[F[:,0],0])*(PV[F[:,1],1]-PV[F[:,0],1]))/2; print('area ha',a.sum()/1e4,'degenerate',(a<1e-7).sum())
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); L=np.sort(E,1); q=L[:,0].astype('i8')*len(PV)+L[:,1]; u,i,n=np.unique(q,return_index=True,return_counts=True); print('edges used 1,2,3+',[(n==1).sum(),(n==2).sum(),(n>2).sum()]); rim=E[i[n==1]]
deg=np.bincount(rim.ravel()); print('rim vertices with odd degree',(deg%2==1).sum())
bad=np.flatnonzero(deg%2==1); print(PV[bad][:20])
# rim edges and the kept faces across
kf=np.flatnonzero(~pick&(pa==0)&(k!=20)&(cx>PV[:,0].min()-50)); kv=t[kf].reshape(-1,3)[:,[0,2]]+0.; kk=np.ascontiguousarray(kv).view('V8').ravel(); rv={PV[j].tobytes():j for j in np.unique(rim)}; hit=np.isin(kk,np.ascontiguousarray(PV[np.unique(rim)]).view('V8').ravel()); ni=np.full(len(kk),-1); ni[hit]=[rv[kk[j].tobytes()] for j in np.flatnonzero(hit)]; NF=ni.reshape(-1,3); side=set()
for a_,b_ in((0,1),(1,2),(2,0)):
    m=(NF[:,a_]>=0)&(NF[:,b_]>=0); side|=set(map(tuple,np.sort(NF[m][:,[a_,b_]],1).tolist()))
un=[e for e in rim.tolist() if (min(e),max(e)) not in side]; mid=np.array([PV[e].mean(0) for e in un]); ln=np.array([np.hypot(*(PV[e[0]]-PV[e[1]])) for e in un]); r=(abs(mid[:,0]+1280)<.01)|(abs(mid[:,0]-2304)<.01)|(abs(mid[:,1]+1536)<.01)|(abs(mid[:,1]-3328)<.01); print('rim edges',len(rim),'without a kept partner',len(un),'of these on the map rim',r.sum()); print(np.c_[mid,ln][~r][:12].round(2),'length',ln[~r].sum())
np.savez(A_/'sel.npz',face=np.flatnonzero(pick).astype('i4'))
