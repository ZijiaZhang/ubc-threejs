"""Garden walls, pillars, board fences, steel rails and gates of the lots. Each maker returns (near, far)."""
import numpy as np
from folders import THRIFT  # and finds the codec
import outer_codec as oc
from foliage import resample, tangents
from noise import noise
K=oc.KINDS
def shade(c,f): return np.clip(np.asarray(c,float)*f,6,240)
def ink(c,look): c=np.clip(np.round(np.asarray(c,float)),6,240).astype(int)&~1; return (c[0]|(look&1),c[1]|(look>>1&1),c[2]|(look>>2&1))
class Course:
    "a line on the ground with its cross direction; point(s, across, up)"
    def __init__(c,line,ground,step=1.2,ease=True):
        c.p,c.s=resample(line,step); c.t,c.w=tangents(c.p); c.N=np.stack([-c.t[:,1],c.t[:,0]],1)*c.w[:,None]; g=np.asarray(ground(c.p[:,0],c.p[:,1]),float); c.g=np.where(np.isfinite(g),g,np.nanmedian(g)); c.L=c.s[-1]
    def at(c,s,a,y):
        s,a,y=np.broadcast_arrays(np.asarray(s,float),np.asarray(a,float),np.asarray(y,float)); I=lambda v: np.interp(s,c.s,v); return np.stack([I(c.p[:,0])+I(c.N[:,0])*a,I(c.g)+y,I(c.p[:,1])+I(c.N[:,1])*a],-1)
def band(m,c,s,lo,hi,rgb0,rgb1,kind,under=False):
    """A strip between two edges given as (across, up) per station; colours at the lower and upper edge.
    An upright strip looks away from the middle of the wall, a level one up, or down if it is the under side."""
    s=np.asarray(s,float); A=c.at(s,*lo); B=c.at(s,*hi); n=len(s); V=np.concatenate([A,B]); i=np.arange(n-1); T=np.concatenate([np.stack([i,i+1,i+1+n],1),np.stack([i,i+1+n,i+n],1)])
    a0,a1=np.mean(np.asarray(lo[0],float)),np.mean(np.asarray(hi[0],float)); q=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
    if abs(a1-a0)>.02: right=q[:,1].sum()*(-1 if under else 1)
    else: w=c.at(s,1.,0.)-c.at(s,0.,0.); right=(q*np.concatenate([(w[:-1]+w[1:])/2]*2)).sum()*np.sign(a0+a1)
    if right<0: T=T[:,[0,2,1]]; q=-q
    if kind==12:                                                 # stone patterns run along the face: a normal that turns within a face would smear them
        q2=q[:n-1]+q[n-1:]; q2/=np.maximum(np.linalg.norm(q2,axis=1)[:,None],1e-9); f=lambda c_: np.broadcast_to(np.asarray(c_,float),(n,3)); c0,c1=[(np.round(f(c_)).astype(int)&~1)|(np.asarray(rgb0).astype(int).reshape(-1,3)[0]&1) for c_ in(rgb0,rgb1)]
        X=np.stack([A[:-1],A[1:],B[1:],B[:-1]],1).reshape(-1,3); C=np.stack([c0[:-1],c0[1:],c1[1:],c1[:-1]],1).reshape(-1,3); j=4*np.arange(n-1); t=np.concatenate([np.stack([j,j+1,j+2],1),np.stack([j,j+2,j+3],1)]); m.tris(X,t[:,[0,2,1]] if right<0 else t,C,kind,np.repeat(q2,4,0)); return
    N=np.zeros_like(V)
    for k in range(3): np.add.at(N,T[:,k],q)
    N/=np.maximum(np.linalg.norm(N,axis=1)[:,None],1e-9); C=np.concatenate([np.broadcast_to(rgb0,(n,3)),np.broadcast_to(rgb1,(n,3))]).astype(float); C=C if kind!=12 else (np.round(C).astype(int)&~1)|(np.asarray(rgb0).astype(int).reshape(-1,3)[0]&1); m.tris(V,T,C,kind,N)
