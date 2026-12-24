"""Every crown of the cliff woods: place, height, spread, species and lean. Writes e/crowns.npz.
Crown tops come from the 2016 height survey (2 m), the lower storey between them is filled by a fixed seed. Old firs of the page on
the strip are replaced by trees of this package at the same place. The light blockers occ/e.npz come from export.py rows, which moves some roots.
python crowns.py"""
import gzip,json,os,sys
os.environ.setdefault('OMP_NUM_THREADS','4')
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
WEB_=Path(__file__).resolve().parents[3]; SH=Path(os.environ.get('SHORE',WEB_.parent)); ED=SH.parent/'edge'; P=Path(os.environ['PROJECT'] if 'PROJECT' in os.environ else WEB_ if (WEB_/'public/trees').exists() else Path(os.path.realpath(WEB_/'node_modules')).parent)/'public'
OUT=SH/'e'; X0,Z0=-1280,-1536
SPECIES=('maple','alder','cedar','fir')

class Ground:
    """1 m heights: a's final ones when they exist, else the study's. Outside the strip the page's own ground."""
    def __init__(s):
        q=np.load(ED/'beach/ground/S-all.npz'); s.ins=q['ins']; h=np.where(q['ins'],q['S'],np.load(OUT/'outer.npy')) # outer.npy: outer.py
        i_=SH/'a/inside.npy'
        if i_.exists() and np.load(i_,mmap_mode='r').shape==h.shape: s.ins=np.load(i_)|s.ins
        f=SH/'a/height.npy'; s.source='study'
        if f.exists():
            a=np.load(f,mmap_mode='r')
            if a.shape==h.shape: a=np.asarray(a,'f4'); ok=np.isfinite(a)&s.ins; h=np.where(ok,a,h); s.source='a'
        bad=~np.isfinite(h); i=nd.distance_transform_edt(bad,return_distances=False,return_indices=True); h=h[tuple(i)]
        s.h=h.astype('f4'); s.d_in=nd.distance_transform_edt(~s.ins)
    def at(s,x,z,g=None):
        g=s.h if g is None else g; u=np.clip(np.asarray(x)-X0,0,g.shape[1]-1.001); v=np.clip(np.asarray(z)-Z0,0,g.shape[0]-1.001); i,j=u.astype(int),v.astype(int); a,b=u-i,v-j
        return g[j,i]*(1-a)*(1-b)+g[j,i+1]*a*(1-b)+g[j+1,i]*(1-a)*b+g[j+1,i+1]*a*b

def cellof(x,z): return ((np.asarray(z)-Z0)/2).astype(int).clip(0,2431),((np.asarray(x)-X0)/2).astype(int).clip(0,1791)
def poly(points,grow=0):
    from PIL import Image,ImageDraw
    im=Image.new('L',(1792,2432)); ImageDraw.Draw(im).polygon([((x-X0)/2,(z-Z0)/2) for x,z in points],fill=1); m=np.array(im)>0
    return nd.distance_transform_edt(~m)*2<=grow if grow else m

def spread(h,sp,rng):
    k=np.array([[.34,1.6],[.24,1.5],[.135,1.7],[.115,1.6]])[sp]; top=np.array([9.8,6.,6.,6.4])[sp]
    return np.minimum(h*k[:,0]+k[:,1],top)*rng.uniform(.9,1.12,len(h))

