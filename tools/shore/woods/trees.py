"""The plants of the cliff woods as numbers: tubes for wood, quads for leaves, three levels each. Web axes (y up), metres.
Used by export.py (page files), cards.py (far pictures) and ShoreWoods.py (Blender). python trees.py writes e/models.npz."""
import math,os,sys,time
os.environ.setdefault('OMP_NUM_THREADS','4')
from pathlib import Path
import numpy as np
WEB_=Path(__file__).resolve().parents[3]; SH=Path(os.environ.get('SHORE',WEB_.parent)); OUT=SH/'e'
CELLS=dict(maple_sprig=0,maple_branch=1,alder_sprig=2,alder_branch=3,cedar_spray=4,cedar_branch=5,fir_spray=6,fir_branch=7,fern=8,salmonberry=9,blackberry=10,salal=11,grass=12,reed=13)
BARK=dict(maple=(14,0),alder=(14,1),cedar=(15,0),fir=(15,1))       # cell, half
FULL,LEFT,RIGHT=0,1,2
unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
smooth=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(x,float)-a)/(b-a),0,1))
def orth(a,n):
    """n made square to a."""
    n=n-(n*a).sum(-1,keepdims=True)*a; return unit(n)

class Plant:
    def __init__(s,name,H,R,bark=None,seed=1): s.name,s.H,s.R,s.bark=name,H,R,bark; s.rng=np.random.default_rng(seed); s.tubes=[]; s.q=[[],[],[]]
    def tube(s,pts,r,sides=(9,6,4),levels=(0,1,2),mossy=1.):
        s.tubes.append((np.asarray(pts,float),np.asarray(r,float),sides,levels,mossy))
    def quads(s,level,c,a,n,size,width,cell,out,tint,sub=0,flex=1.):
        """c centre, a axis (stalk to tip), n face normal, out shading normal; size along the axis, width across relative to it."""
        k=len(c); f=lambda v:np.broadcast_to(np.asarray(v),(k,)).copy(); a=unit(a); n=orth(a,np.asarray(n,float)+1e-6); s.q[level].append(dict(c=np.asarray(c,float),a=a,n=n,out=unit(out),size=f(size).astype(float),width=f(width).astype(float),cell=f(cell).astype(int),sub=f(sub).astype(int),tint=f(tint).astype(float),flex=f(flex).astype(float)))
    def split(s,q,k,level,cells,size,jit,axis=.55,normal=.7,width=1.,cellp=None,keep=None,depth=.35,rel=0.,spread=None):
        """Children of a level: k smaller sprays spread over the face of each parent, so that all levels share one outline."""
        rng=s.rng; n=len(q['c']); m=np.maximum(0,rng.poisson(k,n)); 
        if keep is not None: m=(m*keep).astype(int)
        i=np.repeat(np.arange(n),m); K=len(i); side=np.cross(q['a'][i],q['n'][i]); u,v=rng.uniform(-.5,.5,K),rng.uniform(-.42,.5,K); S=q['size'][i]; c=q['c'][i]+side*(u*S*q['width'][i])[:,None]*jit+q['a'][i]*(v*S)[:,None]*jit+q['n'][i]*(rng.normal(0,depth,K)*S)[:,None]*.5
        a=unit(q['a'][i]+side*(u*1.1)[:,None]*axis*2+rng.normal(0,spread or axis*.45,(K,3))); nn=q['n'][i]+rng.normal(0,normal,(K,3)); out=unit(q['out'][i]+rng.normal(0,.22,(K,3))+(c-q['c'][i])*.5/np.maximum(S,.1)[:,None])
        cell=rng.choice(cells,K,p=cellp); s.quads(level,c,a,nn,size*np.clip(S/np.median(q['size']),.3,1.6)**rel*rng.uniform(.78,1.2,K),width,cell,out,np.clip(q['tint'][i]+rng.normal(0,.10,K),0,1),0,q['flex'][i]); return s.q[level][-1]

def path(p,q,bend,n=8,rng=None,wob=0.):
    t=np.linspace(0,1,n)[:,None]; p,q=np.asarray(p,float),np.asarray(q,float); w=p+(q-p)*t+np.asarray(bend,float)*(4*t*(1-t))
    if wob: d=rng.normal(0,wob,(n,3))*np.linalg.norm(q-p); d[0]=d[-1]=0; w=w+d*[1,.4,1]
    return w

def swell(r,rng):
    """No trunk is turned on a lathe: it swells and narrows by 5 to 10 per cent."""
    k=len(r); w=np.interp(np.arange(k),np.arange(0,k+2,2.),rng.normal(0,.05,len(np.arange(0,k+2,2.)))); w[0]=0; return r*(1+w)
