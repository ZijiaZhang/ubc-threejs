"""The leaf sheet of the cliff woods: our own drawings of leaves, sprays, fronds and blades, and four barks from the scans of the
Blender project (Poly Haven, CC0). 2048 x 2048, 4 x 4 cells of 512. Writes e/leaves.png (RGBA, colour carried on under the holes).
python leaves.py"""
import math,os,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage as nd
from pathlib import Path
WEB_=Path(__file__).resolve().parents[3]; SH=Path(os.environ.get('SHORE',WEB_.parent)); OUT=SH/'e'
PROJECT=Path(os.environ['PROJECT'] if 'PROJECT' in os.environ else os.path.realpath(WEB_/'node_modules')+'/..').resolve(); VEG=Path(os.environ.get('CAMPUS',PROJECT.parent/'ubc-blender/UBC_Campus'))/'Textures/Vegetation/Trees'
N=2048; CELL=512; SS=4; C=CELL*SS     # every cell is drawn four times larger
# mean colour of every kind: a tree must not change its green when it changes its level. Deep green with some blue, as in photographs.
GOAL=dict(maple=(74,94,66),alder=(64,86,64),cedar=(61,81,60),fir=(48,70,58),fern=(60,86,58),salmonberry=(86,110,72),blackberry=(72,96,68),salal=(58,84,64),grass=(112,114,92),reed=(104,102,70))
NAMES=['maple_sprig','maple_branch','alder_sprig','alder_branch','cedar_spray','cedar_branch','fir_spray','fir_branch','fern','salmonberry','blackberry','salal','grass','reed','bark_a','bark_b']
rng=np.random.default_rng(7)
def mix(a,b,t): return np.asarray(a,float)*(1-t)+np.asarray(b,float)*t
def noise(n,scale,seed):
    r=np.random.default_rng(seed); return nd.zoom(r.random((int(scale)+3,)*2),n/int(scale),order=3)[:n,:n]
# ---------- single leaves, 640 px, stalk at the bottom middle, tip up. RGBA float.
L=640
def outline_leaf(half,veins,base,vein,seed,pleat=0.,serr=0.,scale=.94,down=.16):
    """half: outline of the right side in leaf units (stalk joint 0,0; tip 0,1)."""
    h=np.array(half,float); pts=np.r_[h,(h*[-1,1])[::-1]]
    # soften the straight polygon and add small teeth
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(np.r_[pts,pts[:1]],axis=0).T))]; s=np.linspace(0,d[-1],900,endpoint=False); q=np.r_[pts,pts[:1]]; p=np.c_[np.interp(s,d,q[:,0]),np.interp(s,d,q[:,1])]; p=nd.gaussian_filter1d(p,2.2,axis=0,mode='wrap')
    if serr:
        c=p.mean(0); v=p-c; k=np.arange(900); p=c+v*(1+serr*((k%14)/14-.5)[:,None]+serr*.6*((k%5)/5-.5)[:,None])
    k=L*scale/(1+down+.02); ox,oy=L/2,L*(1-down*scale)-6; to=lambda a:np.c_[ox+a[:,0]*k,oy-a[:,1]*k]
    im=Image.new('L',(L*2,L*2)); ImageDraw.Draw(im).polygon([tuple(x) for x in to(p)*2],fill=255); A=np.array(im.resize((L,L),1),float)/255
    yy,xx=np.mgrid[:L,:L]; X=(xx-ox)/k; Y=(oy-yy)/k; dist=np.full((L,L),9.); D2=np.full((L,L),9.); side=np.zeros((L,L))
    for n_,(a,b,w) in enumerate(veins):
        a,b=np.array(a,float),np.array(b,float); u=b-a; t=np.clip(((X-a[0])*u[0]+(Y-a[1])*u[1])/(u@u),0,1); e=np.hypot(X-a[0]-t*u[0],Y-a[1]-t*u[1]); e2=e/(w*(1-.72*t)); dist=np.minimum(dist,e2); D2=np.where(e<D2,e,D2)
    ve=np.exp(-(dist/1.)**2); ridge=np.clip(D2/.085,0,1)      # a blade bulges between its veins
    n1=noise(L,9,seed)-.5; n2=noise(L,46,seed+1)-.5; e=nd.distance_transform_edt(A>.5)/k
    col=np.asarray(base,float)[None,None]*(1+.22*n1+.13*n2+.16*(ridge-.5)-.10*np.exp(-e/.012))[...,None]
    if pleat: col*=(1+pleat*np.sin(D2*70))[...,None]
    col=col*(1-ve[...,None]*.62)+np.asarray(vein,float)[None,None]*ve[...,None]*.62
    # brown nibbles and yellow patches of late summer
    spot=(noise(L,17,seed+2)>.80)*np.clip((noise(L,60,seed+3)-.45)*3,0,1); col=col*(1-spot[...,None]*.55)+np.array([.42,.33,.12])*spot[...,None]*.55
    return np.dstack([np.clip(col,0,1),A])
