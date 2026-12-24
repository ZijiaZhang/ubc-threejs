"""Trail 6 on Wreck Beach: the stairs, the head of the trail on the road, toilets, containers, signs, poles on the sand."""
from world import *
from lines import west
def drum(seed):
    """Toilet of 2012: a ribbed ring under a flat lid that floats over a dark gap. The door looks to +x."""
    rng=np.random.default_rng(seed); s=Soup(); base=rgb('#D8D4CA')*.77; n=60; a=np.arange(n*2+1)/(n*2)*2*math.pi; door=np.abs((a+math.pi)%(2*math.pi)-math.pi)<.36; r=1.33+np.where(np.arange(n*2+1)%2,.022,0)*~door-np.where(door,.035,0)
    ys=[.14,.34,.8,1.5,2.02]; P=np.concatenate([np.stack([np.cos(a)*r,np.full(len(a),y),np.sin(a)*r],1) for y in ys]); d=np.stack([np.cos(a),0*a,np.sin(a)],1); side=np.where(np.arange(n*2+1)%2,0.,0.); N=np.tile(d,(len(ys),1))
    streak=np.tile(smooth(.1,.7,noise(np.stack([a*7,0*a,0*a],1),1,seed)),len(ys)); g=smooth(.9,.1,P[:,1]); C=mix(base*(1+.05*fbm(P,.5,seed))[:,None],rgb('#8E8A78'),.55*g*(.5+.5*noise(P,.25,seed+1))+.42*streak*smooth(2.05,1.2,P[:,1])*.8); C=mix(C,rgb('#6E7552'),(.6*smooth(.55,.12,P[:,1])*(.4+.6*noise(P,.3,seed+7))+.22*smooth(.2,.75,noise(P,.8,seed+9))).clip(0,.75)); C=C*np.tile(np.where(np.arange(n*2+1)%2,1.03,.86),len(ys))[:,None]
    C=np.where(np.tile(door,len(ys))[:,None],rgb('#5F6B62')*(1+.07*fbm(P,.3,seed+2))[:,None],C); G=grid(len(ys),n*2+1); q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if (fn*N[G].sum(1)).sum()>0 else G[:,::-1]; C=mix(C,rgb('#96653F'),(.5*smooth(.55,.85,noise(np.stack([np.tile(a*9,len(ys)),0*P[:,1],0*P[:,1]],1),1,seed+11))*smooth(1.1,2.0,P[:,1])).clip(0,.45)); s.add(P,N,C,'plain',G,1)
    s.put(lathe([(1.46,-.5),(1.46,.12),(1.40,.15),(1.2,.15)],40,lambda P,N:mix(rgb('#A29E94')*(1+.08*fbm(P,.4,3))[:,None],rgb('#6C6B52'),smooth(.12,-.02,P[:,1])*.6),'concrete'))
    s.put(lathe([(1.24,2.0),(1.24,2.14)],30,rgb('#24241F'),'plain')); lid=lambda P,N:mix(rgb('#CFCBC0')*(1+.05*fbm(P,.6,seed+4))[:,None],rgb('#6A6A4C'),.8*smooth(-.1,.6,noise(P,.45,seed+5))*(N[:,1]>.5))
    s.put(lathe([(1.2,2.13),(1.42,2.13)],36,rgb('#8E8B82'),'metal')); s.put(lathe([(1.42,2.13),(1.44,2.15),(1.44,2.26),(1.42,2.28),(1.0,2.30),(.5,2.32),(0,2.33)],36,lid,'plain',grain=0)); m=turn(rng.uniform(0,3)); s.put(box((0,2.34,0),(2.5,.03,.34),color=rgb('#E6E3DB'),mat='plain',faces='xXYzZ'),m)
    for x,z in ((.42,-.55),): s.put(lathe([(.06,2.3),(.06,3.28)],10,rgb('#26282A'),'plain'),t=(x,0,z)); s.put(lathe([(.06,3.27),(.095,3.30),(.095,3.36),(0,3.39)],10,rgb('#1E2022'),'plain'),t=(x,0,z))
    x=1.315; frame_=rgb('#3B423D')
    for z in (-.47,.47): s.put(box((x-.02,1.07,z),(.07,1.86,.05),color=frame_,mat='metal'))
    s.put(box((x-.0,2.0,0),(.07,.05,.98),color=frame_,mat='metal')); s.put(box((x+.02,1.02,.33),(.05,.16,.03),color=rgb('#9FA3A2'),mat='metal')); s.put(box((x+.012,1.5,-.0),(.012,.2,.2),color=rgb('#2F5F93'),mat='painted',faces='X')); s.put(box((x+.0,.2,0),(.34,.06,.9),color=rgb('#8E8A80'),mat='concrete',faces='xXYzZ'))
    f=Soup(); f.put(lathe([(1.34,-.1),(1.34,2.05)],14,rgb('#C9C5BA'),'plain')); f.put(lathe([(1.44,2.13),(1.44,2.28),(0,2.33)],14,rgb('#CFCBC0'),'plain')); return s,f
