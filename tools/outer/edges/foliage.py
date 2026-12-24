"""Clipped hedges and garden shrubs as closed bodies with an uneven skin.

    near, far = hedge(line, ground, height, thick, leaf='cedar', loose=.2, seed=1, base=0, face=-1)
    near, far = shrub(x, z, y, radius, height, leaf, seed)

line    centre line [[x, z], ...]     ground(x, z) -> y of the soil (arrays)
height  metres over the soil, a number or one per point of the line
base    height of a wall under it: the hedge begins there and hangs a hand over its edge
face    the side that a street sees: -1 left, +1 right of the walk along the line, 0 both, 2 none. It gets the fine grid.
"""
import numpy as np
from folders import THRIFT  # and finds the codec
import outer_codec as oc
from noise import noise, cell
LEAF=oc.KINDS['leaf']
# clipped face, new growth on top, dead twigs, the dark inside. sRGB of the leaves in open shade, not of the picture.
# The blue of a colour names the leaf for the shader: b/g above .43 cedar, box and yew, below .37 laurel.
SKIN={'cedar': ((66,75,42),(98,97,55),(98,76,55),(29,31,20)),
      'shaggy':((67,78,43),(90,99,51),(95,73,56),(29,32,20)),
      'yew':   ((51,63,38),(70,82,45),(90,74,53),(25,29,19)),
      'laurel':((63,82,30),(87,101,37),(102,88,32),(27,34,12)),
      'box':   ((77,88,45),(100,107,54),(104,86,57),(33,37,21)),
      'rhodo': ((57,75,27),(78,96,34),(94,84,30),(25,31,11)),
      'maple': ((84,30,35),(106,40,42),(76,36,34),(33,14,16)),
      'thicket':((62,75,37),(82,94,45),(102,80,53),(30,35,20)),
      'heather':((74,78,51),(100,92,66),(90,74,53),(32,31,21)),
      # low shrubs of a planted strip: rust, yellow green, dry straw, white blossom
      'rust':  ((118,62,34),(142,78,40),(96,64,40),(40,27,18)),
      'gold':  ((104,108,46),(136,134,52),(98,84,44),(38,38,17)),
      'straw': ((128,112,74),(150,132,90),(104,86,58),(46,40,26))}
# radius of the shoulder: shears leave an edge on box and yew, a big old cedar is round
ROUND={'box':.10,'yew':.13,'laurel':.17,'cedar':.17,'shaggy':.42,'thicket':.55}
def resample(line,step):
    p=np.asarray(line,float); d=np.hypot(*np.diff(p,axis=0).T); s=np.concatenate([[0],np.cumsum(d)]); n=max(1,int(round(s[-1]/step))); q=np.linspace(0,s[-1],n+1)
    return np.stack([np.interp(q,s,p[:,0]),np.interp(q,s,p[:,1])],1),q
def tangents(p):
    d=np.diff(p,axis=0); d/=np.maximum(np.hypot(*d.T)[:,None],1e-9); t=np.vstack([d[:1],d[:-1]+d[1:],d[-1:]]); l=np.hypot(*t.T)[:,None]; t/=np.maximum(l,1e-9)
    stretch=np.ones(len(p)); stretch[1:-1]=np.minimum(1.6,2/np.maximum(l[1:-1,0],.8)); return t,stretch
def normals(v,t):
    n=np.zeros_like(v); c=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])
    for k in range(3): np.add.at(n,t[:,k],c)
    return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