def coping(m,c,s,H,half,over,thick,rgb,kind,look=None):
    a=half+over; f=(lambda q: ink(q,look)) if look is not None else (lambda q:q)
    band(m,c,s,(a,H),(a,H+thick),f(shade(rgb,.80)),f(shade(rgb,.98)),kind); band(m,c,s,(-a,H),(-a,H+thick),f(shade(rgb,.80)),f(shade(rgb,.98)),kind)
    band(m,c,s,(a,H+thick),(-a,H+thick+.004),f(rgb),f(shade(rgb,.93)),kind); band(m,c,s,(a,H),(half-.02,H),f(shade(rgb,.5)),f(shade(rgb,.4)),kind,True); band(m,c,s,(-a,H),(-half+.02,H),f(shade(rgb,.5)),f(shade(rgb,.4)),kind,True)
def ends(m,c,H,half,rgb,kind):
    for s,o in((0,1),(c.L,-1)):
        a,b,d,e=c.at([s]*4,[half,-half,-half,half],[-.2,-.2,H,H]); m.poly([b,a,e,d] if o>0 else [a,b,d,e],rgb,kind)
def wall(line,ground,height=.6,look='field',seed=1,side=-1,ends_=(True,True)):
    """side: which side of the line the street is on, -1 left. Tops follow the ground in steps of the slope"""
    if look=='boulder': return boulders(line,ground,height,seed,side)
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=1.2 if look=='field' else 2.); half=.20; s=c.s; rng=np.random.default_rng(seed); q=.93+.14*rng.random(len(s)); up=noise(s+seed,2.4,41)*.02
    H=height+up; F=side*half; 
    if look in('field','boulder'):
        rgb=shade((154,148,137),rng.uniform(.86,1.10))
        # stones of a foot in grey mortar are in the skin; the courses at the ground are dark and green
        for a in(half,-half):
            f=lambda v,g=0.: np.array([ink(shade(rgb,v*w)*(1-g)+np.array([84,90,58])*v*g,4) for w in q])
            band(near,c,s,(a,-.2),(a,.13),f(.66,.22),f(.86,.26),12); band(near,c,s,(a,.13),(a,H),f(.86,.26),f(1.),12)
        # flat stones lie on top, each a little different
        x=0.; 
        while x<c.L-.05:
            w=min(rng.uniform(.35,.75),c.L-x); w=c.L-x if c.L-x-w<.2 else w; y=height+rng.uniform(-.015,.03); o=half+.05+rng.uniform(-.02,.03); col=shade((148,144,135),rng.uniform(.84,1.12)); a,b=x+.008,x+w-.008
            A=c.at([a,b,b,a],[o,o,-o,-o],y-.04); B=c.at([a,b,b,a],[o-.015,o-.015,-o+.015,-o+.015],y+.05)
            near.poly(B[[0,3,2,1]],col,K['plaster']) if np.cross(B[3]-B[0],B[2]-B[0])[1]>0 else near.poly(B,col,K['plaster'])
            for i in range(4):
                j=(i+1)%4; f=[A[i],A[j],B[j],B[i]]; n=np.cross(f[1]-f[0],f[2]-f[0]); ctr=np.mean(f,0)-B.mean(0); f=f if n@ctr>0 else f[::-1]
                if i in(0,2) or rng.random()<.2: near.poly(f,shade(col,.80),K['plaster'])
            x+=w
        rough=12; cap=(142,138,129)
    elif look=='block':
        rgb=shade((150,144,132),rng.uniform(.82,1.06)); rough=12; cap=shade((160,156,146),.98)
        z=np.concatenate([np.array([a,b]) for a,b in zip(s[:-1],s[1:])]); foot=lambda f:[ink(shade(rgb,f*v),5) for v in q]     # split stone in thin courses
        for a,sg in((half,1),(-half,-1)):
            band(near,c,s,(a,-.2),(a,.18),np.array(foot(.66)),np.array(foot(.90)),rough); band(near,c,s,(a,.18),(a,H),np.array(foot(.90)),np.array(foot(1.)),rough)
        coping(near,c,s,H,half,.035,.07,cap,K['plaster'])
    else:
        base=[(196,186,170),(206,200,186),(182,170,150),(188,180,172)][rng.integers(4)]; rgb=shade(base,.95); rough=12; cap=shade((168,162,150),.95); 
        lo,mi,hi=[np.array([ink(shade(rgb,f*v),6) for v in q]) for f in(.52,.90,1.)]; dirty=np.array([ink(shade(rgb,.72*v),6) for v in q])
        for a,sg in((half,1),(-half,-1)):
            band(near,c,s,(a,-.2),(a,.14),lo,mi,12); band(near,c,s,(a,.14),(a,H-.09),mi,hi,12); band(near,c,s,(a,H-.09),(a,H),hi,dirty,12)
        coping(near,c,s,H,half,.04,.06,cap,K['plaster'])
        n=max(1,int(c.L/3.4))
        if c.L>4:
            for x in np.linspace(.22,c.L-.22,n+1): near.add(pillar_at(c,x,height+.22,'render',seed,rgb=rgb,half=.21)[0])
    if look!='field': pass
    look_={'block':5,'field':4}[look] if look!='render' else 6
    ends(near,c,height+.02,half,ink(shade(rgb,.8),look_),12)
    e=np.unique(np.concatenate([np.arange(0,len(s),6),[len(s)-1]])); fs=s[e]; fH=height+.06; pc=(lambda f: shade(rgb,f)) if rough!=12 else (lambda f: ink(shade(rgb,f),look_))
    band(far,c,fs,(half+.02,-.2),(half+.02,fH),pc(.66),pc(1.),rough); band(far,c,fs,(-half-.02,-.2),(-half-.02,fH),pc(.66),pc(1.),rough); band(far,c,fs,(half+.03,fH),(-half-.03,fH),shade(cap,1.),shade(cap,.95),K['plaster'])
    for sx,o in((0,1),(c.L,-1)):
        a,b,d,f_=c.at([sx]*4,[half,-half,-half,half],[-.2,-.2,fH,fH]); far.poly([b,a,f_,d] if o>0 else [a,b,d,f_],pc(.8),rough)
    return near,far