def broadleaf(name,H,R,crown,env,nclump,rc,cells,bark,seed,girth,forks=4,fork=.30,stems=1,n2=430,size=(1.45,.66,.44),kids=(4.4,2.6),leaf0=None,widths=(1.,1.,1.),lean=.03,axisdroop=.18,twigs=True,shoots=0):
    P=Plant(name,H,R,bark,seed); rng=P.rng; skel=[]     # skel: polylines with radii that boughs may leave from
    if stems==1:
        top=np.array([rng.normal(0,lean)*H,H*fork,rng.normal(0,lean)*H]); tr=path([0,-.5,0],top,[rng.normal(0,.02)*H,0,rng.normal(0,.02)*H],9,rng,.006); rad=girth*(1-.38*np.linspace(0,1,9)); rad[0]*=1.55; rad[1]*=1.12; rad=swell(rad,rng); P.tube(tr,rad,(14,8,5)); skel.append((tr,rad)); ang0=rng.uniform(0,6.28)
        for i in range(forks):
            a=ang0+6.283*i/forks+rng.normal(0,.3); f=rng.uniform(.62,.90) if forks>1 else .985; rr=(env(f)*R*rng.uniform(.18,.55) if i or forks>2 else .05*R) if forks>1 else .03*R; e=np.array([math.cos(a)*rr,H*f,math.sin(a)*rr])+top*[1,0,1]; b=path(top,e,np.array([math.cos(a),-.15,math.sin(a)])*rr*.22,12,rng,.014); r=girth*(.62 if forks>1 else .62)*(1-.88*np.linspace(0,1,12)**.9)/(forks**.28 if forks>1 else 1); P.tube(b,r,(8,6,4)); skel.append((b,r))
    else:
        for i in range(stems):
            a=6.283*i/stems+rng.normal(0,.4); rr=R*rng.uniform(.25,.75); e=np.array([math.cos(a)*rr,H*rng.uniform(.6,.95),math.sin(a)*rr]); p0=np.array([math.cos(a),0,math.sin(a)])*rng.uniform(.05,.35); b=path(p0-[0,.2,0],e,np.array([math.cos(a),0,math.sin(a)])*rr*-.12,9,rng,.02); r=girth*rng.uniform(.7,1.1)*(1-.8*np.linspace(0,1,9)); P.tube(b,r,(6,4,3)); skel.append((b,r))
    # leaf masses: rounded heaps on the outside of the crown, fewer inside
    f=(np.arange(nclump)+.5)/nclump; f=crown+(1-crown)*f**.92; ang=2.399963*np.arange(nclump)+rng.normal(0,.35,nclump); e=np.array([env(x) for x in f])*R; rad=e*np.where(np.arange(nclump)%4==0,rng.uniform(.1,.4,nclump),rng.uniform(.50,.80,nclump)); C=np.c_[np.cos(ang)*rad,H*f,np.sin(ang)*rad]; RC=rc*R*rng.uniform(.75,1.2,nclump)*(.62+.38*np.clip(e/R,0,1)); C[:,1]=np.minimum(C[:,1],H-RC*.8)
    if stems==1: C[:,[0,2]]+=skel[0][0][-1][[0,2]]*np.clip(f/fork,0,1)[:,None]*.8
    for c,r in zip(C,RC):                       # a bough to every heap
        best=None
        for b,rr in skel:
            d=np.linalg.norm(b-c,axis=1)+np.where(b[:,1]>c[1]-.10*H*(.4+.6*(c[1]/H)),4*H,0)+np.where(b[:,1]<H*crown*.6,H*.2,0); i=int(np.argmin(d))
            if best is None or d[i]<best[0]: best=(d[i],b[i],rr[i])
        l=np.linalg.norm(c-best[1]); b=path(best[1],c,[0,l*.10,0],7,rng,.03); r0=min(best[2]*.75,.016*l+.018); P.tube(b,np.linspace(r0,.010,7),(5,4,3),(0,1)); 
        if twigs:
            for k in range(4): d=unit(rng.normal(size=3)+[0,.35,0]); P.tube(path(b[4],c+d*r*.85,[0,-.04*l,0],4),np.linspace(r0*.45,.005,4),(3,3,3),(0,))
    w=RC**2; m=rng.multinomial(n2,w/w.sum()); i=np.repeat(np.arange(nclump),m); K=len(i); d=unit(rng.normal(size=(K,3))+[0,.30,0]+unit(C[i]*[1,0,1]+1e-6)*.35); low=d[:,1]<-.35; d[low,1]*=-.5; d=unit(d); u=rng.uniform(.55,1.02,K)**.7; squash=np.array([1.,.80,1.]); c=C[i]+d*(RC[i]*u)[:,None]*squash
    c[:,1]=np.maximum(c[:,1],.25*size[0] if crown<.15 else 0); hor=unit(d*[1,.25,1]+rng.normal(0,.5,(K,3))*[1,.3,1]); a=unit(hor+[0,-axisdroop,0]+rng.normal(0,.25,(K,3))); nn=d*.85+np.array([0,.34,0])+rng.normal(0,.45,(K,3)); centre=C.mean(0)*[1,.9,1]; out=unit(d*.75+unit(c-centre)*.55+[0,.12,0]); tint=np.clip(.30+.45*u+.18*d[:,1]+rng.normal(0,.10,K),0,1)
    P.quads(2,c,a,nn,size[0]*rng.uniform(.8,1.18,K),widths[0],rng.choice(cells[0],K),out,tint); q1=P.split(P.q[2][-1],kids[0],1,cells[1],size[1],.95,width=widths[1],spread=.38); P.split(q1,kids[1],0,cells[2],size[2],1.0,axis=.5,width=widths[2],spread=.50)
    # single shoots stand out of the round heaps
    for j in rng.integers(0,nclump,shoots):
        d=unit(unit(C[j]*[1,0,1]+rng.normal(0,.6,3))*[1,0,1]*rng.uniform(.3,1.)+np.array([0,rng.uniform(.5,1.2),0])); p=C[j]+d*RC[j]*.9; L=rng.uniform(.45,.95)*H/4; b=np.stack([p-d*L*.4,p+d*L*.5,p+d*L+[0,-.05*L,0]]); P.tube(b,[.010,.007,.003],(3,3,3),(0,),.2); o=unit(d+[0,.3,0]); f_=unit(np.cross(d,rng.normal(size=3)))
        P.quads(2,[p+d*L*.45],[d],[f_],L*1.1,.55,cells[1][0],[o],.9)
        for lev,n_,s_ in((1,2,.75),(0,5,.42)): t_=(np.arange(n_)+.5)/n_; sg_=np.where(np.arange(n_)%2,1.,-1.)[:,None]; P.quads(lev,p+d*(L*t_)[:,None]+f_*sg_*L*.10,unit(d*.8+f_*sg_*.7+rng.normal(0,.2,(n_,3))),np.cross(d,f_)+rng.normal(0,.4,(n_,3)),L*s_*(1.15-.5*t_),1.,rng.choice(cells[2],n_),np.tile(o,(n_,1)),np.clip(.7+.3*t_,0,1))
    return P