def mix(a,b,t): t=np.asarray(t,float)[...,None]; return np.asarray(a,float)*(1-t)+np.asarray(b,float)*t
def paint(v,n,leaf,seed,y0,H,hole=0,plant=None,dead=.35,bare=0.):
    """Colour of each corner: plant by plant, paler where the shears let the light in, brown low down."""
    face,new,twig,dark=[np.array(c,float) for c in SKIN[leaf]]; h=(v[:,1]-y0)/np.maximum(H,.1); q=v+seed*7.13
    a=noise(q,2.3,3); b=noise(q,.62,4); top=np.clip((n[:,1]-.25)/.6,0,1)
    c=face*(1+.10*a+.10*b)[:,None]
    c=mix(c,new,np.clip(top*.80+.22*np.clip(b,0,1)*(h>.75),0,1))
    if plant is not None:                                        # single plants differ, one in twenty is ill
        w=cell(plant,seed,5); c*=(1+.16*(w-.5))[:,None]; c[:,0]*=1+.10*(cell(plant,seed,6)-.5)
        ill=(cell(plant,seed,7)>.955)*np.clip(.55+.6*noise(q,.5,8),0,1); c=mix(c,twig,.75*ill)
    # bald and brown patches: many near the ground, few above the hip, none on top
    low=np.clip(1-h/.5,0,1); r=noise(q,.55,9)+.5*noise(q,.24,10); t=np.clip((r-(1.02-.80*low*dead-.18*dead))*2.6,0,1)*(1-top); c=mix(c,twig,.82*t)
    if bare>0:                                                   # an old cedar is only twigs where no sun gets, with a ragged border
        edge=bare*(1+.55*noise(q*np.array([1,.3,1]),1.7,33)+.30*noise(q,.5,34)); t=np.clip((edge-h)*5,0,1)*np.clip(.72+.7*noise(q,.7,35),.15,1)*(1-top); c=mix(c,twig,.88*t)
    c=mix(c,dark,np.clip(hole*1.25,0,.92)); foot=np.clip(1-(v[:,1]-y0)/.16,0,1); c=mix(c,dark,.62*foot)
    return np.clip(c,8,235)
def _strip(a,b,ia,ib,flip):
    "triangles between two rows of corners whose spacings differ; ia, ib are the station numbers"
    out=[]; i=j=0
    while i<len(a)-1 or j<len(b)-1:
        if j==len(b)-1 or (i<len(a)-1 and ia[i+1]<=ib[j+1]): out.append((a[i],a[i+1],b[j])); i+=1
        else: out.append((a[i],b[j+1],b[j])); j+=1
    return [(p,r,q) for p,q,r in out] if flip else out
def calm(v,k=33): return np.round(v*k)/k
BROAD=('laurel','rhodo','gold')
_L=(np.arange(256)/255.); _L=np.where(_L<=.04045,_L/12.92,((_L+.055)/1.055)**2.4)
def stain(C,broad,rest=0):
    """Leaf colours in steps of seven, which pack well. The rest says how the plant grows (outer-coat.js): 0 clipped,
    3 wild, 5 a loose shrub. Blue is set so that the shader draws the same kind of leaf on the whole plant."""
    C=np.clip(np.round((np.asarray(C,float)-rest)/7),0 if rest==0 else 0,33)*7+rest; C=C.astype(int); broad=np.broadcast_to(np.asarray(broad,bool),(len(C),)); B=np.arange(36)[None]*7+rest; B=np.minimum(B,255); ratio=np.sqrt(_L[B]/np.maximum(_L[C[:,1]],1e-5)[:,None])
    hi=np.where(ratio<=.36,B,-1).max(1); hi=np.where(hi<0,rest if rest<4 else 0,hi); lo=np.where(ratio>=.42,B,999).min(1); C[:,2]=np.where(broad,np.minimum(C[:,2],hi),np.maximum(C[:,2],lo)); return C
def settle(n):
    "normals in steps of about ten degrees: hidden by the leaves, and the files shrink"
    n=np.round(np.asarray(n)*5)/5; return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9)