MAPLE=[(0,1.),(.05,.89),(.155,.86),(.12,.745),(.225,.69),(.155,.57),(.115,.44),(.13,.335),(.235,.43),(.29,.56),(.365,.545),(.45,.69),(.50,.625),(.71,.70),(.64,.55),(.73,.45),(.575,.415),(.56,.30),(.39,.245),(.25,.155),(.37,.13),(.47,.17),(.50,.055),(.655,-.03),(.505,-.105),(.46,-.225),(.31,-.155),(.13,-.145),(.03,-.03)]
def sym(v): return v+[((-a[0],a[1]),(-b[0],b[1]),w) for a,b,w in v if a[0] or b[0]]
MV=sym([((0,0),(0,.97),.015),((0,0),(.68,.67),.013),((0,0),(.62,-.03),.010),((0,.42),(.21,.68),.007),((0,.62),(.145,.85),.006),((.28,.275),(.29,.54),.007),((.42,.41),(.45,.67),.007),((.38,.37),(.71,.45),.007),((.25,.245),(.54,.31),.006),((.26,-.012),(.45,-.21),.006),((.2,-.01),(.46,.16),.006)])
def ovate(w,n=30,tip=.28,low=.38):
    t=np.linspace(0,1,n); y=1-t; x=w*np.sin(np.pi*np.clip((t**(1.15 if tip>.2 else .8)),0,1))**(.85)*(1-.16*t); x=np.where(t<.12,x*(t/.12)**.35,x); return list(zip(x,y))
