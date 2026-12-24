"""Spanish Banks: benches, tables, bins, fences, the bridge over the creek, the concession, the borders of the car parks."""
from world import *
from lines import N,north
from trail6 import place,notice
from acadia import seaward,facing,railfence,table,bench,border
def bridge():
    """Concrete deck 13 x 8 m along x with timber rails on both sides, stone shoulders."""
    s=Soup(); f=Soup(); c=lambda P,N_:mix(rgb('#A6A299')*(1+.09*fbm(P,1.2,3))[:,None],rgb('#6E6A5E'),.5*smooth(.0,.5,fbm(P,.8,6))+.4*smooth(0,-.9,N_[:,1])); X=np.linspace(-6.5,6.5,14); Z=np.linspace(-4,4,9); V=np.array([(x,.035*(1-(z/4)**2),z) for x in X for z in Z]); G=grid(14,9); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]; NN=np.repeat([[0,1.,0]],len(V),0); s.add(V,NN,c(V,NN),'concrete',G); f.put(box((0,-.2,0),(13,.4,8),color=rgb('#A09C92'),mat='concrete',faces='xXYzZ'))
    for z in (-1,1):
        s.put(box((0,-.22,z*3.98),(13,.44,.04),color=rgb('#96928A'),mat='concrete',faces='Z' if z>0 else 'z')); s.put(box((0,.09,z*3.8),(13,.18,.34),color=rgb('#9C988E'),mat='concrete',faces='xXYzZ',vary=.1)); f.put(box((0,.6,z*3.8),(13,.10,.14),color=rgb('#8E7E68'),mat='timber'))
        for i in range(8): x=-6.2+i*12.4/7; s.put(beam((x,1.16,z*3.8-.07),(x,.1,z*3.8-.07),.14,.14,(0,0,-1),1,.01,'timber','timber',seed=i,crown=False,caps=(True,False)))
        for y,h in ((1.12,.14),(.72,.12),(.42,.12)): s.put(beam((-6.4,y,z*3.70),(6.4,y,z*3.70),.045,h,seg=8,key='board',seed=int(y*10),bevel=.006,bend=.004)); 
        s.put(beam((-6.45,1.20,z*3.78),(6.45,1.20,z*3.78),.24,.05,seg=8,key='board',seed=5,bevel=.006))
    for x in (-1,1): s.put(box((x*6.7,-.9,0),(.4,1.8,8.4),color=rgb('#8B877D'),mat='concrete',faces='xXzZ')); 
    s.put(box((0,-.43,0),(13,.02,7.9),color=rgb('#4A4742'),mat='concrete',faces='y'))
    # The side to the sea: two abutments with the mark of the water, dark between them; the creek comes out below.
    def face(x0,x1,y0,y1,z):
        nx,ny=max(2,int((x1-x0)/.45)),5; V=np.array([(x0+(x1-x0)*i/nx,y0+(y1-y0)*j/ny,z) for i in range(nx+1) for j in range(ny+1)]); G=grid(nx+1,ny+1); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,2].sum()<0 else G[:,::-1]
        C=mix(rgb('#A29E94')*(1+.10*fbm(V,.9,5))[:,None],rgb('#5C5D4C'),.75*smooth(-1.05,-1.45,V[:,1]+.18*noise(V,.5,4))); return s.add(V,(0,0,-1),mix(C,rgb('#6E6A5C'),.5*smooth(.0,.6,noise(V*[1,.12,1],.35,7))),'concrete',G)
    for x0,x1 in ((-6.7,-3.15),(3.15,6.7)):
        face(x0,x1,-1.95,-.40,-3.90); k=1 if x1<0 else -1; s.put(box(((x0+x1)/2,-1.18,-3.55),(x1-x0,1.56,.70),color=rgb('#7E7B70'),mat='concrete',faces='X' if k>0 else 'x'))
    s.put(box((0,-1.2,-3.30),(6.4,1.6,.02),color=rgb('#12130F'),mat='plain',faces='z',vary=0)); f.put(box((0,-1.2,-3.86),(13.2,1.56,.02),color=rgb('#8F8B80'),mat='concrete',faces='z')); f.put(box((0,-1.2,-3.90),(6.3,1.56,.02),color=rgb('#171813'),mat='plain',faces='z')); return s,f
