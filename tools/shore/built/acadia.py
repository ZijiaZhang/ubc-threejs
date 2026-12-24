"""Acadia: the stairs to the beach, fences, tables, the two huts, the sign, the log steps and the anchor of the viewpoint."""
from world import *
from lines import N,north
from trail6 import notice,place,post
def seaward(x,z,far=90):
    """Direction to the nearest water line, as a unit vector on the map."""
    best=None
    for a in np.linspace(0,2*math.pi,48,False):
        d=np.array([math.cos(a),math.sin(a)]); r=np.arange(4,far,3.); h=live(x+d[0]*r,z+d[1]*r); i=np.flatnonzero(h<.3)
        if len(i) and (best is None or r[i[0]]<best[0]): best=(r[i[0]],d)
    return best[1] if best else np.array([0.,-1.])
def facing(d): return math.atan2(-d[0],-d[1])          # turn() that lets -z look along d
def railfence(w,line,seed=1,part=84,step=2.4,skip=(),course=None):
    """Split-rail bays along a line; each bay follows the ground."""
    rng=np.random.default_rng(seed); line=np.asarray(line,float)
    for a,b in zip(line[:-1],line[1:]):
        L=np.hypot(*(b-a)); n=max(1,int(round(L/step)))
        for i in range(n):
            p,q=a+(b-a)*i/n,a+(b-a)*(i+1)/n
            if any(math.hypot(*((p+q)/2-np.array(s[:2])))<s[2] for s in skip): continue
            if course is not None and min(float(np.hypot(course.x-u[0],course.z-u[1]).min()) for u in (p,(p+q)/2,q))<course.half+.45: continue       # the rails of the stairs take over there
            P,Q=seat(*p),seat(*q); d=Q-P; Lm=np.linalg.norm(d); f=unit(d*[1,0,1]); m=np.stack([d/Lm*(Lm/step),(0,1,0),np.cross(f,(0,1,0))],1); s=np.linalg.norm(m,axis=0); r=m/s
            # Rails follow the slope, posts stay plumb: a shear is not possible in a row, so steep bays lean a little.
            u=unit(d); r=np.stack([u,np.cross(np.cross(f,(0,1,0)),u),np.cross(f,(0,1,0))],1); 
            if np.linalg.det(r)<0: r[:,2]*=-1
            w.rows.add(part,(P+Q)/2+[0,rng.normal(0,.015),0],r@turn(rng.normal(0,.008)),(Lm/step,rng.uniform(.94,1.04),1.),rng.uniform(.84,1.14)); w.walk.append(dict(type=2,floor=0,a=tuple(P),b=tuple(Q),r=.07,h=.95))
        if course is None or float(np.hypot(course.x-b[0],course.z-b[1]).min())>course.half+.45: w.rows.add(85,seat(*b,.05),turn(rng.uniform(0,3)),(.6,1.32,.6),rng.uniform(.9,1.15))
def table(w,x,z,yaw,pad,seed=0):
    """Table and pad follow the lie of the ground."""
    e=1.; n=unit([live(x-e,z)-live(x+e,z),2*e,live(x,z-e)-live(x,z+e)]); q=seat(x,z); y=float(max(live(x+a,z+b) for a in (-1.1,0,1.1) for b in (-.9,0,.9)))-.02; q[1]=y; r=np.random.default_rng(seed); m=turn(yaw); w.rows.add(pad,q+[0,0,0],tilt((n[0]*.3,1,n[2]*.3),yaw),1.,r.uniform(.88,1.1),shadow=False); w.rows.add(100,seat(x,z,-.022)+[r.normal(0,.2),0,r.normal(0,.2)],tilt(n,yaw+r.normal(0,.3)),(r.uniform(1.05,1.3),1,r.uniform(1.15,1.4)),r.uniform(.85,1.12),shadow=False); w.rows.add(76,q+[0,.05,0],tilt((n[0]*.3+r.normal(0,.006),1,n[2]*.3),yaw+r.normal(0,.05)),1.,r.uniform(.78,1.18)); a=m@np.array([.95,0,0]); w.walk.append(dict(type=2,floor=0,a=tuple(q-a),b=tuple(q+a),r=.76,h=.8))