def side_veins(n,w,rise=.24): return sym([((0,0),(0,.98),.013)]+[((0,.06+.82*i/n),(w*.93*math.sin(math.pi*min(1,(.96-.82*i/n-rise*.5)))**.85,.06+.82*i/n+rise*(1-.35*i/n)),.0065) for i in range(n)])
def rgb(h): return np.array([int(h[i:i+2],16) for i in(1,3,5)])/255
leaf={}
for i,(b,v) in enumerate([('#66803a','#b4bf78'),('#5c7836','#a9b870'),('#7a8c3c','#c2c57c'),('#8c8d3a','#c9c27a')]): leaf['maple',i]=outline_leaf(MAPLE,MV,rgb(b),rgb(v),11+i*7,serr=.012)
for i,(b,v) in enumerate([('#546f35','#8fa262'),('#4c6832','#879a5c'),('#64793a','#9dab66'),('#6f7f3c','#a8b06a')]): leaf['alder',i]=outline_leaf(ovate(.34),side_veins(11,.34,.2),rgb(b),rgb(v),51+i*7,pleat=.10,serr=.045,down=.10)
for i,(b,v) in enumerate([('#6b8a40','#a4b772'),('#5f8039','#98ab68'),('#7c9246','#b3bf7c')]): leaf['berry',i]=outline_leaf([(0,1),(.06,.9),(.13,.86),(.15,.76),(.25,.70),(.26,.58),(.36,.50),(.33,.36),(.36,.22),(.24,.08),(.10,.0),(0,.0)],side_veins(7,.34,.25),rgb(b),rgb(v),81+i*7,pleat=.13,serr=.05,down=.08)
for i,(b,v) in enumerate([('#42602f','#83975a'),('#4d6b34','#8ca062'),('#5b7038','#98a566')]): leaf['black',i]=outline_leaf(ovate(.33,tip=.1),side_veins(8,.33,.22),rgb(b),rgb(v),111+i*7,pleat=.12,serr=.06,down=.08)
for i,(b,v) in enumerate([('#3f5f34','#73895a'),('#496a38','#7e9462'),('#64803f','#93a56c')]): leaf['salal',i]=outline_leaf(ovate(.31,tip=.3),side_veins(6,.31,.3),rgb(b),rgb(v),141+i*7,serr=.01,down=.06)
# ---------- compositing on a 2048 canvas
class Sheet:
    def __init__(s): s.rgb=np.zeros((C,C,3)); s.a=np.zeros((C,C)); s.dim=np.ones((C,C))
    def stamp(s,im,x,y,size,turn,tilt=1.,roll=1.,shade=1.,tint=(1,1,1),shadow=.42):
        """Leaf with the stalk joint at x,y (canvas px), tip towards `turn` (0 up, clockwise). tilt, roll: foreshortening along and across."""
        k=size/L; c,sn=math.cos(turn),math.sin(turn); jx,jy=L/2,L*.86
        # canvas = p + R * diag(roll,tilt) * (leaf-j) * k
        M=np.array([[c*roll,-sn*tilt],[sn*roll,c*tilt]])*k; I=np.linalg.inv(M); co=np.array([[0,0],[L,0],[0,L],[L,L]])-[jx,jy]; q=co@M.T+[x,y]; x0,y0=np.maximum(np.floor(q.min(0)).astype(int)-6,0); x1,y1=np.minimum(np.ceil(q.max(0)).astype(int)+7,C)
        if x1<=x0 or y1<=y0: return
        off=I@(np.array([x0,y0])-[x,y])+[jx,jy]; args=((x1-x0,y1-y0),0,(I[0,0],I[0,1],off[0],I[1,0],I[1,1],off[1]),2)
        pm=np.dstack([im[...,:3]*im[...,3:],im[...,3:]]); w=[np.array(Image.fromarray(pm[...,i].astype('f4')).transform(*args)) for i in range(4)]; al=np.clip(w[3],0,1)
        if al.max()<=0: return
        g=np.s_[y0:y1,x0:x1]; sh=np.roll(nd.gaussian_filter(al,7),(5,3),(0,1)); s.rgb[g]*=(1-shadow*sh*(1-al))[...,None]     # what lies under a leaf gets darker round it
        col=np.dstack(w[:3])*shade*np.asarray(tint); s.rgb[g]=s.rgb[g]*(1-al[...,None])+col; s.a[g]=s.a[g]*(1-al)+al
    def line(s,pts,w0,w1,col,shade=.25,shadow=0.):
        pts=np.asarray(pts,float); lo=np.maximum(np.floor(pts.min(0)-w0-8).astype(int),0); hi=np.minimum(np.ceil(pts.max(0)+w0+9).astype(int),C)
        if (hi<=lo).any(): return
        if len(pts)>2 and np.prod(hi-lo)>30000:       # long curves piece by piece
            for i in range(len(pts)-1): w=lambda t:w0+(w1-w0)*t/(len(pts)-1); s.line(pts[i:i+2],w(i),w(i+1),col,shade,shadow)
            return
        yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]; best=np.full(xx.shape,1e9); off=np.zeros(xx.shape); n=len(pts)-1; W=np.full(xx.shape,float(w0))
        for i in range(n):
            a,b=pts[i],pts[i+1]; u=b-a; l=max(u@u,1e-6); t=np.clip(((xx-a[0])*u[0]+(yy-a[1])*u[1])/l,0,1); e=np.hypot(xx-a[0]-t*u[0],yy-a[1]-t*u[1]); w=w0+(w1-w0)*(i+t)/n; r=e/w; m=r<best; best=np.where(m,r,best); W=np.where(m,w,W); off=np.where(m,((xx-a[0])*-u[1]+(yy-a[1])*u[0])/math.sqrt(l)/w,off)
        al=np.clip((1-best)*W+.5,0,1); g=np.s_[lo[1]:hi[1],lo[0]:hi[0]]
        if shadow: s.rgb[g]*=(1-shadow*nd.gaussian_filter(al,5)*(1-al))[...,None]
        c_=np.asarray(col)[None,None]*(1-shade*np.clip(off,-1,1))[...,None]*(1-.25*np.clip(best,0,1)**2)[...,None]; s.rgb[g]=s.rgb[g]*(1-al[...,None])+c_*al[...,None]; s.a[g]=s.a[g]*(1-al)+al
    def done(s,gain=1.):
        a=s.a.reshape(CELL,SS,CELL,SS).mean((1,3)); c=(s.rgb).reshape(CELL,SS,CELL,SS,3).mean((1,3)); return np.dstack([c/np.maximum(a,1e-3)[...,None]*gain,a])
def curve(p,q,sag,n=9):
    p,q=np.array(p,float),np.array(q,float); t=np.linspace(0,1,n)[:,None]; m=q-p; nrm=np.array([-m[1],m[0]]); return p+m*t+nrm*sag*(4*t*(1-t))
def tone(k=.13): b=rng.normal(1,k); w=rng.normal(0,k*.35); return np.clip(np.array([1+w,1,1-w])*b,.55,1.5)
STALK=rgb('#8a7f4c'); TWIG=rgb('#6d5a42')