def block(L,D,doors,seed,H=3.6):
    """Concession: low and flat, pale rendered walls, a dark roof with a pale edge, counters open or shuttered. The front looks to -z. Signs carry colours and bars, no words."""
    s=Soup(); f=Soup(); wall=rgb('#CDC9BC'); h1=H-.45
    def side(l):
        n=int(l/.5); X=np.linspace(-l/2,l/2,n+1); Y=np.array([-.5,.0,.18,.45,1.1,2.,h1-.35,h1]); V=np.array([(x,y,0) for x in X for y in Y]); G=grid(n+1,8); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,2].sum()>0 else G[:,::-1]
        C=wall*(1+.06*fbm(V,1.3,seed+int(l)))[:,None]; C=mix(C,rgb('#8A8068'),.62*smooth(.55,.0,V[:,1]+.22*noise(V,.8,seed+5))); C=mix(C,rgb('#83857A'),.5*smooth(.05,.6,noise(V*[1,.08,1],.45,seed+2))*smooth(1.2,h1,V[:,1])); return Soup().add(V,(0,0,1),C,'plain',G)
    for l,yaw,t in ((L,math.pi,(0,0,-D/2)),(L,0,(0,0,D/2)),(D,math.pi/2,(L/2,0,0)),(D,-math.pi/2,(-L/2,0,0))): s.put(side(l),turn(yaw),t)
    s.put(box((0,H-.225,0),(L+1.2,.45,D+1.4),color=rgb('#4B4B48'),mat='plain',faces='xXzZ')); s.put(box((0,h1,0),(L+1.2,.001,D+1.4),color=rgb('#8E8B80'),mat='plain',faces='y')); s.put(box((0,H-.01,0),(L+1.28,.07,D+1.48),color=rgb('#D8D8D2'),mat='metal',faces='xXyzZ')); V=np.array([(x,H+.02,z) for x in np.linspace(-L/2-.6,L/2+.6,9) for z in np.linspace(-D/2-.7,D/2+.7,6)]); G=grid(9,6); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]; s.add(V,(0,1,0),rgb('#4F4F4B')*(1+.18*fbm(V,1.8,seed))[:,None],'grit',G)
    for x,z in ((-L*.2,1.),(L*.28,-.8)): s.put(box((x,H+.35,z),(1.3,.7,1.),color=rgb('#A3A5A2'),mat='metal',faces='xXYzZ'))
    for x,w_,h,y0,c,m,kind in doors:
        z=-D/2-.012; s.put(box((x,y0+h+.05,z-.02),(w_+.2,.1,.08),color=wall*.86,mat='plain')); [s.put(box((x+k*(w_/2+.05),y0+h/2,z-.02),(.1,h,.08),color=wall*.86,mat='plain')) for k in (-1,1)]
        if kind=='open':       # a dark room behind the counter, the shutter rolled up; at night a lamp is left on inside
            s.put(box((x,y0+h/2,z),(w_,h,.02),color=rgb('#17181A'),mat='plain',faces='z',vary=0)); s.put(box((x,y0+h-.13,z-.03),(w_,.26,.05),color=rgb('#A9ACA9'),mat='metal',faces='yYz')); s.put(box((x-.1*w_,y0+h*.47,z-.012),(w_*.62,h*.50,.004),color=rgb('#3B2A16'),mat='lamp',faces='z',vary=0)); [s.put(box((x+w_*(k-.5)*.42,y0+.30,z-.016),(.30,.42+.1*k,.01),color=rgb('#0F1011'),mat='plain',faces='z')) for k in (0,1)]
        else: s.put(box((x,y0+h/2,z),(w_,h,.03),color=rgb(c),mat=m,faces='xXyYz'))
        if w_>1.3:
            if kind!='open': [s.put(box((x,y0+(i+.5)*h/9,z-.02),(w_-.04,.02,.012),color=rgb(c)*.7,mat='metal',faces='yYz')) for i in range(9)]
            s.put(box((x,y0-.04,z-.18),(w_+.3,.07,.40),color=rgb('#A6A299'),mat='concrete'))
        else: s.put(box((x+w_*.36,1.05,z-.03),(.04,.14,.05),color=rgb('#A5A8A8'),mat='metal')); s.put(box((x,y0+h+.42,z-.09),(.30,.16,.16),color=rgb('#3A3B3A'),mat='metal')); s.put(box((x,y0+h+.33,z-.09),(.24,.05,.12),color=rgb('#8A6A3C'),mat='lamp',faces='xXyz',vary=0))
    # A long sign under the roof edge and two boards beside the counters.
    x0=np.mean([d[0] for d in doors if d[1]>1.3]); w_=min(4.6,L*.42); s.put(box((x0,h1-.17,-D/2-.05),(w_,.42,.05),color=rgb('#2F6F7A'),mat='painted',faces='xXyYz')); [s.put(box((x0-w_*.40+k*w_*.135,h1-.17,-D/2-.078),(w_*(.10 if k%3 else .06),.16,.004),color=rgb('#EDE8D6'),mat='painted',faces='z')) for k in range(7)]
    for k,x in enumerate((x0-(2.1 if L<14 else 3.4),x0+3.45)):
        if L<14 and k: continue
        s.put(box((x,1.75,-D/2-.03),(.62,.95,.03),color=rgb('#E4DFCE'),mat='painted',faces='xXyYz')); s.put(box((x,2.08,-D/2-.047),(.54,.2,.003),color=rgb(('#C9603A','#3F7F5A')[k]),mat='painted',faces='z')); [s.put(box((x-.05*(i%2),1.86-.09*i,-D/2-.047),(.42-.06*(i%3),.03,.003),color=rgb('#55534E'),mat='painted',faces='z')) for i in range(6)]
    f.put(box((0,h1/2,0),(L,h1,D),color=wall*.95,mat='plain',faces='xXzZ')); f.put(box((0,H-.2,0),(L+1.2,.45,D+1.4),color=rgb('#55554F'),mat='plain',faces='xXyYzZ')); [f.put(box((x,y0+h/2,-D/2-.02),(w_,h,.02),color=rgb(c) if kind!='open' else rgb('#17181A'),mat=m if kind!='open' else 'plain',faces='z')) for x,w_,h,y0,c,m,kind in doors]; [f.put(box((x-.1*w_,y0+h*.47,-D/2-.05),(w_*.62,h*.5,.004),color=rgb('#3B2A16'),mat='lamp',faces='z')) for x,w_,h,y0,c,m,kind in doors if kind=='open']; f.put(box((x0,h1-.17,-D/2-.05),(w_,.42,.05),color=rgb('#3F757E'),mat='painted',faces='z')); return s,f