def bench(w,x,z,d=None,seed=0):
    d=seaward(x,z) if d is None else d; yaw=facing(d); q=seat(x,z); q[1]=max(q[1],float(live(x+d[1]*.8,z-d[0]*.8)),float(live(x-d[1]*.8,z+d[0]*.8)))-.02; r=np.random.default_rng(seed+77); m=turn(yaw); w.rows.add(78,q,m,(.88,1,.62),r.uniform(.9,1.1),shadow=False); w.rows.add(79,q+[0,.05,0],m,1.,r.uniform(.82,1.12)); a=m@np.array([.88,0,0]); w.walk.append(dict(type=2,floor=0,a=tuple(q-a),b=tuple(q+a),r=.26,h=.88))
def hut(seed):
    """Pit toilet: pale board walls on a slab, shallow roof, a vent stack. The door looks to -z."""
    s=Soup(); wall=rgb('#C9C8C0'); W,D,H=2.2,2.4,2.45; rng=np.random.default_rng(seed); s.put(box((0,-.1,-.15),(W+.3,.4,D+.6),color=rgb('#A09C92'),mat='concrete',seed=seed))
    def side(L,m,t,gap=None):
        n=int(round(L/.2))
        for i in range(n):
            x=-L/2+(i+.5)*L/n
            if gap and gap[0]<x<gap[1]: s.put(box((x,2.32,0),(L/n-.008,.30,.03),color=wall*rng.uniform(.93,1.03),mat='plain',faces='xXyYZ'),m,t); continue
            for y0,y1 in ((.1,.75),(.75,H)): 
                g=rng.uniform(.94,1.03) if y0<.5 else g; q=box((x,(y0+y1)/2,0),(L/n-.008,y1-y0,.03),color=wall*g,mat='plain',faces='xXyYZ',seed=i); p,n_,c,k,u,f=q.arrays(); c[:]=mix(c,rgb('#77765F'),smooth(.6,.1,p[:,1])*.55); s.put(q,m,t)
    side(W,turn(math.pi),(0,0,-D/2),(-.62,.62)); side(W,np.eye(3),(0,0,D/2)); side(D,turn(math.pi/2),(W/2,0,0)); side(D,turn(-math.pi/2),(-W/2,0,0))
    s.put(box((0,H/2,0),(W-.03,H-.1,D-.03),color=rgb('#4B4A44'),mat='plain')); s.put(box((0,1.12,-D/2+.01),(1.0,2.06,.05),color=rgb('#6F7F78'),mat='plain',faces='xXyYz')); s.put(box((.38,1.05,-D/2-.03),(.04,.16,.05),color=rgb('#A5A8A8'),mat='metal')); s.put(box((0,1.62,-D/2-.018),(.2,.2,.006),color=rgb('#2F5F93'),mat='plain',faces='z'))
    for x in (-.56,.56): s.put(box((x,1.15,-D/2-.02),(.08,2.14,.07),color=wall*.82,mat='plain'))
    a=math.radians(9)
    m=np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]]); s.put(box((0,0,0),(W+.5,.06,D+.7),color=rgb('#6B6F6C'),mat='metal',seed=3),m,(0,H+.16,0)); s.put(box((0,-.08,0),(W+.44,.1,D+.62),color=wall*.8,mat='plain',faces='xXzZ'),m,(0,H+.16,0)); s.put(lathe([(.10,H-.2),(.10,H+1.0),(.13,H+1.02),(.13,H+1.1),(0,H+1.14)],10,rgb('#2D2F30'),'metal'),t=(.6,0,.7))
    f=Soup(); f.put(box((0,H/2,0),(W,H,D),color=wall*.95,mat='plain',faces='xXzZ')); f.put(box((0,0,0),(W+.5,.12,D+.7),color=rgb('#6B6F6C'),mat='metal'),m,(0,H+.13,0)); f.put(box((0,1.12,-D/2-.01),(1.,2.06,.02),color=rgb('#6F7F78'),mat='plain',faces='z')); return s,f