def container(L,seed,roof='#D6D2C6',door=True,W=2.44,H=2.6):
    """Shipping container along x, its long side with the service door looks to +z."""
    rng=np.random.default_rng(seed); s=Soup(); base=rgb('#E3DFD3')*.76; rust=rgb('#7A4A2E'); hw,hl=W/2,L/2
    def paint(P,N,k=1.):
        g=smooth(.75,.12,P[:,1]); r=smooth(.35,.75,fbm(P*[1,.45,1],.5,seed+3)+.55*smooth(.4,.16,P[:,1])+.3*smooth(H-.3,H,P[:,1])*0); C=mix(base*k*(1+.05*fbm(P,.8,seed))[:,None],rgb('#8D8974'),.45*g+.18*smooth(0,.8,noise(P*[2.4,.25,2.4],.6,seed+7))); return mix(C,rust,r*.75)
    def corr(length,holes=()):
        """Sheet with trapezoid folds along x, from -length/2: rows of points (x, depth)."""
        out=[]; n=int(round(length/.278)); p=length/n
        for i in range(n): x=-length/2+i*p; out+=[(x,0),(x+p*.26,0),(x+p*.5,-.036),(x+p*.76,-.036)]
        return out+[(length/2,0)]
    ys=[.15,.42,1.0,1.7,H-.09]
    def wall(length,m,t,skip=None):
        q=corr(length); X=np.array([a[0] for a in q]); D=np.array([a[1] for a in q])
        for i in range(len(q)-1):
            if skip and X[i+1]>skip[0]+.01 and X[i]<skip[1]-.01: continue
            nx,nz=-(D[i+1]-D[i]),X[i+1]-X[i]; P=np.array([(X[j],y,D[j]) for y in ys for j in (i,i+1)]); N=np.repeat(unit(np.array([[nx,0,nz]])),len(P),0); C=paint(P,N,1.02 if D[i]==0==D[i+1] else .9 if D[i]!=D[i+1] else .97); G=np.concatenate([[[2*k,2*k+1,2*k+2],[2*k+1,2*k+3,2*k+2]] for k in range(len(ys)-1)]); s.add(P@np.asarray(m).T+t,N@np.asarray(m).T,C,'metal',G,1)
    I=np.eye(3); back=turn(math.pi); dx=(-.2+rng.uniform(-.6,.6))*(L>4); wall(L-.24,I,(0,0,hw-.04),(dx-.56,dx+.56) if door else None); wall(L-.24,back,(0,0,-hw+.04)); wall(W-.24,turn(-math.pi/2)@I,(-hl+.04,0,0))
    rail=base*.93
    for z in (-1,1):
        s.put(box((0,.075,z*(hw-.03)),(L,.15,.06),color=rail*.9,mat='metal',faces='xXyYzZ')); s.put(box((0,H-.045,z*(hw-.03)),(L,.09,.06),color=rail,mat='metal'))
        for x in (-1,1):
            P=box((x*(hl-.07),H/2,z*(hw-.06)),(.14,H,.12),color=rail,mat='metal'); s.put(P)
            for y in (.06,H-.06): s.put(box((x*(hl-.085),y,z*(hw-.08)),(.18,.12,.17),color=rgb('#9B968A'),mat='metal')); s.put(box((x*(hl-.085),y,z*(hw+.006)),(.08,.05,.004),color=rgb('#1A1A18'),mat='plain',faces='Z' if z>0 else 'z'))
    for x in (-1,1):
        for y in (.075,H-.045): s.put(box((x*(hl-.03),y,0),(.06,.12,W-.2),color=rail,mat='metal'))
    # Doors at the +x end with four lock rods.
    for z in (-1,1): s.put(box((hl-.045,H/2,z*(hw/2-.03)),(.05,H-.24,hw-.13),color=base*.96,mat='metal',faces='XzZ',seed=seed))
    for z in (-.85,-.35,.35,.85): s.put(lathe([(.017,.12),(.017,H-.12)],6,rgb('#B9B5AA'),'metal'),t=(hl+.02,0,z)); s.put(box((hl+.035,1.05,z+.1),(.02,.04,.26),color=rgb('#A5A196'),mat='metal')); [s.put(box((hl+.012,y,z),(.05,.07,.09),color=rgb('#8F8B80'),mat='metal')) for y in (.4,1.6,2.2)]
    n=int(L/.30); X=np.linspace(-hl+.05,hl-.05,n*2+1); Yr=H-.02+np.where(np.arange(n*2+1)%2,.0,-.02); P=np.array([(x,y,z) for z in (-hw+.03,0,hw-.03) for x,y in zip(X,Yr)]); G=grid(3,n*2+1); q=P[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]; N=np.repeat([[0,1.,0]],len(P),0); C=mix(rgb(roof)*(1+.06*fbm(P,.7,seed))[:,None],rgb('#6B5A3C'),.6*smooth(.05,.6,fbm(P,.55,seed+9))); s.add(P,N,C,'metal',G,2)
    if door:
        z=hw-.05; s.put(box((dx,1.12,z-.02),(.96,2.0,.05),color=rgb('#C9C6BC'),mat='metal',faces='xXyYZ',seed=seed))
        for x in (-.53,.53): s.put(box((dx+x,1.15,z+.01),(.07,2.12,.1),color=base*.86,mat='metal'))
        s.put(box((dx,2.24,z+.01),(1.13,.07,.1),color=base*.86,mat='metal')); s.put(box((dx+.36,1.08,z+.03),(.03,.15,.06),color=rgb('#6D7070'),mat='metal')); s.put(box((dx,1.75,z+.008),(.32,.22,.006),color=rgb('#DDE3E4'),mat='painted',faces='Z')); s.put(box((dx,.06,z+.30),(1.05,.12,.6),color=rgb('#8B8478'),mat='timber'))
        if L>4:
            for k in range(6): s.put(box((dx+1.35,1.72+.045*k,z+.03),(.5,.03,.05),m=np.array([[1,0,0],[0,.8,-.6],[0,.6,.8]]),color=base*.8,mat='metal'))
    # Scribble up to 1.8 m on the long sides and the end.
    for sg in (-1,1):
        at=lambda u,v,sg=sg:(np.stack([np.asarray(u)*sg,v,np.full(np.shape(u),sg*(hw-.034))],-1),np.tile([0.,0,sg],(len(u),1)))
        for _ in range(int(L*.8)): s.put(scrawl(at,rng,rng.uniform(-hl+.3,hl-1.6),rng.uniform(.6,1.6),rng.uniform(.35,.85),rgb(('#23232A','#23232A','#2F5F93','#A33A34','#5B3F7A','#E8E6DF')[rng.integers(0,6)]),rng.uniform(.02,.05)))
    f=box((0,H/2,0),(L,H,W),color=base*.92,mat='metal',faces='xXYzZ',seed=seed); return s,f