def lamppost(h=5.6):
    """A lamp at a car park: grey pole, short arm, flat head that glows at night."""
    s=Soup(); f=Soup(); g=rgb('#7E8280'); s.put(lathe([(.16,-.3),(.16,.05),(.14,.09),(.075,.10),(.07,.9),(.055,h),(0,h+.02)],10,g,'metal')); s.put(pole([(0,h-.12,0),(0,h+.02,.45),(0,h+.05,1.05)],[.035,.032,.03],7,mat='metal',color=lambda P,N:np.repeat(g[None],len(P),0),rough=0)); s.put(box((0,h+.06,1.3),(.30,.11,.60),color=g*.8,mat='metal')); s.put(box((0,h-.015,1.3),(.25,.05,.52),color=rgb('#B08A55'),mat='lamp',faces='xXyzZ',vary=0))
    f.put(box((0,h/2,0),(.12,h,.12),color=g,mat='metal',faces='xXzZ')); f.put(box((0,h+.03,.95),(.26,.16,1.25),color=g*.8,mat='metal')); f.put(box((0,h-.06,1.3),(.30,.10,.56),color=rgb('#B08A55'),mat='lamp',faces='xXyzZ')); return s,f
def stalls(w,sides,seed,blocks=()):
    """White lines of slanted stalls on both long sides of a lot, worn; sides are lines whose left hand looks into the lot. blocks: numbers of stalls with a concrete block."""
    rng=np.random.default_rng(seed); no=0
    for line in sides:
        for a,b in zip(line[:-1],line[1:]):
            u=unit(b-a); L=float(np.hypot(*(b-a))); n=np.array([u[1],-u[0]]); d=unit(n*math.sin(math.radians(60))+u*math.cos(math.radians(60))); k=int((L-6)/2.95)
            for i in range(max(k,0)+1):
                q=a+u*(2.2+i*2.95)+n*.35; Q=[q+d*t for t in np.linspace(0,5,6)]; h=np.array([float(live(*p)) for p in Q]); P0,P1=np.array([Q[0][0],h[0],Q[0][1]]),np.array([Q[-1][0],h[-1],Q[-1][1]]); up=max(0.,float((h-np.linspace(h[0],h[-1],6)).max()))+.014; no+=1
                if up<.05: w.rows.add(97,(P0+P1)/2+[0,up,0],frame((P1-P0)*(1 if rng.random()<.5 else -1)),(1.,1.,rng.uniform(.85,1.1)),rng.uniform(.70,1.05),shadow=False)
                if no in blocks: c=q+u*(1.5+rng.normal(0,.12))+d*rng.uniform(.35,.6); e=np.array([u[0],0,u[1]]); w.rows.add(98,seat(*c,-.005),frame(unit(e+[0,0,rng.normal(0,.05)])),1.,rng.uniform(.85,1.1)); r=seat(*c); w.walk.append(dict(type=1,floor=0,a=tuple(r-e*.85+[0,.07,0]),b=tuple(r+e*.85+[0,.07,0]),r=.09))