def hedge(line,ground,height,thick=1.05,leaf='cedar',loose=.2,seed=1,base=0.,face=-1,step=None,holes=.06,hem=.0,skirt=0.,old=.4,lobe=0.,cut=None):
    """holes per square metre of face; hem: how high the skirt hangs over the soil (old hedges are bare below)
    skirt: height of a wall right before the street face; the face starts behind its edge    old 0..1: how brown
    lobe: metres by which single bushes swell and tower; 0 is clipped
    cut: from metre to metre, only this piece of a long hedge; its neighbours fit without a seam"""
    step=step or (1.05 if face==2 or lobe>0 else .68); p,s=resample(line,step); L=s[-1]; rnd=min(ROUND.get(leaf,.17)*(1+.5*loose)*(.7+.6*float(cell(np.int64(seed),41))),.36*thick,.22*float(np.mean(height)))
    e=.14+rnd
    if L>1.6:                                                    # two more stations where the body draws in at its ends
        q=np.concatenate([[0,.34*e,e],s[(s>e+.2)&(s<L-e-.2)],[L-e,L-.34*e,L]]); p=np.stack([np.interp(q,s,p[:,0]),np.interp(q,s,p[:,1])],1); s=q
    m=len(p); t,str_=tangents(p); N=np.stack([-t[:,1],t[:,0]],1)*str_[:,None]    # to the right of the walk
    g=np.asarray(ground(p[:,0],p[:,1]),float); g=np.where(np.isfinite(g),g,np.nanmedian(g)); k=max(1,int(2.2/step)); pad=np.pad(g,k,mode='edge'); g=np.convolve(pad,np.ones(2*k+1)/(2*k+1),'valid')
    H=np.interp(s,np.linspace(0,L,len(np.atleast_1d(height))),np.atleast_1d(height)) if np.ndim(height) else np.full(m,float(height))
    # the top follows the shears: long waves, a step of a hand here and there
    flat=float(np.clip(loose*2.2,.18,1)); H=H*(1+.028*flat*noise(s+seed*31,5.5,1))+.040*flat*noise(s+seed*17,1.4,2)+loose*.11*noise(s+seed*5,.55,3)
    if L>2.5: H=H-(.07+.12*float(cell(np.int64(seed),45)))*(1-np.clip(np.minimum(s,L-s)/.75,0,1))**1.6     # shears round the ends off
    if L>8 and not np.ndim(height) and cell(np.int64(seed),42)<.4: at=L*(.25+.5*float(cell(np.int64(seed),43))); H=H+np.where(s>at,1,0)*(.10+.22*float(cell(np.int64(seed),44)))*(-1)**seed    # two owners, two pairs of shears
    H=H+lobe*(.34*noise(s+seed*3,2.6,21)+.16*noise(s+seed*7,1.1,22)); y0=g+base; h=np.maximum(H-base,.25)
    fine={-1:(1,2),1:(2,1),0:(1,1),2:(1,1)}[face]; W=thick/2; dy=(.62 if face!=2 else 1.55,1.05)
    def side(st,street=False):
        "heights of the rows from the foot to the shoulder, as parts"
        if street and skirt>0: n=max(1,int(round((h.mean()-rnd-skirt)/dy[st-1]))); return [(skirt-.10,.0)]+[(None,(skirt+(h.mean()-rnd-skirt)*(q+1)/n)/(h.mean()-rnd)) for q in range(n)]
        n=max(1,int(round((h.mean()-rnd)/dy[st-1]))); r=[(-.20 if base==0 else -.07,.0)]
        return r+[(None,(q+1)/n) for q in range(n)]
    rows=[]                                                       # (across -1..1, function of height, stride)
    for sg,st in((-1,fine[0]),(1,fine[1])):
        r=[(sg,a,b,st) for a,b in side(st,sg==face)]; rows+=[r] if sg==-1 else [r[::-1]]
    prof=[]                                                       # one corner of the section: across, up (arrays), stride, kind of place
    def add(x,y,st,z): prof.append((x,y,st,z))
    batter=.05+.03*loose
    for sg,a,b,st in rows[0]:
        y=np.full(m,a) if a is not None else b*(h-rnd); add(sg*(W-batter*np.clip(y/h,0,1)-(0 if y.mean()>.05 else .05)),y,st,'side')
    x_=W-batter
    if rnd>.30: add(-(x_-.22*rnd),h-.38*rnd,fine[0],'side')
    add(-(x_-(.95 if rnd>.3 else .8)*rnd),h-.015,fine[0],'top')
    if thick>.8 and face!=2: add(0*h,h+.02+.10*rnd,max(fine),'top')
    add((x_-(.95 if rnd>.3 else .8)*rnd),h-.015,fine[1],'top')
    if rnd>.30: add((x_-.22*rnd),h-.38*rnd,fine[1],'side')
    for sg,a,b,st in rows[1]:
        y=np.full(m,a) if a is not None else b*(h-rnd); add(sg*(W-batter*np.clip(y/h,0,1)-(0 if y.mean()>.05 else .05)),y,st,'side')
    # ends: the body draws in over the last hand
    end=np.minimum(s,L-s); r_=min(.40,(.10+rnd)/W); pull=np.where(end<1e-6,1-r_,np.where(end<.5*e,1-.32*r_,np.where(end<1.01*e,.985,1.)))
    V=[];ST=[];row=[];n=0;meta=[]
    for x,y,st,z in prof:
        i=np.arange(0,m,st); 
        if i[-1]!=m-1: i=np.append(i,m-1)
        if m>7 and st>1: i=np.unique(np.concatenate([i,[1,2,m-3,m-2]]))
        X=np.broadcast_to(x,(m,))[i]*pull[i]; Y=np.broadcast_to(y,(m,))[i]; Y=np.where(end[i]<1e-6,np.minimum(Y,h[i]-.03-.80*rnd),np.where(end[i]<.5*e,np.minimum(Y,h[i]-.02-.24*rnd),Y))
        V.append(np.stack([p[i,0]+N[i,0]*X,y0[i]+Y,p[i,1]+N[i,1]*X],1)); row.append(np.arange(n,n+len(i))); n+=len(i); ST.append(i); meta.append((np.sign(np.mean(x)) if abs(np.mean(x))>1e-6 else 0,z))
    V=np.vstack(V); st=np.concatenate(ST); sg=np.concatenate([np.full(len(r),a[0]) for r,a in zip(row,meta)]); istop=np.concatenate([np.full(len(r),a[1]=='top') for r,a in zip(row,meta)])
    # the outward way of each corner, then dents and swellings along it
    out=np.stack([N[st,0]*sg*(~istop),istop*1.,N[st,1]*sg*(~istop)],1); up=V[:,1]-y0[st]; hs=h[st]; free=np.clip(up/.12,0,1)
    w0=.62+.5*cell(np.int64(seed),3); u=s[st]/w0+.35*noise(s[st]+seed,2.7,11); plant=np.floor(u).astype(int); bay=np.abs(2*(u-plant)-1)     # 0 in the middle of a plant, 1 between two
    Q=V+seed*11.7; d=.045*noise(Q,1.15,12)+(.020+.045*loose)*noise(Q,.62,13)-(.020+.045*loose*cell(np.int64(seed),4))*bay**4*(~istop)
    d+=.05*noise(np.stack([s[st],up*.35],1)+seed*3.1,3.1,14)*(~istop)
    if lobe: d+=lobe*(.30*noise(Q,1.7,18)+.12*noise(Q,.8,19))*np.where(istop,.35,1)
    hole=np.zeros(len(V)); rng=np.random.default_rng(seed*977+5); area=L*h.mean()
    for sgn in(-1,1):
        for _ in range(rng.poisson(area*holes)):                   # where a branch died, a dog goes through or the van turned
            c=rng.uniform(.4,max(.5,L-.4)); hh=h[min(m-1,int(c/L*(m-1)))]; yy=min(hh-.25,abs(rng.normal(0,.55*hh))) if hh>.7 else .2; r=rng.uniform(.22,.55); e=np.hypot((s[st]-c)/r,(up-yy)/(r*rng.uniform(.7,1.5))); k=np.clip(1-e*e,0,1)*(sg==sgn)*(~istop); hole=np.maximum(hole,k); d-=k*rng.uniform(.10,.26)
    if hem>0 and base==0:                                          # bare feet
        k=np.clip(1-(up-hem*(1+.5*noise(s[st]+seed,.9,15)))/.25,0,1)*(~istop); d-=k*.30*W; hole=np.maximum(hole,.8*k)
    V=V+out*(d*free)[:,None]; V[:,1]+=istop*loose*.08*noise(Q,.6,16)
    T=[]
    for a,b,ia,ib in zip(row[:-1],row[1:],ST[:-1],ST[1:]): T+=_strip(a,b,ia,ib,True)
    T=np.array(T)
    # shut the ends: a fan round a middle that bulges a little
    for e,flip in((0,True),(-1,False)):
        r=np.array([q[e] for q in row]); c=V[r].mean(0); c[1]=y0[e]+.52*h[e]; way=t[0]*-1 if e==0 else t[-1]; c[[0,2]]+=way*(.06+.25*rnd); V=np.vstack([V,c]); i=len(V)-1; hole=np.append(hole,0); st=np.append(st,0 if e==0 else m-1); plant=np.append(plant,plant[0 if e==0 else len(plant)-1])
        q=np.stack([r[:-1],r[1:],np.full(len(r)-1,i)],1); T=np.vstack([T,q if not flip else q[:,[1,0,2]]]); lid=np.array([[r[-1],r[0],i]]); T=np.vstack([T,lid if not flip else lid[:,[1,0,2]]])
    if np.sum(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])*(V[T].mean(1)-V.mean(0)))<0: T=T[:,[0,2,1]]
    n=normals(V,T); C=paint(V,n,leaf,seed,y0[st],h[st],hole,plant,dead=.12+.5*old,bare=(old-.45)*.75 if leaf in('cedar','shaggy','yew') and old>.55 and base==0 and skirt==0 else 0)
    if cut is not None:
        low=s[st][T].min(1); keep=(low>=cut[0])&(low<cut[1]); u,i=np.unique(T[keep],return_inverse=True); V,n,C,T=V[u],n[u],C[u],i.reshape(-1,3)
    near=oc.Mesh(); near.tris(calm(V),T,stain(C,leaf in BROAD),LEAF,settle(n))
    return near,_far(p,s,N,y0,h,W,batter,leaf,seed,base,cut),dict(top=float((y0+h).max()))