def conifer(name,H,R,crown,prof,nb,kind,seed,girth,rise,sag,up,n2=5,kids=(4.2,2.6),scale=(.66,.40,.26),stub=0,gap=.0,flare=1.5,hang=.35,lead=1.,spike=0.,widths=(.62,.7,.8),minsize=(.7,.42,.30)):
    P=Plant(name,H,R,kind,seed); rng=P.rng; y=np.linspace(-.5,H*.985,18); w=np.cumsum(rng.normal(0,.0016*H,(18,2)),0); tr=np.c_[w[:,0],y,w[:,1]]; tr[:,[0,2]]-=tr[1,[0,2]]; r=girth*np.clip(1-y/H,0.012,1)**.82; r[0]*=flare; r[1]*=1+(flare-1)*.35; r=swell(r,rng); P.tube(tr,r,(14,8,5)); at=lambda h:np.array([np.interp(h,y,tr[:,0]),h,np.interp(h,y,tr[:,2])])
    big,spray=CELLS[kind+'_branch'],CELLS[kind+'_spray']; f=(np.arange(nb)+rng.uniform(.1,.9,nb))/nb; f=np.sort(1-(1-f)**1.12); ang=2.399963*np.arange(nb)+rng.normal(0,.30,nb); bare=rng.uniform(0,6.28)
    for fi,an in zip(f,ang):
        h=H*(crown+(1-crown-spike)*fi); L=R*prof(fi)*rng.uniform(.70,1.14); g=abs((an-bare+math.pi)%(2*math.pi)-math.pi)
        if gap and g<.8 and rng.random()<gap: L*=.45
        if L<.25: L=.25
        d=np.array([math.cos(an),0,math.sin(an)]); s_=np.linspace(0,1,9); rs=rise(fi)+rng.normal(0,.06); yy=L*(rs*s_-sag(fi)*s_**2+up*s_**3.2); p0=at(h); b=p0+d*(s_*L*(1-.10*abs(rs)))[:,None]+np.c_[np.zeros(9),yy,np.zeros(9)]+np.cross(d,[0,1,0])*(rng.normal(0,.05)*L*s_**2)[:,None]; r0=.010*L+.012; P.tube(b,np.linspace(r0,.006,9),(5,3,3),(0,1) if L>1.6 else (0,)); side=np.cross(d,[0.,1,0])
        k=max(2,int(round(n2*(.35+.65*L/R)*(1 if fi<.93 else .7)))); t=(np.arange(k)+rng.uniform(.25,.85,k))/k; t=.12+.88*t; j=np.minimum((t*8).astype(int),7); tan=unit(b[j+1]-b[j]); c=b[j]+(b[j+1]-b[j])*(t*8-j)[:,None]; sg=np.where(np.arange(k)%2,1,-1)*np.where(t>.86,.25,1); lw=L*scale[0]*(1.05-.50*t)*rng.uniform(.8,1.15,k); lw=np.clip(lw,minsize[0]*min(1,.28+1.5*L/R),None)
        a=unit(tan*(.55+.5*t)[:,None]+side*(sg*(.75-.45*t))[:,None]+np.array([0,-hang,0])+rng.normal(0,.12,(k,3))); nn=np.array([0,.72,0])+d*.42+side*(rng.normal(0,.55,k))[:,None]+rng.normal(0,.28,(k,3)); c=c+a*(lw*.36)[:,None]; out=unit(d*.80+np.array([0,.42,0])+side*sg[:,None]*.30+rng.normal(0,.12,(k,3))); tint=np.clip(.22+.62*t+.15*fi+rng.normal(0,.08,k),0,1); P.quads(2,c,a,nn,lw*1.18,widths[0],big,out,tint)
    # the top shoot
    if not spike: c=at(H*.985)+np.array([[0,-.010*H,0],[0,-.03*H,0],[0,-.03*H,0]]); P.quads(2,c,[[.05,1,0],[.4,.9,.2],[-.35,.9,-.25]],[[1,0,.3],[0,.4,1],[.2,.5,-1]],np.array([.042,.034,.034])*H*lead,.34,big,[[0,1,0],[.6,.6,.2],[-.6,.6,-.3]],.8)
    q2={k:np.concatenate([q[k] for q in P.q[2]]) for k in P.q[2][0]}; P.q[2]=[q2]; q1=P.split(q2,kids[0],1,[big],1.,.92,axis=.42,normal=.55,width=widths[1],depth=.20,rel=.8); q1['size'][:]=np.clip(q1['size']*scale[1]*R*.42,minsize[1]*.45,None); q0=P.split(q1,kids[1],0,[spray],1.,.95,axis=.40,normal=.5,width=widths[2],depth=.22,rel=.6); q0['size'][:]=np.clip(q0['size']*scale[2]*R*.42,minsize[2]*.6,None)
    for i in range(stub):                        # dead stubs under the living crown
        h=H*(.12+crown*.86*(i+rng.random())/stub); an=rng.uniform(0,6.28); L=rng.uniform(.5,1.9); d=np.array([math.cos(an),-.18,math.sin(an)]); p=at(h); P.tube(np.stack([p,p+d*L*.55,p+d*L+[0,-.10*L,0]]),[.030,.018,.006],(4,3,3),(0,1),.2)
    return P

