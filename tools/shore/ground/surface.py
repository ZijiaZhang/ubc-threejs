"""The new surface of the shore on 1 m nodes, plus a .5 m detail layer on the bare cliffs.  python surface.py  -> A/surf.npz, A/fine.npz
S      heights (row z+1536, column x+1280): 1 m survey, cliff relief, trails and stairs graded, joined to the old ground at the seam
fine   list of patches with extra height on .5 m nodes: rills, gullies and beds of the bare sand cliffs"""
from lib import *
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw
import places as L
from shapes import CREEK,slide,BOX
X0,Z0,W,H=-1280,-1536,3585,4865
DEEP=-3.5
smooth=lambda t:(lambda u:u*u*(3-2*u))(np.clip(t,0,1))
def at(S,x,z,order=1): return nd.map_coordinates(S,[np.asarray(z)-Z0,np.asarray(x)-X0],order=order,mode='nearest')
def mask(polys,scale=1,box=None):
    x0,z0,x1,z1=box or (X0,Z0,X0+W-1,Z0+H-1); im=Image.new('L',(int((x1-x0)*scale)+1,int((z1-z0)*scale)+1)); d=ImageDraw.Draw(im)
    for p in polys: d.polygon([((q[0]-x0)*scale,(q[-1]-z0)*scale) for q in p],fill=1,outline=1)
    return np.array(im)>0
FD=A_/'f'
def put(**k):
    FD.mkdir(exist_ok=True)
    for n,a in k.items(): np.save(FD/(n+'.npy'),a)
class fields(dict):
    """The rasters, read from disk only where they are used."""
    def __missing__(s,n): s[n]=np.load(FD/(n+'.npy'),mmap_mode='r'); return s[n]
def signed(m): return nd.distance_transform_edt(m)-nd.distance_transform_edt(~m)      # metres inside (+) or outside (-) at 1 m
def noise(shape,s,seed,octaves=1):
    out=np.zeros(shape,'f4'); a=1.
    for k in range(octaves):
        r=np.random.default_rng(seed+k).standard_normal([int(n/(s/2))+4 for n in shape]).astype('f4'); r=nd.gaussian_filter(r,.8); r/=r.std(); f=s/2
        out+=a*nd.map_coordinates(r,np.meshgrid(np.arange(shape[0])/f+1,np.arange(shape[1])/f+1,indexing='ij'),order=3 if max(shape)<1500 else 1).astype('f4'); a*=.55; s=max(1.,s/2.1)
    return out/out.std()