def blockers(X,Y,Z,H,R,Sp,LX,LZ,clear,bare):
    """occ/e.npz from the trees the page draws (export.py rows calls this): leaf clumps in each crown, about 40 % closed seen from below, plus the trunk. A wood floor in the page needs to stay readable without eyes that adapt. Nothing hangs below the cut over the ways, a dead tree is only its trunk."""
    rng=np.random.default_rng(41); V=[];T_=[];C=[];n=0; gold=2.399963; tone=np.array([[96,122,52],[104,128,62],[62,84,42],[52,74,42]],'u1')
    for x,z,yy,h,r_,k,a,b,free,dead in zip(X,Z,Y,H,R,Sp,LX,LZ,clear,bare):
        c0,c1=((.30,1.),(.36,1.),(.10,1.),(.28,1.))[k]; c0=max(c0,min(free/h+.06,.7)); cnt=9 if r_<4 else 14; i=np.arange(cnt)+.5; u=rng.random((cnt,3)); f=i/cnt; hy=c0+(c1-c0)*f
        if not dead:
            prof=np.sqrt(np.clip(1-((f-.42)/.60)**2,0.04,1)) if k<2 else np.clip(1.06-f,.05,1)**.8
            rr=r_*prof*np.sqrt(u[:,0]); th=gold*i+u[:,1]*2; p=np.c_[x+a*hy*h+rr*np.cos(th),yy+hy*h,z+b*hy*h+rr*np.sin(th)]; side=r_*(.62 if k<2 else .50)*prof**.5*(.8+.5*u[:,2]); w=rng.normal(size=(cnt,3)); w[:,1]*=.45; w/=np.linalg.norm(w,axis=1,keepdims=True); nrm=np.c_[w[:,0]*.7,np.abs(w[:,1])+.75,w[:,2]*.7]; nrm/=np.linalg.norm(nrm,axis=1,keepdims=True)
            t1=np.cross(nrm,w[:,[2,0,1]]+.01); t1/=np.linalg.norm(t1,axis=1,keepdims=True); t2=np.cross(nrm,t1); tri=np.stack([p+side[:,None]*(t1*np.cos(q)+t2*np.sin(q)) for q in(0,2.094,4.189)],1); V.append(tri.reshape(-1,3)); T_.append(np.arange(3*cnt).reshape(-1,3)+n); C.append(np.repeat(tone[k][None],cnt,0)); n+=3*cnt
        rt=.05+.011*h; q=np.array([0,2.094,4.189]); ring=np.c_[np.cos(q),np.zeros(3),np.sin(q)]*rt; top=ring*.4+[a*.7*h,.7*h,b*.7*h]; V.append(np.r_[ring+[x,yy-.3,z],top+[x,yy,z]]); T_.append(np.array([[0,1,3],[1,4,3],[1,2,4],[2,5,4],[2,0,5],[0,3,5]])+n); C.append(np.repeat(np.uint8([[92,80,66]]),6,0)); n+=6
    V,T_,C=np.concatenate(V).astype('f4'),np.concatenate(T_).astype('i4'),np.concatenate(C).astype('u1'); np.savez_compressed(SH/'occ/e.tmp.npz',xyz=V,tri=T_,rgb=C); os.replace(SH/'occ/e.tmp.npz',SH/'occ/e.npz'); print('  blockers',len(X),'trees',len(T_),'triangles',os.path.getsize(SH/'occ/e.npz'),'bytes')

