"""The two searchlight towers of the Second World War on the beach, the driftwood shelter, the board fence at the cliff foot, the warning sign."""
from world import *
from lines import N,north
from trail6 import notice,place
RAD,BACK,HEAD_,SILL,LINTEL,ROOF=3.,5.,6.95,4.6,6.42,7.2
LONG=2*BACK+math.pi*RAD+2*RAD
def outline(n_side,n_arc,n_back,r=RAD,inset=0.):
    """Points round the wall from the right rear corner over the front to the back: (x, z), normals, length u. The front looks to -z."""
    P=[];Nn=[];U=[]
    for t in np.linspace(0,1,n_side+1): P.append((r,4-inset-t*(BACK-inset))); Nn.append((1,0)); U.append(t*BACK)
    for t in np.linspace(0,1,n_arc+1): a=t*math.pi; P.append((r*math.cos(a),-1-r*math.sin(a))); Nn.append((math.cos(a),-math.sin(a))); U.append(BACK+t*math.pi*RAD)
    for t in np.linspace(0,1,n_side+1): P.append((-r,-1+t*(BACK-inset))); Nn.append((-1,0)); U.append(BACK+math.pi*RAD+t*BACK)
    for t in np.linspace(0,1,n_back+1): P.append((-r+2*r*t,4-inset)); Nn.append((0,1)); U.append(2*BACK+math.pi*RAD+t*2*RAD)
    return np.array(P),np.array(Nn,float),np.array(U)
def skin(ys,which,hole=None,half=0,mat='painted',n=(6,30,8)):
    """Wall sheet between the heights ys. hole(u0,u1,y0,y1) True leaves a field out. half 0/1: upper or lower strip of the picture."""
    P,Nn,U=outline(*n); s=Soup(); k=len(P)
    V=np.array([(x,y,z) for y in ys for x,z in P]); NN=np.array([(a,0,b) for _ in ys for a,b in Nn]); uv=np.array([(u/LONG,(np.clip((7-y)/7,.004,.996)+half)/2) for y in ys for u in U]); T=[]
    for j in range(len(ys)-1):
        for i in range(k-1):
            if abs(U[i+1]-U[i])<1e-6 or (hole and hole(U[i],U[i+1],ys[j],ys[j+1])): continue
            a,b,c,d=j*k+i,j*k+i+1,(j+1)*k+i,(j+1)*k+i+1; T+=[[a,c,b],[b,c,d]]
    T=np.array(T); q=V[T]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); T=np.where(((fn*NN[T].sum(1)).sum(1)<0)[:,None],T[:,::-1],T)
    return s.add(V,NN,rgb('#747168'),mat,T,1,uv=uv)       # the bare concrete: it shows where the paint lets go and in the joints of the boards
