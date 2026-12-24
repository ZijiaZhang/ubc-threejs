"""What lies under and behind the rows: the dark sheet, the undergrowth grid, ground heights for what grows by the grid, the page trees that go
-> b/stage/canopy.bin, canopy-s.bin, flora.bin, edge.bin, old.bin and b/flora.npz. python floor.py"""
import gzip,struct
from rows import *
from files import pack,plane,DST
import domain as dm
H,W=Dm['chm'].shape; noise=lambda s,seed:nd.zoom(np.random.default_rng(seed).random((H//s+2,W//s+2)),s,order=1)[:H,:W]
yy2=height(np.arange(W)[None]*2.+dm.GX+1,np.arange(H)[:,None]*2.+dm.GZ+1)
def grid_height(step):
    "ground on a coarse grid"
    n=step; j,i=np.mgrid[0:NZ//n+1,0:NX//n+1]; g=nd.uniform_filter(HH,max(1,n//2)); return g[(j*n).clip(0,NZ-1),(i*n).clip(0,NX-1)]
DEEP=nd.distance_transform_edt(Dm['wood'])*2.
def sheet(name,S,keep):
    "8 or 16 m grid at .72 of the canopy, falling to the ground at every edge; crowns as humps"
    k=S//2; m=lambda a,f=np.mean:f(a[:H//k*k,:W//k*k].reshape(H//k,k,W//k,k),axis=(1,3)); chm=np.where(Dm['wood'],Dm['chm'],0); s=nd.gaussian_filter(nd.maximum_filter(chm,3),2.)*.78; s=np.minimum(s,nd.gaussian_filter(nd.minimum_filter(np.where(Dm['wood'],s,0),5),1.5)+2.); top=m(s); y=m(yy2); depth=np.minimum(m(DEEP,np.min),m(Dm['dl'],np.min)); top=np.minimum(top,1.5+.36*np.maximum(depth-9,0)); use=(m(Dm['wood'].astype(float))>.6)&(top>3)&(m(Dm['solid'].astype(float))==0)&m(keep.astype(float),np.max).astype(bool); lab,n=nd.label(use); size=nd.sum(use,lab,np.arange(n+1)); use&=size[lab]>3
    ys,xs=np.nonzero(nd.binary_dilation(use,np.ones((3,3)))); idx=np.full(use.shape,-1); idx[ys,xs]=np.arange(len(ys)); low=m(yy2,np.min); Y=np.where(use,y+top,low-1.2)[ys,xs]; a,b,c_,d=idx[:-1,:-1],idx[:-1,1:],idx[1:,:-1],idx[1:,1:]; ok=(a>=0)&(b>=0)&(c_>=0)&(d>=0)&(use[:-1,:-1]|use[:-1,1:]|use[1:,:-1]|use[1:,1:]); f=np.stack([a[ok],c_[ok],b[ok],b[ok],c_[ok],d[ok]],1).reshape(-1,3)
    used=np.unique(f); re=np.full(len(ys),-1); re[used]=np.arange(len(used)); f=re[f]; hy=(np.round(Y[used]/.25)*5).astype('<i2'); lum=np.clip(np.where(use,top,0)[ys,xs][used]/30,0,1); f=f[np.lexsort((f[:,0],))]
    pack(name,struct.pack('<4I4f',0x31435853,len(used),f.size,0,dm.GX+S/2,dm.GZ+S/2,float(S),.05)+plane(xs[used].astype('<u2'),True)+plane(ys[used].astype('<u2'),True)+plane(hy,True)+(np.round(lum*15)*17).astype('u1').tobytes()+plane(f.reshape(-1).astype('<u4'),True)); print('  sheet',S,len(used),'points',len(f),'triangles')
def flora():
    wood,dl,dr,de=Dm['wood'],Dm['dl'],Dm['dr'],Dm['open']; near=(dl<=46)|(de<=14); K=np.zeros((H,W),'u1'); inner=nd.distance_transform_edt(wood)*2; outer=nd.distance_transform_edt(~wood)*2
    asphalt=np.zeros((H,W),bool); ox=(X0-dm.GX)//2; asphalt[:,ox:ox+NX//2]=(np.isin(GK,(11,13,14,15,21,22,23)).reshape(NZ//2,2,NX//2,2).mean((1,3))>.2); da=nd.distance_transform_edt(~asphalt)*2; hard=np.zeros((H,W),bool); hard[:,ox:ox+NX//2]=(HARD|GRAVEL).reshape(NZ//2,2,NX//2,2).any((1,3))
    gx=nd.sobel(nd.gaussian_filter(yy2,1.),1)/16; gz=nd.sobel(nd.gaussian_filter(yy2,1.),0)/16; slope=np.hypot(gx,gz); a,b,c=noise(6,11),noise(8,12),noise(4,13)
    # ferns want a wood: no strip of trees on a mown median, and a hand's breadth of grass beside asphalt
    disk=np.hypot(*np.mgrid[-4:5,-4:5])<=4.2; mown=np.zeros((H,W),bool); mown[:,ox:ox+NX//2]=((GK==0)|(GK>=2)&(GK<=8)).reshape(NZ//2,2,NX//2,2).mean((1,3))>.6; wood=nd.binary_opening(wood,disk)&~(mown&(dr<13))&(da>2.4)
    inner=nd.distance_transform_edt(wood)*2; outer=nd.distance_transform_edt(~wood)*2
    base=Dm['mine']&~hard&~Dm['solid']&~Dm['blockf']&~Dm['shore']&~Dm['homes']&~Dm['village']; deep=wood&~near
    K[wood&base]=1; K[wood&base&nd.binary_opening(slope>.42,iterations=2)]=11
    # the face of the wood towards roads and open ground: bushes and brush with brambles between them, on a grass shoulder that is never quite straight
    shoulder=4.2+3.4*b; face=base&(da>shoulder+1.6)&(dl>4.)&((outer<4.5)&(outer>0)|wood&(inner<7))&((dr<44)|(de<9)); K[face]=np.where(c[face]>.5,12,13); K[face&(dr>30)&(b>.62)]=3
    fringe=base&(K==0)&(da>2.6)&(dl>2.2)&(nd.distance_transform_edt(~face)*2<=5.2); K[fringe]=6
    trail=wood&base&(dl<4)&(dr>9)&(K!=12)&(K!=13); K[trail&(c>.45)]=3; K[(dl<1.9)|hard]=0; K[deep&base]=1
    D=np.zeros((H,W),bool); D[deep&base]=True
    i0,i1=(250-dm.GX)//2,W; j0,j1=0,H; q=K[j0:j1,i0:i1]; print('  flora ha',{int(k):round(float((q==k).sum()*4e-4),1) for k in np.unique(q)},q.shape); x0,z0=dm.GX+2.*i0,dm.GZ+2.*j0
    # the deep wood: bit 7, its trees grow by the grid as well
    q=q|(D[j0:j1,i0:i1]*128).astype('u1'); pack('flora.bin',struct.pack('<4I4f',0x31464853,q.shape[1],q.shape[0],2,x0,z0,2.,8.)+q.tobytes()); np.savez(OUT+'flora.npz',K=q&127,deep=q>127,x0=x0,z0=z0)
    # ground and canopy height on 8 m for bushes and deep trees
    S=8; gw,gh=q.shape[1]*2//S+2,q.shape[0]*2//S+2; X=x0+np.arange(gw)*S; Z=z0+np.arange(gh)*S; y=height(X[None],Z[:,None],nd.uniform_filter(HH,3)); need=nd.zoom(((q>127)|(q==12)|(q==13)).astype(float),.25,order=0)>0; need=nd.binary_dilation((lambda a:np.pad(a,((0,gh-a.shape[0]),(0,gw-a.shape[1]))))(((q>127)|(q==12)|(q==13))[:q.shape[0]//4*4,:q.shape[1]//4*4].reshape(q.shape[0]//4,4,q.shape[1]//4,4).any((1,3))),np.ones((3,3))); idx=nd.distance_transform_edt(~need,return_distances=False,return_indices=True); y=np.where(need,y,y[tuple(idx)]); 
    for j in range(gh): # flat where nobody asks
        r=need[j]; 
        if r.any(): i=np.maximum.accumulate(np.where(r,np.arange(gw),-1)); y[j]=np.where(i>=0,y[j][np.maximum(i,0)],y[j][np.argmax(r)])
        else: y[j]=0
    t=nd.maximum_filter(np.where(Dm['wood'],Dm['chm'],0),5); tj=((Z+4-dm.GZ)/2).astype(int).clip(0,H-1); ti=((X+4-dm.GX)/2).astype(int).clip(0,W-1); tall=np.where(need,np.round(t[tj[:,None],ti[None]]/4)*8,0).clip(0,255).astype('u1'); v=(np.round(y/.15)*3).astype('<i2'); pack('edge.bin',struct.pack('<4I4f',0x31454853,gw,gh,0,x0,z0,float(S),.05)+plane(v,True)+tall.tobytes())
def old():
    man=json.loads(open(PAGE+'trees/cells/index.json',encoding='utf8').read()); b=np.frombuffer(gzip.decompress(open(PAGE+'trees/cells/trunks.bin','rb').read()),'u1').reshape(35,-1); t=b[4]&127; r=b[5:17].T.copy().view('<f4'); ids=np.cumsum((b[:4].astype('u4')*np.array([1,256,65536,1<<24],'u4')[:,None]).sum(0).astype('i4')); x,z=r[:,0],r[:,2]; q=cell(x,z); in_=(x>250)&(x<2304)&(z>-1536)&(z<3328); mine=in_&Dm['mine'][q]; fir=(t>=34)&(t<=37); zone=mine&(Dm['homes'][q]|Dm['village'][q]|Dm['blockf'][q])
    R=np.load(OUT+'rows.npz'); T=cKDTree(np.c_[R['x'],R['z']]); d=T.query(np.c_[x,z])[0]; near=(Dm['dl'][q]<=46)|(Dm['open'][q]<=16); hide=zone|mine&near&(fir|(d<5)); hide|=in_&Dm['blockf'][q]; hide&=t!=127
    i=np.sort(ids[hide]); np.savez(OUT+'hidden.npz',x=x[hide],z=z[hide],id=ids[hide]); print('  page trees that go',hide.sum(),dict(zip(*np.unique(t[hide],return_counts=True))),'stay in my area',(mine&~hide).sum()); pack('old.bin',struct.pack('<4I',0x314f4853,len(i),0,0)+plane(i.astype('<u4'),True)+plane(np.full(len(i),-32768,'<i2')))
if __name__=='__main__':
    reachable=(Dm['dl']<150)|(Dm['open']<70); sheet('canopy.bin',8,reachable); sheet('canopy-s.bin',16,(Dm['dl']<110)|(Dm['open']<50)); flora(); old()