def cells(L,H,rng,big=.40):
    "stones of a wall that fill its face: random points, moved apart three times, each owns the ground nearest to it"
    from scipy.spatial import Voronoi
    n=max(3,int(L*H/(big*big*.80))); p=np.stack([rng.random(n)*L,rng.random(n)*H],1); out=[]
    for turn in range(4):
        q=np.concatenate([p,p*[-1,1],p*[1,-1],[2*L,0]+p*[-1,1],[0,2*H]+p*[1,-1]]); v=Voronoi(q); out=[v.vertices[v.regions[v.point_region[i]]] for i in range(n)]
        if turn<3: p=p+(np.array([o.mean(0) for o in out])-p)*(.9 if turn<2 else .6)
    return out
def boulders(line,ground,height,seed,side):
    "round granite, a foot to two across, in grey mortar; every stone stands a hand out of the joint"
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=1.6); half=.22; s=c.s; rng=np.random.default_rng(seed); H=height+noise(s+seed,2.4,41)*.02; mortar=(142,138,129); q=(.90+.16*rng.random(len(s)))[:,None]
    # corners of the mortar lie where no stone covers them, or the traced light there would be that of the inside of a stone
    for a in(half,-half): band(near,c,s,(a,-.2),(a,.03),np.array(mortar)*.62*q,np.array(mortar)*.80*q,K['plaster']); band(near,c,s,(a,.03),(a,H),np.array(mortar)*.80*q,np.array(mortar)*.97*q,K['plaster'])
    band(near,c,s,(half,H),(-half,H),np.array(mortar)*q,np.array(mortar)*q,K['plaster']); ends(near,c,height,half,shade(mortar,.8),K['plaster']); PAL=[(172,168,160),(152,150,146),(186,177,161),(172,156,140),(138,138,136),(194,190,180)]
    sg=side; top=float(H.min())-.03       # the garden side shows the mortar only
    for P in cells(c.L,top-.03,rng):
        m=P.mean(0); w,h=np.ptp(P,axis=0); k=8 if max(w,h)>.40 else 7; t=np.arange(k)*2*np.pi/k+rng.random()*6; r=np.zeros(k); d=np.stack([np.cos(t),np.sin(t)],1); e=np.roll(P,-1,0)-P; f=P-m
        for u in range(k):                                       # how far the cell reaches that way
            den=d[u,0]*e[:,1]-d[u,1]*e[:,0]; g=(f[:,0]*e[:,1]-f[:,1]*e[:,0])/np.where(np.abs(den)<1e-9,1e-9,den)
            r[u]=np.where(g>0,g,9.).min()
        r=np.minimum(r-.009,np.sort(r)[k//2]*1.35); size=r.mean()*2
        if size<.10: continue
        xs=m[0]+d[:,0]*r; ys=.03+m[1]+d[:,1]*r; cx,cy=xs.mean(),ys.mean(); out=min(.085,size*.19)*rng.uniform(.7,1.25)
        A=c.at(xs,sg*(half+.004),ys); B_=c.at(cx+(xs-cx)*.80,sg*(half+out*.84),cy+(ys-cy)*.80); M=c.at([min(max(cx,0),c.L)],[sg*(half+out)],[cy])
        V=np.concatenate([A,B_,M]); i=np.arange(k); j=(i+1)%k; T=np.concatenate([np.stack([i,j,k+j],1),np.stack([i,k+j,k+i],1),np.stack([k+i,k+j,np.full(k,2*k)],1)]); n=c.at([cx],[sg*1.],[0])[0]-c.at([cx],[0.],[0])[0]; n/=np.linalg.norm(n); f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
        if (f@n).sum()<0: T=T[:,[0,2,1]]
        N=np.concatenate([n+(A-M-n*((A-M)@n)[:,None])*2.0/size,n+(B_-M-n*((B_-M)@n)[:,None])*.8/size,n[None]]); N/=np.linalg.norm(N,axis=1)[:,None]; col=np.array(PAL[rng.integers(6)])*rng.uniform(.84,1.10); foot=np.clip((ys+.20)/.36,.68,1)[:,None]; near.tris(V,T,np.concatenate([col*.86*foot,col*np.clip(foot+.1,0,1),col[None]]),K['granite'],N)
    e=np.unique(np.concatenate([np.arange(0,len(s),5),[len(s)-1]])); m=(136,132,124)
    for a in(half+.05,-half-.05): band(far,c,s[e],(a,-.2),(a,height),shade(m,.6),shade(m,.9),K['plaster'])
    band(far,c,s[e],(half+.05,height),(-half-.05,height),shade(m,.95),shade(m,.95),K['plaster']); return near,far
def pillar_at(c,s,H,look,seed,rgb=None,half=.25,lamp=False):
    x=c.at([s],[0],[0])[0]; t=c.at([min(c.L,s+.3)],[0],[0])[0]-c.at([max(0,s-.3)],[0],[0])[0]; return pillar(x,np.arctan2(t[2],t[0]),H,look,seed,rgb,half,lamp)
def pillar(foot,yaw,H,look='field',seed=1,rgb=None,half=.25,lamp=False):
    near,far=oc.Mesh(),oc.Mesh(); rng=np.random.default_rng(seed*13+1); u=np.array([np.cos(yaw),0,np.sin(yaw)]); w=np.array([-u[2],0,u[0]]); o=np.asarray(foot,float); up=np.array([0,1.,0])
    if look in('field','boulder'):
        col=ink(shade((134,130,122),rng.uniform(.88,1.05)),4); kind=12
    elif look=='block': col=ink(shade((150,144,132),rng.uniform(.85,1.05)),5); kind=12
    elif look=='brick': col=shade((128,66,50),rng.uniform(.88,1.10)); kind=K['brick']
    else: col=ink(rgb if rgb is not None else (190,180,164),6); kind=12
    a=[(-1,1),(1,1),(1,-1),(-1,-1)]; dark=ink(shade(col,.6),{'field':4,'boulder':4,'block':5}.get(look,6)) if look!='brick' else shade(col,.62)
    if look=='brick': near.box(o+up*.10,(half+.03,.22,half+.03),yaw,shade((150,146,138),.8),K['plaster'],skip='b')
    for i in range(4):
        p,q=a[i],a[(i+1)%4]; P=lambda k,y: o+u*k[0]*half+w*k[1]*half+up*y
        for y0,y1,c0,c1 in((-.2,.22,dark,col),(.22,H,col,col)):
            f=np.array([P(p,y0),P(q,y0),P(q,y1),P(p,y1)]); n=np.cross(f[1]-f[0],f[2]-f[0]); n/=np.linalg.norm(n); near.tris(f,[(0,1,2),(0,2,3)],np.array([c0,c0,c1,c1]),kind,np.repeat(n[None],4,0))
    cap=shade((160,155,145),rng.uniform(.8,1.05)); near.box(o+up*(H+.035),(half+.05,.035,half+.05),yaw,cap,K['plaster']); 
    P=[o+up*(H+.07)+u*a*(half+.05)+w*b*(half+.05) for a,b in((-1,1),(1,1),(1,-1),(-1,-1))]; tip=o+up*(H+.07+.10)
    for i in range(4): near.poly([P[i],P[(i+1)%4],tip],shade(cap,.96),K['plaster'])
    if lamp:                                                                 # a small lantern on the cap
        b=o+up*(H+.17); near.box(b+up*.03,(.06,.03,.06),yaw,(34,36,38),K['metal']); g=[b+up*.06+u*a*.075+w*c_*.075 for a,c_ in((-1,1),(1,1),(1,-1),(-1,-1))]
        for i in range(4): p,q=g[i],g[(i+1)%4]; near.pane(p,q,q+up*.2,p+up*.2,(150,146,130),dusk=True,night=True,room=0)
        T=[v+(v-b-up*.06)*.35+up*.2 for v in g]; tp=b+up*.36
        for i in range(4): near.poly([T[i],T[(i+1)%4],tp],(34,36,38),K['metal'])
        near.poly(T[::-1],(34,36,38),K['metal'])
    far.box(o+up*(H/2+.02),(half+.01,H/2+.07,half+.01),yaw,col,kind,skip='b'); return near,far
WOOD=dict(new=((186,150,104),(170,134,90)),old=((132,126,116),(116,110,100)),brown=((112,86,62),(96,72,52)))
BOARDS=dict(greynew=(150,142,128),cedar=(158,122,84),brown=(104,78,56))
def boards(line,ground,height,look,seed,side):
    "a plain fence between two gardens: upright boards drawn by the skin, posts, a cap rail; the frame is on one side"
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=3.); rng=np.random.default_rng(seed); s=c.s; col=shade(BOARDS[look],rng.uniform(.84,1.08)); tw=K['timber']; sag=rng.normal(0,.02,len(s)); q=.90+.18*rng.random(len(s)); f=lambda v: np.array([ink(shade(col,v*w),3) for w in q])
    for a in(.012,-.012): band(near,c,s,(a,.05+sag),(a,height+sag),f(.66),f(1.),12)
    for y in(height-.22,): band(near,c,s,(-side*.05,y-.045+sag),(-side*.05,y+.045+sag),shade(col,.72),shade(col,.80),tw)
    band(near,c,s,(.055,height+.004+sag),(-.055,height+.004+sag),shade(col,.98),shade(col,.94),tw)
    for i,x in enumerate(s): j=min(i,len(s)-2); yaw=np.arctan2(c.p[j+1,1]-c.p[j,1],c.p[j+1,0]-c.p[j,0]); p=c.at([x],[-side*.03],[0])[0]; near.box(p+[0,height/2-.10,0],(.045,height/2+.09,.045),yaw,shade(col,.82),tw,skip='bt')
    e=np.unique(np.concatenate([np.arange(0,len(s),4),[len(s)-1]])); 
    for a in(.03,-.03): band(far,c,s[e],(a,.02),(a,height),shade(col,.68),shade(col,.94),tw)
    band(far,c,s[e],(.045,height),(-.045,height),col,col,tw); return near,far
def wire(line,ground,height):
    "green mesh between thin posts"
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=2.4); g=(58,74,58); post=(70,82,68)
    for x in c.s: p=c.at([x],[0],[0])[0]; near.box(p+[0,height/2,0],(.021,height/2+.05,.021),0,post,2,skip='b'); far.box(p+[0,height/2,0],(.024,height/2+.05,.024),0,post,2,skip='bt')
    for i in range(len(c.s)-1):
        for y in np.linspace(.06,height,8): a,b=c.at([c.s[i],c.s[i+1]],[0,0],[y,y]); bar(near,a,b,.010 if y>height-.01 else .0042,g)
        a,b=c.at([c.s[i],c.s[i+1]],[0,0],[height,height]); bar(far,a,b,.012,g)
    for x in np.arange(.15,c.L-.05,.15): a,b=c.at([x,x],[0,0],[.05,height]); bar(near,a,b,.0036,g)
    return near,far
