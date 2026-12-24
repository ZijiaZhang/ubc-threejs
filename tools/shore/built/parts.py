"""The parts d places many times (ids 64-127). Each one is a list of levels, finest first. Origin on the ground or, for treads, on the front top edge."""
from kit import *
PARTS={}
def part(id,name,desktop,phone,shadow=(45,18)):
    def deco(f): PARTS[id]=dict(id=id,name=name,make=f,desktop=desktop,phone=phone,shadow=shadow); return f
    return deco
X=np.eye(3)
def leaf(size,seed,color,curl=.18):
    """A big-leaf maple leaf lying about: five lobes, twelve triangles."""
    rng=np.random.default_rng(seed); a=np.array([90,68,48,30,8,-22,-58,-90,-122,-158,172,150,132,112])/180*math.pi; r=np.array([1,.52,.92,.5,.8,.42,.5,.22,.5,.42,.8,.5,.92,.52])*rng.uniform(.88,1.12,14)
    q=np.stack([np.cos(a)*r,np.zeros(14),-np.sin(a)*r],1)*size*.5; q[:,1]=size*curl*(rng.random(14)**2)*np.abs(r); q=np.concatenate([[[0,.004,0]],q]); t=np.stack([np.zeros(14,int),1+np.arange(14),1+(np.arange(14)+1)%14],1)
    fn=np.cross(q[t[:,1]]-q[0],q[t[:,2]]-q[0]); 
    if fn[:,1].sum()<0: t=t[:,::-1]
    n=unit(np.stack([-(q[:,0])*.8/size*curl*3,np.ones(15),-(q[:,2])*.8/size*curl*3],1)); c=np.repeat(np.asarray(color,float)[None],15,0)*rng.uniform(.8,1.12,(15,1)); c[0]*=.82
    return Soup().add(q,n,c,'plain',t)
LEAF=['#8A5A35','#A07A3C','#6B4A30','#7D6A3A','#574030','#9A6A3E','#73703A']

def tread(seed,worn=0.):
    """Squared timber: orange-brown front with a dark wet foot, a pale worn nosing in the middle, dirt and a little moss towards the ends."""
    def f():
        z=-.07; a,b=(-1,0,z),(1,0,z)
        def c(P,N):
            top=N[:,1]>.5; q=woodcolor(P,N,'timber',seed,strand=P[:,1]*6+P[:,2]*5); q=np.where(~top[:,None],mix(q,rgb('#46382A'),smooth(-.04,-.19,P[:,1])*.8),q); w=np.exp(-((P[:,0]-.1*worn)/.5)**2)*top; q=mix(q,rgb('#B2A999'),w*.42)
            q=mix(q,rgb('#5B4E3E'),top*smooth(.45,1.,np.abs(P[:,0]))*(.55+.35*noise(P,.35,seed+1))); return mix(q,rgb('#63693F'),top*smooth(.62,1.,np.abs(P[:,0])+.2*noise(P,.3,seed+4))*(.35+.3*worn))
        l0=beam(a,b,.15,.2,seg=9,bevel=.011,wear=.012+.012*worn,chip=.014+.012*worn,seed=seed,color=c,bottom=False)
        l1=beam(a,b,.15,.2,seg=2,bevel=.012,wear=.01,seed=seed,color=c,bottom=False,crown=False); l2=box((0,-.1,z),(2,.2,.15),color=rgb('#85765F'),mat='timber',faces='YZxX',seed=seed); return [l0,l1,l2]
    return f
part(64,'tread',(9,28,130),(5,16,60))(tread(11)); part(65,'tread worn',(9,28,130),(5,16,60))(tread(23,1.))