def maple_sprig():
    s=Sheet(); base=(C*.5,C*.995); top=(C*.52,C*.46); st=curve(base,top,.05); s.line(st,17,8,TWIG)
    jobs=[(.20,-1.25,.35),(.24,1.25,.36),(.52,-1.0,.41),(.56,.95,.42),(.80,-.60,.39),(.86,.60,.40),(1.,.02,.43)]
    for t,ang,size in jobs:
        i=min(int(t*8),7); p=st[i]*(1-(t*8-i))+st[i+1]*(t*8-i); a=ang+rng.normal(0,.12); l=C*.145*rng.uniform(.8,1.1); q=p+l*np.array([math.sin(a),-math.cos(a)]); s.line(curve(p,q,rng.normal(0,.12)),7,5,STALK); s.stamp(leaf['maple',int(rng.choice(4,p=[.36,.36,.2,.08]))],q[0],q[1],C*size,a+rng.normal(0,.35),rng.uniform(.80,1),rng.uniform(.82,1),rng.uniform(.84,1.08),tone(.07))
    return s.done()
def branch(kind,n,size,width=.92,levels=5,droop=.0,twig=TWIG,ph=None,crown=1.25):
    """A leafy bough seen from outside: dark leaves behind, light ones in front."""
    s=Sheet(); base=np.array([C*.5,C*1.0]); arms=[]
    for a in np.linspace(-1.15,1.15,7)+rng.normal(0,.08,7): e=base+np.array([math.sin(a)*C*.44*width,-math.cos(a)*C*(.56+.32*math.cos(a))]); arms.append(curve(base+[0,-C*.05*abs(a)],e,rng.normal(0,.06),12)); s.line(arms[-1],10,3,twig*.8)
    P=[]
    for k in range(n): arm=arms[rng.integers(7)]; t=rng.beta(2.2,1.25)*11; i=min(int(t),10); p=arm[i]*(1-(t-i))+arm[i+1]*(t-i)+rng.normal(0,C*.062,2); P.append(p)
    P=np.array(P); z=rng.random(n); o=np.argsort(z)
    for j in o:
        p=P[j]; out=(p-base-[0,-C*.42]); a=math.atan2(out[0],-out[1])*.7+rng.normal(0,.75)+droop; m=int(rng.choice(ph if ph is not None else 3)); s.stamp(leaf[kind,m],p[0],p[1],C*size*rng.uniform(.8,1.2),a,rng.uniform(.55,1),rng.uniform(.6,1),.52+.55*z[j]+rng.normal(0,.05),tone(.09),shadow=.5)
    return s.done()
def alder_sprig():
    s=Sheet(); st=curve((C*.5,C*.995),(C*.5,C*.33),-.05,12); s.line(st,13,5,TWIG)
    for i,t in enumerate(np.linspace(.12,1,10)):
        f=t*11; k=min(int(f),10); p=st[k]*(1-(f-k))+st[k+1]*(f-k); a=(-1 if i%2 else 1)*(1.05-.75*t)+rng.normal(0,.12); a=0.05 if i==9 else a; q=p+C*.05*np.array([math.sin(a),-math.cos(a)]); s.line([p,q],5,4,STALK); s.stamp(leaf['alder',int(rng.choice(4,p=[.4,.35,.17,.08]))],q[0],q[1],C*rng.uniform(.34,.42),a,rng.uniform(.8,1),rng.uniform(.75,1),rng.uniform(.82,1.1),tone(.07))
    return s.done()
def scales(s,p,a,l,w,col,depth,lean=0.):
    """Redcedar: flat fan of overlapping scale shoots."""
    m=max(4,int(l/(C*.02))); pts=[np.array(p,float)]; ang=a
    for i in range(m): ang+=lean/m; pts.append(pts[-1]+l/m*np.array([math.sin(ang),-math.cos(ang)]))
    pts=np.array(pts)
    if depth:
        k=max(4,int(l/(C*(.024 if depth>1 else .0165)))); side=1
        for i in range(1,k+1):
            t=i/(k+.6); f=t*m; j=min(int(f),m-1); q=pts[j]*(1-(f-j))+pts[j+1]*(f-j); d=math.atan2(pts[j+1][0]-pts[j][0],-(pts[j+1][1]-pts[j][1])); side=-side; ll=l*(.46 if depth>1 else .36)*(1-t*.74)*rng.uniform(.8,1.2)*(.5+.5*min(1,t*4)); scales(s,q,d+side*rng.uniform(.55,.82),ll,w*(.92 if depth>1 else .95),col*rng.uniform(.86,1.14),depth-1,-side*.32)
    c=col*np.array([1.12,1.06,.9]) if depth==0 else col
    s.line(pts,w,w*.70,np.clip(c,0,1),.30,.30 if depth==0 else .40)
