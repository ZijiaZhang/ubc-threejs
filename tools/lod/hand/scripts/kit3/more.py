# More tools for far versions made by hand: hedges, single stones, trees.
from kit import *

def soft(far,points,name,normal,normals):
    """a flat polygon whose corners have their own normals, for round things"""
    k=len(far.new); far.poly(points,name,normal); q,n,m,o=far.new[k]
    same=np.allclose(q[0],points[0]); s=np.array([np.asarray(x,float)/np.linalg.norm(x) for x in normals])
    far.new[k]=(q,s if same else s[::-1],m,o)

def parts(g,mask,grain=2048):
    """The triangles under the mask as pieces that hang together: a list of index arrays."""
    t=np.flatnonzero(mask); q=np.round(g['P'][t].reshape(-1,3)*grain).astype(np.int64)
    _,inv=np.unique(q,axis=0,return_inverse=True); inv=inv.reshape(-1,3); boss=np.arange(inv.max()+1)
    def find(a):
        while boss[a]!=a: boss[a]=boss[boss[a]]; a=boss[a]
        return a
    for a,b,c in inv: boss[find(a)]=find(b); boss[find(b)]=find(c)
    r=np.array([find(a) for a in inv[:,0]]); o=np.argsort(r,kind='stable'); return np.split(t[o],np.flatnonzero(np.diff(r[o]))+1)

def green(name,least=12): r,g,b=ink(name)[:3]; return g-max(r,b)>least and 'glass' not in name

def hedges(near,far,step=2.6,bend=.12,link=.75,thin=.88):
    """Rows of round bushes as one soft ridge each, which climbs with the row."""
    g=near.g; isg=np.array([green(x) for x in near.names])[near.mat]; B=parts(g,isg)
    lo=np.array([g['P'][p].reshape(-1,3).min(0) for p in B]); hi=np.array([g['P'][p].reshape(-1,3).max(0) for p in B]); c=(lo+hi)/2; r=(hi-lo)/2
    tone=np.array([lin(ink(near.names[near.mat[p[0]]]))*.88 for p in B]); left=set(range(len(B))); before=far.count(); rows=0
    gone=np.zeros(len(far.P),bool); fc=far.P.mean(1); isf=np.array([green(x,5) for x in far.names])[far.mat]
    def walk(i,free):
        path=[i]; free=set(free)-{i}
        while free:
            l=np.array(list(free)); d=np.linalg.norm(c[l]-c[path[-1]],axis=1); k=d.argmin()
            if d[k]>link: break
            path.append(int(l[k])); free.discard(int(l[k]))
        return path
    while left:
        a=walk(next(iter(left)),left); a=walk(a[-1],left); left-=set(a); C=c[a]; rows+=1
        for i in a: gone|=isf&((fc>lo[i]-.15)&(fc<hi[i]+.15)).all(1)
        if len(a)<3:
            for i in a: ball(far,c[i],r[i],hexname('plaster',srgb(tone[i])))
            continue
        # stations where the row bends, and at least one every few metres
        keep={0,len(a)-1}
        def split(i,j):
            if j-i<2: return
            v=C[j]-C[i]; w=C[i+1:j]-C[i]; d=np.linalg.norm(w-np.outer(w@v/(v@v),v),axis=1); k=int(d.argmax())
            if d[k]>bend: keep.add(i+1+k); split(i,i+1+k); split(i+1+k,j)
            elif np.linalg.norm(v)>step*1.4: m=(i+j)//2; keep.add(m); split(i,m); split(m,j)
        split(0,len(a)-1); K=sorted(keep); st=[]
        for n,k in enumerate(K):
            A,Z=C[max(0,k-1)],C[min(len(a)-1,k+1)]; d=(Z-A)*(1-UP); d/=np.linalg.norm(d); side=np.cross(UP,d)
            by=a[max(0,k-3):k+4]; w=np.mean([abs(side)@r[i] for i in by])*thin; h=np.mean(r[by,1])*.92; o=C[k].copy()
            if n==0: o=o-d*(abs(d)@r[a[0]])*.75
            if n==len(K)-1: o=o+d*(abs(d)@r[a[-1]])*.75
            st.append((o,side,w,h,d))
        prof=lambda s:[s[0]-s[1]*s[2]*.8-UP*s[3],s[0]-s[1]*s[2]+UP*s[3]*.3,s[0]+UP*s[3],s[0]+s[1]*s[2]+UP*s[3]*.3,s[0]+s[1]*s[2]*.8-UP*s[3]]
        nor=lambda s:[-s[1]-UP*.35,-s[1]*.8+UP*.6,UP,s[1]*.8+UP*.6,s[1]-UP*.35]
        for n in range(len(st)-1):
            p,q=prof(st[n]),prof(st[n+1]); u,v=nor(st[n]),nor(st[n+1]); inside=a[K[n]:K[n+1]+1]
            for k in range(4):
                l=inside[k%2::2] or inside; m=tone[l].mean(0)
                # two triangles, for the four corners need not lie in one plane
                nm=hexname('plaster',srgb(m)); w=u[k]+u[k+1]
                soft(far,[p[k],q[k],q[k+1]],nm,w,[u[k],v[k],v[k+1]]); soft(far,[p[k],q[k+1],p[k+1]],nm,w,[u[k],v[k+1],u[k+1]])
        for s,d in((st[0],-1),(st[-1],1)): far.poly(prof(s),hexname('plaster',srgb(tone[a].mean(0))),s[4]*d)
    n=far.drop(gone); print('hedges',rows,'rows of',len(B),'bushes, far',before,'-',n,'->',far.count())