def tower(half,seed):
    """Two soups: the painted wall and everything else."""
    rng=np.random.default_rng(seed); ys=[-1.6,0,.6,1.3,2.0,2.5,3.6,4.6,5.2,6.0,LINTEL,HEAD_]; a0,a1=BACK,BACK+math.pi*RAD; ub=2*BACK+math.pi*RAD
    win=lambda u0,u1,y0,y1: y0>=SILL-.01 and y1<=LINTEL+.01 and u0>=a0-.01 and u1<=a1+.01
    door=(ub+2.25,ub+3.0,.6,2.5); recess=(ub+3.75,ub+5.25,3.6,6.0)       # back wall: 8 fields of .75 m
    def hole(u0,u1,y0,y1): return win(u0,u1,y0,y1) or any(u0>=q[0]-.01 and u1<=q[1]+.01 and y0>=q[2]-.01 and y1<=q[3]+.01 for q in (door,recess))
    wall=skin(ys,None,hole,half); s=Soup(); conc=rgb('#8D8A82'); D=rgb('#1B1815')
    grey=lambda P,N:mix(conc*(1+.16*fbm(P,.6,seed))[:,None],rgb('#565A3C'),smooth(-.1,.6,fbm(P,.45,seed+3))*np.where(N[:,1]>.5,.85,.3))
    # Sill, head and jambs of the round opening, .38 m deep, and the steel behind it.
    n=30; A=np.linspace(0,math.pi,n+1); ring=lambda r,y:np.stack([r*np.cos(A),np.full(n+1,y),-1-r*np.sin(A)],1)
    def band(p,q,nrm,color,mat,grain=0):
        V=np.concatenate([p,q]); NN=np.broadcast_to(nrm,(2*(n+1),3)) if np.ndim(nrm)==1 else np.tile(nrm,(2,1)); G=grid(2,n+1); t=V[G]; fn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); G=G if (fn*NN[G].sum(1)).sum()>0 else G[:,::-1]; s.add(V,NN,color(V,NN) if callable(color) else color,mat,G,grain)
    out=np.stack([np.cos(A),0*A,-np.sin(A)],1); band(ring(3,SILL),ring(2.55,SILL+.03),np.array([0,1.,0]),grey,'concrete'); band(ring(3,LINTEL),ring(2.55,LINTEL),np.array([0,-1.,0]),conc*.55,'concrete')
    rust=lambda P,N:mix(rgb('#46301F')*(1+.35*fbm(P*[1,.4,1],.35,seed))[:,None],rgb('#221D19'),smooth(-.1,.5,noise(P,.7,seed+2)))
    # Steel sheets, some gone; bars and mesh posts before the dark.
    for i in range(0,n,2):
        if i in (8,9,16,17,24): continue
        a,b=A[i]+.012,A[i+2]-.012; r=2.62+rng.uniform(-.03,.03); y1=LINTEL if rng.random()<.7 else SILL+rng.uniform(.8,1.5); V=np.array([(r*math.cos(t),y,-1-r*math.sin(t)) for y in (SILL,SILL+(y1-SILL)/2,y1) for t in (a,(a+b)/2,b)]); NN=np.tile(np.array([(math.cos(t),0,-math.sin(t)) for t in (a,(a+b)/2,b)]),(3,1)); G=grid(3,3); t=V[G]; fn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); G=G if (fn*NN[G].sum(1)).sum()>0 else G[:,::-1]; s.add(V,NN,rust(V,NN),'rust',G,1)
    for i in range(0,n+1): t=A[i]; q=(2.72*math.cos(t),0,-1-2.72*math.sin(t)); s.put(lathe([(.014,SILL),(.014,LINTEL)],5,rust,'rust'),t=(q[0],0,q[2])) if i%2 else s.put(box((0,(SILL+LINTEL)/2,0),(.07,LINTEL-SILL,.05),color=rgb('#4A3327'),mat='rust',seed=i),turn(t-math.pi/2),(q[0],0,q[2]))
    for y in (SILL+.62,SILL+1.24): band(ring(2.735,y),ring(2.735,y+.05),out,rust,'rust')
    band(ring(2.2,SILL),ring(2.2,LINTEL),out,D,'plain')
    # The heavy ring beam over the opening.
    for r,y0,y1 in ((3.03,LINTEL-.02,LINTEL+.24),): band(ring(r,y0),ring(r,y1),out,rust,'rust'); band(ring(r,y1),ring(2.98,y1),np.array([0,1.,0]),rgb('#5A3A28'),'rust'); band(ring(r+.05,y0),ring(r+.05,y0+.035),out,rust,'rust'); band(ring(r+.05,y0+.035),ring(3.0,y0+.035),np.array([0,1.,0]),rgb('#4A3327'),'rust'); band(ring(r+.05,y0),ring(2.6,y0),np.array([0,-1.,0]),rgb('#33251D'),'rust')
    for t in A[1::3]: s.put(lathe([(.03,0),(.022,.018),(0,.022)],6,rgb('#4B3022'),'rust'),frame((0,1,0),(math.cos(t),0,-math.sin(t)))[:,[2,1,0]]*[1,1,1],(3.03*math.cos(t),LINTEL+.13,-1-3.03*math.sin(t)))
    # Roof slab with a dark drip edge, moss and needles on it.
    P,Nn,U=outline(4,30,6,RAD+.3); P[:,1]+=np.where(P[:,1]>3.99,.3,0); m=len(P); V=np.array([(x,y,z) for y in (HEAD_,HEAD_+.10,ROOF-.02) for x,z in P]); NN=np.array([(a,0,b) for _ in range(3) for a,b in Nn]); G=grid(3,m); t=V[G]; fn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); G=np.where(((fn*NN[G].sum(1)).sum(1)<0)[:,None],G[:,::-1],G); C=mix(conc*(1+.14*fbm(V,.4,seed))[:,None],rgb('#33322C'),smooth(HEAD_+.13,HEAD_+.02,V[:,1])*.8+.25*smooth(0,.5,noise(V*[1,.2,1],.4,seed))); s.add(V,NN,C,'concrete',G)
    X,Z=np.meshgrid(np.linspace(-3.3,3.3,12),np.linspace(-4.3,4.3,15)); ins=[(x,z) for x,z in zip(X.ravel(),Z.ravel())]
    from scipy.spatial import Delaunay
    inside=lambda x,z,g=.12:abs(x)<3.3-g and z<4.3-g and (z>-1 or math.hypot(x,z+1)<3.3-g); pts=np.concatenate([P,np.array([p for p in ins if inside(*p)])]); _,ui=np.unique(np.round(pts,3),axis=0,return_index=True); pts=pts[np.sort(ui)]; tri=Delaunay(pts).simplices; c=pts[tri].mean(1); tri=tri[[inside(x,z,-.02) for x,z in c]]
    y=ROOF-.02+.05*np.array([min(1,min(3.3-abs(x),4.3-z,(3.3-math.hypot(x,z+1)) if z<-1 else 9)/1.2) for x,z in pts]); V=np.stack([pts[:,0],y,pts[:,1]],1); q=V[tri]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); tri=np.where((fn[:,1]<0)[:,None],tri[:,::-1],tri); s.add(V,(0,1,0),mix(rgb('#6E6A5E')*(1+.15*fbm(V,.5,seed))[:,None],rgb('#5B6236'),smooth(-.25,.35,fbm(V,1.1,seed+1))),'concrete',tri); G2=tri[:,::-1]; V2=V.copy(); V2[:,1]=HEAD_; s.add(V2,(0,-1,0),conc*.5,'concrete',G2)
    # Rear door and the closed recess above: jambs, a board across, dark behind.
    for (u0,u1,y0,y1),dep,panel,mat in ((door,.42,'#4B4E4C','concrete'),(recess,.34,'#5C5A52','concrete')):
        x0,x1=-3+(u0-ub),-3+(u1-ub); z=4.; cx,cy=(x0+x1)/2,(y0+y1)/2
        for p,sz,f in (((x0+.0005,cy,z-dep/2),(.001,y1-y0,dep),'X'),((x1-.0005,cy,z-dep/2),(.001,y1-y0,dep),'x'),((cx,y0+.0005,z-dep/2),(x1-x0,.001,dep),'Y'),((cx,y1-.0005,z-dep/2),(x1-x0,.001,dep),'y')): s.put(box(p,sz,color=conc*(.8 if f in 'xX' else .95 if f=='Y' else .5),mat='concrete',faces=f,seed=seed))
        s.put(box((cx,cy,z-dep),(x1-x0,y1-y0,.02),color=rgb(panel),mat=mat,faces='Z',seed=seed+1,vary=.2))
    s.put(box((-3+2.625,.33,4.14),(1.1,.66,.3),color=rgb('#6B3A36'),mat='concrete',faces='xXYZ',seed=3,vary=.15)); s.put(box((-3+2.625,-.4,4.3),(1.5,.9,.7),color=conc*.85,mat='concrete',faces='xXYZ',seed=3))
    # Steel stubs, a pipe, form ties.
    for u,y in ((1.2,5.7),(3.4,5.4),(17,5.9),(15.6,3.9)):
        i=np.searchsorted(U,min(u,U[-1])); x=3 if u<BACK else -3; z=4-u if u<BACK else -1+(u-BACK-math.pi*RAD); s.put(pole([(x,y,z),(x*1.045,y-.01,z)],.022,6,mat='rust',color=rust))
    s.put(pole([(-2.6,-.3,4.07),(-2.6,3.1,4.08),(-2.58,5.2,4.07)],.035,8,mat='rust',color=rust,grain=1))
    fw=skin([-1.6,2.3,4.6,HEAD_],None,lambda u0,u1,y0,y1:y0>=4.5 and u0>=a0-.01 and u1<=a1+.01,half,n=(1,8,1)); f=Soup(); V=np.array([(3.3*math.cos(t),y,-1-3.3*math.sin(t)) for y in (HEAD_,ROOF) for t in A[::5]]); 
    a8=np.linspace(0,math.pi,9); 
    for y0,y1,r,c in ((SILL,LINTEL,2.75,'#2E231C'),(LINTEL,HEAD_,3.02,'#6A4632')):
        V=np.array([(r*math.cos(t),y,-1-r*math.sin(t)) for y in (y0,y1) for t in a8]); NN=np.tile(np.stack([np.cos(a8),0*a8,-np.sin(a8)],1),(2,1)); G=grid(2,9); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if (fn*NN[G].sum(1)).sum()>0 else G[:,::-1]; f.add(V,NN,rgb(c),'rust',G)
    f.put(box((0,HEAD_+.125,1.65),(6.6,.25,5.3),color=conc*.8,mat='concrete',faces='xXyYZ')); V=np.array([(0,ROOF,-1)]+[(3.3*math.cos(t),ROOF,-1-3.3*math.sin(t)) for t in a8]+[(3.3*math.cos(t),HEAD_,-1-3.3*math.sin(t)) for t in a8]); 
    T=np.array([[0,i,i+1] for i in range(1,9)]); f.add(V,(0,1,0),rgb('#6A6A50'),'concrete',T); T=[]; [T.extend([[i,i+9,i+1],[i+1,i+9,i+10]]) for i in range(1,9)]; T=np.array(T); q=V[T]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); NN=unit(V-[0,0,-1])*[1,0,1]; T=np.where(((fn*NN[T].sum(1)).sum(1)<0)[:,None],T[:,::-1],T); f.add(V,unit(NN+[0,1e-6,0]),conc*.75,'concrete',T); return wall,s,fw,f
