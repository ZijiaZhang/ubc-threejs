"""Driftwood in numpy: trunks with splits, rot pockets, stubs, sawn, broken, worn, hollow and rooted ends.
Axis along x, z up, angle 0 = up. Every level samples the same trunk, so the outline stays when the level changes."""
import numpy as np
from forms import *
WOOD,BARK,CUT=0,1,2
PALE,GREY,DARK,BROWN,HEART,ENDS,OLDEND,SOIL=[srgb(c) for c in('#B4AEA5','#8A8680','#4A433B','#8D7C6B','#6F5D4C','#C2A67E','#968C80','#6B5B4C')]

class Body:
    def __init__(s): s.p=[];s.f=[];s.ink=[];s.uv=[];s.mat=[];s.axis=[];s.n=0
    def add(s,p,f,ink,uv,mat,axis=3):
        p=np.asarray(p,float).reshape(-1,3); f=np.asarray(f,int).reshape(-1,3); k=len(p)
        s.p.append(p); s.f.append(f+s.n); s.ink.append(np.broadcast_to(np.asarray(ink,float),(k,3))); s.uv.append(np.broadcast_to(np.asarray(uv,float),(k,2)))
        s.mat.append(np.broadcast_to(np.asarray(mat),(len(f),))); s.axis.append(np.broadcast_to(np.asarray(axis),(len(f),))); s.n+=k
    def done(s): return [np.concatenate(v) for v in (s.p,s.f,s.ink,s.uv,s.mat,s.axis)]

def softmin(a,b,k):
    h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