CED=rgb('#5f7a38')
def cedar_spray():
    """A hanging branchlet: flat sprays of a hand's length, one over the other."""
    s=Sheet(); st=curve((C*.5,C*.995),(C*.5,C*.24),.05,12); s.line(st,11,5,rgb('#74563a')); J=[]
    for i in range(24): t=.06+.92*i/23; k=t*11; j=min(int(k),10); p=st[j]*(1-(k-j))+st[j+1]*(k-j); side=1 if i%2 else -1; J.append((rng.random(),p,side*rng.uniform(.55,1.15)*(1-.72*t),C*rng.uniform(.34,.50)*(1-.36*t)*(.72+.28*min(1,t*4))))
    for z,p,a,l in sorted(J,key=lambda q:q[0]): scales(s,p,a,l,11.5,CED*(.58+.50*z)*rng.uniform(.9,1.1),2,(-1 if a>0 else 1)*rng.uniform(.2,.6))
    return s.done()
def cedar_branch():
    s=Sheet(); st=curve((C*.5,C*1.0),(C*.5,C*.12),.03,14); s.line(st,13,5,rgb('#6a4a34')); J=[]
    for i in range(165): t=.03+.95*rng.random()**.85; k=t*13; j=min(int(k),12); p=st[j]*(1-(k-j))+st[j+1]*(k-j); side=1 if i%2 else -1; J.append((rng.random(),p,side*rng.uniform(.35,1.35)*(1-.45*t),C*rng.uniform(.17,.29)*(1.-.35*t)))
    J=[(z,p+C*(.30*(1-.75*((C-p[1])/C)))*rng.random()*np.array([math.sin(a),-math.cos(a)*.8]),a,l) for z,p,a,l in J]
    for z,p,a,l in sorted(J,key=lambda q:q[0]): scales(s,p,a,l,10.5,CED*(.42+.68*z)*rng.uniform(.9,1.1),1,(-1 if a>0 else 1)*-.5)
    return s.done()
def needles(s,pts,l,w,col,step,spread_=1.05):
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(pts,axis=0).T))]; n=int(d[-1]/step)
    for i in range(n):
        t=d[-1]*(i+rng.random())/n; x,y=np.interp(t,d,pts[:,0]),np.interp(t,d,pts[:,1]); j=min(np.searchsorted(d,t),len(pts)-1); u=pts[j]-pts[j-1]; a=math.atan2(u[0],-u[1])+rng.choice([-1,1])*rng.uniform(.25,spread_); r=l*rng.uniform(.6,1.08)*(1-.35*(t/d[-1])**4); e=np.array([x+r*math.sin(a),y-r*math.cos(a)]); s.line([(x,y),e],w,w*.55,np.clip(col*tone(.13),0,1),.3)
FIR=rgb('#4c6b3c')
def fir_spray(n=11,ln=.050):
    s=Sheet(); st=curve((C*.5,C*.995),(C*.52,C*.10),.05,14); s.line(st,10,4,rgb('#7a5c42')); J=[]
    for i in range(n*2):
        t=.05+.82*(i+.5)/(n*2); k=t*13; j=min(int(k),12); p=st[j]*(1-(k-j))+st[j+1]*(k-j); side=1 if i%2 else -1; a=side*rng.uniform(.72,1.0); l=C*.43*(1-t*.78)*rng.uniform(.8,1.12); q=p+l*np.array([math.sin(a),-math.cos(a)]); J.append((p,q,side))
    for p,q,side in J:
        b=curve(p,q,side*-.10,10); s.line(b,5,3,rgb('#80633f')); needles(s,b,C*ln,4.6,FIR*rng.uniform(.78,1.12),5.)
        for t in(.35,.6): # third order
            k=t*9; j=int(k); o=b[j]*(1-(k-j))+b[j+1]*(k-j); a=math.atan2(q[0]-p[0],-(q[1]-p[1]))-side*rng.uniform(.6,.9); l=np.hypot(*(q-p))*.42*(1.1-t); needles(s,curve(o,o+l*np.array([math.sin(a),-math.cos(a)]),.05,5),C*ln*.92,4.4,FIR*rng.uniform(.85,1.2),5.5)
    needles(s,st,C*ln,4.6,FIR,5); return s.done()