def outside(P,N,seed,polish):
    """Round wood that has stood in the rain for years: brown, silver on the back, green on the north side (+z), dark and smooth where hands go."""
    a=np.arctan2(N[:,2],N[:,1]); along=P[:,0] if polish else P[:,1]; q=np.stack([along,np.cos(a)*.5,np.sin(a)*.5],1); base=mix(rgb('#7C6951'),rgb('#93866F'),.5+.6*noise(np.stack([a*5,along*.5,0*a],1),1.,seed)); base=base*(1+.10*fbm(q,.5,seed+1)+.05*noise(np.stack([a*14,along*.8,0*a],1),1.,seed+2))[:,None]
    if polish:
        base=mix(base,rgb('#B1A794'),smooth(.35,.95,np.cos(a-.75))*(.45+.4*noise(q,.7,seed+3))); base=mix(base,rgb('#66543F'),np.exp(-((a+.15)/.42)**2)*(.55+.25*noise(q,.8,seed+4))); base=mix(base,rgb('#453B2F'),smooth(-.1,-.9,np.cos(a))*.75)
    return mix(base,rgb('#5E6A41'),smooth(.15,.95,np.sin(a) if polish else N[:,2])*smooth(-.25,.55,noise(q,.55,seed+6))*(.62 if polish else .5))
def bolt(x,r=.06,seed=1):
    """Washer and lag bolt head on the crown of a rail."""
    s=Soup(); s.put(lathe([(.021,-.002),(.021,.004),(0,.004)],8,rgb('#7F8486'),'rust',seed=seed),t=(x,r,.0)); s.put(lathe([(.0095,0),(.0095,.012),(0,.012)],6,rgb('#6E6A66'),'rust',seed=seed),t=(x,r+.004,0)); return s