def totem():
    """Park sign: a squared post with an upright green board. Cream bars instead of words, yellow marks."""
    s=Soup(); s.put(beam((0,2.4,-.1),(0,-.6,-.1),.2,.2,(0,0,-1),3,.012,'timber','timber',seed=2,chip=.005,crown=False)); s.put(box((0,1.5,.115),(.4,1.6,.03),color=rgb('#1F5A40'),mat='painted')); 
    for i,(w_,x) in enumerate(((.05,-.13),(.05,-.05),(.05,.03),(.05,.11))): s.put(box((x,1.75,.1325),(w_*.55,.9-.12*(i%2),.003),color=rgb('#F0EAD2'),mat='painted',faces='Z'))
    for i in range(4): s.put(box((-.12+.08*i,1.05,.1325),(.055,.055,.003),color=rgb('#D9A92E'),mat='painted',faces='Z'))
    s.put(box((0,.84,.1325),(.3,.2,.003),color=rgb('#EEF2EE'),mat='painted',faces='Z')); f=Soup(); f.put(box((0,1.2,0),(.2,2.4,.2),color=rgb('#93836D'),mat='timber',faces='xXYzZ')); f.put(box((0,1.5,.115),(.4,1.6,.03),color=rgb('#1F5A40'),mat='painted')); return s,f