def snag(H,R,seed,girth):
    """A dead fir: grey broken shaft, stubs of branches, ivy at the foot."""
    P=Plant('snag',H,R,'alder',seed); rng=P.rng; y=np.linspace(-.5,H*.99,15); w=np.cumsum(rng.normal(0,.004*H,(15,2)),0); tr=np.c_[w[:,0],y,w[:,1]]; r=girth*(1-.72*np.clip(y/H,0,1)); r[0]*=1.4; r[-1]*=.35; P.tube(tr,r,(12,7,5)); at=lambda h:np.array([np.interp(h,y,tr[:,0]),h,np.interp(h,y,tr[:,2])])
    for i in range(26):
        h=H*(.25+.72*(i+rng.random())/26); an=rng.uniform(0,6.28); L=R*rng.uniform(.25,1.)*(1.1-.5*h/H); d=np.array([math.cos(an),rng.uniform(-.1,.45),math.sin(an)]); p=at(h); P.tube(np.stack([p,p+d*L*.5,p+d*L+[0,-.12*L,0]]),[.055,.035,.010],(5,3,3),(0,1,2) if L>R*.6 else (0,1),.2)
    for lev,(n,sz) in enumerate(((150,.34),(44,.62),(12,1.15))): f=rng.random(n)**1.6; an=rng.uniform(0,6.28,n); o=np.c_[np.cos(an),np.zeros(n),np.sin(an)]; c=np.array([at(h) for h in f*H*.42+.3])+o*(girth+.10); P.quads(lev,c,unit(rng.normal(0,.6,(n,3))+[0,-.5,0]),o+[0,.3,0],sz*rng.uniform(.8,1.2,n),1.,CELLS['salal'],o,rng.uniform(.1,.6,n))
    return P
def stump(seed):
    """A cedar cut a hundred years ago: flared, hollow, a garden of ferns and salal on top."""
    P=Plant('stump',1.7,1.1,'cedar',seed); rng=P.rng; y=np.array([-.6,-.05,.25,.7,1.15,1.38]); P.tube(np.c_[y*.03,y,y*-.02],np.array([1.06,.94,.74,.62,.58,.50]),(16,10,6)); P.tube([[0,1.36,0],[.02,1.43,0]],[.50,.04],(12,8,5))
    for a in rng.uniform(0,6.28,5): d=np.array([math.cos(a),0,math.sin(a)]); P.tube(np.stack([d*.45+[0,.45,0],d*1.05+[0,.02,0],d*1.6-[0,.35,0]]),[.20,.13,.05],(6,4,3),(0,1))
    for lev,(n,sz) in enumerate(((60,.30),(20,.52),(6,.95))): a=rng.uniform(0,6.28,n); r=.50*np.sqrt(rng.random(n)); o=np.c_[np.cos(a),np.zeros(n),np.sin(a)]; side=rng.random(n)<.35; c=np.where(side[:,None],o*.66+np.c_[np.zeros(n),rng.uniform(.2,1.2,n),np.zeros(n)],o*r[:,None]+[0,1.50,0]); P.quads(lev,c,unit(o*.7+np.where(side[:,None],[0,-.5,0],[0,.8,0])+rng.normal(0,.3,(n,3))),o*.6+[0,.7,0],sz*rng.uniform(.8,1.2,n),1.,CELLS['salal'],unit(o+[0,.8,0]),rng.uniform(.2,.9,n))
    F=fern(seed+1,11,.72)
    for lev in range(3):
        for q in F.q[lev]: q=dict(q); q['c']=q['c']+[.12,1.40,.05]; P.q[lev].append(q)
    return P
def nurse(seed):
    """A fallen trunk under moss, with ferns."""
    P=Plant('nurse_log',.9,2.6,'maple',seed); rng=P.rng; x=np.linspace(-2.5,2.4,7); P.tube(np.c_[x,.20+.02*np.sin(x*2),.10*np.sin(x*.9)],np.linspace(.36,.25,7),(10,7,5)); P.tube([[-2.5,.2,-.08],[-2.56,.2,-.08]],[.36,.02],(10,7,5)); P.tube([[2.4,.21,.08],[2.45,.21,.08]],[.25,.02],(10,7,5)); P.tube([[.9,.35,0],[1.3,.85,.25],[1.45,1.05,.3]],[.07,.045,.015],(5,3,3),(0,1))
    for lev,(n,sz) in enumerate(((70,.24),(22,.42),(7,.8))): t=rng.uniform(-2.4,2.3,n); a=rng.normal(0,.75,n); o=np.c_[np.zeros(n),np.cos(a),np.sin(a)]; P.quads(lev,np.c_[t,.20+.30*o[:,1],.30*o[:,2]]+o*.06,unit(rng.normal(0,1,(n,3))*[1,.2,1]+o*.5),o,sz*rng.uniform(.8,1.2,n),1.,CELLS['salal'],o,rng.uniform(.2,.9,n))
    for k,(px,l) in enumerate(((-1.4,.6),(.2,.75),(1.7,.5))):
        F=fern(seed+k,9,l)
        for lev in range(3):
            for q in F.q[lev]: q=dict(q); q['c']=q['c']+[px,.46,.05]; P.q[lev].append(q)
    return P
def fern(seed,n=17,l=1.02):
    P=Plant('fern',.8,.95,None,seed); rng=P.rng
    for lev,count in((0,n),(1,9),(2,5)):
        for i in range(count):
            an=6.283*(i+rng.uniform(-.3,.3))/count*(1 if lev<2 else 1); el=rng.uniform(.55,1.25)+(.25 if i%3==0 else 0); L=l*rng.uniform(.72,1.1); w=(.24 if lev==0 else .32 if lev==1 else .46); d=np.array([math.cos(an),0,math.sin(an)]); side=np.cross(d,[0.,1,0]); half=LEFT+int(rng.integers(2)); k=3 if lev<2 else 1; p=d*.04+[0,0,0]; tint=rng.uniform(.25,.85)
            for j in range(k):
                e=el-(.55+.55*rng.random()*(j>0))*(j+(.0 if k>1 else .7)); a=d*math.cos(e)+np.array([0,math.sin(e),0]); s_=L/k; nn=np.cross(side,a); nn=nn*np.sign(nn[1]+1e-6); P.quads(lev,[p+a*s_/2],[a],[nn],s_,w*2/s_/2,CELLS['fern'],[nn*.6+np.array([0,.6,0])+d*.2],tint,half|((j+1)<<2 if k>1 else 0),flex=.3+.7*(j+1)/k); p=p+a*s_
    return P