def curbs(w,line,seed,gaps=()):
    rng=np.random.default_rng(seed); at=0.
    for a,b in zip(line[:-1],line[1:]):
        L=float(np.hypot(*(b-a))); n=max(1,round(L/3)); 
        for i in range(n):
            s0=at+(i+.5)*L/n
            if any(g0<s0<g1 for g0,g1 in gaps): continue
            P,Q=seat(*(a+(b-a)*i/n)),seat(*(a+(b-a)*(i+1)/n)); w.rows.add(99,(P+Q)/2+[0,rng.normal(0,.006),0],frame(Q-P)@turn(rng.normal(0,.004)),(L/n/3.012,1.,1.),rng.uniform(.82,1.08),shadow=False)
        at+=L
def cabin(size,seed):
    """White box beside the lot: a rented toilet with ribbed walls."""
    x,z,y=size; s=Soup(); f=box((0,y/2,0),(x,y,z),color=rgb('#A9ACAA'),mat='plain',faces='xXYzZ'); n=6; w=rgb('#B4B7B4'); rng=np.random.default_rng(seed); s.put(box((0,.08,0),(x,.16,z),color=rgb('#6A6D6C'),mat='plain')); s.put(box((0,y/2+.02,0),(x-.08,y-.2,z-.08),color=w*.95,mat='plain',seed=seed))
    for a,l,o in ((0,x,z),(math.pi,x,z),(math.pi/2,z,x),(-math.pi/2,z,x)):
        for i in range(n): s.put(box((-l/2+.12+(i+.5)*(l-.24)/n,y/2,o/2-.015),((l-.24)/n*.6,y-.35,.05),color=w,mat='plain',faces='xXyYZ',seed=i),turn(a))
    s.put(box((0,1.05,-z/2-.012),(min(.8,x*.7),1.9,.03),color=rgb('#C7CCCD'),mat='plain',faces='xXyYz')); s.put(box((.26,1.05,-z/2-.04),(.05,.1,.04),color=rgb('#9A3A34'),mat='plain')); s.put(box((0,y-.04,0),(x+.04,.08,z+.04),color=rgb('#EDF0F0'),mat='plain')); s.put(box((0,y+.05,0),(x*.7,.12,z*.7),color=rgb('#EDF0F0'),mat='plain',faces='xXYzZ'))
    # Rain streaks, a green foot and scribble that says nothing.
    p,_,c,_,_,_=s.arrays(); c[:]=mix(c,rgb('#5F6350'),smooth(.55,.05,p[:,1])*.6+.35*smooth(.2,.7,noise(p*[1,.1,1],.22,seed+4)))
    for a,l,o in ((0,x,z),(math.pi/2,z,x),(-math.pi/2,z,x)):
        q=Soup(); at=lambda u,v:(np.stack([np.asarray(u),v,np.full(np.shape(u),o/2+.014)],-1),np.tile([0.,0,1],(len(u),1)))
        for _ in range(2): q.put(scrawl(at,rng,rng.uniform(-l*.4,-l*.1),rng.uniform(.7,1.55),min(.5,l*.27),rgb(('#23232A','#2F5F93','#8E2F2E')[rng.integers(0,3)]),.03))
        s.put(q,turn(a))
    return s,f