def anchor():
    """Sculpture of 1986: a ship's anchor standing on a low round base, crown down. Our own reading; the real one was not seen close."""
    c=lambda P,N:mix(mix(rgb('#4A4340')*(1+.2*fbm(P,.5,4))[:,None],rgb('#7E4C31'),smooth(-.1,.5,fbm(P*[1,.5,1],.5,9))*.75),rgb('#2B2827'),smooth(.2,-.8,N[:,1])*.45); near=Soup(); far=Soup(); R=1.22; y0=.34; T=1.08
    spade=np.array([(-.30,-.13),(-.24,-.29),(.02,-.31),(.36,0),(.02,.31),(-.24,.29),(-.30,.13)])
    for so,n,sd in ((near,17,12),(far,7,6)):
        q=Soup(); t=np.linspace(-T,T,n); e=1-np.abs(t)/T; q.put(pole(np.stack([R*np.sin(t),y0+R*(1-np.cos(t)),0*t],1),.055+.075*e**.7,sd,mat='rust',color=c,rough=.02)); q.put(pole([(0,y0-.10,0),(0,1.2,.01),(0,2.62,0)],[.125,.10,.075],sd,mat='rust',color=c,rough=.02))
        g=turn(.62); q.put(pole(np.array([(-1.02,2.24,0),(-.5,2.25,0),(0,2.25,0),(.5,2.25,0),(1.02,2.24,0)])@g.T,[.04,.055,.07,.055,.04],sd,mat='rust',color=c,rough=.02))
        for k in (-1,1): q.put(lathe([(0,-.085),(.075,-.045),(.085,0),(.075,.045),(0,.085)],max(5,sd-4),rgb('#54413A'),'rust'),None,np.array([k*1.04,2.24,0])@g.T)
        a=np.linspace(0,2*math.pi,19 if n>9 else 9); q.put(pole(np.stack([.21*np.sin(a),2.78-.21*np.cos(a),0*a],1)@turn(-.5).T,.034,8 if n>9 else 4,mat='rust',color=c,rough=0,caps=(False,False)))
        for k in (-1,1):
            u=np.array([k*math.cos(T),math.sin(T),0]); m=np.array([-k*math.sin(T),math.cos(T),0]); z=np.array([0,0,1.]); o=np.array([k*R*math.sin(T),y0+R*(1-math.cos(T)),0])
            q.put(pole([o-u*.03,o+u*.13,o+u*.30],[.058,.045,.008],max(5,sd-4),mat='rust',color=c,rough=.02))      # the bill
            A=o-u*.14+m*.10; P=A+spade[:,:1]*u+spade[:,1:]*z+m*(.05*(spade[:,1:]/.31)**2); 
            for d,sg in ((.0,-1),(.035,1)):
                V=np.concatenate([[A+m*d],P+m*d]); f=np.array([(0,1+i,1+(i+1)%7) for i in range(7)]); w_=V[f]; no=np.cross(w_[:,1]-w_[:,0],w_[:,2]-w_[:,0]).sum(0)@(m*sg); q.add(V,m*sg,c(V,np.repeat([m*sg],8,0)),'rust',f if no>0 else f[:,::-1])
            if n>9:
                for i in range(7):
                    b0,b1=P[i],P[(i+1)%7]; no=unit(np.cross(b1-b0,m)); no=no if no@((b0+b1)/2-A)>0 else -no; V=np.array([b0,b1,b1+m*.035,b0+m*.035]); f=np.array([(0,1,2),(0,2,3)]); w_=V[f]; s_=np.cross(w_[0,1]-w_[0,0],w_[0,2]-w_[0,0])@no; q.add(V,no,rgb('#6E4B38'),'rust',f if s_>0 else f[:,::-1])
        so.put(q,np.array([[math.cos(.085),-math.sin(.085),0],[math.sin(.085),math.cos(.085),0],[0,0,1]]),(.12,0,0))
    base=lambda P,N:mix(rgb('#A5A197')*(1+.10*fbm(P,.8,3))[:,None],rgb('#6C6A58'),.55*smooth(.16,-.05,P[:,1]))
    near.put(lathe([(1.15,-.5),(1.15,.17),(1.11,.21),(.6,.225),(0,.23)],30,base,'concrete')); far.put(lathe([(1.15,-.4),(1.15,.21),(0,.23)],10,rgb('#A09C92'),'concrete'))
    near.put(box((0,.30,.86),(.44,.17,.22),color=rgb('#98948A'),mat='concrete')); near.put(box((0,.392,.86),(.36,.012,.16),color=rgb('#6F5A3E'),mat='metal')); return near,far
def logterrace(w,g,seed):
    """Rows of logs as broad steps down to the sand."""
    rng=np.random.default_rng(seed); a,b=(np.array(q,float) for q in g['line']); c=(a+b)/2; u=unit(b-a); L=g['length_m']; n=np.array([-u[1],u[0]]); d=n if live(*(c+n*6))<live(*(c-n*6)) else -n; rows=g['rows']; D=g['depth_m']; top=c-d*D/2; h0,h1=float(live(*top)),float(live(*(top+d*D)))
    for i in range(rows):
        p=top+d*D*(i+.5)/rows; m_=int(math.ceil(L/4.6)); at=-L/2; y=h0+(h1-h0)*(i+.5)/rows
        for j in range(m_):
            l=L/m_*rng.uniform(.94,1.0); x=at+L/m_/2; at+=L/m_; q=p+u*x+d*rng.normal(0,.05); k=g['log_diameter_m']/2/.16*rng.uniform(.88,1.1); g_=float(live(*q)); w.rows.add(73,(q[0],max(g_,min(y,g_+.25))+.05,q[1]),frame((u[0],rng.normal(0,.008),u[1]))@np.array([[1,0,0],[0,math.cos(v:=rng.uniform(0,6)),-math.sin(v)],[0,math.sin(v),math.cos(v)]]),(l/4,k,k),np.array([1.22,1.2,1.17])*rng.uniform(.85,1.05))
    for x in np.arange(-L/2+1,L/2,2.): p=top+u*x; e=p+d*D; w.walk.append(dict(type=3,floor=0,a=(p[0],h0+.2,p[1]),b=(e[0],h1+.2,e[1]),r=1.02))