def shelter():
    """Poles leaned together by visitors: four posts, crossed rafters, a wall of sticks at the back."""
    s=Soup(); f=Soup(); rng=np.random.default_rng(12)
    def P(a,b,r,k): a,b=np.array(a,float),np.array(b,float); m=(a+b)/2+rng.normal(0,.05,3); s.put(pole([a,m,b],[r,r*.93,r*.8],9,'rail' if k%3 else 'log',seed=k,rough=.08)); f.put(pole([a,b],[r,r*.8],4,'rail',seed=k,rough=0,caps=(False,True)))
    k=0
    for x,z,h in ((-1.9,-1.35,1.95),(1.95,-1.4,2.05),(-1.85,1.4,1.8),(1.9,1.35,1.9)): k+=1; P((x+rng.normal(0,.1),-.45,z),(x+rng.normal(0,.09),h+.12,z+rng.normal(0,.1)),.075,k)
    for a,b in (((-2.3,2.0,-1.35),(2.4,2.08,-1.42)),((-2.25,1.86,1.4),(2.3,1.94,1.3))): k+=1; P(a,b,.07,k)
    for i in range(9): k+=1; x=-1.95+i*.49+rng.normal(0,.08); P((x,2.10+rng.uniform(-.02,.04),-1.8+rng.normal(0,.15)),(x+rng.normal(0,.2),1.98+rng.uniform(-.03,.03),1.75+rng.normal(0,.18)),rng.uniform(.03,.055),k)
    for i in range(11): k+=1; x=-1.8+i*.36+rng.normal(0,.05); P((x,-.25,1.75+rng.normal(0,.12)),(x+rng.normal(0,.12),1.95+rng.uniform(-.15,.35),1.38),rng.uniform(.03,.06),k)
    for i in range(6): k+=1; z=-.9+i*.42; P((-2.2+rng.normal(0,.1),-.25,z),(-1.9,1.7+rng.uniform(0,.4),z+rng.normal(0,.1)),rng.uniform(.03,.05),k)
    P((-1.3,.16,.75),(1.35,.18,.8),.19,40); return s,f