def drape(T,fill=np.nan,size=(H,W)):
    out=np.full(size,fill,'f4'); a,b,c=T[:,0:3].astype('f8'),T[:,3:6].astype('f8'),T[:,6:9].astype('f8')
    lo=np.ceil(np.minimum(np.minimum(a,b),c)[:,[0,2]]-1e-6-[X0,Z0]).astype(int); hi=np.floor(np.maximum(np.maximum(a,b),c)[:,[0,2]]+1e-6-[X0,Z0]).astype(int)
    det=(b[:,0]-a[:,0])*(c[:,2]-a[:,2])-(c[:,0]-a[:,0])*(b[:,2]-a[:,2]); n=(hi-lo+1).max(1); n[abs(det)<1e-9]=0; n[(hi<lo).any(1)]=0; last=0
    for m in (2,4,6,10,18,34,66,140):
        s=np.flatnonzero((n>last)&(n<=m)); last=m
        for p in range(0,len(s),200000//m+1):
            q=s[p:p+200000//m+1]; g=np.arange(m); u=lo[q,0,None,None]+g[None,None,:]; v=lo[q,1,None,None]+g[None,:,None]
            x=u+X0-a[q,0,None,None]; z=v+Z0-a[q,2,None,None]; d=det[q,None,None]
            wb=(x*(c[q,2]-a[q,2])[:,None,None]-z*(c[q,0]-a[q,0])[:,None,None])/d; wc=(z*(b[q,0]-a[q,0])[:,None,None]-x*(b[q,2]-a[q,2])[:,None,None])/d
            ok=(wb>-1e-6)&(wc>-1e-6)&(wb+wc<1+1e-6); y=a[q,1,None,None]*(1-wb-wc)+b[q,1,None,None]*wb+c[q,1,None,None]*wc
            u,v=np.broadcast_to(u,ok.shape)[ok],np.broadcast_to(v,ok.shape)[ok]; k=(u>=0)&(v>=0)&(u<size[1])&(v<size[0]); out[v[k],u[k]]=y[ok][k]
    return out
def every(q,step=.5):
    q=np.asarray(q,'f8'); d=np.r_[0,np.cumsum(np.hypot(*np.diff(q[:,[0,-1]],axis=0).T))]; s=np.arange(0,d[-1]+1e-9,step); return np.stack([np.interp(s,d,q[:,i]) for i in range(q.shape[1])],1)
def gis():
    def utm(lo,la):
        if abs(lo)>1000: return lo,la
        p,l=math.radians(la),math.radians(lo+123); n=A/math.sqrt(1-E2*math.sin(p)**2); T=math.tan(p)**2; ep=E2/(1-E2); C=ep*math.cos(p)**2; a=l*math.cos(p)
        M=A*((1-E2/4-3*E2**2/64-5*E2**3/256)*p-(3*E2/8+3*E2**2/32+45*E2**3/1024)*math.sin(2*p)+(15*E2**2/256+45*E2**3/1024)*math.sin(4*p)-35*E2**3/3072*math.sin(6*p))
        return 500000+.9996*n*(a+(1-T+C)*a**3/6),.9996*(M+n*math.tan(p)*(a*a/2+(5-T+9*C)*a**4/24))
    out=[]
    for F_ in json.loads((R/'GIS/ubcv_psrp_trail.geojson').read_bytes())['features']:
        g=F_['geometry']
        for line in ([g['coordinates']] if g['type']=='LineString' else g['coordinates']):
            q=np.array([utm(*p[:2]) for p in line]); q=np.c_[q[:,0]-E0,N0-q[:,1]]
            if np.hypot(*np.diff(q,axis=0).T).sum()<2: continue
            q=every(q)
            if ((q[:,0]>X0)&(q[:,0]<X0+W-1)&(q[:,1]>Z0)&(q[:,1]<Z0+H-1)).any(): out.append(np.c_[nd.gaussian_filter1d(q[:,0],3),nd.gaussian_filter1d(q[:,1],3)])
    return out
def capped(y,step,limit):
    """Closest line that nowhere climbs faster than limit."""
    lo,hi=y.copy(),y.copy()
    for q,f in((lo,min),(hi,max)):
        s=limit*step if f is min else -limit*step
        for i in range(1,len(q)): q[i]=f(q[i],q[i-1]+s)
        for i in range(len(q)-2,-1,-1): q[i]=f(q[i],q[i+1]+s)
    return (lo+hi)/2
def near(P,reach):
    m=np.ones((H,W),bool); i=np.rint(P-[X0,Z0]).astype(int); ok=(i>=0).all(1)&(i[:,0]<W)&(i[:,1]<H); m[i[ok,1],i[ok,0]]=False; r=np.nonzero(nd.distance_transform_edt(m)<reach+1); d,j=cKDTree(P).query(np.c_[r[1]+X0,r[0]+Z0]); return r,d,j
def bench(N,tr):
    """Trails in the wood are walked level across: 1.5 m, soft shoulders, graded along the line. On the beach there is no path at all."""
    ys=[]
    for l in tr: ys.append(capped(nd.gaussian_filter1d(at(N,l[:,0],l[:,1]),5,mode='nearest'),.5,.62))
    P_=np.concatenate(tr); y=np.concatenate(ys); r,d,j=near(P_,4.5); g=np.hypot(*np.gradient(nd.gaussian_filter(N,2.)))[r]
    wide=2.0+1.4*np.clip(g,0,1); w=(1-smooth((d-.85)/wide))*smooth((y[j]-2.7)/1.); N=N.copy(); N[r]+=(y[j]-N[r])*w; return N,P_,y
def stairs(N):
    """d's lines: exactly their height, level to half on each side, then a cut bank above and a shoulder below."""
    for name,s in L.STAIRS.items():
        q=np.array(s['points']); q=every(q,.25); r,d,j=near(q[:,[0,2]],s['half']+3.2); w=1-smooth((d-s['half']-.45)/2.); N[r]+=(q[j,1]-N[r])*w
    return N
def relief(N,bare,seed=7,amp=.32):
    N0=nd.gaussian_filter(N,1.3); lap=np.abs(nd.laplace(nd.gaussian_filter(N,2.)))
    flat=nd.uniform_filter((lap<.012).astype('f4'),9); g=np.hypot(*np.gradient(nd.gaussian_filter(N,2.))); steep=smooth((g-.22)/.35)
    slope=nd.maximum_filter(smooth((g-.04)/.1),9); facet=nd.gaussian_filter(smooth((nd.maximum_filter(flat,7)-.5)/.35),3.)*slope*(1-bare)
    N1=N+(N0-N)*smooth((g-.1)/.2); N1+=(nd.gaussian_filter(N,4.)-N1)*np.clip(facet,0,1)
    big=nd.gaussian_filter(N,9.); gz,gx=np.gradient(big); l=np.hypot(gx,gz)+1e-6; gx,gz=gx/l,gz/l
    r=np.random.default_rng(seed).standard_normal(N.shape).astype('f4'); band=nd.gaussian_filter(r,1.6)-nd.gaussian_filter(r,4.); band/=band.std(); total=smear(band,gx,gz,9,1.6)
    cut=np.where(total<0,total*1.25,total*.7); return N1+amp*np.clip(cut,-1.8,1.4)*steep*(.45+.55*facet)*(1-bare)
def smear(band,gx,gz,n,step):
    zz,xx=np.mgrid[:band.shape[0],:band.shape[1]].astype('f4'); total=band.copy()
    for s in(-1,1):
        x,z=xx.copy(),zz.copy()
        for i in range(n):
            u=nd.map_coordinates(gx,[z,x],order=1,mode='nearest'); v=nd.map_coordinates(gz,[z,x],order=1,mode='nearest'); x+=s*step*u; z+=s*step*v; total+=nd.map_coordinates(band,[z,x],order=1,mode='nearest')*(1-i/(n+1))
    return total/total.std()
def ellipses(list_,grow=0.):
    return [[(x+(a/2+grow)*math.cos(t),z+(b/2+grow)*math.sin(t)) for t in np.linspace(0,2*math.pi,24,endpoint=False)] for x,z,a,b in list_]
def cliffs():
    """Bare sand 0..1 on the nodes: the face, the loose fans below it, the slumps of the west side."""
    n=noise((H,W),7,31,3); soft=lambda m,w,a: smooth((signed(m)+a*n+w/2)/w)
    face=soft(mask([L.FACE]),2.5,1.6); scar=soft(mask(ellipses(L.SCARS)),2.5,1.5); fan=soft(mask(L.nz(40)),4,2.); bush=soft(mask(L.nz(41)),3,1.5); old=soft(mask(L.nz(42)),4,3.)
    return np.maximum.reduce([face,scar,.8*fan,.5*bush,.6*old]).astype('f4'),np.maximum(face,scar).astype('f4'),face,scar,fan,bush,old
def patches(S,rough,bare):
    """Extra height on .5 m nodes where the cliff is bare."""
    out=[]; lab,k=nd.label(nd.binary_dilation(rough>.02,iterations=4))
    for a,sl in enumerate(nd.find_objects(lab)):
        z0,z1,x0,x1=sl[0].start+Z0,sl[0].stop-1+Z0,sl[1].start+X0,sl[1].stop-1+X0
        if (x1-x0)*(z1-z0)<60: continue
        zz,xx=np.mgrid[0:2*(z1-z0)+1,0:2*(x1-x0)+1]/2.; x=xx+x0; z=zz+z0; h=at(S,x,z,3); own=(at(lab.astype('f4'),x,z,0)==a+1); c=at(rough,x,z)*own; b=at(bare,x,z)*own
        q=nd.gaussian_filter(h,7.); gz,gx=np.gradient(q,.5); l=np.hypot(gx,gz)+1e-6; gx,gz=gx/l,gz/l; steep=smooth((l-.3)/.4); sh=h.shape
        rng=np.random.default_rng(100+a); r=rng.standard_normal(sh).astype('f4'); big=min(sh)>70
        rill=smear(nd.gaussian_filter(r,1.1)-nd.gaussian_filter(r,2.8),gx,gz,12,1.5); r=rng.standard_normal(sh).astype('f4')
        gully=smear(nd.gaussian_filter(r,3.2)-nd.gaussian_filter(r,9.),gx,gz,16,2.6)
        # channels are narrow and sharp, ribs between them broad; they start below the brow and die out on the fans
        ch=lambda t,p:-np.clip(-t-p,0,None)
        cut=.34*ch(rill,.35)+(.95 if big else .4)*ch(gully,.45)
        # beds: thin layers that dip a few degrees to the south-west; the hard ones stand out as ledges
        k=rng.standard_normal(4000).astype('f4'); s=np.clip((h+cut*.35+.055*(z-z.min())-.03*(x-x.min())+.12*noise(sh,18,300+a))/.085,0,3990); bed=nd.gaussian_filter1d(k,3.2)-nd.gaussian_filter1d(k,14.); bed/=bed.std(); hard=nd.map_coordinates(bed,[s],order=1)
        show=smooth(.62+.42*noise(sh,9,400+a,2)); beds=.17*np.clip(hard,-1.6,2.)*show
        # the brow: roots hold the top half metre, below it the sand has run out
        up=nd.map_coordinates(b,[(z+2.6*gz-z0)*2,(x+2.6*gx-x0)*2],order=1,mode='nearest'); brow=smooth((.55-up)/.4)*b
        d=(cut+beds)*steep*c-.8*brow*steep*(1. if big else .6)+.05*noise(sh,2.2,500+a)*c
        d*=.12+.88*smooth((h-3.2-.9*noise(sh,10,600+a))/5.)       # loose sand has run out over the foot
        e=np.minimum(np.minimum(xx,x1-x0-xx),np.minimum(zz,z1-z0-zz)); d*=np.clip(e/1.5,0,1); out.append((x0,z0,d.astype('f4')))
    return out
class Heights:
    """Height, bare-cliff weight and everything else at any point: bilinear on the nodes plus the fine patches."""
    def __init__(s,S,fine):
        s.S,s.fine=S,fine; q=[(every(np.array(c['points']),.25),c['half']) for c in L.STAIRS.values()]; s.course=np.concatenate([p for p,h in q]) if q else np.zeros((0,3));
        for c,(p,h) in zip(L.STAIRS.values(),q):       # where there are no steps d's height is the walking line itself: stay a little under its boards
            u=np.array(c['points']); st=np.array(c.get('steps',[1]*len(u)),'f8'); p[:,1]-=.045*(1-np.interp(np.r_[0,np.cumsum(np.hypot(*np.diff(p[:,[0,2]],axis=0).T))],np.r_[0,np.cumsum(np.hypot(*np.diff(u[:,[0,2]],axis=0).T))],st[:len(u)] if len(st)>=len(u) else np.r_[st,np.repeat(st[-1:],len(u)-len(st))]))
        s.course=np.concatenate([p for p,h in q]) if q else s.course; s.half=np.concatenate([np.full(len(p),h) for p,h in q]) if q else np.zeros(0); g=[np.gradient(p[:,[0,2]],axis=0) for p,h in q]; s.way=np.concatenate([v/np.maximum(np.hypot(*v.T),1e-6)[:,None] for v in g]) if q else np.zeros((0,2)); s.tree=cKDTree(s.course[:,[0,2]]) if q else None; s.dl=np.load(FD/'dl.npy',mmap_mode='r') if (FD/'dl.npy').exists() else None
    def aside(s,x,z):
        """Metres from the edge of d's stairs and ramps, and the number of the nearest point of a course."""
        d,j=s.tree.query(np.c_[np.ravel(x),np.ravel(z)]); return d-s.half[j],j
    def __call__(s,x,z,keep=1.):
        x=np.asarray(x,'f8'); z=np.asarray(z,'f8'); y=at(s.S,x,z).astype('f8')
        for x0,z0,d in s.fine:
            m=(x>=x0)&(z>=z0)&(x<=x0+(d.shape[1]-1)/2)&(z<=z0+(d.shape[0]-1)/2)
            if m.any(): y[m]+=keep*nd.map_coordinates(d,[(z[m]-z0)*2,(x[m]-x0)*2],order=1)
        # the nodes are too coarse for steps on a steep slope: exactly d's height under them
        if s.tree is not None and y.ndim==1 and len(y):
            e,j=s.aside(x,z); w=(1-smooth((e-.45)/2.))*(smooth((at(s.dl,x,z)-.3)/2.4) if s.dl is not None else 1.); c=s.course[j,1].copy(); k=np.flatnonzero(e<.35)     # inside a bend two legs lie over each other: stay under the lower one
            if len(k):
                p=np.c_[x[k],z[k]]
                for i,n in zip(k,s.tree.query_ball_point(p,s.half[j[k]]+.12)):
                    if not n: continue
                    n=np.array(n); u=np.abs(((np.array([x[i],z[i]])-s.course[n][:,[0,2]])*s.way[n]).sum(1))<.2
                    if u.any(): c[i]=min(c[i],s.course[n[u],1].min())
            y+=(c-y)*w
        return y
def build():
    o=np.load(STUDY/'old.npz'); t,k=o['t'],o['k']; f=np.load(A_/'sel.npz')['face']; pk=np.zeros(len(t),bool); pk[f]=True; f=f[k[f]!=20]
    N=np.load(STUDY/'cubic-dtm.npy').copy(); N[np.isnan(N)]=-1.9; old=drape(t[f]); inside=np.isfinite(old); log('old heights')
    cx=t[:,[0,3,6]].mean(1); cz=t[:,[2,5,8]].mean(1); nb=np.flatnonzero(~pk&(k!=19)&(k<20)&(cx>-1300)); keptland=np.isfinite(drape(t[nb]))&~inside
    rough,bare,*_=cliffs(); c=A_/'relief.npy'
    if c.exists() and '--fresh' not in sys.argv: N=np.load(c)
    else: N=relief(N,rough).astype('f4'); np.save(c,N)
    log('relief')
    tr=gis(); st=np.concatenate([every(np.array(s['points']))[:,[0,2]] for s in L.STAIRS.values()]); T_=cKDTree(st)
    # where d has a stair line the park's line is not used
    keep=[]
    for l in tr:
        far=T_.query(l)[0]>5; run=np.split(np.arange(len(l)),np.flatnonzero(np.diff(far.astype(int)))+1); keep+=[l[r] for r in run if far[r[0]] and len(r)>6]
    lines=[('Acadia picnic path',2.),('Spanish Banks path, west part',5.),('Spanish Banks double path',6.)]
    N,TP,TY=bench(N,keep); log('trails',len(keep))
    for name,wd in lines:                                   # paths, car parks and lawns are made ground: even them out
        r,d,j=near(every(np.array(L.nb(name)['line'])),wd/2+3); w=1-smooth((d-wd/2)/2.5); N[r]+=(nd.gaussian_filter(N,2.5)[r]-N[r])*w
    s=smooth((signed(mask(L.nz(52,53,54,55,56)))+1.5)/2.); N+=(nd.gaussian_filter(N,3.5)-N)*s
    # round the trail heads the old campus ground stays as it is, only its corners are rounded: trees and posts stand on it
    h_=np.zeros(len(t),bool); h_[np.load(A_/'heads.npz')['face']]=True; hd=np.isfinite(drape(t[h_&(k!=20)])); hw=smooth((signed(hd)+2.5)/3.); r=hw>0; o_=np.where(np.isfinite(old),old,N); w_=np.isfinite(old).astype('f4'); o_=nd.gaussian_filter(np.where(w_>0,o_,0),1.1)/np.maximum(nd.gaussian_filter(w_,1.1),1e-3); N[r]+=(np.where(w_>0,o_,N)-N)[r]*hw[r]; print('heads m2',int(hd.sum()))
    N=stairs(N); log('stairs')
    m=nd.uniform_filter(N,5); v=nd.uniform_filter(N*N,5)-m*m; water=(N<-1.1)&(v<.035**2); water=nd.binary_opening(water,iterations=3); water=nd.binary_dilation(water,iterations=2)&(N<-1.3)|(N<-1.88)
    dw=nd.distance_transform_edt(water); level=np.where(water,-1.72-.030*dw-.00012*dw*dw,N)
    q=np.load(STUDY/'zone.npz'); sea=np.kron(q['sea'],np.ones((2,2),bool)); sea=np.pad(sea,((0,1),(0,1)),mode='edge'); ds=nd.distance_transform_edt(sea)
    N=np.where(sea&(ds>12),np.minimum(level,-.30-.006*(ds-12)),level); N=np.where(sea&(ds>10)|water,nd.gaussian_filter(N,2.),N)
    dl=nd.distance_transform_edt(~keptland); do=nd.distance_transform_edt(inside|keptland)
    N=np.minimum(N,np.where(sea,DEEP+.09*np.maximum(do-1,0)+.0012*np.maximum(do-1,0)**2,9999)); w=1-smooth((dl-1)/9); S=np.where(inside,N*(1-w)+np.where(np.isfinite(old),old,N)*w,N).astype('f4')
    e=smooth((dl-3)/8); bare=(bare*e).astype('f4'); rough=(rough*e).astype('f4'); fine=[]
    # the big slide and the creek: drawn, not surveyed (shapes.py). The nodes take the shape, half metre patches the rest of it.
    x_,z_,Q,w_=slide(S,X0,Z0); box=np.s_[int(z_[0])-Z0:int(z_[-1])-Z0+1,int(x_[0])-X0:int(x_[-1])-X0+1]; new={n:np.zeros((H,W),'f4') for n in('sface','sfan','stongue','schange')}
    for n,v in w_.items(): new['s'+n][box]=v[::2,::2]
    rough*=1-new['schange']; bare*=1-new['schange']; old_=S[box].copy(); S[box]=Q[::2,::2]; zz,xx=np.meshgrid(z_,x_,indexing='ij'); fine.append((int(x_[0]),int(z_[0]),(Q-at(S,xx,zz)).astype('f4'))); print('slide: cut m3',int((old_-S[box]).sum()),'deepest',round(float((old_-S[box]).max()),1))
    a=CREEK.box; x_=np.arange(a[0],a[2]+.1,.5); z_=np.arange(a[1],a[3]+.1,.5); zz,xx=np.meshgrid(z_,x_,indexing='ij'); h0=at(S,xx,zz,1); b_=CREEK.bed(xx.ravel(),zz.ravel()).reshape(xx.shape); k_=.45; u=np.clip(.5+.5*(b_-h0)/k_,0,1); Q=np.where(b_<50,b_*(1-u)+h0*u-k_*u*(1-u),h0); Q=np.minimum(Q,h0); box=np.s_[int(z_[0])-Z0:int(z_[-1])-Z0+1,int(x_[0])-X0:int(x_[-1])-X0+1]; creek=np.zeros((H,W),'f4'); creek[box]=nd.maximum_filter(h0-Q,3)[::2,::2]; S[box]=Q[::2,::2]; fine.append((int(x_[0]),int(z_[0]),(Q-at(S,xx,zz)).astype('f4'))); print('creek: m2',int((creek>.05).sum()),'deepest',round(float(creek.max()),2))
    fine=patches(S,rough,bare)+fine; rough=np.maximum(rough,np.maximum(new['sface'],.12*new['schange'])); half=((rough>.2)|(creek>.06)).astype('f4'); half=nd.maximum_filter(half,3); g_=np.hypot(*np.gradient(nd.gaussian_filter(S,.7))).astype('f4'); put(creek=creek,half=half,grade=g_,**new); log('patches',[(x,z,d.shape) for x,z,d in fine])
    for l,w_ in L.GRIT: keep.append(every(np.array(l,'f8'))); TP=np.concatenate([TP,keep[-1]]); TY=np.r_[TY,at(S,*keep[-1].T)]
    np.savez(A_/'trails.npz',tp=TP,ty=TY,tl=np.concatenate([np.full(len(l),i) for i,l in enumerate(keep)])); put(S=S,ins=inside,dl=dl.astype('f4'),do=do.astype('f4'),sea=sea,bare=bare,rough=rough)
    np.savez(A_/'fine.npz',**{f'd{i}':d for i,(x,z,d) in enumerate(fine)},at=np.array([(x,z) for x,z,d in fine])); log('saved'); return S,fine
def load():
    d=fields(); q=np.load(A_/'fine.npz'); return d,Heights(d['S'],[(*q['at'][i],q[f'd{i}']) for i in range(len(q['at']))])
if __name__=='__main__': build()