def rails(line,ground,height):
    "two old boards on two posts, across a gap in a hedge"
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=9); yaw=np.arctan2(c.p[-1,1]-c.p[0,1],c.p[-1,0]-c.p[0,0]); w=(122,112,98)
    for x in(.06,c.L-.06): p=c.at([x],[0],[0])[0]; near.box(p+[0,height/2-.05,0],(.05,height/2+.12,.05),yaw,shade(w,.9),K['timber'],skip='b')
    for y in(.48,height-.12): p=c.at([c.L/2],[.06],[y])[0]; near.box(p,(c.L/2,.07,.018),yaw,w,K['timber'])
    p=c.at([c.L/2],[0],[height-.12])[0]; far.box(p,(c.L/2,.07,.03),yaw,w,K['timber']); return near,far
def fence(line,ground,height=1.8,look='new',seed=1,side=-1):
    if look in BOARDS and look!='brown_': return boards(line,ground,height,look,seed,side)
    if look=='wire': return wire(line,ground,height)
    if look=='rails': return rails(line,ground,height)
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=2.4); rng=np.random.default_rng(seed); a,b=WOOD[look]; tw=K['timber']; s=c.s; board=.142; lean=rng.normal(0,.012,len(s)) if look!='new' else np.zeros(len(s)); sag=rng.normal(0,.015,len(s))*(look!='new')
    y0=lambda x: np.interp(x,s,sag)
    X=[];T=[];C=[];N=[];k=0; out=c.N/np.hypot(*c.N.T)[:,None]*side
    x=.06
    while x<c.L-.10:
        w=board-.006; col=np.array(a if rng.random()<.6 else b)*rng.uniform(.84,1.12); gone=look!='new' and rng.random()<.008; top=height-.07+(rng.normal(0,.008) if look!='new' else 0); d=side*(.022+rng.uniform(-.004,.004)); 
        if not gone:
            for dd,flip in((d,side<0),):
                q=c.at([x,x+w,x+w,x],[dd]*4,np.array([.06,.06,top,top])+y0(x)); q=q if not flip else q[[1,0,3,2]]; n=np.cross(q[1]-q[0],q[2]-q[0]); n/=np.linalg.norm(n); X.append(q); N.append(np.repeat(n[None],4,0)); C.append(np.array([col*.62,col*.62,col*rng.uniform(.95,1.02),col])); T.append(np.array([(0,1,2),(0,2,3)])+k); k+=4
        x+=board
    near.tris(np.concatenate(X),np.concatenate(T),np.concatenate(C),tw,np.concatenate(N))
    band(near,c,s,(-side*.004,.06),(-side*.004,height-.07),np.array(a)*.52,np.array(a)*.86,tw)       # the back is one sheet, posts and rails stand before it
    for i,x in enumerate(s):                                                 # posts with a cap
        p=c.at([x],[-side*.01],[0])[0]; j=min(i,len(s)-2); yaw=np.arctan2(c.p[j+1,1]-c.p[j,1],c.p[j+1,0]-c.p[j,0]); h=height+.10; near.box(p+[0,h/2-.1,0],(.047,h/2+.1,.047),yaw,shade(a,.92),tw,skip='bt'); near.box(p+[0,h+.015,0],(.062,.016,.062),yaw,shade(a,.86),tw)
    for i in range(len(s)-1):                                                # cap rail, foot board
        x0,x1=s[i]+.05,s[i+1]-.05; yaw=np.arctan2(c.p[i+1,1]-c.p[i,1],c.p[i+1,0]-c.p[i,0])
        for y,hh,w,f in((height-.045,.022,.055,1.02),(.12,.07,.03,.7)):
            A=c.at([x0,x1,x1,x0],[w,w,-w,-w],y-hh+y0(np.array([x0,x1,x1,x0]))); B=A+[0,2*hh,0]; ctr=(A.mean(0)+B.mean(0))/2
            fs=[[A[0],A[1],B[1],B[0]],[A[2],A[3],B[3],B[2]],[B[0],B[1],B[2],B[3]]]
            for q in fs:
                n=np.cross(np.subtract(q[1],q[0]),np.subtract(q[2],q[0])); q=q if n@(np.mean(q,0)-ctr)>0 else q[::-1]; near.poly(q,shade(a,f),tw)
    e=np.unique(np.concatenate([np.arange(0,len(s),2),[len(s)-1]])); m=(np.array(a)+np.array(b))/2; q=(.93+.14*rng.random(len(e)))[:,None]
    band(far,c,s[e],(.03,0.02),(.03,height),m*.72*q,m*.97*q,tw); band(far,c,s[e],(-.03,0.02),(-.03,height),m*.72*q,m*.97*q,tw); band(far,c,s[e],(.05,height),(-.05,height),m,m,tw)
    return near,far