def fir_branch():
    s=Sheet(); st=curve((C*.5,C*1.),(C*.5,C*.08),-.03,14); s.line(st,13,5,rgb('#6d5340')); J=[]
    for i in range(44):
        t=.03+.90*(i+.5)/44; k=t*13; j=min(int(k),12); p=st[j]*(1-(k-j))+st[j+1]*(k-j); side=1 if i%2 else -1; a=side*rng.uniform(.75,1.25); l=C*.46*(1-t*.80)*rng.uniform(.7,1.1); J.append((rng.random(),p,p+l*np.array([math.sin(a),-math.cos(a)]),side))
    for z,p,q,side in sorted(J,key=lambda q:q[0]):
        b=curve(p,q,side*-.12,9); g=.55+.55*z; s.line(b,5,3,rgb('#6f5638')*g); needles(s,b,C*.032,4.4,FIR*g,4.6,1.2)
        for t in(.25,.45,.65,.82): k=t*8; j=int(k); o=b[j]*(1-(k-j))+b[j+1]*(k-j); a=math.atan2(q[0]-p[0],-(q[1]-p[1]))+rng.choice([-1,1])*rng.uniform(.55,.9); l=np.hypot(*(q-p))*.40*(1.15-t); needles(s,curve(o,o+l*np.array([math.sin(a),-math.cos(a)]),.05,4),C*.030,4.2,FIR*g*rng.uniform(.9,1.2),5,1.2)
    needles(s,st,C*.03,3.4,FIR,6); return s.done()
def fern():
    """Two sword fern fronds side by side, stalk at the bottom."""
    s=Sheet()
    for f,(x0,g) in enumerate(((.25,1.),(.75,.88))):
        st=curve((C*x0,C*.995),(C*(x0+(.012 if f else -.012)),C*.02),.012,24); s.line(st,8,3,rgb('#77693a')); n=58; col=rgb('#4f7033') if f==0 else rgb('#5e7a38')
        for i in range(n):
            t=.045+.935*(i+.3)/n; k=t*23; j=min(int(k),22); p=st[j]*(1-(k-j))+st[j+1]*(k-j); env=min(1,(t/.16)**.8)*(1-t**3.2)**.9; l=C*.222*env*rng.uniform(.93,1.04)
            for side in(-1,1):
                a=side*(1.50-.52*t)+rng.normal(0,.035); q=p+l*np.array([math.sin(a),-math.cos(a)]); m=(p+q)/2; w=C*.0098*(.55+.45*env); u=(q-p)/max(l,1); v=np.array([-u[1],u[0]]); b=curve(p,q,side*-.06,6); s.line(b,w,w*.25,np.clip(col*g*tone(.09)*rng.uniform(.86,1.1),0,1),.38 if side>0 else .22,.35)
    return s.done()
def compound(kind,nl,jobs,stem,size,spine=False):
    s=Sheet(); st=curve((C*.5,C*.995),(C*.5,C*.30),.07,12); s.line(st,11,5,stem)
    for t,ang in jobs:
        k=t*11; j=min(int(k),10); p=st[j]*(1-(k-j))+st[j+1]*(k-j); l=C*.13*rng.uniform(.8,1.1); q=p+l*np.array([math.sin(ang),-math.cos(ang)]); s.line(curve(p,q,.08),5,4,stem*1.05); g=rng.uniform(.82,1.1); tt=tone(.07); m=int(rng.integers(3))
        for da,sz in ((-1.25,.80),(1.25,.80),(0,1.)) if nl==3 else ((-1.7,.62),(1.7,.62),(-.9,.86),(.9,.86),(0,1.)):
            s.stamp(leaf[kind,m],q[0],q[1],C*size*sz*rng.uniform(.92,1.05),ang+da+rng.normal(0,.08),rng.uniform(.8,1),rng.uniform(.8,1),g*rng.uniform(.9,1.08),tt)
    return s.done()
def salal():
    s=Sheet(); st=curve((C*.5,C*.995),(C*.5,C*.22),-.10,12); s.line(st,10,5,rgb('#8c5a40'))
    for i,t in enumerate(np.linspace(.08,1,11)):
        k=t*11; j=min(int(k),10); p=st[j]*(1-(k-j))+st[j+1]*(k-j); a=(-1 if i%2 else 1)*(1.15-.7*t)+rng.normal(0,.15); a=0 if i==10 else a; s.stamp(leaf['salal',int(rng.choice(3,p=[.45,.4,.15]))],p[0]+C*.02*math.sin(a),p[1]-C*.02*math.cos(a),C*rng.uniform(.33,.42),a,rng.uniform(.75,1),rng.uniform(.75,1),rng.uniform(.85,1.12),tone(.07))
    return s.done()