def main():
    rng=np.random.default_rng(41); G=Ground(); c=np.load(ED/'chm.npz'); chm=np.where(c['ok']&(c['chm']<62)&(c['chm']>-1),c['chm'],0).astype('f4')
    zn=np.load(ED/'beach/ground/zone.npz'); lab,_=nd.label(zn['zone']); main=lab==lab[(1200-Z0)//2,(-90-X0)//2]; sea=zn['sea']; land=main&~sea
    near=nd.distance_transform_edt(~land)*2; area=(near<=40)&~sea
    # houses are high in the survey too: leave 4 m around every mapped outline, and the towers and huts of the beach
    pl=json.loads((P/'places.json').read_text('utf-8')); hard=np.zeros_like(sea)
    from PIL import Image,ImageDraw
    im=Image.new('L',(1792,2432)); d=ImageDraw.Draw(im)
    for b in pl['buildings']:
        for ring in b['polygons']: d.polygon([((ring[i]-X0)/2,(ring[i+1]-Z0)/2) for i in range(0,len(ring),2)] if not isinstance(ring[0],(list,tuple)) else [((x-X0)/2,(z-Z0)/2) for x,z in ring],fill=1)
    hard=nd.binary_dilation(np.array(im)>0,iterations=3)
    free=np.zeros_like(sea)
    west,north=[json.load(open(ED/f'beach/{w}/beach.json',encoding='utf-8')) for w in('west','north')]
    for x,z,r in [(-582,-446,7),(-198.5,-782,7),(-568,473,9),(2272,-1176,18),(831,-1408,4)]: free[cellof(x+0.,z+0.)]=1; j,i=cellof(x,z); k=int(r/2)+1; yy,xx=np.ogrid[-k:k+1,-k:k+1]; free[j-k:j+k+1,i-k:i+k+1]|=(yy*yy+xx*xx)*4<=r*r
    # the slide north of the breakwater has grown since the flight: bare to y 42, with a band of bushes at y 18 to 24
    y2=G.at(*(np.meshgrid(np.arange(1792)*2+X0+1,np.arange(2432)*2+Z0+1))); xx,zz=np.meshgrid(np.arange(1792)*2+X0+1,np.arange(2432)*2+Z0+1)
    slide=(xx<-694)&(xx>-775)&(zz>62)&(zz<206)&(y2<43); bare=slide.copy()
    for s in west['cliff']['scars']:
        (x,z),(w,h)=s['at'],s['size']; bare|=((xx-x)/(w*.42))**2+((zz-z)/(h*.42))**2<1
    lots=np.zeros_like(sea)
    for z in north['zones']:
        if z['kind'] in('asphalt','lawn','gravel'): lots|=poly([(q[0],q[-1]) for q in z['poly']])
    s=nd.gaussian_filter(np.where(hard|free,0,chm),.7); ok=area&~hard&~free&~bare
    pk=(s==nd.maximum_filter(s,size=3))&(s>5)&ok; j,i=np.nonzero(pk); x=i*2+X0+1.+rng.uniform(-.8,.8,len(i)); z=j*2+Z0+1.+rng.uniform(-.8,.8,len(i)); h=np.maximum(s[j,i],nd.maximum_filter(chm,3)[j,i]*.97); mean=nd.uniform_filter(s,5)[j,i]; sharp=(h-mean)/np.maximum(h,8)
    print('survey crowns',len(x))
    # the page's own trees here
    b=np.frombuffer(gzip.decompress((P/'trees/cells/trunks.bin').read_bytes()),'u1').reshape(35,-1); t=b[4]&127; r=b[5:17].T.copy().view('<f4'); ax=b[17:35].T.copy().view('<i2').reshape(-1,9)/2048; ids=np.cumsum((b[:4].astype('u4')*np.array([1,256,65536,1<<24],'u4')[:,None]).sum(0).astype('i4'))
    jj,ii=cellof(r[:,0],r[:,2]); on=(near[jj,ii]<=40)&~sea[jj,ii]; fir=on&(t>=34)&(t<=37); keep=on&~fir&(t!=127); print('page trees near',on.sum(),'firs to replace',fir.sum(),'kept',keep.sum())
    fh=np.abs(ax[fir,4])*np.array([9.3,8.4,19.4,14.3])[t[fir]-34]; fx,fz=r[fir,0],r[fir,2]
    # an old fir stays at its place; the survey crown next to it is the same tree
    wood=nd.gaussian_filter((s>4).astype('f4'),2)
    T=cKDTree(np.c_[fx,fz]); dd,_=T.query(np.c_[x,z]); pick=dd>5; jf,if_=cellof(fx,fz); fy=~bare[jf,if_]
    px=np.r_[fx[fy],x[pick]]; pz=np.r_[fz[fy],z[pick]]; ph=np.r_[np.maximum(fh[fy],s[jf,if_][fy]*.9),h[pick]]; old=np.r_[np.ones(fy.sum(),bool),np.zeros(pick.sum(),bool)]
    q=cellof(px,pz); ps=(ph-nd.uniform_filter(s,5)[q])/np.maximum(ph,8)
    kt=cKDTree(np.c_[r[keep,0],r[keep,2]])
    m=kt.query(np.c_[px,pz])[0]>3.5; px,pz,ph,ps,old=(a[m] for a in(px,pz,ph,ps,old))
    # zones: foot belt within 26 m of the open beach or below y 9, upper third, slope between
    q=cellof(px,pz); y=G.at(px,pz); rim=nd.maximum_filter(nd.gaussian_filter(np.where(area,y2,0),2),81)[q]; open_=nd.distance_transform_edt(~((y2<5.)&(s<3)|sea))*2; do=open_[q]
    zone=np.where((y<9)|(do<20),0,np.where((y>.62*rim)&(ph>27),2,1)); sp=np.zeros(len(px),int); banks=px>1230
    share={0:(.30,.55,.15,0),1:(.40,.20,.22,.18),2:(.36,.04,.12,.48)}
    for k in range(3):
        for bank in(False,True):
            m=np.flatnonzero((zone==k)&(banks==bank)); n=len(m)
            if not n: continue
            score=ps[m]+rng.normal(0,.035,n)+.006*(ph[m]-22)+ (.03 if k==2 else 0); o=np.argsort(-score); w=np.array(share[k]); w=w[[3,2,0,1]] if k else w[[2,3,0,1]]; code=(3,2,0,1) if k else (2,3,0,1); e=np.r_[0,np.round(np.cumsum(w)*n).astype(int)]
            for a,bb,co in zip(e[:-1],e[1:],code): sp[m[o[a:bb]]]=co
    tall=(ph>31)&(sp<2); sp[tall]=np.where(rng.random(tall.sum())<.6,3,2); low=(ph<9)&(sp==3); sp[low]=1
    # lower storey: the largest holes of the closed canopy are filled first, until none is wider than 4 m
    rad=spread(ph,sp,rng); X,Z,Hh,Sp,R=[list(a) for a in(px,pz,ph,sp,rad)]; can=(nd.gaussian_filter(chm*ok,1.)>4.5)&ok; hole=np.kron(can,np.ones((2,2),bool)); n0=len(X)
    # no trunk on roads, paths, lawns of the page, trails; crowns may hang over them
    kd=np.load(OUT/'kind.npy'); way=np.isin(kd,(5,7,8,11,12,13,14,15,16,17,18,19))&~G.ins; tr=np.ones(kd.shape,bool)
    for l in json.load(open(ED/'beach/ground/out/trails.json'))+[[(q[0],q[-1]) for q in l] for l in [next(b for b in west['built'] if b['id']=='trail6_stairs')['line_xyz']]]:
        l=np.array(l,float)[:,:2]; d=np.r_[0,np.cumsum(np.hypot(*np.diff(l,axis=0).T))]; q=np.arange(0,d[-1],.5); tr[np.rint(np.interp(q,d,l[:,1])-Z0).astype(int).clip(0,tr.shape[0]-1),np.rint(np.interp(q,d,l[:,0])-X0).astype(int).clip(0,tr.shape[1]-1)]=False
    trail=nd.distance_transform_edt(tr); np.save(OUT/'trail.npy',trail.astype('f4')); banned=nd.binary_dilation(way,iterations=2)|(trail<1.8)
    def stamp(x,z,r):
        i,j=(x-X0),(z-Z0); k=int(r)+1; a,b=int(i),int(j); v,u=np.ogrid[b-k:b+k+1,a-k:a+k+1]; sl=np.s_[max(b-k,0):b+k+1,max(a-k,0):a+k+1]; w=((u-i)**2+(v-j)**2<=r*r)[max(k-b,0):,max(k-a,0):]; t=hole[sl]; t&=~w[:t.shape[0],:t.shape[1]]
    for a in zip(X,Z,R): stamp(a[0],a[1],a[2]*.86)
    for least in(5,4,3.2,2.6,2.2,2.,2.,2.):
        e=nd.distance_transform_edt(hole); q=np.where(banned[:-1,:-1],0,e); pkj,pki=np.nonzero((q==nd.maximum_filter(q,size=7))&(q>=least)); o=np.argsort(-q[pkj,pki]); added=0
        for f in o:
            jj_,ii_=pkj[f],pki[f]; e_=e[jj_,ii_]
            if not hole[jj_,ii_]: continue
            x=ii_+X0+rng.uniform(-.4,.4); z=jj_+Z0+rng.uniform(-.4,.4); cj,ci=min((jj_)//2,2431),min(ii_//2,1791); hh=chm[max(cj-1,0):cj+2,max(ci-1,0):ci+2].max()
            if hh<4.5: hole[jj_,ii_]=False; continue
            yy=G.h[jj_,ii_]; foot=yy<9 or open_[cj,ci]<20; hh*=rng.uniform(.66,.94); w=np.array((.38,.50,.12,0) if foot else (.42,.24,.28,.06) if hh<20 else (.40,.06,.34,.20)); w=w*(np.array([9.8,6,6,6.4])>=e_*.9)+1e-9; k=rng.choice(4,p=w/w.sum()); r_=float(np.clip(spread(np.array([hh]),np.array([k]),rng)[0],2.2,None)); X.append(x);Z.append(z);Hh.append(hh);Sp.append(k);R.append(r_); stamp(x,z,r_*.92); added+=1
        print('  holes over',least,'m:',added,'left open',round(hole.sum()*1e-4,1),'ha')
    X,Z,Hh,R=(np.array(a,'f8') for a in(X,Z,Hh,R)); Sp=np.array(Sp); N=len(X); print('crowns',n0,'+ lower storey',N-n0); kind=np.r_[np.where(old,2,0),np.ones(N-n0,int)]
    y=G.at(X,Z); g=nd.gaussian_filter(G.h,3); e=2.; nx=-(G.at(X+e,Z,g)-G.at(X-e,Z,g))/(2*e); nz=-(G.at(X,Z+e,g)-G.at(X,Z-e,g))/(2*e); sl=np.hypot(nx,nz)
    # broadleaf at the edge leans out to the light, downhill or towards the open beach
    os_=nd.gaussian_filter(open_,2); q=cellof(X,Z); gx=-nd.sobel(os_,1)[q]; gz=-nd.sobel(os_,0)[q]; l=np.hypot(gx,gz)+1e-6; edge=np.clip(1-open_[q]/14,0,1); lx=nx*.32*(Sp<2)+gx/l*edge*.36*(Sp<2)+rng.normal(0,.035,N); lz=nz*.32*(Sp<2)+gz/l*edge*.36*(Sp<2)+rng.normal(0,.035,N); a=np.hypot(lx,lz); f=np.minimum(1,.42/np.maximum(a,1e-6)); lx*=f; lz*=f
    keepm=(y>.9)&(y<120)&~hard[q]&~free[q]; print('dropped (too low, on houses)',(~keepm).sum())
    X,Z,Hh,R,Sp,kind,y,lx,lz=(a[keepm] for a in(X,Z,Hh,R,Sp,kind,y,lx,lz)); N=len(X)
    cov=~hole; print('trees',N,{SPECIES[k]:int((Sp==k).sum()) for k in range(4)},'height pct',np.percentile(Hh,[5,50,95]).round(1),'canopy ha',can.sum()*4e-4,'covered',round(1-hole.sum()/(can.sum()*4),3))
    np.savez_compressed(OUT/'crowns.npz',x=X.astype('f4'),z=Z.astype('f4'),y=y.astype('f4'),h=Hh.astype('f4'),r=R.astype('f4'),species=Sp.astype('u1'),kind=kind.astype('u1'),lx=lx.astype('f4'),lz=lz.astype('f4'),replaced=ids[fir],can=can,bare=bare,open=open_.astype('f4'),slide=slide)
if __name__=='__main__': main()
