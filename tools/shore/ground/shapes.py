"""Two places where the survey of 2016 is not what one sees today: the slide north of the breakwater and the mouth of Canyon Creek.
Both are drawn after what the 3D view shows (positions +-2 m by eye); everything else keeps the survey."""
import math,numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
smooth=lambda t:(lambda u:u*u*(3-2*u))(np.clip(t,0,1))
# ------------------------------------------------------------------ the creek
# Middle of the water: x, z, height of the water, half width between the tops of the banks to the west and to the east (metres)
COURSE=np.array([(1702.4,-1288.0,2.16,7.2,7.4),(1702.4,-1292.0,2.12,6.0,6.4),(1702.9,-1296.5,2.02,5.0,5.2),(1702.5,-1302.7,1.84,5.6,4.8),(1704.2,-1308.8,1.62,5.2,5.6),(1706.9,-1315.0,1.38,5.8,5.4),(1710.0,-1320.3,1.17,8.4,6.4),
 (1713.6,-1323.6,1.01,11.0,7.4),(1718.4,-1327.2,.80,12.0,8.4),(1722.4,-1331.0,.60,12.5,9.0),(1725.4,-1335.4,.40,13.0,10.),(1727.8,-1340.4,.21,14.0,11.),(1729.6,-1345.4,.06,15.0,12.),(1731.0,-1350.5,-.14,16.,13.),(1732.,-1356.,-.36,17.,14.)],'f8')
WATER=1.25          # half the width of the water, metres
class Creek:
    box=(1684.,-1362.,1752.,-1278.)
    def __init__(s):
        q=COURSE; d=np.r_[0,np.cumsum(np.hypot(*np.diff(q[:,:2],axis=0).T))]; t=np.arange(0,d[-1],.2); p=np.stack([np.interp(t,d,q[:,i]) for i in range(5)],1)
        for i in range(5): p[:,i]=nd.gaussian_filter1d(p[:,i],8,mode='nearest')
        p[:,0]+=.35*np.sin(t*.55)+.22*np.sin(t*1.27+1.); s.t=t; s.p=p; g=np.gradient(p[:,:2],axis=0); s.n=np.c_[-g[:,1],g[:,0]]/np.maximum(np.hypot(*g.T),1e-9)[:,None]; s.tree=cKDTree(p[:,:2]); r=np.random.default_rng(5); w=lambda a,k: a*nd.gaussian_filter1d(r.standard_normal(len(t)+200),k)[100:-100]*np.sqrt(k)*1.9
        s.half=WATER+w(.24,9); s.shelf=[w(.55,14),w(.55,14)]; s.edge=[w(.9,18),w(.9,18)]
    def at(s,x,z):
        """Distance from the middle of the water (west side negative), number of the nearest point."""
        d,j=s.tree.query(np.c_[np.ravel(x),np.ravel(z)]); o=np.c_[np.ravel(x),np.ravel(z)]-s.p[j,:2]; return d*np.where((o*s.n[j]).sum(1)>0,1,-1),j
    def level(s,x,z):
        """Height of the water, 0 away from the creek."""
        e,j=s.at(x,z); d=np.abs(e); side=(e>0).astype(int); w=np.maximum(0,s.p[j,2])*((d<np.where(side==1,s.p[j,4],s.p[j,3])-.4)&s.inside(x,z)); return w
    def inside(s,x,z): x,z=np.ravel(x),np.ravel(z); a=s.box; return (x>a[0])&(x<a[2])&(z>a[1])&(z<-1287.2)
    def bed(s,x,z):
        """The hollow of the creek; the ground is the lower one of this and what was there. High (99) outside."""
        x,z=np.ravel(x).astype('f8'),np.ravel(z).astype('f8'); out=np.full(len(x),99.); a=s.box; m=np.flatnonzero((x>a[0])&(x<a[2])&(z>a[1])&(z<a[3]))
        if not len(m): return out
        e,j=s.at(x[m],z[m]); d=np.abs(e); q=e>0; y=s.p[j,2]; h=s.half[j]; top=np.where(q,s.p[j,4]+s.edge[1][j],s.p[j,3]+s.edge[0][j]); sh=np.maximum(.3,np.where(q,s.shelf[1][j],s.shelf[0][j])+.8+np.maximum(0,.55*(top-6.)))
        deep=.17+.05*np.sin(s.t[j]*.9); under=y-deep*(1-(d/h)**2)                     # bowl below the water
        shore=y+.16*(d-h)                                                             # gravel beside it
        rise=np.clip((3.7-y-.16*sh)/np.maximum(top-h-sh,1.4),.45,.95); bank=y+.16*sh+rise*(d-h-sh)
        b=np.where(d<h,under,np.maximum(shore,bank)); b=b+.05*np.sin(x[m]*2.1+z[m]*.7)*np.sin(z[m]*1.7)*np.clip(d-h,0,1)
        # under the deck and in front of it the stones rise from the pool to the foot of the bridge
        r=2.72+.30*(z[m]+1287.9)*(z[m]>-1287.9)*2.2; ramp=np.where(z[m]>-1292.5,2.0+(r-2.0)*smooth((z[m]+1292.8)/4.6),-9.); across=np.where(z[m]>-1288.6,np.maximum(0,np.abs(x[m]-1702.4)-5.3)*1.3,np.maximum(0,np.abs(x[m]-1702.4)-6.0)*.75); ramp=np.where(z[m]>-1292.8,ramp+across,-9.); ramp=np.where(z[m]>-1287.9,np.maximum(ramp,2.72+.62*np.maximum(0,z[m]+1287.4)),ramp); b=np.where(z[m]>-1292.8,np.maximum(b*(z[m]<-1287.9)-9*(z[m]>=-1287.9),ramp),b)
        out[m]=b; return out
    def rows(s,step=1.):
        """Points along the water line, on the bed and on the banks for the triangles to follow."""
        k=max(1,int(step/.2)); p=s.p[::k,:2]; n=s.n[::k]; h=s.half[::k]; out=[p]
        for side,c in ((1,4),(-1,3)):
            top=s.p[::k,c]+s.edge[int(side>0)][::k]
            for o in (h-.45,h+.02,h+.55,h+1.5,.5*(h+1.5+top),top,top+.9): out.append(p+n*(side*o)[:,None])
        q=np.concatenate(out); return q[(q[:,1]<-1288.2)&(s.bed(q[:,0],q[:,1])<50)]