IRON=(36,38,40)
def bar(m,p,q,r,rgb,kind=2,sides=3):
    "a thin rod with three sides"
    p,q=np.asarray(p,float),np.asarray(q,float); d=q-p; d/=np.linalg.norm(d); a=np.cross(d,[0,1,0] if abs(d[1])<.9 else [1,0,0]); a/=np.linalg.norm(a); b=np.cross(d,a); g=np.arange(sides)*2*np.pi/sides; o=np.cos(g)[:,None]*a+np.sin(g)[:,None]*b; V=np.concatenate([p+o*r,q+o*r]); i=np.arange(sides); j=(i+1)%sides; T=np.concatenate([np.stack([i,j,j+sides],1),np.stack([i,j+sides,i+sides],1)])
    if np.sum(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])*(V[T].mean(1)-(p+q)/2))<0: T=T[:,[0,2,1]]
    m.tris(V,T,rgb,kind,np.concatenate([o,o]))
def rail(line,ground,height=1.1,seed=1):
    near,far=oc.Mesh(),oc.Mesh(); c=Course(line,ground,step=2.2)
    for x in c.s: p=c.at([x],[0],[0])[0]; near.box(p+[0,height/2,0],(.028,height/2+.06,.028),0,IRON,2,skip='b'); far.box(p+[0,height/2,0],(.028,height/2+.06,.028),0,IRON,2,skip='bt')
    for i in range(len(c.s)-1):
        for y in(.10,height-.03): a,b=c.at([c.s[i],c.s[i+1]],[0,0],[y,y]); bar(near,a,b,.022,IRON,sides=4); bar(far,a,b,.022,IRON)
    for x in np.arange(.13,c.L-.05,.125): a,b=c.at([x,x],[0,0],[.10,height-.03]); bar(near,a,b,.0095,IRON)
    for x in [] if THRIFT else np.arange(.4,c.L-.05,1.1): a,b=c.at([x,x],[0,0],[.10,height-.03]); bar(far,a,b,.016,IRON)
    return near,far
