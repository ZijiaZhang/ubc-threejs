"""Shrubs grown into one mass: beds, banks, the green slope at the Mall. One closed skin over many plants.

    near, far = mass(line, ground, width, height, mix, seed=1, plant=.8, loose=.5, wild=False, cut=None, taper=1.)

line    middle line [[x, z], ...]          width, height   metres, numbers or one per point of the line
mix     [(share, leaf name of foliage.SKIN), ...] or {'leaf': share}: which plants stand in it
plant   radius of a middle plant: they stand closer than that, so that a third to a half of each is in its neighbour
wild    leaf colours of the kind on which outer-coat.js grows leaves to be seen from across a street
cut     from metre to metre, only this piece; the neighbours fit without a seam
"""
import numpy as np
from folders import THRIFT  # and finds the codec
from foliage import SKIN, SEEDS, resample, tangents, normals, mix as blend, calm, settle, stain, BROAD, oc
from noise import noise, cell
LEAF=oc.KINDS['leaf']
def _plants(L,w,hh,plant,seed,mix):
    "plants in bands across the bed: along, across, radius, height, kind, tone, dry"
    rng=np.random.default_rng(seed*61+13); names=list(mix); share=np.array([mix[k] for k in names],float); share/=share.sum(); out=[]
    s=-.2*plant; k=0
    while s<L+.2*plant:
        W=float(np.interp(s,*w)); H=float(np.interp(s,*hh)); n=max(1,int(round(2*W/(1.25*plant)))); f=min(1.,.60+min(s,L-s)/(1.6*plant)*.4) if L>3*plant else 1.
        for j in range(n):
            a=((j+.5)/n*2-1)*W*(1-.42*plant/max(W,.3) if n>1 else .15)+rng.normal(0,.12*plant); r=plant*rng.uniform(.80,1.28); r=min(r,W*1.15)
            back=1-.28*abs(a)/max(W,.2); u=rng.random(); kind=names[int(np.searchsorted(np.cumsum(share),.5*u+.5*float(noise(np.array([[s+seed*3.,a]]),3.2*plant,51)[0]*.5+.5)*.999))]
            out.append((s+rng.normal(0,.2*plant),a,r,H*f*back*rng.uniform(.74,1.16),SK.index(kind),rng.uniform(.84,1.16),rng.random())); k+=1
        s+=plant*rng.uniform(.72,1.02)
    return np.array(out)