def post(h,size=.09,color='#7A6C58'): return beam((0,h,-size/2),(0,-.5,-size/2),size,size,(0,0,-1),2,.006,'timber','timber',seed=int(h*10),chip=.004,crown=False,caps=(True,False),color=lambda P,N:rgb(color)*(1+.14*fbm(P*[4,.6,4],.3,2))[:,None])
def notice(w,h,y,color,head,mat='painted',posts=1,seed=1):
    """A board on one or two posts. Coloured blocks and thin lines stand for the print: nothing to read."""
    s=Soup(); rng=np.random.default_rng(seed); xs=[0] if posts==1 else [-w/2+.06,w/2-.06]
    for x in xs: s.put(post(y+h/2+.06),t=(x,0,-.055))
    s.put(box((0,y,0),(w,h,.02),color=rgb(color),mat=mat)); s.put(box((0,y+h/2-.09*h/.45,.011),(w*.94,.13*h/.45,.004),color=rgb(head),mat=mat,faces='Z')); v=y+h/2-.22*h/.45
    while v>y-h/2+.05: l=rng.uniform(.45,.86)*w; s.put(box((-w*.44+l/2,v,.0112),(l,.012,.003),color=rgb('#4C4A48'),mat=mat,faces='Z')); v-=.034
    f=box((0,y,0),(w,h,.02),color=rgb(color),mat=mat,faces='zZ'); f.put(box((0,y/2,-.05),(.09,y,.09),color=rgb('#7A6C58'),mat='timber',faces='xXzZ')) if posts==1 else None; return s,f