def gate(line,ground,height=1.8,look='bars',seed=1,side=-1):
    near,far=oc.Mesh(),oc.Mesh(); black=look=='iron'; look='bars' if black else look; c=Course(line,ground,step=9); rng=np.random.default_rng(seed); col=IRON if black else [(150,152,150),(44,46,48),(52,48,44),(120,124,124)][rng.integers(4)]; L=c.L; y=float(c.at([L/2],[0],[0])[0,1]); g=np.asarray(ground(np.interp([.1,L/2,L-.1],c.s,c.p[:,0]),np.interp([.1,L/2,L-.1],c.s,c.p[:,1]))); base=float(np.nanmax(g))+.07; P=lambda s,h,a=0: np.r_[c.at([s],[a],[0])[0][[0]],base+h,c.at([s],[a],[0])[0][[2]]]; yaw=np.arctan2(c.p[-1,1]-c.p[0,1],c.p[-1,0]-c.p[0,0])
    arch=lambda s: height*(.86+.14*np.sin(np.pi*np.clip(s/L,0,1))) if look!='slats' else height
    for a,b in((.05,L/2-.02),(L/2+.02,L-.05)):
        for m,sd in((near,4),(far,3)):
            for s in(a,b): bar(m,P(s,0),P(s,arch(s)),.028,col,sides=sd)
            n=4 if m is near else 1; q=np.linspace(a,b,n+1)
            for u,v in zip(q[:-1],q[1:]): bar(m,P(u,arch(u)),P(v,arch(v)),.024,col,sides=sd)
            for h in(.03,.72): bar(m,P(a,h),P(b,h),.022,col,sides=sd)
        def sheet(m,h0,h1,k,rgb):
            for t in(-1,1):
                f=[P(a,h0,t*.006),P(b,h0,t*.006),P(b,h1,t*.006),P(a,h1,t*.006)]; n=np.cross(f[1]-f[0],f[2]-f[0]); o=P(a,h0,t)-P(a,h0,0); m.poly(f if n@o>0 else f[::-1],rgb,k)
        if look=='panel': sheet(near,.03,.72,2,shade(col,.95)); sheet(far,.03,.72,2,shade(col,.95))
        if look=='slats':
            for h in np.arange(.06,height-.08,.115):
                near.box((P(a,h+.05)+P(b,h+.05))/2,((b-a)/2,.048,.012),yaw,shade((128,88,56),rng.uniform(.85,1.1)),K['timber'])
            sheet(far,.05,height-.03,K['timber'],(118,82,54))
        else:
            for s in np.arange(a+.13,b-.04,.145): bar(near,P(s,.72 if look=='panel' else .03),P(s,arch(s)),.0085,col)
            for s in [] if THRIFT else np.arange(a+.3,b-.04,.62): bar(far,P(s,.72 if look=='panel' else .03),P(s,arch(s)),.014,col)
    return near,far
if __name__=='__main__':
    from terrain import ground
    l=[(812,-372),(815,-358),(818.5,-342)]
    for n,q in(('field',wall(l,ground,.7,'field')),('block',wall(l,ground,.6,'block')),('render',wall(l,ground,.7,'render')),('fence',fence(l,ground)),('old fence',fence(l,ground,look='old')),('rail',rail(l,ground)),('boulder',wall(l,ground,.8,'boulder')),('wire',fence(l,ground,1.2,'wire')),('boards',fence(l,ground,1.6,'cedar')),('rails',fence([(818,-372),(818,-370.6)],ground,1.05,'rails')),('brick',pillar((818,85,-350),.3,1.9,'brick')),('pillar',pillar((818,85,-350),.3,1.9,'field',lamp=True)),('pillar b',pillar((818,85,-350),.3,1.9,'block')),('gate',gate(l[:1]+[(813.1,-367.6)],ground)),('gate s',gate(l[:1]+[(813.1,-367.6)],ground,look='slats')),('gate p',gate(l[:1]+[(813.1,-367.6)],ground,look='panel'))):
        print(n,q[0].triangles,q[1].triangles,oc.check(q[0].arrays()),oc.check(q[1].arrays()))