SK=list(SKIN)
def mass(line,ground,width,height,mix,seed=1,plant=.8,loose=.5,wild=False,cut=None,step=None,rows=None):
    step=step or .52*plant+.08; mix=dict(mix) if isinstance(mix,dict) else {b:a for a,b in mix}
    p,s=resample(line,step); L=s[-1]; m=len(p); t,_=tangents(p); N=np.stack([-t[:,1],t[:,0]],1); q=np.linspace(0,L,len(np.atleast_1d(width))); W=np.interp(s,q,np.atleast_1d(width))/2 if len(q)>1 else np.full(m,float(np.atleast_1d(width)[0]))/2
    q2=np.linspace(0,L,len(np.atleast_1d(height))); H=np.interp(s,q2,np.atleast_1d(height)) if len(q2)>1 else np.full(m,float(np.atleast_1d(height)[0])); P=_plants(L,(s,W),(s,H),plant,seed,mix)
    def dome(ss,aa):
        "height over the soil, the plant that carries it, how deep in a crease between two"
        d=((ss[:,None]-P[:,0])**2+(aa[:,None]-P[:,1])**2)/P[:,2]**2; z=np.where(d<1,P[:,3]*np.maximum(1-d**1.35,0)**.46,-d*.02); o=np.sort(z,axis=1); k=z.argmax(1); return np.maximum(o[:,-1],.0),k,np.clip(1-(o[:,-1]-(o[:,-2] if z.shape[1]>1 else 0))/(.16*np.maximum(o[:,-1],.2)),0,1)
    # the outline: how far the plants reach to each side, a little drawn together
    side=[]
    for sg in(-1,1):
        d=P[:,2]**2-(s[:,None]-P[:,0])**2; e=np.where(d>0,sg*P[:,1]+np.sqrt(np.maximum(d,0)),-9).max(1); near=np.abs(s[:,None]-P[:,0]).argmin(1); e=np.where(e<-5,sg*P[near,1]+.3*P[near,2],e); pad=np.pad(e,1,mode='edge'); e=.25*pad[:-2]+.5*pad[1:-1]+.25*pad[2:]; side.append(e)
    end=np.clip(np.minimum(s,L-s)/(.9*plant),0,1); taper=np.sqrt(np.clip(1-(1-end)**2,0,1)); mid=(side[1]-side[0])/2; half=np.maximum((side[0]+side[1])/2,.12)*np.maximum(taper,.22)
    def body(st,ang):
        "stations st, angles from the foot of the left side (0) to the foot of the right one (pi)"
        i=np.repeat(st,len(ang)); g=np.tile(ang,len(st)); c=np.cos(g); a=mid[i]-half[i]*np.sign(c)*np.abs(c)**.80; top,k,crease=dome(s[i],mid[i]+(a-mid[i])*.86); up=np.sin(g)**.62; low=np.isclose(up,0,atol=1e-3); top=np.maximum(top,.35*P[k,3])*np.maximum(taper[i],.30)
        x=p[i,0]+N[i,0]*a; z=p[i,1]+N[i,1]*a; y0=np.asarray(ground(x,z),float); y0=np.where(np.isfinite(y0),y0,np.nanmedian(y0)); y=top*up; V=np.stack([x,y0+np.where(low,-.15,y),z],1); out=np.stack([-N[i,0]*c,up*.8+.1,-N[i,1]*c],1); Q=V+seed*5.3
        d=plant*(.20*noise(Q,.85*plant,31)+.13*noise(Q,.36*plant+.08,32))*(.5+loose)-crease*plant*.12; V=V+out*(d*np.where(low,.25,1))[:,None]; return V,i,k,crease,y/np.maximum(H[i],.1),low,Q
    def skin(V,n,i,k,crease,hgt,low,Q,far=False):
        F,Y,T_,D=[np.array([SKIN[SK[int(v)]][c] for v in P[k,4]],float) for c in range(4)]; tone=P[k,5][:,None]; c=F*tone*(1+.12*noise(Q,1.4*plant,3))[:,None]; new=np.clip((n[:,1]-.2)*1.1,0,1)*np.clip(hgt*1.4,0,1)*(.45+.55*P[k,6]); c=blend(c,Y*tone,new)
        if wild: dry=(P[k,6]>.66)*np.clip(hgt*1.5-.25,0,1)*np.clip(.5+noise(Q,.5,36),0,1); c=blend(c,np.array(SEEDS),.62*dry)
        twig=np.clip((noise(Q,.6*plant,9)-.45)*2,0,1)*np.clip(1-hgt*1.6,0,1); c=blend(c,T_,.6*twig); c=blend(c,D,np.clip(.55*crease+.75*np.clip(1-hgt/.22,0,1),0,.93)*np.where(low,1.,.9)); return np.clip(c,8,235)
    out=[]
    n=rows or int(np.clip(round(2.*W.mean()/plant)+4,6,9))
    for fine in(True,False):
        ang=np.linspace(0,np.pi,n+1) if fine else np.array([0,.9,np.pi-.9,np.pi]); st=np.arange(m) if fine else np.unique(np.append(np.arange(0,m,max(1,int(round((3.2 if wild else 2.4)*plant/step)))),m-1)); V,i,k,crease,hgt,low,Q=body(st,ang); w=len(ang)
        a=np.arange((len(st)-1)*w).reshape(-1,w)[:,:-1].ravel(); b=a+w; odd=(a//w+a%w)%2==1; T=np.concatenate([np.where(odd[:,None],np.stack([a,a+1,b],1),np.stack([a,a+1,b+1],1)),np.where(odd[:,None],np.stack([a+1,b+1,b],1),np.stack([a,b+1,b],1))])
        lids=[]
        for e,f in((0,1),(len(st)-1,-1)): r=e*w+np.arange(w); c_=V[r].mean(0); c_[[0,2]]-=t[st[e]]*f*.12*plant; c_[1]=V[r][:,1].min()+.4*(np.ptp(V[r][:,1])); V=np.vstack([V,c_]); q_=np.stack([r[:-1],r[1:],np.full(w-1,len(V)-1)],1); lids.append(q_ if f<0 else q_[:,[1,0,2]]); i=np.append(i,st[e]); k=np.append(k,k[r[w//2]]); crease=np.append(crease,0); hgt=np.append(hgt,.4); low=np.append(low,False); Q=np.vstack([Q,c_+seed*5.3])
        T=np.vstack([T]+lids); C0=np.stack([p[i,0]+N[i,0]*mid[i],V[:,1]*0+np.interp(i,st,[V[j*w:(j+1)*w,1].min() for j in range(len(st))])+.1,p[i,1]+N[i,1]*mid[i]],1); F=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
        if np.sum(F*(V[T].mean(1)-C0[T].mean(1)))<0: T=T[:,[0,2,1]]; F=-F
        ok=np.linalg.norm(F,axis=1)>1e-6; T=T[ok]; n_=normals(V,T); C=skin(V,n_,i,k,crease,hgt,low,Q); wide=np.array([SK[int(v)] in BROAD for v in P[k,4]])
        if cut is not None: lo=s[i][T].min(1); keep=(lo>=cut[0])&(lo<cut[1]); u,j=np.unique(T[keep],return_inverse=True); V,n_,C,wide,T=V[u],n_[u],C[u],wide[u],j.reshape(-1,3)
        q=oc.Mesh(); q.tris(calm(V),T,stain(C,wide,3 if wild else 5),LEAF,settle(n_)); out.append(q)
    return out[0],out[1]
if __name__=='__main__':
    from terrain import ground
    for kw in(dict(width=2.6,height=.85,mix={'rust':.4,'gold':.35,'straw':.25},plant=.55),dict(width=4.,height=2.4,mix={'thicket':.5,'laurel':.2,'shaggy':.3},plant=1.35,wild=True)):
        a,b=mass([(838,-1),(850,-3.4),(862,-5.8)],ground,seed=4,**kw); print(kw,a.triangles,b.triangles,round(a.triangles/24.5,1),'per m',oc.check(a.arrays()),oc.check(b.arrays()))