def tent():
    """Blue tarpaulin over four crooked poles, sagging between them."""
    s=Soup(); n=9; m=7; U,V=np.meshgrid(np.linspace(-1,1,n),np.linspace(-1,1,m),indexing='ij'); h=2.25-.35*np.abs(V)**1.5-.16*(1-U**2)*(1-.3*np.abs(V))-.10*(np.abs(U)**6)+.03*np.sin(U*9+V*5); P=np.stack([U*2.05,h,V*1.55],-1); 
    dU=np.gradient(P,axis=0);dV=np.gradient(P,axis=1); N=unit(np.cross(dV,dU)); N=np.where(N[...,1:2]<0,-N,N); C=rgb('#4F86B8')*(1+.10*fbm(P.reshape(-1,3),.6,3)+.10*(np.abs(U).ravel()>.9))[:,None]; G=grid(n,m); q=P.reshape(-1,3)[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]
    s.add(P.reshape(-1,3),N.reshape(-1,3),C,'canvas',G,0); s.add(P.reshape(-1,3)-N.reshape(-1,3)*.006,-N.reshape(-1,3),C*.62,'canvas',G[:,::-1],0)
    for x in (-2,2):
        for z in (-1.5,1.5): s.put(pole([(x*1.04,-.4,z*1.05),(x*1.0,.8,z*1.02),(x*.99,1.85,z*.99)],[.035,.03,.024],7,'rail',seed=int(x*3+z*5)))
        s.put(pole([(x,2.17,-.1),(x*.98,2.2,.1)],.02,5,'rail',seed=2)); 
        for z in (-1.5,1.5): s.put(pole([(x,1.86,z),(x*1.55,.0,z*1.5)],.006,3,mat='rope',color=lambda P,N:np.repeat(rgb('#D8C9A0')[None],len(P),0),caps=(False,False)))
    s.put(box((.4,.22,-.5),(1.5,.44,.6),color=rgb('#8E7A5C'),mat='timber')); s.put(box((-1.1,.17,.2),(.6,.34,.4),color=rgb('#C8D4D8'),mat='plain')); s.put(box((-1.1,.36,.2),(.62,.05,.42),color=rgb('#A33A34'),mat='plain'))
    f=Soup(); q=np.array([(-2,1.85,-1.5),(2,1.85,-1.5),(2,2.2,0),(-2,2.2,0),(2,1.85,1.5),(-2,1.85,1.5)]); f.put(plate(q[[0,1,2,3]],(0,1,-.2),rgb('#4F86B8'),'canvas')); f.put(plate(q[[3,2,4,5]],(0,1,.2),rgb('#4F86B8'),'canvas')); return s,f
def mapboard():
    """Map board under a small shingled roof."""
    s=Soup(); 
    for x in (-1.05,1.05): s.put(post(2.05,.14,'#6B5B47'),t=(x,0,0))
    s.put(box((0,1.45,0),(1.96,1.12,.05),color=rgb('#6B5B47'),mat='timber')); s.put(box((0,1.44,.03),(1.8,.96,.01),color=rgb('#DAD8C6'),mat='painted',faces='Z')); s.put(box((0,1.84,.037),(1.8,.16,.004),color=rgb('#8FB8AC'),mat='painted',faces='Z'))
    rng=np.random.default_rng(4)
    for c,x,y,w,h in (('#A9BE8E',-.42,1.42,.78,.62),('#9CC0CC',-.72,1.5,.18,.46),('#6F8E62',-.36,1.36,.36,.3),('#C9B98E',.45,1.55,.7,.3),('#E9E6DA',.45,1.2,.7,.34)): s.put(box((x,y,.0365+.0006*rng.integers(0,3)),(w,h,.002),color=rgb(c),mat='painted',faces='Z'))
    for k in range(6): s.put(box((.45,1.31-.045*k,.0385),(.6*rng.uniform(.6,1),.012,.002),color=rgb('#55534E'),mat='painted',faces='Z'))
    for sg in (-1,1):
        a=math.radians(28); m=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)*sg],[0,math.sin(a)*sg,math.cos(a)]])
        for k in range(3): r=.12+.2*k; s.put(box((0,2.36-r*math.sin(a)+.012*(3-k)*0+.006,sg*r*math.cos(a)),(2.6,.03,.24),m=m,color=rgb('#7A6A55')*(.9+.08*k),mat='timber',seed=k+5))
        s.put(box((sg*1.22,2.2,0),(.05,.10,.86),color=rgb('#6B5B47'),mat='timber',grain=2))
    f=box((0,1.45,0),(1.96,1.12,.05),color=rgb('#C9C8B4'),mat='painted',faces='zZ'); f.put(box((0,2.27,0),(2.6,.16,.9),color=rgb('#7A6A55'),mat='timber',faces='xXYzZ')); [f.put(box((x,1,0),(.14,2,.14),color=rgb('#6B5B47'),mat='timber',faces='xXzZ')) for x in (-1.05,1.05)]; return s,f