def _far(p,s,N,y0,h,W,batter,leaf,seed,base,cut=None):
    "a clipped body of five faces, its corners where the line or the top bends"
    keep=[0]; q=np.stack([p[:,0],y0+h,p[:,1]],1)
    for i in range(1,len(p)-1):
        a,b=q[keep[-1]],q[i+1]; u=np.linspace(0,1,i+2-keep[-1])[1:-1,None]; dev=np.abs(q[keep[-1]+1:i+1]-(a+(b-a)*u)).max()
        if dev>(.30 if THRIFT else .14) or s[i]-s[keep[-1]]>(24 if THRIFT else 12): keep.append(i)
    keep.append(len(p)-1); i=np.array(keep); f=oc.Mesh(); face,new,twig,dark=[np.array(c,float) for c in SKIN[leaf]]
    P=lambda k,x,y: np.array([p[k,0]+N[k,0]*x,y0[k]+y,p[k,1]+N[k,1]*x]); wt=W-batter; lo=(-.40 if THRIFT else -.25) if base==0 else -.05
    w=.86+.2*cell(np.arange(len(i)),seed,21); V=[];C=[];M=[]      # four corners a station; slanting normals on the shoulder make it round
    foot=mix(face,dark,.45)*.95; t,_=tangents(p); e0,e1=.55,.83
    for j,k in enumerate(i):
        way=np.array([t[k,0],0,t[k,1]])*(-1 if j==0 else 1 if j==len(i)-1 else 0); n=np.array([N[k,0],0,N[k,1]]); n/=np.linalg.norm(n); y=h[k]-.03; c=face*w[j]
        for x,z_,nn,col in((W,lo,n,foot),(wt,y,n*e0+[0,e1,0],mix(c,new,.45)),(-wt,y,-n*e0+[0,e1,0],mix(c,new,.45)),(-W,lo,-n,foot)): q_=nn+way*.75; V.append(P(k,x,z_)); M.append(q_/np.linalg.norm(q_)); C.append(col)
    T=[]
    for j in range(len(i)-1):
        a,b=4*j,4*j+4
        for u in range(3): T+=[(a+u,a+u+1,b+u+1),(a+u,b+u+1,b+u)]
    e=4*(len(i)-1); T+=[(3,2,1),(3,1,0),(e,e+1,e+2),(e,e+2,e+3)]; V=np.array(V); T=np.array(T); M=np.array(M)
    if np.sum(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])*M[T].mean(1))<0: T=T[:,[0,2,1]]
    C=np.array(C)
    if cut is not None:
        low=np.repeat(s[i],4)[T].min(1); keep=(low>=cut[0])&(low<cut[1]); u,k=np.unique(T[keep],return_inverse=True); V,M,C,T=V[u],M[u],C[u],k.reshape(-1,3)
    f.tris(calm(V),T,np.round(C/5)*5,LEAF,settle(M))
    return f