def rail(L,seg,seed):
    def f():
        h=L/2; rng=np.random.default_rng(seed); x=np.linspace(-h,h,seg+1); y=.012*np.sin(np.linspace(0,math.pi,seg+1)*rng.uniform(1,1.6)); z=.010*np.sin(np.linspace(0,math.pi,seg+1)*rng.uniform(1,2)+rng.uniform(0,1)); y[[0,-1]]=0; z[[0,-1]]=0
        r=.06*(1+.05*noise(np.stack([x*2,x*0,x*0],1),1,seed)); r[[0,-1]]*=.97
        def col(P,N):       # iron runs out of the bolts and blackens the wood round them
            q=outside(P,N,seed,True); return mix(q,rgb('#3B342C'),np.exp(-((np.abs(P[:,0])-h+.055)/.05)**2)*.55)
        l0=merge(pole(np.stack([x,y,z],1),r,12,'rail',seed=seed,split=.20,grain=0,color=col),bolt(-h+.055),bolt(h-.055))
        for i in (2,5) if L>2.5 else (3,):       # knots
            a=rng.uniform(.3,1.4); l0.put(lathe([(.02,0),(.012,.006),(0,.007)],6,rgb('#5F4F3C'),'cut'),frame((1,0,0),(0,math.sin(a),math.cos(a)))[:,[0,1,2]],(x[i]+.07,math.sin(a)*.058,math.cos(a)*.058))
        k=max(1,seg//4); xs=np.linspace(-h,h,k+1); return [l0,pole(np.stack([xs,xs*0,xs*0],1),.06,6,'rail',seed=seed,grain=0,rough=.03,color=lambda P,N:outside(P,N,seed,True)),pole([(-h,0,0),(h,0,0)],.06,4,'rail',seed=seed,grain=0,rough=0,caps=(False,False),color=lambda P,N:outside(P,N,seed,True))]
    return f
part(66,'rail long',(9,30,150),(5,16,70))(rail(3.4,10,31)); part(67,'rail short',(9,30,150),(0,14,60))(rail(1.7,6,47))
@part(68,'post',(9,30,150),(0,16,70))
def post():
    y=np.array([-.35,0,.3,.62,.96]); x=np.array([0,0,.006,-.004,0]); r=np.array([.062,.062,.059,.058,.057])
    def c(P,N): q=outside(P,N,5,False); q=mix(q,rgb('#3E3528'),smooth(.38,-.02,P[:,1])*.8); return mix(q,rgb('#4C4133'),smooth(.86,.96,P[:,1])*.4)
    return [pole(np.stack([x,y,x*.5],1),r,10,seed=5,caps=(False,True),split=.16,color=c,grain=1),pole([(0,-.3,0),(0,.45,0),(0,.96,0)],.058,6,seed=5,caps=(False,True),color=c,rough=.02,grain=1),pole([(0,-.2,0),(0,.96,0)],.058,3,seed=5,caps=(False,False),color=c,rough=0,grain=1)]
@part(69,'edge board',(9,28,110),(0,14,50))
def board():
    def c(P,N):       # splashed with soil at the foot, moss along the top and on the north side (+z)
        q=woodcolor(P,N,'board',9,strand=P[:,1]*9+P[:,2]*4); q=mix(q,rgb('#4A3F31'),smooth(.24,.0,P[:,1]+.05*noise(P,.35,3))*.8); q=mix(q,rgb('#5C6640'),((N[:,1]>.5)*.5+smooth(.05,.3,P[:,1])*(N[:,2]>.5)*.45)*smooth(-.35,.5,noise(P,.4,5))); return q*(1-.25*smooth(.88,1.,np.abs(P[:,0])))[:,None]
    return [beam((-1,.21,0),(1,.21,0),.05,.42,seg=8,bevel=.008,chip=.016,key='board',mat='timber',seed=9,bottom=False,color=c),beam((-1,.21,0),(1,.21,0),.05,.42,seg=2,bevel=.01,key='board',mat='timber',seed=9,bottom=False,crown=False,color=c),box((0,.0,0),(2,.42,.05),color=rgb('#74674F'),mat='timber',faces='YzZ')]
@part(70,'fallen leaves',(8,20),(4,10),shadow=(0,0))
def leaves():
    rng=np.random.default_rng(4); a=Soup(); b=Soup()
    for i in range(8):
        x,z=rng.normal(0,.16),rng.normal(0,.11); s=rng.uniform(.09,.2); y=.006+.006*i/3; m=turn(rng.uniform(0,6.3)); q=rgb(LEAF[i%7]); a.put(leaf(s,i+3,q),m,(x,y,z))
        e=s*.42; b.add(np.array([(-e,0,-e),(e,0,-e*.8),(e*.9,.01,e),(-e,.01,e*.9)])@m.T+(x,y,z),(0,1,0),q,'plain',[[0,2,1],[0,3,2]])
    for i in range(3):
        x,z=rng.normal(0,.2),rng.normal(0,.12); d=rng.uniform(0,6.3); l=rng.uniform(.08,.2); a.put(pole([(x-l*math.cos(d),.008,z-l*math.sin(d)),(x,.014,z),(x+l*math.cos(d),.008,z+l*math.sin(d))],.004,4,'log',seed=i,caps=(False,False),grain=3))
    return [a,b]
@part(94,'leaf drift',(9,22),(4,11),shadow=(0,0))
def drift():
    """What gathers in the corner under a riser: a low bank of needles and mould along x, leaves on it. The riser stands at z = 0, +z leads away from it."""
    rng=np.random.default_rng(12); a=Soup(); b=Soup()
    for o,n,m in ((a,9,4),(b,4,2)):
        x=np.linspace(-.42,.42,n+1); z=np.linspace(0,1,m+1); X,Z=np.meshgrid(x,z,indexing='ij'); e=np.sqrt(np.clip(1-(X/.42)**2,0,1)); w=(.07+.13*e)*(1+.3*noise(np.stack([X.ravel(),0*X.ravel(),0*X.ravel()],1),.13,3).reshape(X.shape)); h=.045*e*(1-Z)**1.4*(1+.4*noise(np.stack([X.ravel(),0*X.ravel(),Z.ravel()],1),.17,5).reshape(X.shape)); P=np.stack([X,h-.004*Z,Z*w-.012],-1).reshape(-1,3)
        G=grid(n+1,m+1); q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]; fn=fn if fn[:,1].sum()>0 else -fn; N=np.zeros_like(P); np.add.at(N,G.reshape(-1),np.repeat(fn,3,0)); o.add(P,unit(N+[0,1e-5,0]),rgb('#4E3B2A')*(1+.22*fbm(P,.08,7))[:,None],'grit',G)
    for i in range(9):
        x=rng.normal(0,.2); z=rng.uniform(.02,.15); s=rng.uniform(.08,.17); y=.012+.03*(1-min(1,z/.16))*(1-min(1,abs(x)/.42)); t=rng.uniform(-.1,.5); m=turn(0)@np.array([[1,0,0],[0,math.cos(t),-math.sin(t)],[0,math.sin(t),math.cos(t)]])@turn(rng.uniform(0,6.3)); q=rgb(LEAF[(i*3+1)%7])*rng.uniform(.6,1.); a.put(leaf(s,i+31,q),m,(x,y,z))
        if i<6: e=s*.42; b.add(np.array([(-e,0,-e),(e,0,-e*.8),(e*.9,.01,e),(-e,.01,e*.9)])@m.T+(x,y+.004,z),m[:,1],q,'plain',[[0,2,1],[0,3,2]])
    for i in range(3):
        x,z=rng.uniform(-.3,.3),rng.uniform(.05,.12); d=rng.normal(0,.35); l=rng.uniform(.08,.2); a.put(pole([(x-l*math.cos(d),.022,z-l*math.sin(d)),(x,.032,z),(x+l*math.cos(d),.02,z+l*math.sin(d))],.004,4,'log',seed=i,caps=(False,False),grain=3))
    return [a,b]