def screen(sides=((0,0,3.0,0),(1.5,-1.1,2.2,1),(-1.5,-1.1,2.2,1)),h=2.4,color='#8D8981'):
    """Board screen: upright weathered boards with gaps, each a little out of line."""
    s=Soup(); f=Soup(); rng=np.random.default_rng(6)
    for x,z,L,t in sides:
        n=int(L/.148); m=np.eye(3) if t==0 else turn(math.pi/2)
        for i in range(n):
            u=-L/2+(i+.5)*L/n; g=rng.uniform(.82,1.14); y=h+rng.normal(0,.012); q=beam((0,y,0),(0,-.1,0),.136,.022,(0,0,1),2,.003,'board','timber',seed=i,crown=False,bottom=True,caps=(True,False),color=lambda P,N,g=g,i=i:mix(rgb(color)*g*(1+.12*fbm(P*[5,.4,5],.3,i))[:,None],rgb('#55573F'),smooth(.5,0,P[:,1])*.5)); s.put(q,m,np.array([x,0,z])+m@np.array([u,0,rng.normal(0,.003)]))
        for y in (.45,1.95): s.put(box((x,y,z),(L,.09,.05),m=m,color=rgb(color)*.8,mat='timber'),t=m@np.array([0,0,-.04]))
        f.put(box((0,h/2,0),(L,h,.03),color=rgb(color)*.95,mat='timber',faces='zZY',grain=1),m,(x,0,z))
    return s,f
def place(near,far,pair,yaw,p,scale=1.,up=(0,1,0)):
    m=tilt(up,yaw)*scale; near.put(pair[0],m,p); far.put(pair[1],m,p)
def logstairs(w,a,b,width,steps,seed):
    """Steps of logs up a sandy bank from a (below) to b (above), points on the ground."""
    rng=np.random.default_rng(seed); a,b=np.asarray(a,float),np.asarray(b,float); d=unit((b-a)*[1,0,1]); side=np.cross((0,1,0),d); m=np.stack([side,(0,1,0),np.cross(side,(0,1,0))],1)
    for i in range(steps):
        t=(i+.5)/steps; p=a+(b-a)*t; y=a[1]+(b[1]-a[1])*(i+1)/steps; k=rng.uniform(.78,.95); yaw=rng.normal(0,.03); L=width*rng.uniform(1.,1.18); w.rows.add(73,(p[0]+side[0]*rng.normal(0,.05),y-.135*k,p[2]+side[2]*rng.normal(0,.05)),m@turn(yaw),(L/4,k,k),rng.uniform(.85,1.12))
    w.walk.append(dict(type=3,floor=0,a=tuple(a+[0,.02,0]),b=tuple(b+[0,.05,0]),r=width/2))