def border(w,line,seed,logs=True,posts=False,step=3.05):
    rng=np.random.default_rng(seed); line=np.asarray(line,float)
    for a,b in zip(line[:-1],line[1:]):
        L=np.hypot(*(b-a)); n=int(L/step); u=unit(b-a); off=(L-n*step)/2
        for i in range(n):
            q=a+u*(off+(i+.5)*step)
            if logs: P,Q=seat(*(q-u*1.3)),seat(*(q+u*1.3)); w.rows.add(86,(P+Q)/2+[0,.11,0],frame(Q-P)@turn(rng.normal(0,.02)),(1.,rng.uniform(.9,1.08),rng.uniform(.9,1.08)),rng.uniform(.8,1.12)); w.walk.append(dict(type=1,floor=0,a=tuple(P+[0,.11,0]),b=tuple(Q+[0,.11,0]),r=.15))
            if posts: s=seat(*(q+u*1.5)); w.rows.add(85,s,tilt((rng.normal(0,.02),1,rng.normal(0,.02)),facing(u)+rng.normal(0,.04)),(1,rng.uniform(.94,1.06),1),rng.uniform(.8,1.12)); w.walk.append(dict(type=0,a=tuple(s),b=(0,s[1]+.72,0),r=.13))
def build(w):
    from scipy.spatial import cKDTree
    c=Course('acadia',json.load(open(SCR+'/stairs.json'))['acadia']); near,far=Soup(),Soup(); stair(c,w.rows,w.walk,near,far,seed=51,sides=lambda s:('rail','rail'),leaves=.3,grit='#A09B90',rail_tint=1.04,gap=[(0,.6),(c.length-.8,c.length+1)]); w.piece('acadia','stairs',near,far,near_to=(80,36),far_to=(400,180),lift=.3)
    head,foot=c.at(0.),c.at(c.length)
    for i,l in enumerate(north['Acadia split-rail fence']['line']): railfence(w,l,60+i,skip=[(head[0],head[2],2.6),(foot[0],foot[2],2.2)],course=c)
    path=np.array(north['Acadia picnic path']['line']); near,far=Soup(),Soup()
    for i in range(1,5): t=north[f'Acadia picnic table {i}']; x,_,z=t['pos']; table(w,x,z,-math.atan2(*(path[2]-path[1])[::-1])+.05*i,78,i)
    for i in (1,2): x,_,z=north[f'Acadia pit toilet {i}']['pos']; y=float(max(live(x+a,z+b) for a in (-1,1) for b in (-1.2,1.2)))-.05; q=(x,y,z); place(near,far,hut(i),.02*i,q); w.walk.append(dict(type=2,floor=2,a=(x,y,z-1.2),b=(x,y,z+1.2),r=1.1,h=2.8))
    x,_,z=north['Acadia entrance sign']['pos']; q=seat(x,z); place(near,far,totem(),2.4,q); w.walk.append(dict(type=0,a=tuple(q),b=(0,q[1]+2.4,0),r=.16)); w.piece('acadia','huts and sign',near,far,near_to=(90,40),far_to=(500,220))
    n2,f2=Soup(),Soup(); x,_,z=north['anchor sculpture']['pos']; q=seat(x,z); place(n2,f2,anchor(),-.44,q); w.piece('acadia','anchor',n2,f2,near_to=(80,36),far_to=(500,220)); w.walk.append(dict(type=0,a=tuple(q),b=(0,q[1]+3,0),r=1.15))
    for i,k in enumerate(('log steps, west flight','log steps, east flight')): logterrace(w,north[k],71+i)
    # The car park: logs along the sea side, posts at the ends.
    P=[z for z in N['zones'] if z['name']=='Acadia car park'][0]['poly']; border(w,np.array(P)[[14,13,12,11]]+[0,-1.2],80); border(w,np.array(P)[[10,9,8,7,6]]+[0,-1.2],81)