def ball(sub):
    """Icosahedron of radius 1, each face cut into four sub times."""
    g=(1+5**.5)/2; P=[(-1,g,0),(1,g,0),(-1,-g,0),(1,-g,0),(0,-1,g),(0,1,g),(0,-1,-g),(0,1,-g),(g,0,-1),(g,0,1),(-g,0,-1),(-g,0,1)]; P=[unit(q) for q in P]
    T=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(sub):
        at={}; out=[]
        def m(a,b):
            k=(min(a,b),max(a,b))
            if k not in at: at[k]=len(P); P.append(unit(P[a]+P[b]))
            return at[k]
        for a,b,c in T: x,y,z=m(a,b),m(b,c),m(c,a); out+=[(a,x,z),(b,y,x),(c,z,y),(x,y,z)]
        T=out
    return np.array(P),np.array(T)
def worn(sub,seed,size):
    """A stone broken long ago: a few flat sides, no sharp edge left. Long side 1."""
    rng=np.random.default_rng(seed); p,t=ball(sub) if sub>=0 else (np.array([(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)],float)@turn(.6).T,np.array([(2,4,0),(2,0,5),(2,5,1),(2,1,4),(3,0,4),(3,5,0),(3,1,5),(3,4,1)]))
    n=unit(rng.normal(size=(7,3))); d=rng.uniform(.66,.88,7); k=1/np.maximum(1,(np.maximum(p@n.T,0)/d)).max(1); p=p*(k*(1+.07*noise(p,.6,seed)))[:,None]; p=p*np.asarray(size)*.5*(1.12 if sub>=0 else 1.22)
    q=p[t]; f=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); N=np.zeros_like(p); np.add.at(N,t.reshape(-1),np.repeat(f,3,0)); return p,unit(N),t
def clutch(seed):
    """Small stones that lie together, about a metre across: they close the gaps between the big ones."""
    def f():
        rng=np.random.default_rng(seed); at=[]; k=0
        while len(at)<8 and k<4000:
            k+=1; L=rng.uniform(.26,.46) if len(at)>1 else rng.uniform(.40,.50); a,r=rng.uniform(0,6.3),.46*math.sqrt(rng.random()); x,z=r*math.cos(a),r*math.sin(a)
            if all(math.hypot(x-q[0],z-q[1])>.40*(L+q[2]) for q in at): at.append((x,z,L))
        out=[]
        for sub in (1,0,-1):
            s=Soup(); R=np.random.default_rng(seed+1)
            for i,(x,z,L) in enumerate(at):
                size=(1.,R.uniform(.58,.76),R.uniform(.70,.92)); m=turn(R.uniform(0,6.3))@frame(unit([1,R.normal(0,.16),R.normal(0,.16)])); g=R.uniform(.70,1.10); c=rgb(('#A9AFAE','#9A9688','#949A9D','#B6B2A5')[R.integers(0,4)])*g; y=L*size[1]*R.uniform(.10,.24)
                if sub<0 and L<.31: continue
                p,n,t=worn(sub,seed*31+i,size); up=(p@m.T)[:,1]; col=np.repeat(c[None],len(p),0)*((1+.10*noise(p,.35,i))*(.72+.28*smooth(-.25,.10,up)))[:,None]; s.put(Soup().add(p*L,n,col,'rubble',t),m,(x,y,z))
            out.append(s)
        return out
    return f
part(95,'small stones a',(6,20,75),(0,7,36),(20,0))(clutch(3)); part(96,'small stones b',(6,20,75),(0,7,36),(20,0))(clutch(8))