def build(w):
    c=Course('trail6',json.load(open(SCR+'/stairs.json'))['trail6']); L=c.length; near,far=Soup(),Soup()
    from stairs_north import lower
    low=lower(c)
    def sides(s):
        # Both sides on the steep flights in the middle and at the end; elsewhere a rail where it falls away and a board against the bank.
        if s<12 or 60<s<126 or s>150: return 'rail','rail'
        i=min(len(c.s)-1,int(round(s/.25))); return ('rail','board') if low[0][i]>=low[1][i] else ('board','rail')
    stair(c,w.rows,w.walk,near,far,seed=6,sides=sides,gap=[(0,5.4),(L-1.0,L+1)])
    from scipy.spatial import cKDTree
    tree=cKDTree(np.stack([c.x,c.z],1)); key=lambda q:c.s[tree.query(q[:,[0,2]])[1]]//62
    w.split('trail6','stairs',near,far,key,lift=.30)
    # ---- the clearing with the toilets
    near,far=Soup(),Soup(); T=west['toilets']; beach=np.array([-1,0,.12])
    for i,d in enumerate(T['drums']):
        x,z=d['at']; y=float(np.min([live(x+u,z+v) for u in (-1.2,1.2) for v in (-1.2,1.2)])); yaw=[math.pi*.97,-.5,math.pi*1.03,.35][i]; place(near,far,drum(i+3),yaw,(x,y,z)); w.walk.append(dict(type=2,floor=2,a=(x-.35,y,z),b=(x+.35,y,z),r=1.22,h=2.4))
    p0,p1=(np.array(q) for q in T['containers']['line']); d=unit(p1-p0); at=0.
    for i,(len_,roof) in enumerate(((3.0,'#5B5B58'),(6.1,'#D6D2C6'),(6.1,'#CBC7BA'))):
        q=p0+d*(at+len_/2-.2); at+=len_+.12; y=float(np.min([live(*(q+d*u)) for u in (-len_/2,0,len_/2)]))+.02; m=np.stack([[d[0],0,d[1]],[0,1,0],np.cross([d[0],0,d[1]],[0,1,0])],1)
        if m[0,2]>0: m=m@np.diag([-1,1,-1])
        n_,f_=container(len_,i+4,roof); near.put(n_,m,(q[0],y,q[1])); far.put(f_,m,(q[0],y,q[1])); e=d*(len_/2); w.walk.append(dict(type=2,floor=2,a=(q[0]-e[0],y,q[1]-e[1]),b=(q[0]+e[0],y,q[1]+e[1]),r=1.22,h=2.6))
        for sx in (-1,1):
            for sz in (-1,1): v=np.array([q[0],0,q[1]])+m@np.array([sx*(len_/2-.3),0,sz*.95]); near.put(box((v[0],y-.15,v[2]),(.4,.34,.3),color=rgb('#7E7566'),mat='timber'))
    logstairs(w,seat(-582.4,466.4),seat(-576.4,467.2),1.6,7,3); logstairs(w,seat(-582.0,473.8),seat(-575.6,473.2),2.0,7,5)
    rng=np.random.default_rng(9)
    def edge(points,sink=.05,k=(.7,1.),floor=True):
        for (x0,z0),(x1,z1) in zip(points[:-1],points[1:]):
            n=max(1,int(round(math.hypot(x1-x0,z1-z0)/3.8)))
            for i in range(n):
                a=seat(x0+(x1-x0)*i/n,z0+(z1-z0)*i/n); b=seat(x0+(x1-x0)*(i+1)/n,z0+(z1-z0)*(i+1)/n); q=rng.uniform(*k); r=.16*q; a[1]+=r-sink; b[1]+=r-sink; Lg=np.linalg.norm(b-a); m=frame(b-a)@np.array([[1,0,0],[0,math.cos(v:=rng.uniform(0,6.3)),-math.sin(v)],[0,math.sin(v),math.cos(v)]]); w.rows.add(73,(a+b)/2,m,(Lg*rng.uniform(.93,1.0)/4,q,q),rng.uniform(.8,1.12)); w.walk.append(dict(type=1,floor=0,a=tuple(a),b=tuple(b),r=r))
    edge([(-578.2,454),(-577.0,461.5),(-576.6,465.2)]); edge([(-576.0,468.8),(-575.6,471.6)]); edge([(-575.4,475.2),(-576.0,479.5),(-573.0,483.5),(-568.5,485.0)])
    # A log to sit on beside the foot of the stairs, sawn rounds, notice, tent.
    # The log to sit on: sawn off, grey, two metres and a half, a hand's breadth of it in the sand, so that no light falls through under it.
    e=c.at(L-3.); a_,b_=(seat(-567.4+s_*1.27*math.cos(.35),512.6-s_*1.27*math.sin(.35)) for s_ in(-1,1)); m_=(a_+b_)/2; m_[1]=min(m_[1],float(live(m_[0],m_[2])))
    near.put(pole([a_+[0,.115,0],(a_+m_)/2+[0,.118,.012],m_+[0,.122,.018],(b_+m_)/2+[0,.118,.010],b_+[0,.110,0]],[.222,.216,.212,.205,.196],22,'log',seed=4,rough=.045,split=.018))
    far.put(pole([a_+[0,.115,0],b_+[0,.11,0]],[.22,.197],7,'log',seed=4,rough=0)); w.walk.append(dict(type=2,floor=0,a=tuple(a_),b=tuple(b_),r=.21,h=.33))
    for i,(x,z) in enumerate(west['seats']['at']): w.rows.add(75,seat(x,z,.03),tilt((rng.normal(0,.03),1,rng.normal(0,.03)),i*2.),rng.uniform(.9,1.05),(.95,1.08,1.)[i]); q=seat(x,z); w.walk.append(dict(type=2,floor=0,a=tuple(q-[.12,0,0]),b=tuple(q+[.12,0,0]),r=.36,h=.42))
    q=seat(-566.0,505.0); place(near,far,notice(.62,.46,1.62,'#EDEBE0','#3D6B52',seed=2),-math.pi/2+.25,q,up=(.03,1,.02)); w.walk.append(dict(type=0,a=tuple(q),b=tuple(q+[0,2,0]),r=.08))
    q=seat(-655,300); place(near2:=Soup(),far2:=Soup(),notice(.6,.8,1.5,'#4E2F3D','#D8B23C',seed=5),-math.pi/2,q,up=(-.05,1,.02)); w.piece('trail6','rule sign',near2,far2,near_to=(60,28),far_to=(200,80)); w.walk.append(dict(type=0,a=tuple(q),b=tuple(q+[0,2,0]),r=.08))
    q=seat(-558,541); n3,f3=Soup(),Soup(); place(n3,f3,tent(),.3,q); w.piece('trail6','tent',n3,f3,near_to=(90,40),far_to=(500,300))
    w.walk.append(dict(type=2,floor=0,a=tuple(q+turn(.3)@[-.3,0,-.5]),b=tuple(q+turn(.3)@[1.1,0,-.5]),r=.3,h=.44)); [w.walk.append(dict(type=0,a=tuple(q+turn(.3)@[x,0,z]),b=tuple(q+turn(.3)@[x,0,z]+[0,2,0]),r=.05)) for x in (-2,2) for z in (-1.5,1.5)]
    w.piece('trail6','clearing',near,far,near_to=(110,34))
    # ---- standing poles: the crowd of the 3D view and the last ones of 2017
    P=[]; k=0; rng=np.random.default_rng(17)
    while len(P)<35 and k<9000:
        k+=1; x,z=rng.uniform(-566,-549),rng.uniform(521,565)
        if any(math.hypot(x-a,z-b)<2.9 for a,b in P) or live(x,z)>2.75 or math.hypot(x+558,z-541)<4: continue
        P.append((x,z))
    hs=[rng.uniform(4,6.5) for _ in P]
    for x,z,h in [(*p,h) for p,h in zip(P,hs)]+[(q['at'][0],q['at'][1],q['height']) for q in west['poles']['positions_2017']]:
        q=seat(x,z,.25); th=rng.uniform(.8,1.25); lean=np.radians(rng.uniform(1,4)); a=rng.uniform(0,6.3); up=(math.sin(lean)*math.cos(a),math.cos(lean),math.sin(lean)*math.sin(a)); g=rng.uniform(.82,1.15); w.rows.add(71 if rng.random()<.6 else 72,q,tilt(up,rng.uniform(0,6.3)),(th,(h+.25)/5,th),tuple(g*np.array([(1,.985,.96),(.90,.83,.74),(.74,.66,.57),(.95,.93,.90)][int(rng.integers(4))]))); w.walk.append(dict(type=0,a=tuple(q),b=(0,q[1]+h,0),r=.16*th))
    print('poles',len(P))
    head(w,c)