class Trunk:
    """length, radius; ends: 'saw','broken','worn','hollow','root','fork'. x runs 0..length inside, centred when built.
    valleys: shallow furrows the weather washed along the grain; scars: places where a slab split off; knots lie flush, stubs are what is left of a branch."""
    def __init__(s,seed,length,radius,taper=.72,ends=('saw','saw'),sweep=.12,spiral=.10,oval=.06,cracks=6,pockets=(),stubs=0,knots=4,valleys=4,scars=1,bark=0.,flute=0.,flat=None,tone=(PALE,GREY),brown=.25,roots=None,limbs=(),deep=1.):
        s.__dict__.update(locals()); r=s.r=np.random.default_rng(seed); L=length
        s.phase=r.uniform(0,6.28,6); s.bend=np.array([r.uniform(.4,1)*sweep*r.choice([-1,1]),r.uniform(.1,.35)*sweep*r.choice([-1,1]),r.uniform(-.3,.3)*sweep])
        s.lines=[]
        for k in range(cracks):          # long splits along the grain: angle, from, to, width, depth
            l=min(L*.98,r.uniform(.18,.62)*L*(1.35 if k==0 else 1)); at=r.choice([0,L-l,r.uniform(0,L-l)],p=[.33,.33,.34]); w=r.uniform(.016,.042)*(radius/.35)**.7*(1.35 if k==0 else 1)
            a=(k+r.uniform(.2,.8))/cracks*2*np.pi*.86-np.pi*.86
            s.lines.append(dict(a=a,x0=at-.01 if at==0 else at,x1=at+l+(.01 if at+l>=L-.02 else 0),w=w*deep,d=min(radius*.45,w*r.uniform(1.5,2.6))*deep,floor=0,wob=r.uniform(0,9)))
        for k in range(valleys):         # furrows: wide, shallow, nearly as long as the trunk
            l=L*r.uniform(.45,1.05); at=r.uniform(-.1,.5)*L; w=r.uniform(.09,.20)*(radius/.35); x1=min(at+l,L); at=max(at,0); s.furrows=getattr(s,'furrows',[])+[dict(a=(k+r.uniform(.1,.9))/valleys*2*np.pi-np.pi,x0=at,x1=x1,w=w,d=w*r.uniform(.12,.24),wob=r.uniform(0,9))]
        s.furrows=getattr(s,'furrows',[]); s.scar=[(r.uniform(.12,.80)*L,r.uniform(.10,.24)*L,r.uniform(-1.9,1.9),r.uniform(.84,.93)) for _ in range(scars)]
        for a,x0,x1,w,d in pockets: s.lines=[l for l in s.lines if l['x1']<x0*L-.1 or l['x0']>x1*L+.1 or abs(np.angle(np.exp(1j*(l['a']-a))))>(w+l['w'])/2/radius+.12]
        for a,x0,x1,w,d in pockets: s.lines.append(dict(a=a,x0=x0*L,x1=x1*L,w=w,d=d,floor=1,wob=r.uniform(0,9)))
        s.stub=[(r.uniform(.15,.9)*L,r.uniform(-2.0,2.0),r.uniform(.12,.21)*radius*(1.6 if radius<.2 else 1),r.uniform(.05,.16) if r.random()<.75 else r.uniform(.18,.42),r.integers(1e9)) for _ in range(stubs)]
        s.knot=[(r.uniform(.08,.94)*L,r.uniform(-2.2,2.2),min(r.uniform(.020,.042),.13*radius),0,r.integers(1e9)) for _ in range(knots)]
        s.girth=r.integers(1e6)
        s.jag=[r.integers(1e9),r.integers(1e9)]; s.tilt=r.uniform(-.13,.13,(2,2)); s.amp=[r.uniform(.35,.8)*(radius/.35),r.uniform(.35,.8)*(radius/.35)]
    # -- shape
    def axis(s,x):
        t=x/s.length; y=s.bend[0]*np.sin(np.pi*t)+s.bend[2]*np.sin(2*np.pi*t); z=s.bend[1]*np.sin(np.pi*t)*.5; return y,z
    def mean(s,x):
        t=np.clip(x/s.length,0,1); r=s.radius*(1-(1-s.taper)*t**1.1)*(1+.05*fbm(np.stack([x*.42+s.seed,x*0,x*0],-1),s.seed+15,2))
        if s.flute or s.roots: r=r*(1+(.34 if s.roots else .16)*np.exp(-x/(s.radius*(1.7 if s.roots else 2.0))))
        for k,e in enumerate(s.ends):
            d=x if k==0 else s.length-x
            if e=='worn': w=s.radius*(.95 if k else .75); q=np.clip(1-d/w,0,1); r=r*(1-(.18 if k else .13)*q**2.6)
            if e=='fork': q=np.clip(1-d/(3.0*s.radius),0,1); r=r*(1-.66*q**1.3)
            if e=='broken': r=r*(1-.22*smooth(s.amp[k]*1.6,0,d))
            if e=='saw': r=r*(1-.05*smooth(s.radius*.35,0,d))
        return r
    def skin(s,a,x,fine=True):
        R=s.mean(x); c,q=np.cos(a),np.sin(a); f=1+s.oval*np.cos(2*(a-s.phase[0]))+.035*np.cos(3*(a-s.phase[1])+x*.15)
        P=np.stack([x*.55+s.seed,c*1.5,q*1.5],-1); f=f+.060*fbm(P,s.seed,2)+.035*fbm(np.stack([x*1.6,c*1.2,q*1.2+s.seed],-1),s.seed+2,2)
        if s.flute: f=f+s.flute*np.exp(-x/(s.radius*7))*np.cos(6*(a-s.phase[2])+.6*np.sin(a*2))
        if s.roots:      # the foot opens into buttresses, one for each thick root
            m=max(3,s.roots[0]//2); f=f+np.exp(-x/(s.radius*1.25))*(.04+.24*np.cos(m*(a-s.phase[3])))
        for t in s.stub+s.knot: h=np.angle(np.exp(1j*(a-t[1]))); f=f+.11*np.exp(-((x-t[0])/(.10+2.2*t[2]))**2-(h/.42)**2)
        r=R*f+(.012*fbm(np.stack([x*.8,c*5,q*5+s.seed],-1),s.seed+3,2) if fine else 0)
        for k,e in enumerate(s.ends):      # the sea takes most from one side of a worn end
            if e=='worn': d=(x if k==0 else s.length-x)/s.radius; g=np.exp(-(d/.75)**2); f_=.26*fbm(np.stack([c*1.3+k*5,q*1.3,x*0+s.seed],-1),s.seed+31,2)-.20*(.5+.5*np.cos(a-s.phase[4]-k*2)); r=r*(1+g*f_)
        if s.flat:     # one side split away: a plane at a distance from the axis
            ang,dist=s.flat; k=np.cos(a-ang); lim=np.where(k>.12,s.radius*dist*(1+.10*fbm(np.stack([x*.9,k*0,q*7],-1),s.seed+8,3))/np.maximum(k,.12),9); r=softmin(r,lim,.10*s.radius)
        for x0,l,ang,dist in s.scar:      # a slab came off: a shallow scoop along the grain, frayed at both ends
            k=np.cos(a-ang); d=dist+.42*np.clip(np.abs(x-x0)/l,0,3)**2+.05*fbm(np.stack([x*1.1,q*4,c*4],-1),s.seed+88,3); lim=np.where(k>.2,R*d/np.maximum(k,.2),9); r=softmin(r,lim,.12*s.radius)
        for l in s.furrows: h=np.abs(np.angle(np.exp(1j*(a-l['a']-.05*np.sin(x*.9+l['wob'])))))*s.radius/(l['w']*.62); r=r-l['d']*s.split(l,x)*np.exp(-h*h)
        return r
    def onscar(s,a,x):
        o=np.zeros(np.shape(a+x))
        for x0,l,ang,dist in s.scar: k=np.cos(a-ang); d=dist+.42*np.clip(np.abs(x-x0)/l,0,3)**2; o=np.maximum(o,smooth(-.02,.05,1.0-d/np.maximum(k,.2))*(k>.2))
        return o
    def onflat(s,a,x):
        if not s.flat: return np.zeros(np.shape(a))
        ang,dist=s.flat; k=np.cos(a-ang); return ((k>.12)&(s.mean(x)*1.02>s.radius*dist/np.maximum(k,.12))).astype(float)
    def split(s,l,x):
        w=smooth(l['x0'],l['x0']+.16*(l['x1']-l['x0'])+.02,x) if l['x0']>0 else np.ones(np.shape(x)); w=w*(1-smooth(l['x1']-.16*(l['x1']-l['x0'])-.02,l['x1'],x) if l['x1']<s.length else 1)
        w=w*(1+.45*fbm(np.stack([x*1.7,x*0+l['wob'],x*0],-1),s.seed+20,2)); return np.where(w>.06,w,0)
    def ink(s,a,x,depth=0):
        """dry colour: bleached on top, grey at the sides, brown where bark or a layer came off, streaks along the grain"""
        c,q=np.cos(a),np.sin(a); g=np.stack([x*.35,c*2.2,q*2.2],-1); streak=fbm(np.stack([x*.22,c*8,q*8],-1),s.seed+50,3); wide=fbm(g,s.seed+51,3)
        t=np.clip(.50+.40*c+.50*wide+.70*streak,0,1)[...,None]; col=s.tone[1]*(1-t)+s.tone[0]*t
        b=smooth(.10,.42,fbm(g*np.array([1.2,.8,.8])+7,s.seed+52,3)+.22*streak+(s.brown-.25))[...,None]; col=col*(1-.60*b)+BROWN*.60*b
        u=smooth(-.35,-.95,c)[...,None]; col=col*(1-.24*u)+DARK*1.15*.24*u
        o=s.onflat(a,x)[...,None]; col=col*(1-.55*o)+(BROWN*.55+PALE*.45)*.55*o
        if s.roots: e=(.80*np.exp(-x/(s.radius*1.5)))[...,None]; col=col*(1-e)+(GREY*.82+BROWN*.24)*e
        o=s.onscar(a,x)[...,None]; col=col*(1-.40*o)+(BROWN*.62+PALE*.38)*.40*o
        d=np.clip(depth,0,1)[...,None] if np.ndim(depth) else depth; col=col*(1-.82*d)+HEART*.42*.82*d
        return np.clip(col*(1+.30*streak[...,None]),0,1)
    # -- mesh
    def build(s,M,N,lines=9,caps=2,stubs=True,seed=1):
        b=Body(); L=s.length; r=np.random.default_rng(s.seed+seed); use=sorted(s.lines,key=lambda l:-l['w']*(l['x1']-l['x0'])-9*l['floor'])[:lines]
        base=(np.arange(M)+r.uniform(-.22,.22,M))/M*2*np.pi-np.pi
        cols=[] if use else [(a,None,0) for a in base]
        for l in use:
            cols+= [(l['a'],l,-1.),(l['a'],l,-.45),(l['a'],l,.45),(l['a'],l,1.)] if l['floor'] else [(l['a'],l,-1.),(l['a'],l,0.),(l['a'],l,1.)]
        for _ in range(max(M-len(use),M*3//5) if use else 0):      # plain lines fill the widest gaps, so that the outline stays round
            g=np.sort([c[0]+c[2]*c[1]['w']/2/s.radius if c[1] else c[0] for c in cols]); e=np.diff(np.r_[g,g[0]+2*np.pi]); i=int(e.argmax()); v=g[i]+e[i]*r.uniform(.42,.58); cols.append(((v+np.pi)%(2*np.pi)-np.pi,None,0))
        cols.sort(key=lambda c:c[0]+(c[2]*c[1]['w']/2/s.radius if c[1] else 0)); K=len(cols)
        xs=np.sort(np.clip((np.arange(N+1)+np.r_[0,r.uniform(-.28,.28,N-1),0])/N,0,1))*L
        extra=[]
        if N>8:
            for l in use:
                for v in (l['x0'],l['x1']):
                    if .3<v<L-.3: extra.append(v)
        for k,e in enumerate(s.ends):
            if e in('saw','hollow') and N>4: extra.append(.018 if k==0 else L-.018)
            if e in('worn',):
                for q in ((.03,.12,.35,.8) if N>8 else (.05,.4)): extra.append(q*s.radius if k==0 else L-q*s.radius)
            if e=='broken' and N>8: extra+= [s.amp[k]*q if k==0 else L-s.amp[k]*q for q in(.35,.75)]
        xs=np.unique(np.round(np.r_[xs,extra],4)); xs=xs[np.r_[True,np.diff(xs)>.012]]; S=len(xs)
        X=np.repeat(xs[:,None],K,1); A=np.empty((S,K)); D=np.zeros((S,K)); 
        turn=s.spiral*(xs-L/2)/s.length*2+.05*fbm(np.stack([xs*.7,xs*0,xs*0+s.seed],-1),s.seed+9,2)
        for j,(a,l,side) in enumerate(cols):
            A[:,j]=a+turn
            if l is not None:
                w=s.split(l,xs)*l['w']; A[:,j]=l['a']+turn+(.05*fbm(np.stack([xs*1.3,xs*0+l['wob'],xs*0],-1),s.seed+12,2) if l['floor']==0 else .10*fbm(np.stack([xs*1.1,xs*0+l['wob'],xs*0],-1),s.seed+12,2))+side*w/2/np.maximum(s.mean(xs),.05)
                if abs(side)<1: D[:,j]=s.split(l,xs)*l['d']*(1 if l['floor']==0 else 1+.3*np.sin(xs*4+j))
        for j,(a,l,side) in enumerate(cols):       # plain lines give way to a wide pocket
            if l is not None: continue
            for m in use:
                if not m['floor']: continue
                w=s.split(m,xs)*m['w']/2/np.maximum(s.mean(xs),.05)+.05; c=m['a']+turn; q=A[:,j]-c; hit=(np.abs(q)<w)&(w>.055); A[:,j]=np.where(hit,c+np.where(q<0,-w,w),A[:,j])
        R=s.skin(A,X); R=np.maximum(R-D,R*.18); Y,Z=s.axis(X)
        # broken ends: every line ends somewhere else
        def jag(k,A,q=1.):      # how far the break lies inside, over the whole section: q from the heart 0 to the rim 1
            c=np.stack([q*np.cos(A)*2.6,q*np.sin(A)*2.6,A*0+k*9],-1); slant=.5+.5*q*np.cos(A-s.jag[k]%628/100); b=(cells(c*np.array([.62,.62,1.])+.3*fbm(c*1.3,s.jag[k]%99991+9,1)[:,None] if c.ndim==2 else c*np.array([.62,.62,1.]),s.jag[k]%99991)[2]>>7&255)/255; return np.clip(.60*slant+.05+.34*b+.24*fbm(c*1.6,s.jag[k]%99991+5,2),0,1)      # bundles of fibres, each broken at its own length
        for k,e in enumerate(s.ends):
            d=X if k==0 else L-X
            if e=='worn': g=np.random.default_rng(s.jag[k]).uniform(0,6.28); D=D*smooth(.10*s.radius,1.5*s.radius,d); X=X+(1 if k==0 else -1)*s.radius*(.30*(.5+.5*np.cos(A-g))+.30*fbm(np.stack([np.cos(A)*1.7,np.sin(A)*1.7,A*0+k],-1),s.seed+33,2))*smooth(s.radius*1.2,0,d)
            if e=='broken': X=X+(1 if k==0 else -1)*s.amp[k]*jag(k,A)*smooth(s.amp[k]*1.7,0,d)
            elif e in('saw','hollow'):
                X=X+(R*np.cos(A)*s.tilt[k][0]+R*np.sin(A)*s.tilt[k][1])*smooth(.5,0,d); R=R-.02*(d<.004)*np.minimum(1,s.radius/.3)
        P=np.stack([X-L/2,Y+R*np.sin(A),Z+R*np.cos(A)],-1); depth=np.minimum(D/np.maximum(.3*s.radius,.02),1)
        I=s.ink(A,X,np.sqrt(depth)); I=I*(1-.0*depth[...,None])
        circ=2*np.pi*s.radius; V=np.maximum.accumulate((A-turn[:,None]).mean(0)); V=(V-V[0])*s.radius; U=np.stack([X+.3,np.repeat(V[None],S,0)+.05],-1)
        wrap=lambda q,add=0:np.concatenate([q,q[:,:1]+add],1)
        P2,I2,U2=wrap(P),wrap(I),wrap(U,np.array([0,circ])); K1=K+1; i=np.arange(S-1)[:,None]*K1+np.arange(K)[None]
        q=i.ravel(); f=np.stack([np.stack([q,q+1,q+K1+1],1),np.stack([q,q+K1+1,q+K1],1)],1)
        alt=((np.arange(S-1)[:,None]+np.arange(K)[None])%2==1).ravel(); f[alt]=np.stack([np.stack([q,q+1,q+K1],1),np.stack([q+1,q+K1+1,q+K1],1)],1)[alt]; f=f.reshape(-1,3)[:,::-1]
        b.add(P2.reshape(-1,3),f,I2.reshape(-1,3),U2.reshape(-1,2),WOOD)
        for k,e in enumerate(s.ends): s.cap(b,k,e,P[0 if k==0 else -1],A[0 if k==0 else -1],R[0 if k==0 else -1],D[0 if k==0 else -1],I[0 if k==0 else -1],caps,jag)
        if stubs:
            for t in s.stub: s.knob(b,t,stubs)
            if stubs>1:
                for t in s.knot: s.eye(b,t)
        if s.bark and caps>1: s.shell(b)
        if s.roots: s.rootplate(b,caps)
        for m,q in enumerate(s.limbs): s.limb(b,q,caps,m)
        return b.done()
    def cap(s,b,k,e,rim,A,R,D,I,caps,jag):
        L=s.length; K=len(rim); y,z=s.axis(np.array([0. if k==0 else L])); c=np.array([rim[:,0].mean(),y[0],z[0]]); sign=-1 if k==0 else 1; r=np.random.default_rng(s.jag[k]+3)
        def fan(rows,cols,mat,axis,centre=False):
            p=np.concatenate(rows); q=[]
            for m in range(len(rows)-1):
                if len(rows[m+1])==1:
                    for j in range(K): q.append((m*K+j,m*K+(j+1)%K,(m+1)*K))
                else:
                    for j in range(K): a,h=m*K+j,m*K+(j+1)%K; q+=[(a,h,a+K),(h,h+K,a+K)]
            q=np.array(q); q=q if sign>0 else q[:,::-1]
            uv=np.clip(p[:,1:]-c[1:],-.49,.49)+.5 if centre else np.stack([p[:,0]-p[:,0].min()+.1,np.linalg.norm(p[:,1:]-c[1:],axis=1)+.1],-1); b.add(p,q[:,::-1],np.concatenate(cols),uv,mat,axis)
        if e=='root': return
        if e=='fork': e='worn'
        if e=='worn' and caps>1:      # a rough dull face, not a dome
            T=np.c_[np.ones(K),rim[:,1]-c[1],rim[:,2]-c[2]]; w=np.linalg.lstsq(T,rim[:,0],rcond=None)[0]; off=rim[:,0]-T@w; g=I.mean(0)[None]; soft=np.mean([np.roll(I,j,0) for j in range(-2,3)],0); high=r.uniform(.07,.16); lean=r.uniform(-.16,.16,2)
            def ring(q,keep,j):
                p=c+(rim-c)*(q*(1+.07*fbm(np.c_[np.cos(A)*1.4,np.sin(A)*1.4,np.full(K,j*3.)],s.seed+76,2)))[:,None]; f=fbm(np.c_[p[:,1:]*2.6/s.radius,np.full(len(p),j)],s.seed+77,2); u=(p[:,1:]-c[1:])/s.radius; p[:,0]=T@(w*[1,q,q])+off*keep+sign*s.radius*(high*np.sqrt(max(1-q*q,0))*(1+u@lean)+.12*f*(1-.6*q)); return p,f[:,None]
            rows=[ring(q,k_,j) for j,(q,k_) in enumerate(((.90,.62),(.68,.25),(.38,.05)))]; m=c.copy(); m[0]=w[0]+sign*s.radius*high; deep_=[(.30,.92),(.55,.84),(.72,.76)]
            fan([rim]+[q[0] for q in rows]+[m[None]],[I]+[np.clip((soft*(1-b_)+(g*.7+OLDEND*.25)*b_)*v*(1+.16*q[1]),0,1) for q,(b_,v) in zip(rows,deep_)]+[g*.50+OLDEND*.18],CUT,3,centre=True); return
        if e=='worn' or caps==0:
            m=c.copy(); m[0]+=sign*(.0 if e!='worn' else .10*s.radius); col=I.mean(0)*.95; col=col if e=='worn' or e=='broken' else (ENDS*.4+OLDEND*.6); fan([rim,m[None]],[I if e=='worn' else np.repeat(col[None],K,0),col[None]],CUT if e in('saw','hollow') else WOOD,0); return
        rr=np.linalg.norm(rim[:,1:]-c[1:],axis=1); dark=np.clip(D/np.maximum(.25*s.radius,.02),0,1)
        if e=='saw':
            fresh=r.uniform(.0,.45); col=OLDEND*(1-fresh)+ENDS*fresh; n=fbm(np.stack([np.cos(A)*2,np.sin(A)*2,A*0+k],-1),s.seed+70,2)
            oc=col*(.9+.16*n[:,None])*(1-.38*dark[:,None]); mid=c+(rim-c)*.58; mid[:,0]=rim[:,0]*.5+c[0]*.5; ic=col*(.95+.07*n[:,None])*(1-.10*dark[:,None])
            hc=(col*.84+HEART*.1)[None]
            if caps>1: fan([rim,mid,c[None]],[oc,ic,hc],CUT,0)
            else: fan([rim,c[None]],[oc,hc],CUT,0)
        elif e=='hollow':
            lip=.60+.13*fbm(np.stack([np.cos(A)*1.6,np.sin(A)*1.6,A*0],-1),s.seed+71,2); col=OLDEND*.75+ENDS*.25; m1=c+(rim-c)*lip[:,None]; m1[:,0]=rim[:,0]-sign*r.uniform(0,.05,K)
            m2=c+(rim-c)*(lip*.86)[:,None]; m2[:,0]=c[0]-sign*(.28+r.uniform(-.06,.06,K)); m3=c+(rim-c)*(lip*.55)[:,None]; m3[:,0]=c[0]-sign*(.85+r.uniform(-.1,.1,K)); e4=c.copy(); e4[0]-=sign*1.0
            hue=lambda v:np.repeat((HEART*v)[None],K,0); fan([rim,m1],[np.repeat(col[None],K,0)*(1-.5*dark[:,None]),hue(.75)],CUT,0)
            if caps>1: fan([m1,m2,m3,e4[None]],[hue(.6),hue(.24),hue(.09),HEART[None]*.05],WOOD,0)
            else: fan([m1,m2,e4[None]],[hue(.5),hue(.12),HEART[None]*.05],WOOD,0)
        elif e=='broken':      # one slanting, splintered face through the whole section
            amp=s.amp[k]; col=BROWN*.55+PALE*.45; x0=(0 if k==0 else L)-L/2; rows=[rim]; hue=[I*.95]
            for q in ((.80,.56,.30,0.) if caps>1 else (.5,0.)):
                g=A if q else A[:1]; j=jag(k,g,q); p=np.repeat(c[None],len(g),0) if not q else c+(rim-c)*q; p=p.copy(); p[:,0]=x0-sign*amp*np.clip(j,-.05,1.15); rows.append(p); hue.append(np.clip(col[None]*(.78+r.uniform(-.09,.09,len(g))+.35*(j-.5))[:,None],0,1))
            fan(rows,hue,WOOD,0)
    def tube(s,b,pts,rad,K,ink0,ink1,seed,mat=WOOD,tip=True,oval=1.,flat=False):
        """a bent tapering limb through points"""
        pts=np.asarray(pts,float); rad=np.asarray(rad,float); S=len(pts); t=unit(np.gradient(pts,axis=0)); up=np.array([0,0,1.]); u=unit(np.cross(t,up)+1e-6); v=np.cross(t,u); a=np.arange(K)/K*2*np.pi
        r=np.random.default_rng(seed); k=(1+r.uniform(-.09,.09,(S,K))) if not flat else (1+r.uniform(-.13,.13,K)[None]+r.uniform(-.05,.05,(S,K))); ring=pts[:,None]+(u[:,None]*np.cos(a)[None,:,None]*oval+v[:,None]*np.sin(a)[None,:,None])*(rad[:,None]*k)[...,None]
        p=np.concatenate([ring.reshape(-1,3),pts[-1:]+t[-1:]*rad[-1]*(.4 if tip else .1)]); f=[]
        for i in range(S-1):
            for j in range(K): q=i*K+j; h=i*K+(j+1)%K; f+=[(q,h,q+K),(h,h+K,q+K)]
        for j in range(K): f.append(((S-1)*K+j,(S-1)*K+(j+1)%K,S*K))
        g=np.linspace(0,1,S); col=ink0[None]*(1-g[:,None])+ink1[None]*g[:,None]; col=np.repeat(col[:,None],K,1)*(1+r.uniform(-.13,.13,(S,K,1)))*(.95-.08*np.sin(a)[None,:,None]); col=np.concatenate([col.reshape(-1,3),ink1[None]*.8])
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; uv=np.stack([np.repeat(d[:,None],K,1),np.repeat((a*rad.mean())[None],S,0)],-1).reshape(-1,2)+.1; uv=np.concatenate([uv,[[d[-1]+.1,.1]]])
        b.add(p,np.array(f),np.clip(col,0,1),uv,mat)
    def knob(s,b,t,detail):
        """a knot, or what is left of a branch: worn, leaning to the crown, the same grey as the trunk"""
        x,a,rad,h,seed=t; r=np.random.default_rng(seed); y,z=s.axis(np.array([x])); X=np.array([x]*3); q=np.array([a-.12,a,a+.12]); R=s.skin(q,X); e=np.stack([np.zeros(3),R*np.sin(q),R*np.cos(q)],-1)
        n=np.cross(e[2]-e[0],[1.,0,0]); n=n/np.linalg.norm(n); n=n if n@e[1]>0 else -n; o=np.array([x-s.length/2,y[0],z[0]])+e[1]; d=unit(n+np.array([r.uniform(.1,.9),0,0])+r.normal(0,.12,3)); I=s.ink(np.array([a]),np.array([x]))[0]
        tip=r.uniform(.62,.88); pts=[o-n*rad*.9,o+n*rad*.10,o+n*rad*.25+d*h*.5+r.normal(0,.010,3),o+n*rad*.25+d*h]; w=[rad*2.0,rad*1.12,rad*(1+tip)/2,rad*tip]; c1=I*.88+HEART*.05
        s.tube(b,pts,w,9 if detail>1 else 6,I,c1,seed)
    def eye(s,b,t):
        """a knot worn flush: rings of its own grain, a dark check in the middle"""
        x,a,rad,h,seed=t; r=np.random.default_rng(seed); K=9; g=np.arange(K)/K*2*np.pi; k=1+r.uniform(-.10,.10,K); y,z=s.axis(np.array([x])); I=s.ink(np.array([a]),np.array([x]))[0]; R0=float(s.mean(np.array([x]))[0]); L=s.length; rows=[]
        for q,up,col in ((1.6,-.004,I),(1.05,.002,I*.95),(.55,.003,I*.84+HEART*.03),(0.,-.001,I*.52)):
            X=x+rad*q*1.35*np.cos(g)*k; A=a+rad*q*np.sin(g)*k/R0; X=X if q else X[:1]; A=A if q else A[:1]; R=s.skin(A,X)+up; Y,Z=s.axis(X); rows.append((np.stack([X-L/2,Y+R*np.sin(A),Z+R*np.cos(A)],-1),np.repeat(col[None],len(X),0)*r.uniform(.9,1.1,(len(X),1)),np.stack([g[:len(X)]*rad*.9+.2,np.full(len(X),(q*rad)*1.4+seed%50/10)],-1)))
        p,c,u=(np.concatenate([q[i] for q in rows]) for i in range(3)); f=[]
        for m in range(2):
            for j in range(K): e,h=m*K+j,m*K+(j+1)%K; f+=[(e,h,e+K),(h,h+K,e+K)]
        for j in range(K): f.append((2*K+j,2*K+(j+1)%K,3*K))
        f=np.array(f); c0=p.mean(0); o=np.array([x-L/2,y[0],z[0]]); flip=(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])@(c0-o))<0; f[flip]=f[flip][:,::-1]; b.add(p,f,np.clip(c,0,1),u,WOOD)
    def limb(s,b,q,caps,m):
        """one arm of a forked trunk: angle round the axis, length, thickness, how far it opens"""
        a,l,w,open_=q; L=s.length; r=np.random.default_rng(s.seed+700+m); y,z=s.axis(np.array([L])); o=np.array([L/2,y[0],z[0]]); R=float(s.mean(np.array([L-3.*s.radius]))[0]); out=np.array([0,np.sin(a),np.cos(a)]); side=np.array([0,np.cos(a),-np.sin(a)]); n=9 if caps>1 else 5 if caps else 3; t=np.linspace(0,1,n); wv=r.uniform(0,6,2)
        pts=np.array([o+np.array([-3.2*R*(1-v)**2+l*v,0,0])+out*(R*.42*min(v*3.2,1)+open_*l*v**1.15+.05*l*np.sin(3*v+wv[0])*v)+side*(.06*l*np.sin(4*v+wv[1])*v) for v in t]); rad=R*w*(1-.55*t**1.1)*np.minimum(.45+2.6*t,1); c0=s.ink(np.array([.5]),np.array([L*.9]))[0]; s.tube(b,pts,rad,(11,7,4)[2-caps],c0,c0*.9+BROWN*.06,int(r.integers(1e9)),flat=True)
    def shell(s,b):
        """what is left of the bark, in long rags"""
        r=np.random.default_rng(s.seed+400)
        for m in range(int(np.ceil(s.bark*3))):
            l=r.uniform(.16,.34)*s.length; x0=r.uniform(.05,.6)*s.length; a0=r.uniform(-1.9,1.9); w=r.uniform(.55,1.25); nx=max(5,int(l/.32)); na=5
            g=np.linspace(0,1,nx); xs=x0+g*l; turn=s.spiral*(xs-s.length/2)/s.length*2; half=w/2*np.sin(np.pi*np.clip(g,.02,.98))**.45*(1+.35*fbm(np.stack([g*6,g*0+m,g*0],-1),s.seed+401,2))
            A=a0+turn[:,None]+half[:,None]*np.linspace(-1,1,na)[None]; X=np.repeat(xs[:,None],na,1)+r.uniform(-.06,.06,(nx,na)); R=s.skin(A,X); edge=np.minimum(np.minimum(np.arange(na),na-1-np.arange(na))[None]>0,(np.minimum(np.arange(nx),nx-1-np.arange(nx))>0)[:,None])
            R=R+np.where(edge,.028*(s.radius/.35)+r.uniform(-.007,.007,(nx,na)),-.012); Y,Z=s.axis(X); P=np.stack([X-s.length/2,Y+R*np.sin(A),Z+R*np.cos(A)],-1); q=(np.arange(nx-1)[:,None]*na+np.arange(na-1)[None]).ravel()
            f=np.concatenate([np.stack([q,q+1,q+na+1],1),np.stack([q,q+na+1,q+na],1)])[:,::-1]; col=srgb('#5F5349')*(1+r.uniform(-.2,.2,(nx,na,1)))*np.where(edge,1,.6)[...,None]
            b.add(P.reshape(-1,3),f,np.clip(col.reshape(-1,3),0,1),np.stack([X,A*s.radius+4],-1).reshape(-1,2),BARK)
    def rootplate(s,b,caps):
        """the torn-out foot: thick roots out of the buttresses, broken off blunt and forked, thin ones between, a lumpy heart with soil in it"""
        r=np.random.default_rng(s.seed+500); n,size=s.roots; y,z=s.axis(np.array([0.])); o=np.array([-s.length/2,y[0],z[0]]); R0=s.radius*1.25; m=max(3,n//2); K=8 if caps>1 else 5 if caps else 3; seg=7 if caps>1 else 4 if caps else 3; spots=[]
        for k in range(n):
            main=k<m; a=s.phase[3]+2*np.pi*k/m+r.uniform(-.18,.18) if main else r.uniform(0,2*np.pi); l=size*(r.uniform(.72,1.05) if main else r.uniform(.45,.95)); out=np.array([0,np.sin(a),np.cos(a)]); side=np.array([0,np.cos(a),-np.sin(a)]); back=r.uniform(-.60,.10) if k%3 else r.uniform(-.95,-.5)
            g=np.linspace(0,1,seg); curl=r.normal(0,.42)*size; w=r.uniform(-3,3,3)
            pts=np.array([o+np.array([(1.15 if main else .3)*R0,0,0])*(1-t)**1.5+out*(R0*(.62 if main else .40)*(1-t)+l*t)+np.array([back*l*t**1.6+.09*np.sin(5*t+w[0])*t,0,0])+side*(curl*t*t+.11*np.sin(6*t+w[1])*t) for t in g])
            rad=R0*(r.uniform(.40,.62) if main else r.uniform(.13,.24))*(1-r.uniform(.66,.90)*g**.62)*(1+.13*np.sin(9*g+w[2]))+.010; col0=GREY*.82+BROWN*.24; s.tube(b,pts,rad,K if main else max(K-2,3),col0,PALE*.70+BROWN*.28,int(r.integers(1e9)),oval=.74)
            if caps and (main or r.random()<.35):
                for q0,wq in ((.45,.62),(.68,.55))[:2 if main and caps>1 else 1]:
                    c=int(round((seg-1)*q0)); d=unit(out*.55+side*r.choice([-1,1])*r.uniform(.6,1.2)+np.array([r.uniform(-.8,.35),0,0])); ln=l*r.uniform(.28,.55); q=np.array([pts[c]+d*ln*t+out*.12*ln*t*t+side*.05*np.sin(6*t+w[2]) for t in np.linspace(0,1,4 if caps>1 else 3)])
                    s.tube(b,q,rad[c]*wq*(1-.84*np.linspace(0,1,len(q))**.8)+.007,K-2 if caps>1 else 3,GREY*.82+BROWN*.22,PALE*.76+BROWN*.2,int(r.integers(1e9)))
        for k in range(6 if caps>1 else 3 if caps else 0):      # thin roots that lie across the heart, half in the soil: no pegs that point at one
            a=2*np.pi*k/(6 if caps>1 else 3)+r.uniform(-.45,.45); out=np.array([0,np.sin(a),np.cos(a)]); side=np.array([0,np.cos(a),-np.sin(a)])*r.choice([-1,1]); l=R0*r.uniform(.9,1.6); d=unit(out*r.uniform(-.25,.35)+side+np.array([r.uniform(-.22,.02),0,0])); q0=o+out*R0*r.uniform(.30,.75)-side*.35*l+np.array([-r.uniform(.28,.42)*R0,0,0])
            q=np.array([q0+d*l*t+side*.22*l*t*t+np.array([.30*l*t*t,0,0]) for t in np.linspace(0,1,5 if caps>1 else 3)]); s.tube(b,q,R0*r.uniform(.07,.15)*(1-.72*np.linspace(0,1,len(q))**.9)+.008,6 if caps>1 else 4,GREY*.70+BROWN*.26,PALE*.66+BROWN*.26,int(r.integers(1e9)),oval=.8)
        m=20 if caps>1 else 9 if caps else 5; aa=np.arange(m)/m*2*np.pi+r.uniform(0,.3); steps=((.20,1.10),(-.08,1.04),(-.27,.84),(-.42,.56),(-.49,.27)) if caps>1 else ((.16,1.06),(-.28,.80),(-.46,.38)); p=[];lump=[]
        for x,q in steps+((-.52,0.),):      # what is left of the soil between the roots, with hollows washed into it
            g=aa if q else aa[:1]; d=np.stack([g*0+x*2.2,np.sin(g)*q,np.cos(g)*q],-1); n=fbm(d*1.9,s.seed+91,3 if caps>1 else 1); lump.append(n); p.append(o+np.stack([x*R0+n*.42*R0*(1 if x<.1 else .2),np.sin(g)*R0*q*(1+.55*n),np.cos(g)*R0*q*(1+.55*n)],-1))
        z=len(steps); f=[]; p=np.concatenate(p); lump=np.concatenate(lump)
        for q in range(z-1):
            for j in range(m): e,h=q*m+j,q*m+(j+1)%m; f+=[(e,e+m,h),(h,e+m,h+m)]
        for j in range(m): f.append(((z-1)*m+j,z*m,(z-1)*m+(j+1)%m))
        f=np.array(f); fc=p[f].mean(1)-(o+np.array([.3*R0,0,0])); bad=(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])*fc).sum(1)<0; f[bad]=f[bad][:,::-1]
        k=np.r_[np.repeat(np.linspace(0,1,z),m),1.][:,None]; col=((GREY*.66+BROWN*.14)*(1-k)+(SOIL*.30+GREY*.20+HEART*.06)*k)*np.clip(1+1.5*lump+r.uniform(-.12,.12,len(p)),.35,1.5)[:,None]; b.add(p,f,np.clip(col,0,1),p[:,1:]+3,WOOD)

def weld(p,f,tol=.0004):
    q=np.round(p/tol).astype(np.int64); _,first,back=np.unique(q,axis=0,return_index=True,return_inverse=True); back=back.reshape(-1); g=back[f]; ok=(g[:,0]!=g[:,1])&(g[:,1]!=g[:,2])&(g[:,0]!=g[:,2])
    P=p[first]; a=np.linalg.norm(np.cross(P[g[:,1]]-P[g[:,0]],P[g[:,2]]-P[g[:,0]]),axis=1); ok&=a>1e-7
    _,at,n=np.unique(np.sort(g,1),axis=0,return_inverse=True,return_counts=True); ok&=n[at.reshape(-1)]==1
    return P,g[ok],ok