def shrub(name,H,R,seed,cells,n,size,stems,cane=0,colour=(.3,.8),flat=.55,wood='maple',mound=False):
    """Salmonberry thicket, bramble heap, salal: arching canes with sprigs from the ground up."""
    P=Plant(name,H,R,wood,seed); rng=P.rng; pts=[]
    for i in range(stems):
        an=6.283*i/stems+rng.normal(0,.4); L=rng.uniform(.75,1.1); d=np.array([math.cos(an),0,math.sin(an)]); r=R*rng.uniform(.35,.95); top=H*rng.uniform(.62,1.); s_=np.linspace(0,1,9); y=top*np.sin(np.clip(s_*(1.9 if mound else 1.35),0,math.pi))*(1. if mound else 1.03); y=np.maximum(y,0); b=np.c_[d[0]*r*s_**1.25+rng.normal(0,.05),y,d[2]*r*s_**1.25+rng.normal(0,.05)]; b[0,1]=-.1; P.tube(b,np.linspace(.013,.004,9),(4,3,3),(0,)); pts.append(b)
    for lev,(cnt,sz) in enumerate(zip(n,size)):
        i=rng.integers(0,stems,cnt); t=rng.beta(1.7,1.2,cnt)*7.999; j=t.astype(int); B=np.array(pts); c=B[i,j]+(B[i,j+1]-B[i,j])*(t-j)[:,None]+rng.normal(0,.11*R,(cnt,3))*[1,.7,1]; c[:,1]=np.clip(c[:,1],.16*sz,None); o=unit(c*[1,0,1]+1e-6)*np.clip(np.hypot(c[:,0],c[:,2])/R,0,1)[:,None]; o=unit(o*.8+[0,.25+.0,0]+np.c_[np.zeros(cnt),c[:,1]/H*.6,np.zeros(cnt)]+rng.normal(0,.2,(cnt,3))); a=unit(o*[1,.3,1]+rng.normal(0,.55,(cnt,3))*[1,.5,1]+[0,.22,0]); nn=o*.55+np.array([0,flat,0])+rng.normal(0,.35,(cnt,3)); tint=np.clip(colour[0]+(colour[1]-colour[0])*c[:,1]/H+rng.normal(0,.12,cnt),0,1); P.quads(lev,c,a,nn,sz*rng.uniform(.8,1.2,cnt),1.,rng.choice(cells,cnt),o,tint)
    return P
def scrap(P,lev,c,n,size,rng):
    """A leaf or two torn from a sprig, lying where they fell: one sixth of the maple's cell."""
    k=len(c); a=unit(rng.normal(size=(k,3))*[1,.10,1]); P.quads(lev,c,a,np.array([0,1.,0])+rng.normal(0,n,(k,3)),size*rng.uniform(.75,1.25,k),1.5,CELLS['maple_sprig'],np.tile([0,1.,0],(k,1)),rng.uniform(.1,.95,k),rng.integers(1,3,k)|(rng.integers(1,3,k)<<2),0.)
def branch(seed):
    """A dead limb on the floor, forked, with the leaves it caught."""
    P=Plant('branch',.45,1.5,'alder',seed); rng=P.rng; x=np.linspace(-1.4,1.3,8); y=.05+.10*np.abs(np.sin(x*1.3+.4))+.02; z=.16*np.sin(x*1.1); b=np.c_[x,y,z]; r=np.linspace(.038,.010,8); P.tube(b,r,(5,3,3),(0,1),.3)
    for j,s,l in((2,1,.8),(3,-1,.95),(4,1,.6),(5,-1,.5),(6,1,.34)):
        d=unit(np.array([.75,rng.uniform(.05,.45),s*rng.uniform(.6,1.)])); m=b[j]+d*l*.5+[0,.03,0]; e=b[j]+d*l+[0,-.02,0]; e[1]=max(e[1],.02); P.tube([b[j],m,e],[r[j]*.62,.010,.004],(3,3,3),(0,1) if l>.55 else (0,),.3)
        if l>.55: q=unit(d+np.array([0,.1,-s*.9])); P.tube([m,m+q*l*.42],[.008,.003],(3,3,3),(0,),.3)
    for lev,n,sz in((0,9,.11),(1,3,.17)): t=rng.uniform(-1.3,1.2,n); scrap(P,lev,np.c_[t,.03+.05*rng.random(n),.16*np.sin(t*1.1)+rng.normal(0,.12,n)],.35,sz,rng)
    return P
def litter(seed):
    """Fallen maple leaves, curled, some of them on edge. The page paints them brown."""
    P=Plant('litter',.10,.80,None,seed); rng=P.rng
    for lev,n,sz in((0,30,.095),(1,9,.16)): r=.80*np.sqrt(rng.random(n)); a=rng.uniform(0,6.28,n); scrap(P,lev,np.c_[r*np.cos(a),.018+.030*rng.random(n),r*np.sin(a)],.30,sz,rng)
    return P
def thatch(seed):
    """Stalks of last year, broken down and lying over each other."""
    P=Plant('thatch',.30,.85,None,seed); rng=P.rng
    for lev,n in((0,8),(1,4),(2,2)):
        a=unit(rng.normal(size=(n,3))*[1,.10,1]+[.8,0,0]); c=np.c_[rng.normal(0,.22,n),rng.uniform(.05,.24,n),rng.normal(0,.22,n)]; P.quads(lev,c,a,np.array([0,1.,0])+rng.normal(0,.30,(n,3)),rng.uniform(.9,1.4,n),.34,CELLS['reed'],np.tile([0,1.,0],(n,1)),rng.uniform(.2,.9,n),0)
    return P