def ball(far,c,r,name,sides=5):
    """a round bush: two rings of corners and soft normals"""
    ring=lambda f,y:[c+np.array([np.cos(a)*f*r[0],y*r[1],np.sin(a)*f*r[2]]) for a in np.arange(sides)*2*np.pi/sides]
    A,B=ring(1.,-.4),ring(1.,.4); top,low=c+UP*r[1],c-UP*r[1]; n=lambda p:(p-c)/r
    for k in range(sides):
        l=(k+1)%sides
        for q in([A[k],A[l],B[l],B[k]],[B[k],B[l],top],[A[l],A[k],low]):
            m=np.mean(q,0)-c; soft(far,q,name,m,[n(x) for x in q])

def stones(near,far,colours,count,size=(.48,.2),out=.02,boost=1.,least=.02,box=None,long=9.,strong_=.5):
    """The stones that stand out most from the mean of their wall, light and dark in balance, each one quad.
    They keep to columns and courses, one size for a wall: the same numbers again and again pack well."""
    g=near.g; isg=np.isin(np.array([x.split()[1] for x in near.names]),colours)[near.mat]; cand=[]; W,H=size
    F=upright(dict(P=far.P,N=far.N,V=far.V,mat=far.mat),far.live); tone=np.array([lin(ink(x)) for x in near.names])
    kind=near.names[near.mat[np.flatnonzero(isg)[0]]].split()[0]; box=None if box is None else np.array(box,float).reshape(-1,6)
    for m in np.unique(near.mat[isg]):
        for p in parts(g,isg&(near.mat==m)):
            w=near.seen[p]; see=w.sum()
            if see<least: continue
            n=(g['N'][p].mean(1)*w[:,None]).sum(0)*(1-UP)
            if np.linalg.norm(n)<1e-6: continue
            n/=np.linalg.norm(n); n=np.round(n*127)/127; n/=np.linalg.norm(n); u=np.cross(UP,n); q=g['P'][p].reshape(-1,3); x=q@u; y=q[:,1]; c=q.mean(0)
            if x.max()-x.min()>long or box is not None and not ((c>box[:,:3])&(c<box[:,3:])).all(1).any(): continue
            cand.append((see,m,n,u,(x.min()+x.max())/2,(y.min()+y.max())/2,(q@n).max(),y.max()-y.min()))
    if not cand: print('stones: none'); return 0
    see=np.array([c[0] for c in cand]); T=tone[[c[1] for c in cand]]; mean=(T*see[:,None]).sum(0)/see.sum(); dev=(T-mean).sum(1); full={}; got={1:[],-1:[]}; none=0
    print('  stone height',np.round(np.percentile([c[7] for c in cand],[10,50,90]),2),'walls',len({tuple(c[2]) for c in cand}))
    # those of the strongest tones, spread over all walls by chance
    rng=np.random.default_rng(7); strong=abs(dev)>=np.percentile(abs(dev),100*(1-strong_)); order=np.argsort(-(strong+rng.random(len(cand))*np.minimum(1,see/np.median(see))*.99))
    pane=np.array(['glass' in x for x in far.names])[far.mat[F['t']]]
    for i in order:
        _,m,n,u,x,y,at,_h=cand[i]; sign=1 if dev[i]>0 else -1
        if len(got[sign])>=count//2: continue
        k=(F['n']@n>.999)&(np.abs(F['u']@u)>.999)&(F['x0']<x-.1)&(F['x1']>x+.1)&(F['y0']<y)&(F['y1']>y)&(abs(F['at']-at)<.25)
        if not k.any(): none+=1; continue
        at=round((max(at,F['at'][k].max())+out)*50)/50; col=round((x-W/2)/W*2); row=int(y//H); wall=(round(n[0],2),round(n[2],2),at)
        x0,x1=F['x0'][k].min(),F['x1'][k].max()
        if col*W/2<x0-.02 or col*W/2+W>x1+.02 or any((wall,col+d,row) in full for d in(-1,0,1)): continue
        hit=pane&(F['n']@n>.99)&(abs(F['at']-at)<.5)&(F['x0']<col*W/2+W-.03)&(F['x1']>col*W/2+.03)&(F['y0']<row*H+H-.03)&(F['y1']>row*H+.03)
        if hit.any(): continue
        full[(wall,col,row)]=i; got[sign].append(i)
    a=sum(dev[i]*see[i]/see[i] for i in got[1]); b=-sum(dev[i] for i in got[-1]); f={1:min(1,b/max(a,1e-9)),-1:min(1,a/max(b,1e-9))}; g128=lambda v:np.round(v*64)/64
    for (wall,col,row),i in sorted(full.items(),key=lambda e:e[0]):
        n,u=cand[i][2],cand[i][3]; c=mean+(T[i]-mean)*boost*f[1 if dev[i]>0 else -1]
        p=g128(col*W/2*u+wall[2]*n)+row*g128(H)*UP; du,dy=g128(W*u),g128(H)*UP; far.poly([p,p+du,p+du+dy,p+dy],hexname(kind,srgb(np.clip(c,0,1))),n)
    print('stones',len(full),'of',len(cand),'light and dark %.2f'%(a/max(b,1e-9)),'without a wall behind',none,'mean',hexname('',srgb(mean))); return len(full)

def wall(near,far,colours,name,least=.5,share=.38,reach=.15,points=24):
    """Big far faces that lie where the near version has this stone, but took on another finish
    or tone while they were joined with their neighbours."""
    g=near.g; isg=np.isin(np.array([x.split()[1] for x in near.names]),colours)[near.mat]; rng=np.random.default_rng(3)
    P=g['P'][isg&(near.seen>1e-4)]; n0=g['N'][isg&(near.seen>1e-4)].mean(1); c=P.mean(1); lo,hi=P.min(1),P.max(1)
    fn=far.N.mean(1); area=flat(far.P)[1]; glass=far.classes('glass'); kinds=np.array([x.split()[1] for x in far.names])[far.mat]
    like=np.array([abs(ink(x)-ink(name)).max()<34 for x in far.names])[far.mat]; k=np.flatnonzero(like&far.live&~glass&(abs(fn[:,1])<.05)&(area>least)&(kinds!=name.split()[1])); st=[]; to=far.material(name)
    for t in k:
        n=fn[t]/np.linalg.norm(fn[t]); w=rng.dirichlet((1,1,1),points); q=w@far.P[t]
        near_=(abs((c-q.mean(0))@n)<reach+.4)&((n0@n)>.3)
        if near_.sum()<20: continue
        L,Hh=lo[near_]-reach*.5,hi[near_]+reach*.5; on=np.array([((x>L)&(x<Hh)).all(1).any() for x in q]).mean()
        if on>share: st.append((t,area[t])); far.mat[t]=to
    print('wall',name,len(st),'faces','%.0f m2'%sum(a for _,a in st))

def signs(near,far,colour,board,box,cover=.5,out=.015,least=.003):
    """Letters of a sign: one quad each, in the tone the letter and its board have together."""
    g=near.g; box=np.array(box,float); c=g['P'].mean(1); isg=np.array([x.split()[1]==colour for x in near.names])[near.mat]&((c>box[:3])&(c<box[3:])).all(1); k=0
    kind=near.names[near.mat[np.flatnonzero(isg)[0]]].split()[0]; tone=hexname(kind,srgb(cover*lin(ink(kind+' '+colour))+(1-cover)*lin(ink(kind+' '+board))))
    B=parts(g,isg); w=near.seen; n=sum((g['N'][p].mean(1)*w[p][:,None]).sum(0) for p in B)*(1-UP); n/=np.linalg.norm(n); u=np.cross(UP,n)
    for p in B:
        q=g['P'][p].reshape(-1,3); x=q@u; y=q[:,1]; at=(q@n).max()+out
        if (x.max()-x.min())*(y.max()-y.min())<least: continue
        far.poly([X*u+Y*UP+at*n for X,Y in((x.min(),y.min()),(x.max(),y.min()),(x.max(),y.max()),(x.min(),y.max()))],tone,n); k+=1
    print('signs',k,'of',len(B))

def bushes(near,far,colour,link=.45,round_=.9):
    """Leaves in tufts become one round bush for each pot."""
    g=near.g; isg=np.array([x.split()[1]==colour for x in near.names])[near.mat]; B=parts(g,isg); c=np.array([g['P'][p].reshape(-1,3).mean(0) for p in B]); left=set(range(len(B))); k=0
    kind=near.names[near.mat[B[0][0]]]
    while left:
        a={left.pop()}; new=set(a)
        while new:
            l=[j for j in left if min(np.linalg.norm((c[j]-c[i])*(1-UP)) for i in new)<link]; new=set(l); a|=new; left-=new
        q=np.concatenate([g['P'][B[i]].reshape(-1,3) for i in a]); lo,hi=q.min(0),q.max(0); ball(far,(lo+hi)/2,(hi-lo)/2*round_,kind); k+=1
    print('bushes',k)

def _path(p,bend):
    """The middle line of a tube: its points, few where it is straight."""
    c=p.mean(0); d=np.linalg.svd(p-c,full_matrices=False)[2][0]; t=(p-c)@d; off=(p-c)-np.outer(t,d)
    far_=np.linalg.norm(off,axis=1).max()
    if far_<.09 or np.ptp(t)<1.2: e=[t.min(),t.max()]; return [c+d*e[0],c+d*e[1]]
    # bent: along its own length; curved: round a centre in the plan
    x,z=p[:,0],p[:,2]; s=np.linalg.lstsq(np.c_[2*x,2*z,np.ones(len(p))],x*x+z*z,rcond=None)[0]; a=np.arctan2(z-s[1],x-s[0])
    if far_<.3*np.ptp(t): a=t/np.ptp(t)*3
    o=np.argsort(a); g=np.diff(np.r_[a[o],a[o[0]]+2*np.pi]); k=int(g.argmax())
    whole=g[k]<.35; o=np.roll(o,-(k+1)); b=np.unwrap(a[o]); cut=np.flatnonzero(np.diff(b)>np.ptp(b)/len(b)*2.5)+1; m=np.array([p[i].mean(0) for i in np.split(o,cut)])
    if len(m)>120: m=m[::len(m)//120+1]
    if whole: m=np.r_[m,m[:1]]
    keep={0,len(m)-1}
    def split(i,j):
        if j-i<2: return
        v=m[j]-m[i]; w=m[i+1:j]-m[i]; q=np.linalg.norm(w-np.outer(w@v/max(v@v,1e-9),v),axis=1); n=int(q.argmax())
        if q[n]>bend: keep.add(i+1+n); split(i,i+1+n); split(i+1+n,j)
    if whole: keep|={len(m)//3,2*len(m)//3}
    K=sorted(keep)
    for i,j in list(zip(K,K[1:])): split(i,j)
    return [m[i] for i in sorted(keep)]

def bars(near,far,colour,box=None,bend=.05,thick=None,least=.25,sides=2,pick=None,name=None,clear=True):
    """Rails, posts and beams: every piece of this colour as a strip that one sees from both sides
    (sides 2), or as a beam with four (sides 4). What the far version had of them goes."""
    g=near.g; c=g['P'].mean(1); box=None if box is None else np.array(box,float); inn=lambda q:np.ones(len(q),bool) if box is None else ((q>box[:3])&(q<box[3:])).all(1)
    isg=np.array([x.split()[1]==colour for x in near.names])[near.mat]&inn(c); B=parts(g,isg); n0=far.count(); k=0
    if clear: far.drop(np.array([x.split()[1]==colour for x in far.names])[far.mat]&inn(far.P.mean(1)))
    name=name or near.names[near.mat[B[0][0]]]
    for b in B:
        q=g['P'][b].reshape(-1,3); lo,hi=q.min(0),q.max(0)
        if np.linalg.norm(hi-lo)<least or pick and not pick(lo,hi,near.seen[b].sum()): continue
        L=_path(q,bend); k+=1
        for p,r in zip(L,L[1:]):
            d=(r-p)/np.linalg.norm(r-p); m=(p+r)/2; by=q[np.abs((q-m)@d)<np.linalg.norm(r-p)/2+.02]
            side=np.cross(UP,d) if abs(d[1])<.9 else np.array([1.,0,0]); side/=np.linalg.norm(side); up=np.cross(d,side)
            if abs(d[1])>=.9:
                # an upright post looks out along its flat side
                f=near.seen[b][:,None]*g['N'][b].mean(1); s=f.sum(0)*(1-UP); side=s/np.linalg.norm(s) if np.linalg.norm(s)>1e-6 else side; up=np.cross(d,side)
            v=by if len(by)>5 else q; w=np.ptp((v-np.outer((v-p)@d,d))@side)/2 if len(L)==2 else None; h=np.ptp((v-np.outer((v-p)@d,d))@up)/2 if len(L)==2 else None
            if w is None: w=h=.02
            # a long piece that bends a little is no thicker for it
            thin=flat(g['P'][b])[1].sum()/sum(np.linalg.norm(j-i) for i,j in zip(L,L[1:]))/8; w,h=(thin if w>4*thin else w),(thin if h>4*thin else h)
            t=thick/2 if thick else 0; w,h=max(w,t),max(h,t)
            if sides==2:
                for s in(1,-1): far.poly([p-up*h,r-up*h,r+up*h,p+up*h],name,side*s)
            else:
                for s in(1,-1):
                    far.poly([p-up*h+side*w*s,r-up*h+side*w*s,r+up*h+side*w*s,p+up*h+side*w*s],name,side*s); far.poly([p-side*w+up*h*s,r-side*w+up*h*s,r+side*w+up*h*s,p+side*w+up*h*s],name,up*s)
    print('bars',colour,k,'of',len(B),n0,'->',far.count())

def trees(near,far,trunk='6c6861',boughs=('6c6861','4f5451'),twigs=44,wide=.055):
    """Bare trees: trunk and boughs as slim three-sided spikes, the longest twigs as single thin
    triangles that look outwards, so that the crown stays when the tree is far."""
    g=near.g; isg=np.array([x.split()[1]==trunk for x in near.names])[near.mat]; B=parts(g,isg)
    lo=np.array([g['P'][b].reshape(-1,3).min(0) for b in B]); hi=np.array([g['P'][b].reshape(-1,3).max(0) for b in B])
    stems=[i for i,b in enumerate(B) if len(b)==36]; root=np.array([(lo[i]+hi[i])/2 for i in stems]); n0=far.count()
    # each piece belongs to the nearest stem
    c=(lo+hi)/2; d=np.linalg.norm((c[:,None]-root[None])*(1-UP),axis=2); own=d.argmin(1); near_=d.min(1)<3.2
    fc=far.P.mean(1); isf=np.array([x.split()[1] in boughs for x in far.names])[far.mat]; R=np.linalg.norm((fc[:,None]-root[None])*(1-UP),axis=2)
    far.drop(isf&(R.min(1)<3)&(fc[:,1]>np.array([lo[i][1] for i in stems])[R.argmin(1)]-.1)); tone=near.names[near.mat[B[0][0]]]
    for k,i in enumerate(stems):
        S=[]
        for j in np.flatnonzero(near_&(own==k)):
            q=np.unique(g['P'][B[j]].reshape(-1,3).round(4),axis=0); m=q.mean(0); v=np.linalg.svd(q-m,full_matrices=False)[2][0]; t=(q-m)@v
            a,b=q[t<np.quantile(t,.25)],q[t>np.quantile(t,.75)]; ra,rb=[np.linalg.norm(e-e.mean(0),axis=1).mean() for e in(a,b)]
            A,Z=(a.mean(0),b.mean(0)) if ra>=rb else (b.mean(0),a.mean(0)); S.append((np.linalg.norm(Z-A),max(ra,rb),min(ra,rb),A,Z,j==i))
        S.sort(key=lambda s:(not s[5],-s[1]*s[0]**.5)); big=S[:1+max(4,twigs//5)]; rest=sorted(S[len(big):],key=lambda s:-s[0]*s[1]**.3)[:twigs]
        for l,ra,rb,A,Z,stem in big:
            v=(Z-A)/l; s=np.cross(v,[1,0,0] if abs(v[0])<.8 else [0,0,1]); s/=np.linalg.norm(s); w=np.cross(v,s); f=[s*np.cos(x)+w*np.sin(x) for x in(0,2.1,4.2)]; ra=max(ra,wide/2)
            for x in range(3):
                p,q=f[x],f[(x+1)%3]
                if stem: soft(far,[A+p*ra*1.3,A+q*ra*1.3,Z+q*rb*1.1,Z+p*rb*1.1],tone,p+q,[p,q,q,p])
                else: soft(far,[A+p*ra,A+q*ra,Z],tone,p+q,[p,q,p+q])
        for l,ra,rb,A,Z,_ in rest:
            v=(Z-A)/l; out=(A+Z)/2-root[k]*(1-UP)-UP*A[1]; s=np.cross(v,out+1e-3); s/=np.linalg.norm(s) or 1; n=np.cross(s,v); n/=np.linalg.norm(n) or 1; n=n+UP*.4
            Z=Z+(Z-A)*.1; far.poly([A-s*wide/2,A+s*wide/2,Z],tone,n)
    print('trees',len(stems),'pieces',len(B),n0,'->',far.count())

def stripes(near,far,colour,every=2,out=.015,least=.004,kind=None):
    """Stacks of slats in two tones: every second dark slat, twice as high, as a flat band
    just before the column, only on the sides that are seen."""
    g=near.g; B=parts(g,np.array([x.split()[1]==colour for x in near.names])[near.mat]); n0=far.count(); stacks={}
    for b in B:
        p=g['P'][b].reshape(-1,3); stacks.setdefault(tuple(np.round(p.mean(0)[[0,2]]*4)),[]).append((p[:,1].min(),p[:,1].max(),b))
    for S in stacks.values():
        S.sort(key=lambda s:s[0])
        # which upright sides of the slats in this stack are seen at all
        side={}
        for _,_,b in S:
            for t in b:
                n=np.round(g['N'][t].mean(0),2)
                if abs(n[1])<.1: side.setdefault(tuple(n),[0,[]]); side[tuple(n)][0]+=near.seen[t]; side[tuple(n)][1].append(g['P'][t])
        for n,(seen,P) in side.items():
            if seen<least*len(S): continue
            n=np.array(n)/np.linalg.norm(n); q=np.concatenate(P); u=np.cross(UP,n); x=q@u; at=(q@n).max()+out; a,b=x.min(),x.max()
            for y0,y1,_ in S[::every]:
                h=(y1-y0)*every/2; y=(y0+y1)/2; far.poly([n*at+u*s+UP*t for s,t in((a,y-h),(b,y-h),(b,y+h),(a,y+h))],near.names[near.mat[S[0][2][0]]],n)
    print('stripes',len(B),'slats',len(stacks),'stacks',n0,'->',far.count())