def build(w):
    B=N['built']; k=0
    for q in B:
        if q.get('type')=='bench' and q['name']!='bench_marine': k+=1; bench(w,q['pos'][0],q['pos'][2],seed=k)
        if q.get('type')=='picnic table' and q['name'].startswith('table_'): k+=1; d=seaward(q['pos'][0],q['pos'][2]); table(w,q['pos'][0],q['pos'][2],facing(d)+np.random.default_rng(k).normal(0,.25),77,k)
        if q['name']=='dome-lid bins':
            for i,(x,z) in enumerate(q['list'][2:]): w.rows.add(80,seat(x,z),turn(i*2.),1.,rng_tint(i)); w.walk.append(dict(type=0,a=tuple(seat(x,z)),b=(0,float(live(x,z))+1.1,0),r=.3))
    # Seen from above both fences end at the bridge, about 2 m inside its deck; they are led to the ends of its rails.
    fences=[list(l) for l in north['creek fences']['line']]; fences[0][-1:]=[[1690.2,-1287.9],[1695.8,-1287.7]]; fences[1][:2]=[[1709.2,-1280.],[1712.,-1279.9],[1717.,-1281.1]]
    for i,l in enumerate(fences): railfence(w,l,90+i)
    near,far=Soup(),Soup(); q=north['creek bridge']['pos']; d=unit([1708.8-1696.3,0,-1283.4+1284.3]); yaw=-math.atan2(d[2],d[0]); ends=[float(live(q[0]+d[0]*t,q[2]+d[2]*t)) for t in (-6.8,6.8)]; y=max(np.mean(ends),q[1]-.35)+.05; print('bridge',ends,y); P=(q[0],y,q[2]); place(near,far,bridge(),yaw,P); w.piece('spanish','creek bridge',near,far,near_to=(90,40),far_to=(400,200)); m=turn(yaw)
    a,b=np.array(P)+m@np.array([-6.5,.02,0]),np.array(P)+m@np.array([6.5,.02,0]); w.walk.append(dict(type=3,floor=2,a=tuple(a),b=tuple(b),r=3.6)); [w.walk.append(dict(type=2,floor=0,a=tuple(np.array(P)+m@np.array([-6.5,0,z])),b=tuple(np.array(P)+m@np.array([6.5,0,z])),r=.12,h=1.2)) for z in (-3.8,3.8)]
    w.walk.append(dict(type=2,floor=0,a=tuple(np.array(P)+m@np.array([-6.5,-1.95,-3.6])),b=tuple(np.array(P)+m@np.array([6.5,-1.95,-3.6])),r=.25,h=1.4))
    for t,e in ((-1,a),(1,b)): o=np.array([e[0]+t*d[0]*1.6,0,e[2]+t*d[2]*1.6]); o[1]=float(live(o[0],o[2])); w.walk.append(dict(type=3,floor=1,a=tuple(e),b=tuple(o),r=3.6))
    n2,f2=Soup(),Soup()
    for name,doors in (('concession, east block',[(-5.4,2.6,1.4,1.05,'#A9ACA9','plain','open'),(-2.2,2.6,1.4,1.05,'#A9ACA9','plain',''),(1.6,1.,2.1,.02,'#4B5653','plain',''),(5.2,1.,2.1,.02,'#4B5653','plain','')]),('concession, west block',[(3.2,1.,2.1,.02,'#9C3A33','plain',''),(-2.6,1.9,1.2,1.1,'#A9ACA9','plain','open')])):
        q=north[name]; L,D,H=q['size']['length_m'],q['size']['depth_m'],q['size']['height_m']; x,_,z=q['pos']; yaw=-math.radians(q['heading_of_front']-360); y=float(np.max([live(*(np.array([x,0,z])+turn(yaw)@np.array([u,0,v]))[[0,2]]) for u in (-L/2,L/2) for v in (-D/2,D/2)]))-.05; place(n2,f2,block(L,D,doors,int(L),H),yaw,(x,y,z)); e=turn(yaw)@np.array([L/2,0,0]); w.walk.append(dict(type=2,floor=2,a=tuple(np.array([x,y,z])-e),b=tuple(np.array([x,y,z])+e),r=min(5.1,D/2),h=H)); print(name,'y',round(y,2))
    w.piece('spanish','concession',n2,f2,near_to=(130,60),far_to=(790,400)); n3,f3=Soup(),Soup()
    for name,s in (('white utility box',1),('white box at the lot',2)): q=north[name]; sz=q['size']['m']; p=seat(q['pos'][0],q['pos'][2]); place(n3,f3,cabin(sz,s),.1,p); w.walk.append(dict(type=2,floor=2,a=tuple(p-[.3,0,0]),b=tuple(p+[.3,0,0]),r=sz[0]/2,h=2.2))
    w.piece('spanish','white boxes',n3,f3,near_to=(80,36),far_to=(400,200))
    x,_,z=north['beach posts']['pos']; [(w.rows.add(71,seat(x+i*2.6,z-.4*i,.3),tilt((.02,1,.015*(1-2*i)),i*2.),(.85,.86,.85),1.),w.walk.append(dict(type=0,a=tuple(seat(x+i*2.6,z-.4*i)),b=(0,float(live(x+i*2.6,z-.4*i))+4,0),r=.13))) for i in (0,1)]
    Z={q['name']:np.array(q['poly'],float) for q in N['zones'] if 'poly' in q}
    # Logs in front of the cars on the sea side, posts between lawn and lot at the short ends.
    P=Z['extension car park']; border(w,P[[3,4,0]]+[0,-1.],101); border(w,P[[3,2]]+[-1.,0],102,False,True); border(w,P[[0,1]]+[1.,0],103,False,True)
    P=Z['middle car park']; border(w,P[[0,8,7,6,5]]+[0,-1.],104); border(w,P[[5,4]]+[1.,0],105,False,True)
    P=Z['west car park']; border(w,P[[1,0]]+[0,-1.],106); border(w,P[[1,2]]+[-1.,0],107,False,True)
    P=Z['central car park']; border(w,P[[4,5,0]]+[0,-1.],108)
    # Lines and curbs. The lots are long from west to east; a line runs so that the lot lies at its left hand (n = (u_z, -u_x)).
    for name,north_,south,seed,blocks in (('extension car park',(3,4,0),(2,1),201,(3,4,6,45)),('middle car park',(0,8,7,6,5),(1,2,3,4),202,(18,19,21)),('west car park',(1,0),(2,3),203,()),('central car park',(4,5,0),(3,2,1),204,(2,4,5))):
        P=Z[name]; a,b=P[list(north_)],P[list(south)]; mid=P.mean(0); lines=[]
        for l in (a,b):
            u=l[-1]-l[0]; m=mid-l.mean(0); lines.append(l if u[1]*m[0]-u[0]*m[1]>0 else l[::-1])
        stalls(w,lines,seed,blocks); L=float(np.hypot(*np.diff(b,axis=0).T).sum()); curbs(w,b,seed+50,((L*.10,L*.10+7),(L*.86-7,L*.86)))
    n4,f4=Soup(),Soup()
    for x,z,yaw in ((1578.,-1287.2,0.),(2222.,-1165.4,math.pi)): q=seat(x,z); place(n4,f4,lamppost(),yaw,q,up=(.01,1,.008)); w.walk.append(dict(type=0,a=tuple(q),b=(0,q[1]+3,0),r=.12))
    w.piece('spanish','car park lamps',n4,f4,near_to=(110,45),far_to=(790,585))
def rng_tint(i): return ((.8,.8,.8),(.78,1.05,1.7),(.8,.82,.8))[i%3]