def fence(w):
    """Nine metres of dark upright boards at the foot of the cliff, leaning out of line."""
    x,_,z=north['dark timber fence at the cliff foot']['pos']; e=2.; gx,gz=(live(x+e,z)-live(x-e,z)),(live(x,z+e)-live(x,z-e)); g=unit([gx,0,gz]); d=np.array([-g[2],0,g[0]]); near,far=Soup(),Soup(); rng=np.random.default_rng(8); n=58
    for i in range(n):
        q=np.array([x,0,z])+d*((i+.5)/n-.5)*9.; q=seat(q[0],q[2]); lean=-.10+.05*math.sin(i*.35)+rng.normal(0,.02); tw=rng.normal(0,.025); up=unit(g*lean*-1+d*tw+[0,1,0]); h=1.8+rng.normal(0,.05)-(.5 if rng.random()<.06 else 0)
        if rng.random()<.05: continue
        c=rgb('#3E362E')*rng.uniform(.7,1.25); near.put(beam(q+up*h,q-up*.4,.145,.026,g,3,.003,'board','timber',seed=i,crown=False,caps=(True,False),color=lambda P,N,c=c,q=q:mix(c*(1+.2*fbm(P*[5,.5,5],.3,3))[:,None],rgb('#5E6542'),smooth(q[1]+.7,q[1],P[:,1])*.55)))
    for h in (.5,1.45): a=seat(*(np.array([x,0,z])-d*4.5+g*.1)[[0,2]]); b=seat(*(np.array([x,0,z])+d*4.5+g*.1)[[0,2]]); near.put(beam(a+[0,h,0],b+[0,h,0],.05,.1,seg=3,key='board',seed=2)); 
    a=seat(*(np.array([x,0,z])-d*4.5)[[0,2]]); b=seat(*(np.array([x,0,z])+d*4.5)[[0,2]]); v=np.array([a-[0,.3,0],b-[0,.3,0],b+[0,1.8,0]+g*.15,a+[0,1.8,0]+g*.15]); far.put(plate(v,-g,rgb('#4A4036'),'timber',1)); far.put(plate(v,g,rgb('#4A4036'),'timber',1)); w.walk.append(dict(type=2,floor=0,a=tuple(a),b=tuple(b),r=.12,h=1.7)); w.piece('towers','cliff fence',near,far,near_to=(70,30),far_to=(300,120))