CREEK=Creek()
# ------------------------------------------------------------------ the slide
BOX=(-764.,48.,-680.,214.)
def _wave(z,seed,size,octaves=2):
    r=np.random.default_rng(seed); out=np.zeros_like(z); a=1.
    for k in range(octaves):
        n=r.standard_normal(int((z.max()-z.min())/size)+8); out+=a*nd.map_coordinates(n,[(z-z.min())/size+3],order=3); a*=.5; size/=2.1
    return out
def _field(shape,step,size,seed):
    a=size if isinstance(size,tuple) else (size,size); r=np.random.default_rng(seed).standard_normal([int(n*step/s)+6 for n,s in zip(shape,a)]); return nd.map_coordinates(r,np.meshgrid(*[np.arange(n)*step/s+2 for n,s in zip(shape,a)],indexing='ij'),order=3)
GULLIES=((67,3.0,4.2),(78.5,4.6,5.2),(88,2.4,3.4),(97.5,4.8,5.6),(110,3.4,4.2),(120.5,4.4,5.2),(131,2.6,3.6),(140.5,4.6,5.4),(151.5,3.0,4.4),(161,2.0,3.2),(169,1.6,2.8),(177.5,2.2,3.2),(185.5,1.4,2.6))   # middle z, metres cut back, half width
FANS=((67.5,17.0,1.25),(79,21.0,1.3),(97.5,23.0,1.15),(120.5,22.5,1.15),(140.5,21.0,1.15),(152,15.0,1.4),(177.5,9.5,1.2))        # middle z, height of the tip, how narrow
def slide(S,X0,Z0):
    """New heights on half metre nodes in BOX and what lies where: returns z0, x0, H, dict of weights (face, fan, tongue)."""
    x=np.arange(BOX[0],BOX[2]+.1,.5); z=np.arange(BOX[1],BOX[3]+.1,.5); zz,xx=np.meshgrid(z,x,indexing='ij'); y0=nd.map_coordinates(np.asarray(S),[zz-Z0,xx-X0],order=3); base=nd.gaussian_filter(y0,2.4)
    b=smooth((z-158)/11)                                                              # 0 high face, 1 the lower layered bank in the south
    # the brow lies where the survey bends over to the wood: the height above which it is flatter than 33 degrees
    gx=np.gradient(base,.5,axis=1); A=np.zeros(len(z)); B=np.zeros(len(z))
    for i,(r,g) in enumerate(zip(base,gx)):
        q=np.flatnonzero((r>30)&(g<.62)&(x>-726)); A[i]=min(r[q[0]] if len(q) else 47.5,47.5)-.5; q=np.flatnonzero((r>9)&(g<.62)&(x>-744)); B[i]=min(r[q[0]] if len(q) else 24,26.)-.5
    A=np.minimum(np.maximum(A,24),base[:,x<-692].max(1)-1.5); w9=nd.gaussian_filter1d(A*(1-b)+B*b,6); top=w9+.6*_wave(z,3,9)
    foot=20.3*(1-b)+6.4*b+1.0*_wave(z,4,11); foot=np.minimum(foot,top-6)                # where the loose sand begins
    mid=6.5*(1-b)+1.6*b
    j=np.array([np.argmax(r>=t) if (r>=t).any() else len(r)-1 for r,t in zip(base,top)]); xb=nd.gaussian_filter1d(x[j].astype('f8'),3)
    Y=np.arange(1.5,75.1,.25); zy=np.broadcast_to(z[:,None],(len(z),len(Y))); yy=np.broadcast_to(Y[None],zy.shape); f=foot[:,None]; t=top[:,None]; m=mid[:,None]; bb=b[:,None]
    # beds dip to the south west by a few degrees and wander
    bed=yy+.035*(zy-110)+.25*_field(zy.shape,.5,16.,8)
    s=np.where(yy<f,.70,np.where(yy<f+m,1.10+.35*bb,2.75+.35*bb)); s=np.where(yy>t,3.2,s); s=nd.gaussian_filter1d(s,2.,axis=1); W=np.cumsum(.25/s,axis=1); at_top=np.take_along_axis(W,np.clip(((top-1.5)/.25).astype(int),0,len(Y)-1)[:,None],1); xf=xb[:,None]+W-at_top
    G=np.zeros_like(xf)
    for i,(c,deep,half) in enumerate(GULLIES):
        way=.9*np.sin(yy*.21+i*1.7)+.5*np.sin(yy*.53+i); u=np.abs(zy-c-way)/(half*(.75+.25*smooth((yy-f)/14))); G=np.maximum(G,deep*np.clip(1-u,0,1)**1.15)
    rise=smooth((yy-f+1.5)/(5*(1-bb)+2.5*bb)); G*=rise*(1-.25*smooth((yy-t+3)/4))*1.15
    xs=np.array([np.interp(Y,np.maximum.accumulate(r)+np.arange(len(r))*1e-4,x) for r in base]); lim=xs+3.+(5.2-3.2*np.clip((yy-f)/np.maximum(t-f,1),0,1))*(1-bb)+.6*(1-bb)*_wave(z,12,14)[:,None]; k_=1.2; h_=np.clip(.5+.5*(xf-lim)/k_,0,1); xf=lim*h_+xf*(1-h_)-k_*h_*(1-h_)+G     # nowhere cut back further than this
    q=nd.gaussian_filter1d(np.array([np.interp(v,Y,r) for v,r in zip(foot+.5,xf)]),3)[:,None]; back=1.5*np.sin(math.pi*np.clip((yy-3)/np.maximum(f-3,1),0,1))*(1-.6*bb)*(1+.35*_wave(z,9,6))[:,None]; low=q-(f+.5-yy)/.70+back; v=smooth((yy-f+.6)/1.4); xf=low*(1-v)+xf*v     # below it loose sand at its own slope, a little hollow
    # hard beds: a ledge on top of each, an undercut below it that the height field shows as an upright step
    for k,(h,thick,out) in enumerate(((9.4,.9,.5),(13.0,.7,.45),(17.2,1.0,.55),(28.6,.8,.55),(34.2,1.1,.75),(40.8,.8,.6))):
        w=smooth(.55+.75*_wave(z,40+k,7))[:,None]*rise; e=bed-h; xf=xf-out*w*smooth((e+thick)/.3)*(1-smooth(e/.3))
    ch=lambda t,p:np.clip(t-p,0,1.8); xf=xf+rise*(.30*_field(zy.shape,.5,3.2,21)+.14*_field(zy.shape,.5,1.3,22)+.62*ch(_field(zy.shape,.5,(2.3,5.),23),.25)+.55*ch(_field(zy.shape,.5,(4.6,8.),24),.2));      # Y runs in quarter metres: furrows 10 to 16 m long down the face xf=xf
    xf=np.maximum.accumulate(xf+np.arange(len(Y))*1e-4,axis=1); face=np.array([np.interp(x,q,Y) for q in xf])
    k=.35; h=np.clip(.5+.5*(face-y0)/k,0,1); H=face*(1-h)+y0*h-k*h*(1-h)                # only takes away
    fan=np.full(H.shape,-9.); mean=nd.gaussian_filter1d(H,8,axis=0)
    for i,(c,tip,narrow) in enumerate(FANS):
        q=int(round((c-z[0])*2)); r=np.argmax(mean[q]>=tip); X=x[r]+.15; dx=np.minimum(xx-X,0); d=np.sqrt(dx*dx+((zz-c)*narrow)**2+.8**2)-.8; y=tip-.665*d-.0016*d*d; y=np.where(xx>X+3.,-9,y); fan=np.maximum(fan,y)
    fan=fan+.10*_field(H.shape,.5,3.,31)
    u=np.clip(.5+.5*(fan-H)/.7,0,1); L=H*(1-u)+fan*u+.7*u*(1-u)*.5; on=fan>H-1.2; H2=np.where(on,L,H)
    e=smooth((xx-BOX[0])/8)*smooth((BOX[2]-xx)/10)*smooth((zz-BOX[1]-3)/11)*smooth((199-zz)/11)*smooth((y0-1.3)/1.2); H2=y0+(nd.gaussian_filter(H2,.4)-y0)*e
    g=np.hypot(*np.gradient(nd.gaussian_filter(H2,1.),.5)); steep=smooth((g-.95)/.35)*e*(xx<xb[:,None]+G.max(1)[:,None]+1.); is_fan=smooth((fan-H+.25)/.5)*smooth((H2-2.2)/1.2)*e*(1-.8*steep); low=smooth((H2-2.9)/1.)*(1-smooth((H2-f+1.)/3.5))*e
    return x,z,H2,dict(face=steep,fan=is_fan,tongue=low*(1-is_fan)*(1-steep),change=e)
