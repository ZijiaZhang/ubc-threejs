"""Timber stairs with grit fill, round rails, edge boards and litter along a course from lines.py."""
from kit import *
import json
S=os.environ.get('SHORE') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','..'))      # the folder beside the working copy
class Rows:
    def __init__(s): s.r=[]
    def add(s,part,p,m=None,scale=(1,1,1),tint=1.,shadow=True,rank=0,floats=False): s.r.append((part,tuple(p),quat(np.eye(3) if m is None else m),tuple(scale) if np.ndim(scale) else (scale,)*3,tuple(np.broadcast_to(np.asarray(tint,float),(3,))),(1 if shadow else 0)|(2 if floats else 0)|rank<<3))
FIRST={'trail4':.16,'trail6':.05,'trail7':.12}      # metres, see Course.rise
class Course:
    def __init__(s,name,d):
        s.name=name; s.s,s.x,s.y,s.z=(np.array(d[k]) for k in 'sxyz'); s.half=d['half']; s.flights=d['flights']; s.length=s.s[-1]
        s.y=s.y+s.rise(s.s); dx=np.gradient(s.x,s.s); dz=np.gradient(s.z,s.s); l=np.hypot(dx,dz); s.dx=dx/l; s.dz=dz/l
    def rise(s,t):
        """The first metres start on the old campus ground, which stands a little higher than the measured line; the treads come up with it."""
        q=np.clip((8.-np.asarray(t,float))/5.,0,1); return FIRST.get(s.name,0.)*q*q*(3-2*q)
    def at(s,t): return np.stack([np.interp(t,s.s,s.x),np.interp(t,s.s,s.y),np.interp(t,s.s,s.z)],-1)
    def dir(s,t): q=np.stack([np.interp(t,s.s,s.dx),np.zeros(np.shape(t)),np.interp(t,s.s,s.dz)],-1); return unit(q)
    def level(s,t):
        """Height of the step surface; equal to the walking line on plain ground."""
        t=np.asarray(t,float); y=np.interp(t,s.s,s.y)
        for f in s.flights: m=(t>=f['a'])&(t<=f['b']); y=np.where(m,f['y0']+f['riser']*np.searchsorted(f['at'],t)+s.rise(t),y)
        return y