def head(w,c):
    """The start of the trail beside the road."""
    near,far=Soup(),Soup(); rng=np.random.default_rng(23); top=c.at(0.); d=c.dir(0.); r=np.array([-d[2],0,d[0]])       # d goes down, r to its right
    def loc(a,b): return seat(*(top+d*a+r*b)[[0,2]])
    yaw=math.atan2(-d[0],-d[2])        # one who walks down looks along d; boards look back to the road
    face=yaw                           # +z of a board towards -d
    def rail(p,q):
        n=max(1,int(round(np.linalg.norm(q-p)/3.2))); T=[p+(q-p)*i/n for i in range(n+1)]; T=[seat(t[0],t[2]) for t in T]
        for t in T: w.rows.add(68,t,tilt((rng.normal(0,.02),1,rng.normal(0,.02)),rng.uniform(0,6)),(1.15,1.05,1.15),rng.uniform(.95,1.2))
        for a,b in zip(T[:-1],T[1:]):
            for h,k in ((1.0,1.),(.55,.85)): m=frame(b-a); L=np.linalg.norm(b-a); w.rows.add(66,(a+b)/2+[0,h,0],m,((L+.12)/3.4,k,k),(1.18*rng.uniform(.9,1.05),)*3)
            w.walk.append(dict(type=2,floor=0,a=tuple(a),b=tuple(b),r=.07,h=1.05))
    # Everything stands on the trodden yard behind the pavement (a from .6 to 5.2), nothing on the road; the fence runs along its back.
    rail(loc(5.3,1.25),loc(5.2,12.2)); rail(loc(5.3,-1.25),loc(5.2,-11.6))
    def put(pair,a,b,turn_=0.,block=None):
        q=loc(a,b); place(near,far,pair,face+turn_,q)
        if block: m=turn(face+turn_); e=m@np.array([block[0],0,0]); w.walk.append(dict(type=2,floor=0,a=tuple(q-e),b=tuple(q+e),r=block[1],h=block[2]))
        return q
    put(mapboard(),2.4,5.6,.12,(1.15,.12,2.1)); 
    # The notice board, 1.5 x 1 m on two posts: a coloured field like a plan, a photograph-like block, bars for lines. Beside it the marker post of the trail.
    nb,fb=notice(1.5,1.0,1.5,'#ECEBE4','#3F6E5C',posts=2,seed=8); nb=Soup(); [nb.put(post(2.12,.12,'#6B5B47'),t=(x,0,-.06)) for x in (-.70,.70)]; nb.put(box((0,1.5,0),(1.5,1.0,.03),color=rgb('#E6E3D6'),mat='painted')); nb.put(box((0,2.02,.0),(1.62,.05,.12),color=rgb('#6B5B47'),mat='timber')); nb.put(box((0,.985,.0),(1.62,.04,.08),color=rgb('#6B5B47'),mat='timber')); r8=np.random.default_rng(8)
    for col,x,y,w_,h in (('#3F6E5C',0,1.90,1.44,.12),('#A9BE8E',-.36,1.45,.66,.70),('#8FB5C4',-.57,1.55,.20,.44),('#D8CBA0',-.44,1.50,.07,.56),('#6F8E62',-.18,1.30,.24,.28),('#7C93A6',.36,1.62,.62,.32),('#5C6F4B',.36,1.52,.62,.10)): nb.put(box((x,y,.0165+.0008*r8.integers(0,4)),(w_,h,.002),color=rgb(col),mat='painted',faces='Z'))
    for i in range(8): l=r8.uniform(.35,.60); nb.put(box((.05+l/2,1.40-.045*i,.0175),(l,.014,.002),color=rgb('#4C4A48'),mat='painted',faces='Z'))
    q=loc(2.3,-3.3); place(near,far,(nb,fb),face-.12,q); e=turn(face-.12)@np.array([.72,0,0]); w.walk.append(dict(type=2,floor=0,a=tuple(q-e),b=tuple(q+e),r=.07,h=2.)); print('notice board',q.round(2),'top',top.round(2),'d',d.round(2),'beside the way',round(float((q-top)@r),2),'along',round(float((q-top)@d),2),[loc(*k).round(1).tolist() for k in ((-3.2,3.6),(-2.6,-3.4),(-3.5,-8.2))])
    pn,pf=Soup(),Soup(); pn.put(post(1.35,.16,'#75644E')); pn.put(box((0,1.12,.083),(.13,.28,.012),color=rgb('#2F5F4A'),mat='painted')); pn.put(box((0,1.16,.0905),(.05,.09,.002),color=rgb('#E9D9A0'),mat='painted',faces='Z')); pn.put(box((0,.93,.083),(.13,.05,.01),color=rgb('#D9B23C'),mat='painted')); pf.put(box((0,.67,0),(.16,1.35,.16),color=rgb('#75644E'),mat='timber',faces='xXYzZ')); put((pn,pf),1.0,1.45,0.,(.02,.1,1.3))
    put(screen(),4.5,-8.4,.05,(1.5,.1,2.4)); put(notice(.45,.6,1.7,'#EDEBE0','#8B3A32',seed=11),1.0,-1.6,.1,(.03,.06,2)); put(notice(.4,.4,1.9,'#F0EEE4','#3D6B52',seed=12),1.1,7.4,-.1,(.03,.06,2))
    for i in range(6):
        q=loc(1.9,7.9+i*.86); w.rows.add(81,q,turn(face+rng.normal(0,.03)+math.pi),1.,rng.uniform(.9,1.1)); 
    a,b=loc(1.9,7.8),loc(1.9,12.3); w.walk.append(dict(type=2,floor=2,a=tuple(a),b=tuple(b),r=.38,h=1.1))
    for i in range(8): w.rows.add(83,loc(2.1,-5.2-i*.85),turn(face+math.pi/2+rng.normal(0,.03)),1.,rng.uniform(.9,1.1))
    a,b=loc(2.1,-5.0),loc(2.1,-11.3); w.walk.append(dict(type=2,floor=2,a=tuple(a),b=tuple(b),r=.35,h=.8))
    # The A-board.
    s=Soup()
    for sg in (-1,1): m=np.array([[1,0,0],[0,math.cos(.2),math.sin(.2)*sg],[0,-math.sin(.2)*sg,math.cos(.2)]]); s.put(box((0,.5,0),(.62,1.0,.02),color=rgb('#D9D5C8'),mat='painted'),m,(0,0,sg*.21)); s.put(box((0,.62,sg*.012),(.5,.3,.004),color=rgb('#C96F35'),mat='painted',faces='Z' if sg>0 else 'z'),m,(0,0,sg*.21))
    put((s,box((0,.5,0),(.62,1.,.3),color=rgb('#D9D5C8'),mat='painted',faces='xXzZ')),.95,2.9,.25,(.3,.2,1.))
    w.piece('trail6','trailhead',near,far,near_to=(85,40),far_to=(300,150))