_RING={}
def _ring(m,rows):
    """a dome on a low trunk of leaves: rows of m corners, a top corner"""
    if (m,rows) not in _RING:
        T=[]
        for r in range(rows-1):
            for k in range(m):
                a,b=r*m+k,r*m+(k+1)%m; c,d=a+m,b+m
                T+=[(a,c,b),(b,c,d)] if (k+r)%2 else [(a,d,b),(a,c,d)]
        for k in range(m): T.append(((rows-1)*m+k,rows*m,(rows-1)*m+(k+1)%m))
        _RING[m,rows]=np.array(T)
    return _RING[m,rows]
def shrub(x,z,ground,radius,height,leaf='rhodo',seed=1,ball=False):
    """A garden shrub: several boughs grown into one another, seen from a point inside as one closed skin.
    Where two boughs meet runs a dark crease; so it has a broken outline and is no ball."""
    y=float(ground(np.array([x]),np.array([z]))[0]); rng=np.random.default_rng(seed*31+7); out=[]; mid=.32; c=np.array([x,y+mid*height,z]); S=np.array([radius,height*.62,radius])
    clipped=ball or leaf in('box','heather') and radius<1.; n=3 if clipped else int(np.clip(round(3+radius*2.6),4,8)); turn=rng.uniform(0,2*np.pi)
    # boughs in a space where the bush is a ball of radius 1
    a=turn+np.arange(n)*2*np.pi/n*1.0+rng.normal(0,.28,n); e=np.where(np.arange(n)%3==2,rng.uniform(.75,1.25,n),rng.uniform(-.22,.45,n)); off=rng.uniform(.26,.40,n) if clipped else rng.uniform(.40,.60,n); rad=(1.02-off)*rng.uniform(.86,1.10,n); rad[rng.integers(n)]*=1.12
    if ball: off=off*.45; rad=1.03-off                                    # shorn round
    B=np.stack([np.cos(a)*np.cos(e),np.sin(e),np.sin(a)*np.cos(e)],1)*off[:,None]
    for m,up in((max(8,min(14,int(round(6.5+radius*4.4)))),((-.70,-.28,.12,.50,.88,1.24) if radius>.6 else (-.70,-.25,.2,.65,1.1)) if radius<1.2 else (-.52,-.16,.16,.46,.76,1.04,1.32)),(6,(-.52,.42) if THRIFT and radius<1.2 else (-.52,.05,.75))):
        w=[[np.cos(t)*np.cos(u),np.sin(u),np.sin(t)*np.cos(u)] for r,u in enumerate(up) for t in (np.arange(m)+.5*(r%2))*2*np.pi/m]+[[0,1,0]]; w=np.array(w)
        d=w@B.T; q=rad**2-(B**2).sum(1)+d*d; r=np.where(q>0,d+np.sqrt(np.maximum(q,0)),0); o=np.sort(r,axis=1); R_=np.maximum(o[:,-1],.42); crease=np.clip(1-(o[:,-1]-o[:,-2])/.11,0,1)*(o[:,-1]>.42)
        if m>6: R_[m:2*m]=np.maximum(R_[m:2*m],.45*(R_[2*m:3*m]+np.roll(R_[2*m:3*m],1)))            # twigs hang to the grass, no stone on a point
        V=c+w*S*R_[:,None]; Q=V+seed*3.7; V=V+w*((.13*noise(Q,.95,31)+.08*noise(Q,.40,32)-.05*crease)*min(1,radius)*(1 if m>6 else .5))[:,None]
        crown=V[-1-m:-1]; V[-1,1]=max(V[-1,1],crown[:,1].mean()+.30*np.hypot(*(crown[:,[0,2]]-crown[:,[0,2]].mean(0)).T).mean())          # a tip, no lid
        T=_ring(m,len(up)); low=y-.08; k=V[:,1]<low; k[:m]=True; g=c-V; f=np.where(k&(np.abs(g[:,1])>1e-3),(low-V[:,1])/np.where(np.abs(g[:,1])>1e-3,g[:,1],1),0); V=V+g*np.clip(f,-1.5,.8)[:,None]; h0,h1=np.hypot(*(V[:m]-c)[:,[0,2]].T),np.hypot(*(V[m:2*m]-c)[:,[0,2]].T); h1=.5*(h1+np.roll(h1,1)); V[:m,::2]=c[::2]+(V[:m]-c)[:,::2]*np.minimum(1.15,(.94 if radius<1.2 else .95)*h1/np.maximum(h0,1e-6))[:,None]; V[:m,1]=low
        if np.sum(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])*(V[T].mean(1)-c))<0: T=T[:,[0,2,1]]
        n_=normals(V,T); dark=np.clip(.62*crease+np.clip(-.7*noise(Q,.42,32),0,1)*.45,0,1); dark[:m]=.95; C=paint(V,n_,leaf,seed,y,height,dark,None,dead=.1); q=oc.Mesh(); q.tris(calm(V),T,stain(C,leaf in BROAD,0 if ball or leaf=='box' else 5),LEAF,settle(n_)); out.append(q)      # rest 5: a loose shrub, outer-coat.js gives it other twigs than a clipped hedge
    return out[0],out[1] if radius>.8 else oc.Mesh()                 # nobody sees a small one from 150 m