def tuft(name,H,R,seed,cell,n,w,lean=.35):
    P=Plant(name,H,R,None,seed); rng=P.rng
    for lev,cnt in enumerate(n):
        for i in range(cnt):
            an=math.pi*(i+rng.uniform(-.3,.3))/cnt; d=np.array([math.cos(an),0,math.sin(an)]); o=np.cross(d,[0,1.,0])*rng.choice([-1,1]); r=R*rng.uniform(.0,.55) if cnt>2 else 0; h=H*rng.uniform(.78,1.08); a=unit(np.array([0,1.,0])+o*rng.uniform(.1,1)*lean); p=o*r; P.quads(lev,[p+a*h/2],[a],[o],h,w*(1 if lev<2 else 1.25)*R*2/h,cell,[o*.35+np.array([0,.9,0])],rng.uniform(.2,.9),0)
    return P

def all_plants():
    dome=lambda c,wide=.42,p=.5:(lambda f:max(.12,1-((f-(c+(1-c)*wide))/((1-c)*(1-wide)*1.06 if f>c+(1-c)*wide else (1-c)*wide*1.5))**2)**p)
    c=CELLS; T=[]
    T.append(broadleaf('maple_a',22,6.6,.30,dome(.30,.45),30,.36,([c['maple_branch']],[c['maple_branch']],[c['maple_sprig']]),'maple',3,.34,forks=5,fork=.27,n2=540,size=(1.95,.98,.54),kids=(4.4,3.1)))
    T.append(broadleaf('maple_b',13,5.6,.05,dome(.05,.40,.45),30,.36,([c['maple_branch']],[c['maple_branch']],[c['maple_sprig']]),'maple',5,.24,forks=4,fork=.16,n2=540,size=(1.60,.82,.49),kids=(4.4,2.9)))
    T.append(broadleaf('alder',16,3.8,.26,dome(.26,.36,.62),36,.34,([c['alder_branch']],[c['alder_branch']],[c['alder_sprig']]),'alder',8,.19,forks=1,fork=.50,n2=540,size=(1.42,.72,.42),kids=(4.2,2.6),axisdroop=.05))
    T.append(broadleaf('bush',4,2.6,.02,dome(.02,.38,.4),20,.40,([c['alder_branch'],c['alder_branch'],c['maple_branch']],[c['alder_branch'],c['alder_sprig'],c['salmonberry']],[c['alder_sprig'],c['alder_sprig'],c['salmonberry']]),'alder',11,.045,stems=8,n2=340,size=(1.05,.56,.34),kids=(3.8,2.4),axisdroop=0.,shoots=26))
    ced=lambda f:(1-f)**.80*(1.0 if f>.06 else .85)+.03
    T.append(conifer('cedar_a',28,4.6,.18,ced,122,'cedar',21,.40,lambda f:.05+.35*f,lambda f:.95-.35*f,.42,n2=7,hang=.80,flare=1.9,lead=.9,widths=(1.05,1.05,1.05),scale=(.80,.58,.56),minsize=(.8,.55,.42)))
    T.append(conifer('cedar_b',17,4.3,.015,ced,112,'cedar',23,.28,lambda f:.02+.35*f,lambda f:.95-.35*f,.46,n2=7,hang=.80,flare=1.8,lead=.9,widths=(1.05,1.05,1.05),scale=(.80,.58,.56),minsize=(.7,.5,.38)))
    fir=lambda f:(min(1,(1-f)*1.55)**.85)*(.62+.38*min(1,f*3.2))+.02
    T.append(conifer('fir_a',36,5.2,.36,fir,112,'fir',31,.40,lambda f:-.12+.75*f,lambda f:.38-.25*f,.16,n2=7,hang=.40,stub=30,gap=.50,flare=1.35,widths=(.95,.95,1.),scale=(.74,.52,.50),minsize=(.8,.5,.4)))
    T.append(conifer('fir_b',24,4.8,.10,fir,112,'fir',33,.29,lambda f:-.10+.72*f,lambda f:.40-.25*f,.16,n2=7,hang=.42,stub=8,gap=.4,flare=1.35,widths=(.95,.95,1.),scale=(.74,.52,.50),minsize=(.7,.48,.36)))
    # a veteran: long bare shaft, few heavy drooping boughs in tiers, dead top
    old=lambda f:(.72+.20*math.sin(3.1+f*17)+.16*math.sin(1+f*41))*(1.05-.86*f)*(.75+.25*min(1,f*5))+.05
    T.append(conifer('fir_c',42,6.0,.44,old,66,'fir',37,.52,lambda f:-.05+.5*f,lambda f:.52-.25*f,.16,n2=8,kids=(4.6,2.8),hang=.50,stub=46,gap=.75,flare=1.4,spike=.055,widths=(.95,.95,1.),scale=(.66,.50,.50),minsize=(.8,.5,.4)))
    T.append(snag(21,2.0,39,.36))
    U=[fern(41),fern(43,13,.86)]
    U.append(shrub('salmonberry',1.55,1.15,51,[c['salmonberry']],(225,60,14),(.315,.60,1.25),11,colour=(.2,.9),wood='maple'))
    U.append(shrub('thimbleberry',1.15,.95,53,[c['maple_sprig'],c['salmonberry']],(165,48,11),(.30,.55,1.1),10,colour=(.35,1.),wood='maple'))
    U.append(shrub('blackberry',1.25,1.45,55,[c['blackberry']],(250,66,15),(.32,.64,1.35),14,colour=(.15,.8),flat=.8,wood='maple',mound=True))
    U.append(shrub('salal',.85,.95,57,[c['salal']],(205,54,12),(.265,.52,1.05),13,colour=(.2,.8),flat=.6,wood='maple'))
    U.append(tuft('dune_grass',.80,.42,61,c['grass'],(9,5,2),1.)); U.append(tuft('dune_grass_b',.62,.34,63,c['grass'],(7,4,2),1.,.5)); U.append(tuft('reed',1.65,.50,65,c['reed'],(9,5,2),1.,.14)); U.append(tuft('sedge',.72,.48,67,c['grass'],(8,4,2),1.,.42)); U.append(stump(71)); U.append(nurse(73)); U.append(branch(75)); U.append(litter(77)); U.append(thatch(79))
    return T,U