def stair(c,rows,walk,near,far,seed=1,sides=lambda s:('rail','rail'),leaves=.95,grit='#867F75',soil='#5A4C3C',timber=1.,rail_tint=1.,gap=(),fine=True):
    """sides(s) -> what stands left and right (looking down the course): 'rail', 'board' or None. gap: stretches (a, b) of s without anything at the sides."""
    rng=np.random.default_rng(seed); W=c.half; right=lambda d:np.stack([-d[...,2],0*d[...,0],d[...,0]],-1)       # to the right when walking down the line (y up)
    def side(s,k):
        for a,b in gap:
            if a<=s<=b: return None
        # In a hairpin no rail of one leg stands in the way of the other.
        p=c.at(s)+right(c.dir(s))*((W+.1)*(1 if k else -1)); other=np.abs(c.s-s)>2.6
        if other.any() and np.hypot(c.x[other]-p[0],c.z[other]-p[2]).min()<W+.55: return None
        return sides(s)[k]
    for f in c.flights:
        at=np.array(f['at']); r=f['riser']; downhill=r<0
        for i,s in enumerate(at):
            d=c.dir(s); d=d if downhill else -d; top=f['y0']+r*(i if downhill else i+1)+float(c.rise(s)); p=c.at(s); w=rng.normal(0,.012)
            m=np.stack([np.cross((0,1,0),d),(0,1,0),d],1); a=rng.normal(0,.007); m=m@np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]]); m=turn(rng.normal(0,.013))@m
            if rng.random()<.5: m=m@np.diag([-1,1,1])@np.diag([-1,1,1])
            g=rng.uniform(.70,1.06); rows.add(65 if rng.random()<.42 else 64,(p[0]+d[0]*w,top+rng.normal(0,.004),p[2]+d[2]*w),m,((W*2+rng.uniform(.02,.12))/2,rng.uniform(.98,1.06),rng.uniform(.95,1.15)),np.array([g,g*rng.uniform(.95,1.0),g*rng.uniform(.86,.99)])*timber)
        # Grit between the timbers: hollow where people step, banked against the riser above, leaf mould in the corners.
        edges=np.r_[f['a'],at,f['b']]; U=np.array([-1,-.72,-.36,0,.36,.72,1.]) if fine else np.array([-1,-.6,0,.6,1.]); nu=len(U)
        for i in range(len(edges)-1):
            a,b=edges[i],edges[i+1]
            if downhill: a0,b0=a,(b-.12 if i<len(at) else b)
            else: a0,b0=(a+.12 if i>0 else a),b
            if b0-a0<.03: continue
            n=(2 if b0-a0<.5 else 3) if fine else 1 if b0-a0<.5 else 2; T=np.linspace(a0,b0,n+1); y=f['y0']+r*i+float(c.rise((a0+b0)/2)); P=[]
            for j,t in enumerate(T):
                q=c.at(t); R=right(c.dir(t)); u=(t-a0)/(b0-a0); u=u if downhill else 1-u        # u 0 at the riser above
                h=-.014-.020*np.exp(-(U/.55)**2)*math.sin(math.pi*min(1,.25+u*.9))+.022*math.exp(-u/.18)*(.4+.6*np.abs(U)); P.append(q+R*(U*(W+.03))[:,None]+np.stack([0*U,y-q[1]+h+.006*rng.normal(size=nu),0*U],1))
            P=np.array(P); v=P.reshape(-1,3); G=grid(n+1,nu); q=v[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
            if fn[:,1].sum()<0: G=G[:,::-1]; fn=-fn
            N=np.zeros_like(v); np.add.at(N,G.reshape(-1),np.repeat(fn,3,0)); N=unit(N+[0,1e-6,0])
            uu=np.repeat(np.linspace(0,1,n+1) if downhill else np.linspace(1,0,n+1),nu); L=np.clip(.85*smooth(.42,1.,np.abs(np.tile(U,n+1)))+.75*np.exp(-uu/.20)+.40*fbm(v,.5,seed)+.02,0,1)
            C=mix(rgb(grit)*(1+.10*fbm(v,.3,seed+2))[:,None],rgb(soil),L*.85); near.add(v,N,C,'grit',G)
        # Banks at both ends of the treads, down into the slope.
        for k,sg in ((0,-1),(1,1)):
            for i in range(len(edges)-1):
                a,b=edges[i],edges[i+1]; y=f['y0']+r*i-.03+float(c.rise((a+b)/2)); q0,q1=c.at(a),c.at(b); R0,R1=right(c.dir(a))*sg,right(c.dir(b))*sg; lo=W-.03; hi=W+.62; e=.0
                A=np.array([q0+R0*lo,q1+R1*lo]); A[:,1]=y; B=A.copy(); B[0,1]=q0[1]-abs(r)*.5-.06; B[1,1]=q1[1]-abs(r)*.5-.06; D=np.array([q0+R0*hi,q1+R1*hi]); D[:,1]=[q0[1]-.40,q1[1]-.40]
                v=np.concatenate([A,B,B,D]); nb=unit(np.array([R0,R1])); nd=unit(np.array([R0,R1])+[0,1.6,0]); N=np.concatenate([nb,nb,nd,nd]); G=np.array([[0,2,1],[1,2,3],[4,6,5],[5,6,7]]); w=v[G]; fn=np.cross(w[:,1]-w[:,0],w[:,2]-w[:,0]); G=np.where(((fn*N[G].sum(1)).sum(1)<0)[:,None],G[:,::-1],G)
                near.add(v,N,rgb(soil)*(1+.16*fbm(v,.6,seed+3))[:,None]*np.array([1,1,1,1,1,1,.85,.85])[:,None],'grit',G)
        if leaves:
            # Loose leaves along the edges where nobody treads, and a drift of them with needles in the corner under the riser above.
            for _ in range(int(len(at)*leaves)):
                i=rng.integers(0,len(edges)-1); a,b=edges[i],edges[i+1]; u=rng.uniform(.1,.6); s=a+(b-a)*(u if downhill else 1-u); sg=rng.choice([-1,1]); q=c.at(s)+right(c.dir(s))*sg*W*rng.uniform(.35,.93); rows.add(70,(q[0],f['y0']+r*i-.012+float(c.rise(s)),q[2]),turn(rng.uniform(0,6.3)),rng.uniform(.7,1.2),rng.uniform(.7,1.1),shadow=False,rank=1)
            for i in range(1 if downhill else 0,len(edges)-(1 if downhill else 2)):
                if rng.random()>leaves*1.05: continue
                a,b=edges[i],edges[i+1]; s=a+.03 if downhill else b-.03; d=c.dir(s)*(1 if downhill else -1); sg=rng.choice([-1,1]); q=c.at(s)+right(c.dir(s))*sg*W*rng.uniform(.28,.72)
                rows.add(94,(q[0],f['y0']+r*i-.004+float(c.rise(s)),q[2]),np.stack([np.cross((0,1,0),d),(0,1,0),d],1)@np.diag([1,1,1]),(rng.uniform(.7,1.25),rng.uniform(.7,1.25),rng.uniform(.8,1.3)),rng.uniform(.7,1.1),shadow=False,rank=1)
    # The level stretches between two flights are held by a timber along each edge.
    for f,g in zip(c.flights[:-1],c.flights[1:]):
        a,b=f['b']+.1,g['a']-.1; n=max(1,int(round((b-a)/2.05)))
        for sg in (-1,1):
            T=np.linspace(a,b,n+1); E=c.at(T)+right(c.dir(T))*sg*(W-.02)
            for i in range(n):
                q=(E[i]+E[i+1])/2; other=np.abs(c.s-(T[i]+T[i+1])/2)>2.6
                if other.any() and np.hypot(c.x[other]-q[0],c.z[other]-q[2]).min()<W+.5: continue
                L=np.linalg.norm(E[i+1]-E[i]); k=rng.uniform(.8,1.1); rows.add(64,q+[0,rng.uniform(.04,.09),0],frame(E[i+1]-E[i])@(np.eye(3) if sg>0 else np.diag([-1,1,-1])),(L/2*.99,1.,1.),np.array([k,k*.99,k*.96])*timber)
    # Rails and boards.
    for k,sg in ((0,-1),(1,1)):
        s=0.; runs=[]
        while s<c.length:
            w=side(s,k); e=s
            while e<c.length and side(e,k)==w: e+=.25
            if w and e-s>1.5: runs.append((w,s,min(e,c.length)))
            s=e
        for w,a,b in runs:
            if w=='rail': n=max(1,int(round((b-a)/1.7))); T=np.linspace(a,b,n+1); T[1:-1]+=rng.uniform(-.14,.14,n-1)
            else:       # boards of two to three metres, shorter in a bend, so that they stay outside of the treads
                T=[a]
                while T[-1]<b-.05:
                    t=min(b,T[-1]+rng.uniform(2.,3.)); t=b if b-t<.9 else t
                    while t-T[-1]>1.:
                        v=np.linspace(T[-1],t,9); q=(c.at(v)+right(c.dir(v))*sg*(W+.09))[:,[0,2]]; k9=q[-1]-q[0]; L9=np.hypot(*k9); bow=((q-q[0])@np.array([-k9[1],k9[0]])/L9)*(1 if (np.array([-k9[1],k9[0]])@(right(c.dir(v[4]))*sg)[[0,2]])>0 else -1)
                        if bow.max()<.06: break
                        t-=.15
                    T.append(t)
                T=np.array(T); n=len(T)-1
            P=c.at(T)+right(c.dir(T))*(sg*(W+(.10 if w=='rail' else .11)))
            if w=='board':
                for i in range(n):
                    e0,e1=P[i],P[i+1]; L=np.linalg.norm(e1-e0); out=right(c.dir((T[i]+T[i+1])/2))*sg; j0,j1=(out*rng.normal(0,.011)+[0,rng.normal(0,.013),0] for _ in (0,1)); m=frame(e1+j1-e0-j0); v=rng.normal(0,.035); m=m@np.array([[1,0,0],[0,math.cos(v),-math.sin(v)],[0,math.sin(v),math.cos(v)]])
                    if m[2,2]>0: m=m@np.diag([-1,1,-1])       # the green side looks north
                    g=rng.uniform(.55,.98); rows.add(69,(e0+e1+j0+j1)/2+[0,.03,0],m,((L-rng.uniform(.012,.03))/2,rng.uniform(.9,1.06),rng.uniform(.9,1.15)),np.array([g,g*rng.uniform(.96,1.),g*rng.uniform(.88,1.)]))
                    if L>.4: walk.append(dict(type=2,floor=0,a=tuple(e0),b=tuple(e1),r=.05,h=.24))
                for e0 in P[::1]: rows.add(68,e0+[0,-.68+rng.normal(0,.025),0],turn(math.pi+rng.uniform(-.8,.8)),(k9:=rng.uniform(.82,1.),.98,k9),rng.uniform(.6,.95),rank=1)
                continue
            tops=[]
            for i in range(n+1):
                lean=turn(rng.uniform(0,6.3))@np.array([[1,.02*rng.normal(),0],[0,1,0],[.022*rng.normal(),0,1]]).T@np.diag([1,1,1]); up=unit(np.array([rng.normal(0,.018),1,rng.normal(0,.018)])); m=frame(up,(1,0,0))[:,[1,0,2]]; m=np.stack([np.cross(up,unit(np.cross((0,0,1),up)))*0+unit(np.cross(up,(0,0,1))),up,np.cross(unit(np.cross(up,(0,0,1))),up)],1)
                if np.linalg.det(m)<0: m[:,0]*=-1
                sc=rng.uniform(.90,1.12); g=rng.uniform(.58,1.0); rows.add(68,P[i]+[0,-.02,0],m@turn(math.pi+rng.uniform(-.8,.8)),(sc,1.,sc),np.array([g,g*rng.uniform(.96,1.01),g*rng.uniform(.88,1.)])*rail_tint); tops.append((P[i]+[0,-.02,0],up))
            i=0
            while i<n:
                j=i+1; q0=tops[i][0]; q1=tops[j][0]
                if j<n:
                    q2=tops[j+1][0]; d1=unit(q1-q0); d2=unit(q2-q1)
                    if d1@d2>.9965 and np.linalg.norm(q2-q0)<4.3: j=i+2; q1=q2
                for h,r in ((1.0,1.),(.5,.70)):
                    e0=q0+tops[i][1]*h; e1=q1+tops[j][1]*h; L=np.linalg.norm(e1-e0); m=frame(e1-e0); m=m@np.array([[1,0,0],[0,math.cos(.3),-math.sin(.3)],[0,math.sin(.3),math.cos(.3)]]) if h<.9 else m
                    long=L>2.6; g=rng.uniform(.56,1.0) if rng.random()<.88 else 1.12      # now and then a new one
                    if m[2,2]>0: m=m@np.diag([-1,1,-1])       # the green side looks north
                    rows.add(66 if long else 67,(e0+e1)/2,m,(L/(3.4 if long else 1.7),(k9:=r*rng.uniform(.91,1.11)),k9*rng.uniform(.97,1.03)),np.array([g,g*rng.uniform(.96,1.01),g*rng.uniform(.87,1.)])*rail_tint)
                walk.append(dict(type=2,floor=0,a=tuple(q0),b=tuple(q1),r=.07,h=1.05)); i=j
    # One walks on the line through the middle of the risers.
    n=max(1,int(round(c.length/1.6))); T=np.linspace(0,c.length,n+1); P=c.at(T)
    for i in range(n): walk.append(dict(type=3,floor=0 if any(f['a']-.4<=(T[i]+T[i+1])/2<=f['b']+.4 for f in c.flights) else 1,a=tuple(P[i]),b=tuple(P[i+1]),r=W+.04))
    # Far form: a banded ramp just under the fill.
    n=max(2,int(c.length/1.2)); T=np.linspace(0,c.length,n+1); P=c.at(T); R=right(c.dir(T)); v=np.concatenate([P-R*(W+.1),P+R*(W+.1)]); v[:,1]-=.17; o=n+1; i=np.arange(n); G=np.concatenate([np.stack([i,i+1,i+o],1),np.stack([i+1,i+o+1,i+o],1)]); q=v[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=np.where((fn[:,1]<0)[:,None],G[:,::-1],G); on=np.zeros(n+1,bool)
    for f in c.flights: on|=(T>=f['a']-.6)&(T<=f['b']+.6)
    band=np.tile(np.arange(n+1)%2,2); C=mix(rgb(grit),rgb('#93836D'),band*.7)*.82; m=on[G[:,0]%o]&on[G[:,1]%o]; far.add(v,(0,1,0),C,'grit',G[m])

def points(path):
    """Points on the treads of all stairs, for stairground.mjs."""
    import json; from world import SCR
    o=[]
    for n,d in json.load(open(SCR+'/stairs.json')).items():
        c=Course(n,d); D=c.dir(c.s); R=np.stack([-D[:,2],D[:,0]],1); o+=[[f'{n}|{c.s[i]:.2f}|{k}',float(c.x[i]+k*R[i,0]),float(c.z[i]+k*R[i,1]),float(c.y[i])] for i in range(len(c.s)) for k in (-.8,0,.8)]
    json.dump(o,open(path,'w')); return len(o)