SEEDS=(98,84,52)                                                  # bunches of dry seeds
def _clumps(m,at,axis,size,C,seed,leaf,brown=0.):
    "Clumps of leaves that swell out of a bush: closed caps of five sides, each of its own tone, some full of dry seeds."
    rng=np.random.default_rng(seed*53+11); n=len(at); a=axis/np.linalg.norm(axis,axis=1)[:,None]; e=np.cross(a,np.where(np.abs(a[:,1:2])<.8,[[0,1.,0]],[[1.,0,0]])); e/=np.linalg.norm(e,axis=1)[:,None]; o=np.cross(e,a); X=[];N=[];K=[]
    face,young,twig,dark=[np.array(c_,float) for c_ in SKIN[leaf]]; tone=(.88+.26*rng.random(n))[:,None]; dry=np.where(rng.random(n)<brown,.12+.36*rng.random(n),0); young_=mix(C*tone,young,.20+.35*rng.random(n)); top=mix(young_,np.array(SEEDS),dry); foot=mix(C*tone*.74,np.array(SEEDS)*.62,.8*dry); t0=rng.random(n)*6.283
    for row,(rad,up,col) in enumerate(((.92,-.62,foot),(.80,.36,mix(foot,top,.7)))):
        for j in range(5):
            w=t0+(j+.5*row)*2*np.pi/5+.35*(rng.random(n)-.5); k=rad*(1+.44*(rng.random(n)-.5)); q=e*np.cos(w)[:,None]+o*np.sin(w)[:,None]; X.append(at+(q*k[:,None]+a*(up+.24*(rng.random(n)-.5))[:,None])*size[:,None]); g=q*(1.-.35*row)+a*(.35+.35*row)+np.array([0,.12,0]); N.append(g/np.linalg.norm(g,axis=1)[:,None]); K.append(col)
    X.append(at+a*(size*(.86+.3*rng.random(n)))[:,None]+(rng.random((n,3))-.5)*size[:,None]*.3); N.append(a); K.append(top); i=np.arange(n); T=[]
    for j in range(5):
        p,q,r_,u=i+j*n,i+(j+1)%5*n,i+(5+j)*n,i+(5+(j+1)%5)*n; T+=[np.stack([p,q,r_],1),np.stack([q,u,r_],1),np.stack([r_,u,i+10*n],1)]
    X,N,K,T=np.concatenate(X),np.concatenate(N),np.concatenate(K),np.concatenate(T); F=np.cross(X[T[:,1]]-X[T[:,0]],X[T[:,2]]-X[T[:,0]]); T=np.where(((F*N[T].sum(1)).sum(1)<0)[:,None],T[:,[0,2,1]],T); m.tris(calm(X),T,stain(K,leaf in BROAD,3),LEAF,settle(N))