def oldbin(seed=5):
    """The yellow bin at tower One: dented, scribbled over, rusty at the foot. Its lid sits a little askew."""
    rng=np.random.default_rng(seed); s=Soup(); ys=np.array([-.1,.03,.10,.12,.15,.24,.34,.42,.45,.55,.65,.72,.75,.79]); rib=np.isin(ys,(.12,.42,.72))*.012; n=28; A=np.linspace(0,2*math.pi,n+1)
    def r(a,y):
        k=.288+np.interp(y,ys,rib)
        for a0,y0,wa,wy,d in ((.9,.52,.34,.13,.055),(3.4,.30,.45,.10,.04),(4.9,.68,.25,.09,.035)): e=(a-a0+math.pi)%(2*math.pi)-math.pi; k=k-d*np.exp(-(e/wa)**2-((y-y0)/wy)**2)
        return k
    def at(u,v,out=0.): a=np.asarray(u)/.29; v=np.asarray(v,float); k=r(a,v)+out; return np.stack([np.cos(a)*k,v,np.sin(a)*k],-1),np.stack([np.cos(a),0*a,np.sin(a)],-1)
    U,V=np.meshgrid(A*.29,ys); P,N=at(U.ravel(),V.ravel()); G=grid(len(ys),n+1); q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if (fn*N[G].sum(1)).sum()>0 else G[:,::-1]; fn=fn if (fn*N[G].sum(1)).sum()>0 else -fn; NN=np.zeros_like(P); np.add.at(NN,G.reshape(-1),np.repeat(np.cross(P[G][:,1]-P[G][:,0],P[G][:,2]-P[G][:,0]),3,0)); NN[::n+1]=NN[n::n+1]=NN[::n+1]+NN[n::n+1]
    C=mix(rgb('#BDA55C')*(1+.12*fbm(P,.3,seed))[:,None],rgb('#7A4A28'),(smooth(.22,.0,P[:,1])*.8+.55*smooth(.15,.6,fbm(P,.16,seed+2))).clip(0,.85)); s.add(P,unit(NN),C,'metal',G,1)
    lid=lambda P,N:mix(rgb('#A08F55')*(1+.12*noise(P,.2,3))[:,None],rgb('#4A3A28'),smooth(.0,.6,noise(P,.15,8))*.6); s.put(dome([(.290,.752),(.306,.762),(.307,.80),(.303,.85),(.291,.91),(.270,.965),(.236,1.02),(.185,1.066),(.12,1.098),(.055,1.113),(.0005,1.117)],28,lid,(-math.pi/2,.50,.835,.985),rgb('#86763F')),turn(0)@np.array([[math.cos(.03),-math.sin(.03),0],[math.sin(.03),math.cos(.03),0],[0,0,1]]))
    for u,v,z,c,wd in ((.10,.44,.40,'#1E1C20',.024),(.62,.26,.34,'#1E1C20',.018),(1.02,.58,.26,'#E4E1D8',.016),(1.32,.42,.36,'#1E1C20',.024),(.30,.22,.16,'#8E2F2E',.014)): s.put(scrawl(lambda a,b:at(a,b,.004),rng,u,v,z,rgb(c),wd))
    for i in range(3): s.put(box((.2+.13*i,.012,-.42+.07*i),(.09,.05,.07),turn(i*1.3),color=rgb(('#B9B4A4','#5E6E78','#8A4A38')[i]),mat='plain'))      # what fell beside it
    f=lathe([(.29,-.1),(.29,.8),(.29,.95),(0,1.12)],7,rgb('#B7963A'),'metal'); return s,f