# ---------- wood as triangles
def reach(P):
    """How high every tube goes with all that grows from it."""
    top=[float(t[0][:,1].max()) for t in P.tubes]
    for i in range(len(P.tubes)-1,0,-1):
        for j in range(i):
            if np.abs(P.tubes[j][0]-P.tubes[i][0][0]).sum(1).min()<1e-6: top[j]=max(top[j],top[i]); break
    return [P.H]+top[1:]
def wood(P,level):
    high=reach(P); Z=[]
    V,N,UV,G,F=[],[],[],[],[]; n=0; cell,half=BARK[P.bark] if P.bark else (14,0); u0,v0=(cell%4)*.25+half*.125,(cell//4)*.25
    for (pts,r,sides,levels,moss),z_ in zip(P.tubes,high):
        if level not in levels: continue
        k=sides[level]; 
        if level: # fewer rings
            st=(2 if r[0]>.12 else 4) if level==1 else 3; i=np.unique(np.r_[np.arange(0,len(pts),st),len(pts)-1]); 
            if len(pts)<=4: i=np.array([0,len(pts)-1])
            pts,r=pts[i],r[i]
        m=len(pts); t=np.gradient(pts,axis=0); t=unit(t); ref=np.where(np.abs(t[:,1:2])>.9,[[1.,0,0]],[[0.,1,0]]); x=unit(np.cross(ref,t)); 
        for i in range(1,m): x[i]=orth(t[i],x[i-1])
        z=np.cross(t,x); a=np.arange(k)/k*2*np.pi; nn=x[:,None]*np.cos(a)[None,:,None]+z[:,None]*np.sin(a)[None,:,None]; p=pts[:,None]+nn*r[:,None,None]
        if level==0 and r[0]>.15: # roots and flutes at the foot
            y_=np.maximum(pts[:,1],0)[:,None]; w=np.exp(-y_/(1.5*r[0])); q_=np.random.default_rng(int(r[0]*1e4)); rib=np.clip(np.cos(a*5+1.3+.5*np.sin(a+2.1)),0,1)**1.5*(.55+.75*(.5+.5*np.sin(a*2+q_.uniform(0,6.28))))-.16; p+=nn*(r[:,None]*(w*.62*rib[None]+.045*np.exp(-y_/(9*r[0]))*np.sin(a*5+1.3)[None]))[...,None]
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; tile=np.clip(9*r.mean(),.5,3.2); vv=L/tile; vv=np.abs((vv+1)%2-1) if len(pts)>2 else np.linspace(0,1,m); vv=np.where(np.arange(m)%2,1.,0.) if (np.diff(L).max()>tile*.9) else vv
        thin=r[0]<.06; c_=k if thin else k+1; uu=np.abs(2*(np.arange(k)+.25*(k%2))/k-1) if thin else np.arange(k+1)/k; p,nn=(a_ if thin else np.concatenate([a_,a_[:,:1]],1) for a_ in(p,nn)); q=np.zeros((m,c_,2)); q[...,0]=u0+.125*(.02+.96*uu)[None]; q[...,1]=v0+.25*(.02+.96*vv)[:,None]; V.append(p.reshape(-1,3)); N.append(nn.reshape(-1,3)); UV.append(q.reshape(-1,2)); G.append(np.repeat(r,c_)); Z.append(np.full(m*c_,min(z_,P.H)))
        i,j=np.meshgrid(np.arange(m-1),np.arange(k),indexing='ij'); A=n+i*c_+j; B_=n+i*c_+((j+1)%k if thin else j+1); F.append(np.stack([A,A+c_,B_,B_,A+c_,B_+c_],-1).reshape(-1,3)); n+=m*c_
    if not V: return None
    return dict(v=np.concatenate(V),n=np.concatenate(N),uv=np.concatenate(UV),r=np.concatenate(G),top=np.concatenate(Z),f=np.concatenate(F))
def leaves(P,level): return {k:np.concatenate([q[k] for q in P.q[level]]) for k in P.q[level][0]} if P.q[level] else None
def corners(q):
    """4 corners per quad (stalk left, stalk right, tip right, tip left) and their place in the sheet, v down."""
    s=np.cross(q['a'],q['n']); h=q['size'][:,None]*.5; w=(q['size']*q['width'])[:,None]*.5; c=q['c']; V=np.stack([c-q['a']*h-s*w,c-q['a']*h+s*w,c+q['a']*h+s*w,c+q['a']*h-s*w],1)
    x,y=q['cell']%4,q['cell']//4; half=q['sub']&3; third=q['sub']>>2; u0=np.where(half==2,.5,0.); u1=np.where(half==1,.5,1.); v0=np.where(third>0,(third-1)/3,0.); v1=np.where(third>0,third/3,1.); e=.004; U=np.stack([np.stack([u0+e,1-v0-e],1),np.stack([u1-e,1-v0-e],1),np.stack([u1-e,1-v1+e],1),np.stack([u0+e,1-v1+e],1)],1); U=(U+np.stack([x,y],1)[:,None])*.25; return V,U
F4=np.array([[0,1,2],[0,2,3]])

class Rays:
    """Rays through a plant whose leaves are holes and blades: sheet=None takes the mean cover of each cell by chance, else looks at the picture."""
    def __init__(s,W,q,sheet=None,cover=None,seed=3):
        from embreex.mesh_construction import TriangleMesh
        from embreex.rtcore_scene import EmbreeScene
        V=[];T=[];n=0; s.nw=0; s.W=W; s.q=q
        if W is not None: V.append(W['v']); T.append(W['f']); n=len(W['v']); s.nw=len(W['f'])
        if q is not None: s.C,s.U=corners(q); V.append(s.C.reshape(-1,3)); T.append((np.arange(len(s.C))[:,None,None]*4+F4[None]+n).reshape(-1,3))
        s.V=np.concatenate(V).astype('f4'); s.T=np.concatenate(T).astype('i4'); s.E=EmbreeScene(); TriangleMesh(s.E,s.V,s.T); s.sheet=sheet; s.cover=cover; s.rng=np.random.default_rng(seed)
    def shoot(s,o,d,steps=24):
        n=len(o); prim=np.full(n,-1); uv=np.zeros((n,2)); dist=np.full(n,np.inf); live=np.arange(n); p=o.astype('f4').copy(); go=np.zeros(n)
        for _ in range(steps):
            r=s.E.run(p[live],d[live].astype('f4'),output=1); h=r['primID']>=0; live=live[h]
            if not len(live): break
            f=r['primID'][h]; u,v,t=r['u'][h],r['v'][h],r['tfar'][h]; leaf=f>=s.nw; ok=~leaf; quad=(f-s.nw)//2; tri=(f-s.nw)%2
            if leaf.any():
                l=np.flatnonzero(leaf); q=quad[l]; co=s.U[q]; k=F4[tri[l]]; i=np.arange(len(l)); U=co[i,k[:,0]]*(1-u[l]-v[l])[:,None]+co[i,k[:,1]]*u[l][:,None]+co[i,k[:,2]]*v[l][:,None]; uv[live[l]]=U
                if s.sheet is not None: a=s.sheet[(U[:,1]*s.sheet.shape[0]).astype(int).clip(0,s.sheet.shape[0]-1),(U[:,0]*s.sheet.shape[1]).astype(int).clip(0,s.sheet.shape[1]-1)]; ok[l]=a>.5
                else: ok[l]=s.rng.random(len(l))<s.cover[s.q['cell'][q]]
            hit=live[ok]; prim[hit]=f[ok]; dist[hit]=go[hit]+t[ok]
            m=~ok; live=live[m]; step=t[m]+1e-3; go[live]+=step; p[live]=(o[live]+d[live]*go[live][:,None]).astype('f4')
        return prim,uv,dist
def shade(P,cover,rays=40):
    """Open sky at the wood and at the foot and tip of every leaf quad, own crown only: 0..1."""
    rng=np.random.default_rng(9); out=[]
    for lev in range(3):
        W,q=wood(P,lev),leaves(P,lev)
        if W is None and q is None: out.append([None,None]); continue
        base=leaves(P,min(lev+1,2)) if len(P.q[2]) else q; R=Rays(None,base,cover=cover) ; res=[]
        def sky(p,n):
            K=len(p); d=unit(rng.normal(size=(K,rays,3))); d=unit(d+n[:,None]*1.02); d[...,1]=np.abs(d[...,1]); t,_,_=R.shoot(np.repeat(p,rays,0),d.reshape(-1,3),10); return (t<0).reshape(K,rays).mean(1)
        if q is not None:
            n=unit(q['out']*.6+[0,.6,0]); h=q['size'][:,None]*.38; res.append(np.stack([sky(q['c']-q['a']*h+n*.04,n),sky(q['c']+q['a']*h+n*.04,n)],1))
        else: res.append(None)
        if W is not None:
            k=np.unique((W['v']/.6).round().astype(int),axis=0,return_index=True,return_inverse=True); ii=k[1]; v=sky(W['v'][ii]+W['n'][ii]*.08,unit(W['n'][ii]+[0,.4,0])); res.append(v[k[2].ravel()])
        else: res.append(None)
        out.append(res)
    return out
def main():
    from PIL import Image
    sheet=np.asarray(Image.open(OUT/'leaves.png'))[...,3]/255.; cover=np.array([(sheet[i//4*512:i//4*512+512,i%4*512:i%4*512+512]>.5).mean() for i in range(16)]); T,U=all_plants(); D={}; t=time.time()
    for g,plants in(('t',T),('u',U)):
        for i,P in enumerate(plants):
            S=shade(P,cover); 
            for lev in range(3):
                W,q=wood(P,lev),leaves(P,lev); k=f'{g}{i}_{lev}_'
                if q is not None:
                    for a,b in q.items(): D[k+a]=b.astype('f4') if b.dtype.kind=='f' else b.astype('u1')
                    D[k+'sky']=S[lev][0].astype('f4')
                if W is not None:
                    for a,b in W.items(): D[k+'w'+a]=b.astype('f4') if a!='f' else b.astype('i4')
                    D[k+'wsky']=S[lev][1].astype('f4')
            print(P.name,[(2*len(leaves(P,l)['c']) if P.q[l] else 0,len(wood(P,l)['f']) if wood(P,l) else 0) for l in range(3)],'leaf m2 per m2 ground',round(float((lambda q:(q['size']**2*q['width']*cover[q['cell']]).sum())(leaves(P,0))/(math.pi*P.R**2)),1),f'{time.time()-t:.0f}s',flush=True)
        D[g+'_names']=np.array([P.name for P in plants]); D[g+'_size']=np.array([[P.H,P.R] for P in plants])
    np.savez(OUT/'models.npz',cover=cover,**D)
if __name__=='__main__': main()