def wildbush(x,z,ground,radius,height,leaf='thicket',seed=1,back=False):
    """What sows itself on a bank: boughs of different length grown through one another, shoots all over, hollows
    between, bunches of dry seeds. Coarse below, where grass and the next bush hide it."""
    y=float(ground(np.array([x]),np.array([z]))[0]); rng=np.random.default_rng(seed*37+5); mid=.36; c=np.array([x,y+mid*height,z]); S=np.array([radius*rng.uniform(.88,1.15),height*.62,radius*rng.uniform(.88,1.15)]); out=[]
    n=int(np.clip(round(4+radius*2.2),5,9)); a=rng.uniform(0,2*np.pi)+np.arange(n)*2.4+rng.normal(0,.3,n); e=rng.uniform(-.25,1.15,n); off=rng.uniform(.42,.74,n); rad=(1.06-off)*rng.uniform(.80,1.18,n); B=np.stack([np.cos(a)*np.cos(e),np.sin(e),np.sin(a)*np.cos(e)],1)*off[:,None]
    for fine in(True,False):
        m,up=(int(np.clip(round(5+radius*2.),6,9)),(-.50,.0,.50,1.0)) if fine else (6,(-.52,.05,.75))
        w=[[np.cos(t)*np.cos(u),np.sin(u),np.sin(t)*np.cos(u)] for r,u in enumerate(up) for t in (np.arange(m)+.5*(r%2))*2*np.pi/m]+[[0,1,0]]; w=np.array(w)
        d=w@B.T; q=rad**2-(B**2).sum(1)+d*d; r=np.where(q>0,d+np.sqrt(np.maximum(q,0)),0); o=np.sort(r,axis=1); R_=np.maximum(o[:,-1],.40); crease=np.clip(1-(o[:,-1]-o[:,-2])/.13,0,1)*(o[:,-1]>.40); R_=R_-.13*crease*(fine)
        V=c+w*S*R_[:,None]; Q=V+seed*3.7; V=V+w*((.17*noise(Q,.95,31)+.16*noise(Q,.45,32))*min(1.2,radius))[:,None]
        T=_ring(m,len(up)); low=y-.10; k=V[:,1]<low; k[:m]=True; g=c-V; f=np.where(k&(np.abs(g[:,1])>1e-3),(low-V[:,1])/np.where(np.abs(g[:,1])>1e-3,g[:,1],1),0); V=V+g*np.clip(f,-1.5,.8)[:,None]; h0,h1=np.hypot(*(V[:m]-c)[:,[0,2]].T),np.hypot(*(V[m:2*m]-c)[:,[0,2]].T); h1=.5*(h1+np.roll(h1,1)); V[:m,::2]=c[::2]+(V[:m]-c)[:,::2]*np.minimum(1.1,.86*h1/np.maximum(h0,1e-6))[:,None]
        if np.sum(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])*(V[T].mean(1)-c))<0: T=T[:,[0,2,1]]
        n_=normals(V,T); hollow=np.clip(.75*crease+np.clip(-.8*noise(Q,.8,32),0,1)*.55,0,1); hollow[:m]=.95; C=paint(V,n_,leaf,seed,y,height,hollow,None,dead=.25); q=oc.Mesh(); q.tris(calm(V),T,stain(C,leaf in BROAD,3),LEAF,settle(n_))
        if fine or radius>1.4:
            k=int(round(2+2.1*radius)) if fine else 1; r1=np.random.default_rng(seed*41+3); az=r1.uniform(0,6.283)+np.arange(k)*2.4; el=np.where(np.arange(k)%3==0,r1.uniform(.7,1.25,k),r1.uniform(-.05,.7,k)); w2=np.stack([np.cos(az)*np.cos(el),np.sin(el),np.sin(az)*np.cos(el)],1); near_=(w2@w.T).argmax(1)
            _clumps(q,V[near_]*.86+c*.14,w2*.75+np.array([0,.55,0]),radius*r1.uniform(.36,.58,k),C[near_],seed,leaf,brown=.36*float(cell(np.int64(seed),53))); 
        out.append(q)
    return out[0],out[1] if radius>.8 else oc.Mesh()
if __name__=='__main__':
    from terrain import ground
    for kw in(dict(height=2.4),dict(height=1.2,leaf='box',thick=.9),dict(height=3.4,leaf='shaggy',loose=.9,face=0),dict(height=1.8,leaf='laurel',loose=.5)):
        n,f,i=hedge([(818,-372),(821,-358),(824.5,-342)],ground,seed=7,**kw); a=n.arrays(); print(kw,n.triangles,f.triangles,round(n.triangles/30.7,1),'per m',oc.check(a),oc.check(f.arrays()))