def blades(n,hi,w,cols,bend,heads=None):
    s=Sheet(); J=[]
    for i in range(n): x=C*(.5+rng.normal(0,.13)); h=C*rng.uniform(.45,1)*hi; J.append((h,x,rng.normal(0,bend)))
    for i,(h,x,b) in enumerate(sorted(J,key=lambda q:-q[0])):
        a=b+(x/C-.5)*.9; end=(x+h*math.sin(a),C*.998-h*math.cos(a)*.985); p=curve((x,C*.999),end,-a*.14,12); col=cols[rng.integers(len(cols))]*tone(.10)*(.72+.3*i/n); s.line(p,w*rng.uniform(.8,1.2),w*.22,np.clip(col,0,1),.28,.25)
        if heads and rng.random()<heads: s.line(p[-4:-1],w*1.9,w*1.7,rgb('#7a4d2c')*tone(.08),.35)
    return s.done()
def bark(file,tint,sat=1.,rows=None,gain=1.,moss=0.,lichen=0.,seed=1,squash=1,furrow=None):
    """A strip of 256 x 512 that repeats up and round, from a scan. Colour moved to the species."""
    im=Image.open(VEG/file).convert('RGB'); w,h=im.size; im=im.crop((0,0,w//2 if squash>1 else w,h)); a=np.asarray(im.resize((256,512),1),float)/255; l=a@[.3,.6,.1]; g=l/ nd.gaussian_filter(l,60,mode='wrap'); g=1+(g-1)*gain; a=np.asarray(tint)[None,None]*g[...,None]*(1+sat*(a/np.maximum(l,.02)[...,None]-(a/np.maximum(l,.02)[...,None]).mean((0,1)))*.6)
    r=np.random.default_rng(seed); f=lambda s_:(lambda q:(q-q.min())/(q.max()-q.min()))(nd.gaussian_filter(r.random((512,256)),s_,mode='wrap'))
    if furrow: # plates and deep cracks along the trunk: how many, how long, how deep
        n_,long_,deep,thin=furrow; from scipy.spatial import cKDTree
        p=np.c_[r.random(n_)*256,r.random(n_)*512/long_]; p=np.concatenate([p+[i*256,j*512/long_] for i in(-1,0,1) for j in(-1,0,1)]); jj,ii=np.mgrid[:512,:256]; wob=f((14,5))-.5; wub=f((5,5))-.5; q=np.c_[(ii+(wob*34+wub*9)*min(1,6/long_)*thin).ravel(),(jj/long_+wub*4).ravel()]; d,_=cKDTree(p).query(q,k=2,workers=4); gap=(d[:,1]-d[:,0]).reshape(512,256); fine=f((9,1.1)); wide=(1.3+3.2*f((30,9)))*thin; crack=np.clip(gap/wide+.9*(fine-.5),0,1)**.7; crack=1-(1-crack)*(.35+.65*np.clip(f((34,6))*2.2-.5,0,1))      # some cracks shallow, some deep
        a=a*(1-deep+deep*(.15+1.1*crack))[...,None]*(.88+.30*f((26,1.6)))[...,None]*(.82+.36*f((30,10)))[...,None]
    if lichen: q=f((9,13)); m=np.clip((q-.52)*7,0,1)*lichen; a=a*(1-m[...,None])+rgb('#c9c8bd')*(.9+.25*(g[...,None]-1))*m[...,None]; q=f((3,16)); m=np.clip((q-.70)*9,0,1)*.7; a=a*(1-m[...,None]*.55)
    if moss: q=f((26,14)); m=np.clip((q-.50)*5+(f((3,3))-.5)*1.2,0,1)*moss; a=a*(1-m[...,None])+rgb('#6a7a2e')*(.7+.55*f((2,2)))[...,None]*m[...,None]
    # close the seam
    for ax,n in((0,40),(1,24)):
        t=np.linspace(0,1,n)[(slice(None),None,None) if ax==0 else (None,slice(None),None)]; A=np.take(a,range(n),ax); B=np.roll(a,a.shape[ax]//2,ax); B=np.take(B,range(n),ax); idx=[slice(None)]*3; idx[ax]=slice(0,n); E=np.take(a,range(a.shape[ax]-1,a.shape[ax]-1-n,-1),ax); a[tuple(idx)]=A*(.5+.5*t)+E*(.5-.5*t); idx[ax]=slice(a.shape[ax]-1,a.shape[ax]-1-n,-1); a[tuple(idx)]=E*(.5+.5*t)+A*(.5-.5*t)
    return np.dstack([np.clip(a,0,1),np.ones(a.shape[:2])])
def main(only=None):
    make=dict(maple_sprig=maple_sprig,maple_branch=lambda:branch('maple',92,.185,.76,ph=[0,0,0,1,1,1,2,2,3]),alder_sprig=alder_sprig,alder_branch=lambda:branch('alder',200,.13,.84,ph=[0,0,0,1,1,1,2,2,3]),cedar_spray=cedar_spray,cedar_branch=cedar_branch,fir_spray=fir_spray,fir_branch=fir_branch,fern=fern,
        salmonberry=lambda:compound('berry',3,[(.10,-1.2),(.2,1.15),(.45,-1.0),(.58,.95),(.80,-.62),(.88,.6),(1,0)],rgb('#9a8350'),.27),blackberry=lambda:compound('black',5,[(.10,-1.15),(.24,1.1),(.42,-.95),(.60,.95),(.78,-.65),(1,.1)],rgb('#8a4a42'),.25),salal=salal,
        grass=lambda:blades(110,.98,7.5,[rgb('#a8a25e'),rgb('#8f9450'),rgb('#bdb072'),rgb('#7f8a48')],.30),reed=lambda:blades(60,.99,11,[rgb('#7c8a46'),rgb('#6f7f40'),rgb('#93934e'),rgb('#a88e52')],.13,.16))
    im=np.zeros((N,N,4)); again=only==['goals']; only=NAMES[:14] if again else only
    if only and (OUT/'leaves.png').exists(): im=np.asarray(Image.open(OUT/'leaves.png'),float)/255
    for i,k in enumerate(NAMES):
        if again or only and k not in only: continue
        y,x=i//4*CELL,i%4*CELL
        if k=='bark_a': c=np.concatenate([bark('jolcham_oak_bark_01/jolcham_oak_bark_01_diff_2k.jpg',rgb('#7d7263'),.7,gain=.9,moss=.75,seed=3),bark('jolcham_oak_bark_01/jolcham_oak_bark_01_diff_2k.jpg',rgb('#9a958a'),.25,gain=.34,lichen=.85,moss=.16,seed=5)],1)
        elif k=='bark_b': c=np.concatenate([bark('fir_tree_01/textures/fir_tree_01_bark_diff_1k.png',rgb('#7a6d63'),.30,gain=.75,moss=.12,seed=8,squash=2,furrow=(120,26.,.36,.80)),bark('fir_tree_01/textures/fir_tree_01_bark_diff_1k.png',rgb('#6b6158'),.30,gain=.95,moss=.14,seed=9,furrow=(170,10.,.46,.66))],1)
        else: c=make[k]()
        im[y:y+CELL,x:x+CELL]=c; print(k,'cover',round(float((c[...,3]>.5).mean()),3),'mean',np.round(255*(c[...,:3]*c[...,3:]).sum((0,1))/c[...,3].sum()).astype(int),flush=True)
    for i,k in enumerate(NAMES):
        g=GOAL.get(k.split('_')[0])
        if g is None or (only and k not in only): continue
        y,x=i//4*CELL,i%4*CELL; c=im[y:y+CELL,x:x+CELL]; m=255*(c[...,:3]*c[...,3:]).sum((0,1))/c[...,3].sum(); c[...,:3]=np.clip(c[...,:3]*(np.array(g)/m),0,1)
    # carry the colour of the nearest leaf under the holes, inside each cell, so that small mip levels stay green
    for i in range(0 if again else 14):
        if only and NAMES[i] not in only: continue
        y,x=i//4*CELL,i%4*CELL; c=im[y:y+CELL,x:x+CELL]; a=c[...,3]; idx=nd.distance_transform_edt(a<.35,return_distances=False,return_indices=True); near=c[...,:3][tuple(idx)]; mean=(c[...,:3]*a[...,None]).sum((0,1))/a.sum(); d=nd.distance_transform_edt(a<.35); w=np.exp(-d/14)[...,None]; c[...,:3]=np.where((a<.35)[...,None],near*w+mean*(1-w),c[...,:3])
    Image.fromarray(np.uint8(np.clip(im,0,1)*255+.5)).save(OUT/'leaves.png')
if __name__=='__main__': main(sys.argv[1:] or None)