def build(w):
    for k,name in enumerate(('searchlight tower One','searchlight tower Two')):
        t=north[name]; x,_,z=t['pos']; yaw=-math.radians(t['heading']); m=turn(yaw); base=float(np.mean([live(*(np.array([x,0,z])+m@np.array([a,0,b]))[[0,2]]) for a in (-3,0,3) for b in (-4,0,4)]))-.12; tl=tilt((.012*(1-2*k),1,.008),yaw); print(name,'base %.2f'%base,[round(float(live(*(np.array([x,0,z])+m@np.array([a,0,b]))[[0,2]])),2) for a,b in ((0,-4),(3,0),(-3,0),(0,4))]); wall,s,fw,f=tower(k,31+k); P=(x,base,z)
        a,b,c,d=(Soup().put(q,tl,P) for q in (wall,s,fw,f)); w.piece('towers',name+' wall',a,c,near_to=(130,60),kind='mural'); w.piece('towers',name,b,d,near_to=(130,60))
        e=m@np.array([0,0,1.]); w.walk.append(dict(type=2,floor=2,a=tuple(np.array(P)-e*1.0-[0,1,0]),b=tuple(np.array(P)+e*4-[0,1,0]),r=2.98,h=8.2)); w.walk.append(dict(type=2,floor=2,a=tuple(np.array(P)-e*2.7-[0,1,0]),b=tuple(np.array(P)-e*1-[0,1,0]),r=2.3,h=8.2)); w.walk.append(dict(type=2,floor=2,a=tuple(np.array(P)-e*3.6-[0,1,0]),b=tuple(np.array(P)-e*2.7-[0,1,0]),r=1.3,h=8.2))
        q=north['dome-lid bins']['list'][k]
        if k: w.rows.add(80,seat(*q),turn(yaw+1.),1.,(.95,1.25,1.7))
        else: n9,f9=oldbin(); place(b,d,(n9,f9),yaw+2.2,seat(*q),up=(.05,1,-.03))
        w.walk.append(dict(type=0,a=tuple(seat(*q)),b=(0,float(live(*q))+1.1,0),r=.3))
    x,_,z=north['driftwood shelter']['pos']; n_,f_=Soup(),Soup(); q=seat(x,z,.05); place(n_,f_,shelter(),-math.radians(318),q); w.piece('towers','driftwood shelter',n_,f_,near_to=(75,32),far_to=(400,150)); m=turn(-math.radians(318)); 
    for a,b,r in (((-1.9,0,1.55),(1.9,0,1.55),.25),((-2.05,0,-.9),(-2.05,0,1.4),.15)): w.walk.append(dict(type=2,floor=0,a=tuple(q+m@np.array(a)),b=tuple(q+m@np.array(b)),r=r,h=1.8))
    for a in ((-1.9,0,-1.35),(1.95,0,-1.4),(1.9,0,1.35)): v=q+m@np.array(a); w.walk.append(dict(type=0,a=tuple(v),b=(0,v[1]+1.9,0),r=.09))
    fence(w); x,_,z=north['warning sign on a pole']['pos']; n_,f_=Soup(),Soup(); q=seat(x,z); place(n_,f_,notice(.45,.3,1.75,'#F2F2EE','#C23B32',seed=9),math.pi/2+math.pi,q,up=(-.05,1,.03)); w.piece('towers','warning sign',n_,f_,near_to=(60,28),far_to=(200,80)); w.walk.append(dict(type=0,a=tuple(q),b=(0,q[1]+2,0),r=.08))
