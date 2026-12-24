"""Lanterns, hydrants, bins, signs and the wooden power poles of the lanes: meshes, and rows that say where each one stands.

    python things.py [--light light.npz] [--points points.npz] [folder public/outer/props]     after layout.py

--points writes where the light of every row has to be known, for tools/outer/load/trace.py; --light takes the answer.
Without it the light is a guess from the open sky. Also parts/edges/lamps.json for the trace.
"""
import sys, json, os
import numpy as np
from folders import WEB, PARTS as FOLDER
import codec
from masonry import oc, bar, shade
from terrain import drawn, ground, CACHE
M={n:i for i,n in enumerate(codec.MATERIALS)}; PAINT,RUST,LAMP,PLAIN,TIMBER,METAL=M['painted'],M['rust'],M['lamp'],M['plain'],M['timber'],M['metal']
PARTS=dict(lantern=128,hydrant=129,bin=130,binb=131,parking=132,stop=133,pole=134,polecan=135,wires=136,table=137,trampoline=138,woodpile=139,planter=140,grill=141,parasol=142,bend=143,trolley=144,span=145,hang=146,davit=147,signal=148,post=149)
def lathe(m,prof,n,rgb,kind,flute=0.,turn=0.):
    "prof: (radius, height[, shade]); a round thing about the y axis, corners shared along and round"
    a=np.arange(n)*2*np.pi/n+turn; R=np.array([[p[0]*(1-(flute if k%2 and 0<i<len(prof)-1 else 0)) for k in range(n)] for i,p in enumerate(prof)]); V=np.concatenate([np.stack([R[i]*np.cos(a),np.full(n,p[1]),R[i]*np.sin(a)],1) for i,p in enumerate(prof)]); T=[]
    for i in range(len(prof)-1):
        if prof[i][:2]==prof[i+1][:2]: continue
        for k in range(n): q=(k+1)%n; T+=[(i*n+k,(i+1)*n+k,(i+1)*n+q),(i*n+k,(i+1)*n+q,i*n+q)]
    T=np.array(T); f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); keep=np.linalg.norm(f,axis=1)>1e-9; T,f=T[keep],f[keep]; N=np.zeros_like(V)
    for k in range(3): np.add.at(N,T[:,k],f)
    N/=np.maximum(np.linalg.norm(N,axis=1)[:,None],1e-9); C=np.repeat([shade(rgb,p[2] if len(p)>2 else 1.) for p in prof],n,0); m.tris(V,T,C,kind,N)
IRON=(82,90,97)
def lantern(level):
    m=oc.Mesh(); n=(14,7,4)[level]
    if level==0: prof=[(.215,-.12,.6),(.215,.05,.7),(.185,.09,.9),(.185,.13),(.15,.17,.75),(.128,.24),(.112,.90),(.108,.93,.8),(.135,.95,1.1),(.135,.985,.95),(.085,1.02,.8),(.066,1.10),(.054,2.36),(.066,2.38,1.1),(.066,2.42,.9),(.052,2.44),(.042,3.98),(.06,4.0,1.1),(.06,4.03,.9),(.04,4.06),(.085,4.13,.8),(.125,4.155)]
    elif level==1: prof=[(.215,-.12,.6),(.20,.10,.85),(.13,.22,.9),(.108,.93),(.13,.97),(.066,1.08),(.045,4.02),(.12,4.155)]
    else: prof=[(.17,-.12,.7),(.12,.95),(.055,1.05),(.05,4.12),(.12,4.155)]
    lathe(m,prof,n,IRON,PAINT,flute=.10 if level==0 else 0,turn=np.pi/4)
    q=[(-1,-1),(1,-1),(1,1),(-1,1)]; lo,hi=.115,.205; y0,y1=4.165,4.665; P=lambda k,w,y: np.array([q[k%4][0]*w,y,q[k%4][1]*w])
    if level<2:
        r0,r1=(.88,1.12) if level==0 else (1,1)
        for k in range(4):
            a,b,c,d=P(k,lo*.97,y0),P(k+1,lo*.97,y0),P(k+1,hi*.97,y1),P(k,hi*.97,y1); f=np.cross(b-a,d-a); m.poly([a,b,c,d] if f@(a+b)>0 else [b,a,d,c],(216,210,192),LAMP)
            bar(m,P(k,lo,y0),P(k,hi,y1),.011,shade(IRON,.8),PAINT,sides=3)
            if level==0: bar(m,P(k,lo+.004,y0+.005),P(k+1,lo+.004,y0+.005),.012,IRON,PAINT); bar(m,P(k,hi+.004,y1),P(k+1,hi+.004,y1),.014,IRON,PAINT); bar(m,(P(k,lo,y0)+P(k+1,lo,y0))/2,(P(k,hi,y1)+P(k+1,hi,y1))/2,.006,shade(IRON,.8),PAINT)
    else: m.box((0,(y0+y1)/2,0),(.155,.25,.155),0,(196,192,178),LAMP,skip='bt')
    w=.245
    for k in range(4):
        a,b,c,d=P(k,w,y1+.01),P(k+1,w,y1+.01),P(k+1,.075,y1+.17),P(k,.075,y1+.17); f=np.cross(b-a,d-a); m.poly([a,b,c,d] if f@(a+b)>0 else [b,a,d,c],shade(IRON,.92),PAINT)
    m.poly([P(3,w,y1+.01),P(2,w,y1+.01),P(1,w,y1+.01),P(0,w,y1+.01)][::(-1 if np.cross(P(2,w,0)-P(3,w,0),P(1,w,0)-P(3,w,0))[1]>0 else 1)],shade(IRON,.6),PAINT)
    lathe(m,[(.10,y1+.17),(.075,y1+.23),(.03,y1+.25),(.035,y1+.30),(.0,y1+.335)] if level==0 else [(.085,y1+.17),(.0,y1+.33)],8 if level==0 else 4,shade(IRON,.95),PAINT,turn=np.pi/4)
    if level<2:                                                                # the bar for the ladder
        bar(m,(-.33,3.80,0),(.33,3.80,0),.014,IRON,PAINT,sides=4 if level==0 else 3)
        if level==0:
            for s in(-1,1): m.box((s*.335,3.80,0),(.022,.022,.022),.6,IRON,PAINT)
    return m
def hydrant(level):
    m=oc.Mesh(); red=(172,36,28); n=(12,6)[level]
    lathe(m,[(.15,-.1,.5),(.15,.05,.9),(.115,.055,.5),(.112,.07,.8)],n,(30,30,32),PAINT); lathe(m,[(.112,.07),(.112,.17,1.25)],n,(104,58,44),METAL); lathe(m,[(.112,.17,.82),(.112,.56),(.14,.565,.9),(.14,.60),(.125,.605,.8)] if level==0 else [(.112,.17,.82),(.112,.56),(.135,.60)],n,red,METAL)      # paint that lets go, splashed soil at the foot
    lathe(m,[(.13,.60,.9),(.12,.66),(.085,.72),(.04,.745),(.036,.79),(.0,.795)] if level==0 else [(.13,.60),(.08,.72),(.0,.78)],n,(206,202,190),METAL)
    for a,r,l,h in((0,.055,.21,.44),(np.pi,.055,.21,.44),(np.pi/2,.075,.20,.40)):
        q=oc.Mesh(); lathe(q,[(r*.8,.08),(r*.8,l-.05),(r,l-.05,.9),(r,l),(0,l+.012)] if level==0 else [(r,.08),(r,l),(0,l+.01)],(8,5)[level],red if a!=np.pi/2 else (222,220,212),PAINT); o=q.arrays(); c,s=np.cos(a),np.sin(a); X=np.array([[0,1,0],[c,0,s],[-s,0,c]],float); X[2]=np.cross(X[0],X[1])
        o['xyz']=(o['xyz'].astype(float)[:,[0,1,2]]@np.array([X[0],X[1],X[2]])+[0,h,0]).astype('f4'); o['n']=(o['n'].astype(float)@np.array([X[0],X[1],X[2]])).astype('f4'); m.add(o)
    return m
def bin_(level,lid):
    m=oc.Mesh(); body=(74,78,83); b=[(-.21,-.26),(.21,-.26),(.21,.22),(-.21,.22)]; t=[(-.285,-.34),(.285,-.34),(.285,.33),(-.285,.33)]; P=lambda q,y: np.array([q[0],y,q[1]])
    def face(p,rgb,kind=PLAIN):
        f=np.cross(p[1]-p[0],p[2]-p[0]); c=np.mean(p,0); m.poly(p if f@(c-[0,.55,0])>0 else p[::-1],rgb,kind)
    for k in range(4): j=(k+1)%4; face([P(b[k],.05),P(b[j],.05),P(t[j],.97),P(t[k],.97)],shade(body,(.92,1.0,.96,.9)[k]))
    for k in range(4): j=(k+1)%4; q=[(a*1.06,c*1.05) for a,c in t]; face([P(q[k],.93),P(q[j],.93),P(q[j],.99),P(q[k],.99)],shade(body,.85))
    l=[(-.31,-.40),(.31,-.40),(.31,.36),(-.31,.36)]; h=[1.0,1.0,1.045,1.045]; mid=[(-.24,-.30),(.24,-.30),(.24,.28),(-.24,.28)]; g=[1.055,1.055,1.10,1.10]
    for k in range(4): j=(k+1)%4; face([P(l[k],h[k]-.035),P(l[j],h[j]-.035),P(l[j],h[j]),P(l[k],h[k])],shade(lid,.75)); face([P(l[k],h[k]),P(l[j],h[j]),P(mid[j],g[j]),P(mid[k],g[k])],lid)
    face([P(mid[k],g[k]) for k in range(4)],shade(lid,1.08))
    for s in(-1,1):
        q=oc.Mesh(); lathe(q,[(0,-.03),(.115,-.03),(.115,.03),(0,.03)],(10,6)[level],(24,24,25),PLAIN); o=q.arrays(); R=np.array([[0,0,1.],[1,0,0],[0,1,0]]); o['xyz']=(o['xyz'].astype(float)@R+[s*.27,.115,.25]).astype('f4'); o['n']=(o['n'].astype(float)@R).astype('f4'); m.add(o)
    if level==0: bar(m,(-.24,.98,.40),(.24,.98,.40),.016,shade(body,.8),PLAIN,sides=5); bar(m,(-.24,.95,.33),(-.24,.98,.40),.014,shade(body,.8),PLAIN); bar(m,(.24,.95,.33),(.24,.98,.40),.014,shade(body,.8),PLAIN)
    return m
def plate(m,p,rgb,y,w,h,z,both=True):
    for s in((1,-1) if both else (1,)):
        q=np.array(p,float)*[w,h]; V=np.stack([q[:,0]*s,q[:,1]+y,np.full(len(q),z*s)],1); f=np.cross(V[1]-V[0],V[2]-V[0]); m.poly(V if f[2]*s>0 else V[::-1],rgb if s>0 else (168,170,170),PAINT)
SQ=[(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]
def sign(kind,level):
    m=oc.Mesh(); post=(122,126,128); H=2.35 if kind=='parking' else 2.95 if kind=='stop' else 2.85; bar(m,(0,-.2,-.035),(0,H,-.035),.026,post,METAL,sides=(4,3)[level])
    if kind=='parking':
        plate(m,SQ,(232,232,226),2.08,.30,.45,.0); a=np.linspace(0,2*np.pi,13)[:-1]
        if level==0:
            for r,c,z in((.105,(178,34,32),.003),(.080,(232,232,226),.005)): plate(m,np.stack([np.cos(a),np.sin(a)],1),c,2.15,r,r,z,False)
            for w,h,x,y in((.016,.10,-.022,2.15),(.040,.016,-.004,2.196),(.040,.016,-.004,2.156),(.016,.045,.020,2.176)): V=np.array([(x-w/2,y-h/2,.007),(x+w/2,y-h/2,.007),(x+w/2,y+h/2,.007),(x-w/2,y+h/2,.007)]); m.poly(V,(34,34,36),PAINT)
            V=np.array([(-.085,2.265-.0,.008),(-.065,2.265,.008),(.085,2.035,.008),(.065,2.035,.008)]); m.poly(V[[1,0,3,2]] if np.cross(V[0]-V[1],V[3]-V[1])[2]>0 else V[[0,1,2,3]],(178,34,32),PAINT)
            V=np.array([(-.09,1.93,.003),(.09,1.93,.003),(.09,1.955,.003),(-.09,1.955,.003)]); m.poly(V,(34,34,36),PAINT)
        else: plate(m,[(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)],(186,70,66),2.15,.17,.17,.004,False)
    elif kind=='bend':                                                       # yellow diamond, an arrow that turns
        D=[(0,-1),(1,0),(0,1),(-1,0)]; plate(m,D,(40,40,38),2.48,.435,.435,.0); plate(m,D,(206,158,24),2.48,.415,.415,.003,False)
        if level==0:
            for V in([(-.10,2.27),(-.03,2.27),(-.03,2.44),(-.10,2.47)],[(-.10,2.47),(-.03,2.44),(.07,2.52),(.03,2.58)],[(.10,2.65),(-.03,2.60),(.115,2.485)]):
                V=np.array([(x,y,.007) for x,y in V]); f=np.cross(V[1]-V[0],V[2]-V[0]); m.poly(V if f[2]>0 else V[::-1],(26,26,26),PAINT)
    else:
        a=np.arange(8)*np.pi/4+np.pi/8; o=np.stack([np.cos(a),np.sin(a)],1); plate(m,o,(228,226,220),2.55,.335,.335,.0); plate(m,o,(170,28,30),2.55,.305,.305,.003,False)
        if level==0:
            G={'S':[(0,1,1,.16),(0,.5,1,.16),(0,0,1,.16),(-.42,.75,.16,.5),(.42,.25,.16,.5)],'T':[(0,1,1,.16),(0,.5,.16,1.1)],'O':[(0,1,1,.16),(0,0,1,.16),(-.42,.5,.16,1),(.42,.5,.16,1)],'P':[(0,1,1,.16),(0,.5,1,.16),(-.42,.5,.16,1.1),(.42,.75,.16,.5)]}; w,h=.085,.165
            for i,c in enumerate('STOP'):
                for x,y,a_,b_ in G[c]: X=(i-1.5)*.118+x*w; Y=2.55-h/2+y*h; m.poly([(X-a_*w/2,Y-b_*h/2,.007),(X+a_*w/2,Y-b_*h/2,.007),(X+a_*w/2,Y+b_*h/2,.007),(X-a_*w/2,Y+b_*h/2,.007)],(232,230,224),PAINT)
    return m
def pole(level,can):
    m=oc.Mesh(); w=(112,96,80); lathe(m,[(.155,-.3,.6),(.150,.5,.9),(.13,5.,1.),(.105,9.9,1.05),(0,9.92,.8)],(9,5)[level],w,TIMBER); m.box((0,9.3,.10),(1.15,.055,.045),0,shade(w,.92),TIMBER)
    for x in(-1.05,-.35,1.05):
        if level==0: lathe_at(m,(x,9.36,.10),[(.02,0),(.05,.03),(.05,.07),(.03,.10),(0,.13)],6,(150,146,138),PAINT)
        else: m.box((x,9.42,.10),(.03,.06,.03),0,(150,146,138),PAINT,skip='b')
    if level==0: bar(m,(0,8.75,.10),(.75,9.27,.10),.018,(90,90,90),METAL); bar(m,(0,8.75,.10),(-.75,9.27,.10),.018,(90,90,90),METAL); bar(m,(.10,-.1,.10),(.09,3.2,.09),.03,(120,122,120),METAL)
    if can: lathe_at(m,(-.02,7.55,-.40),[(0,0,.6),(.21,0,.7),(.22,.05),(.22,.85),(.17,.93,1.1),(0,.95,1.1)],(12,6)[level],(134,138,138),PAINT)
    return m
def lathe_at(m,at,prof,n,rgb,kind): q=oc.Mesh(); lathe(q,prof,n,rgb,kind); o=q.arrays(); o['xyz']=(o['xyz']+np.array(at)).astype('f4'); m.add(o)
def wires(level):
    m=oc.Mesh(); n=(8,4)[level]
    for x,h,s in((-1.05,9.49,.75),(-.35,9.49,.8),(1.05,9.49,.7),(.12,7.2,.9)):
        q=np.linspace(-5,5,n+1); y=h-s*(1-(q/5)**2)
        for a,b,u,v in zip(q[:-1],q[1:],y[:-1],y[1:]): bar(m,(a,u,x+.1),(b,v,x+.1),.011 if h>9 else .016,(28,28,30),PLAIN,sides=3)
    return m
STEEL=(98,96,92); GALVANISED=(150,154,156); OFF=.72                       # the hung lantern's distance from its pole
def curve(m,P,r0,r1,rgb,kind,sides):
    P=[np.array(p,float) for p in P]; n=len(P)-1
    for i,(a,b) in enumerate(zip(P[:-1],P[1:])): d=(b-a)/np.linalg.norm(b-a)*.01; bar(m,a-d,b+d,r0+(r1-r0)*(i+.5)/n,rgb,kind,sides=sides)
def trolley(level):
    "a steel pole at the curb of the boulevard, its arm reaches over the lane (+x) and holds two wires"
    m=oc.Mesh(); lathe(m,[(.19,-.1,.6),(.19,.05,.8),(.118,.06),(.112,3.,1.),(.092,8.35,1.05),(0,8.42,.8)] if level==0 else [(.12,-.1,.8),(.095,8.4)],(9,4)[level],STEEL,METAL)
    curve(m,[(.08,6.32,0),(4.42,6.40,0)],.030,.026,STEEL,METAL,(6,3)[level]); curve(m,[(.06,8.05,0),(2.9,6.42,0)],.010,.010,(70,70,70),PLAIN,3)
    if level==0:
        m.box((.13,6.32,0),(.05,.10,.10),0,shade(STEEL,.8),METAL); m.box((.12,2.3,0),(.035,.17,.11),0,(196,198,196),PAINT)
        for x in(3.42,4.02): curve(m,[(x,6.38,0),(x,5.80,0)],.012,.012,(60,60,62),PLAIN,3); m.box((x,6.02,0),(.028,.055,.028),0,(120,70,52),PAINT)
    return m
def span(level):
    m=oc.Mesh(); n=(4,1)[level]
    for x in(-.30,.30):
        q=np.linspace(-11,11,n+1); y=5.76-.12*(1-(q/11)**2)
        for a,b,u,v in zip(q[:-1],q[1:],y[:-1],y[1:]): bar(m,(a,u,x),(b,v,x),.0085,(34,30,28),PLAIN,sides=3)
    return m
def hang(level):
    "a lantern on a short arm at the pole, its glass as in lantern()"
    m=oc.Mesh(); q=[(-1,-1),(1,-1),(1,1),(-1,1)]; lo,hi=.115,.205; y0,y1=4.165,4.665; P=lambda k,w,y: np.array([OFF+q[k%4][0]*w,y,q[k%4][1]*w])
    curve(m,[(.08,4.72,0),(.30,5.02,0),(OFF,5.08,0)],.020,.018,IRON,PAINT,(5,3)[level]); curve(m,[(OFF,5.09,0),(OFF,4.90,0)],.014,.014,IRON,PAINT,3)
    for k in range(4):
        a,b,c,d=P(k,lo*.97,y0),P(k+1,lo*.97,y0),P(k+1,hi*.97,y1),P(k,hi*.97,y1); f=np.cross(b-a,d-a); m.poly([a,b,c,d] if f@(a+b-[2*OFF,0,0])>0 else [b,a,d,c],(216,210,192),LAMP)
        if level==0: bar(m,P(k,lo,y0),P(k,hi,y1),.011,shade(IRON,.8),PAINT,sides=3); bar(m,P(k,lo+.004,y0),P(k+1,lo+.004,y0),.012,IRON,PAINT); bar(m,P(k,hi+.004,y1),P(k+1,hi+.004,y1),.014,IRON,PAINT)
        w=.245; a,b,c,d=P(k,w,y1+.01),P(k+1,w,y1+.01),P(k+1,.05,y1+.23),P(k,.05,y1+.23); f=np.cross(b-a,d-a); m.poly([a,b,c,d] if f@(a+b-[2*OFF,0,0])>0 else [b,a,d,c],shade(IRON,.92),PAINT)
    return m
def davit(level):
    "a grey lamp of the big roads: the pole bends over the lane (+x) and ends in a flat head"
    m=oc.Mesh(); lathe(m,[(.19,-.1,.6),(.19,.05,.8),(.105,.06),(.098,2.,1.),(.070,7.1,1.02)] if level==0 else [(.105,-.1,.8),(.070,7.1)],(9,4)[level],GALVANISED,METAL)
    C=[(0,7.08,0),(.05,7.65,0),(.24,8.16,0),(.60,8.55,0),(1.10,8.78,0),(2.10,8.92,0)] if level==0 else [(0,7.08,0),(.24,8.16,0),(1.10,8.78,0),(2.10,8.92,0)]; curve(m,C,.066,.032,GALVANISED,METAL,(7,3)[level])
    V=[(2.02,8.90,.05),(2.02,8.90,-.05),(2.36,8.90,-.13),(2.72,8.93,-.10),(2.72,8.93,.10),(2.36,8.90,.13)]; top=[(x,y+.085-.03*(i in(3,4)),z*.8) for i,(x,y,z) in enumerate(V)]; mid=np.array([2.4,8.93,0])
    def face(p,rgb,kind):
        p=np.array(p,float); f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if f@(p.mean(0)-mid)>0 else p[::-1],rgb,kind)
    face(V,(176,178,172),PAINT); face(top,GALVANISED,METAL)
    for i in range(6): j=(i+1)%6; face([V[i],V[j],top[j],top[i]],shade(GALVANISED,.85),METAL)
    if level==0: m.box((0,.62,.10),(.06,.13,.015),0,shade(GALVANISED,.8),METAL)
    return m
def head(m,x,y,z,body,level,lit=2):
    "three lights that look to -z, 30 cm each; lit: which one is on"
    m.box((x,y,z),(.17,.50,.11),0,body,PAINT); a=np.linspace(0,2*np.pi,(9,5)[level])[:-1]
    if level==0: V=np.array([(x-.30,y-.63,z+.05),(x+.30,y-.63,z+.05),(x+.30,y+.63,z+.05),(x-.30,y+.63,z+.05)]); m.poly(V,(24,24,25),PAINT); m.poly(V[::-1]-[0,0,.004],(24,24,25),PAINT)
    for i,c in enumerate(((210,30,28),(214,150,30),(40,206,140))):
        yy=y+.32-.32*i; p=np.stack([x+.115*np.cos(a),yy+.115*np.sin(a),np.full(len(a),z-.114)],1); f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if f[2]<0 else p[::-1],c if i==lit else shade(c,.28),LAMP if i==lit else PLAIN)
        if level==0:
            v=np.linspace(-.15,np.pi+.15,5); q=np.stack([x+.125*np.cos(v),yy+.125*np.sin(v),np.full(5,z-.11)],1); w=q-[0,0,.20]
            for j in range(4): e=np.array([q[j],q[j+1],w[j+1],w[j]]); m.poly(e,(26,26,27),PAINT); m.poly(e[::-1],(18,18,19),PAINT)
def signal(level):
    "traffic lights on a bent mast over the lane (+x), one more at the pole; they look to -z, against the traffic"
    m=oc.Mesh(); lathe(m,[(.20,-.1,.6),(.20,.05,.8),(.115,.06),(.095,4.5)] if level==0 else [(.115,-.1,.8),(.095,4.5)],(9,4)[level],GALVANISED,METAL); curve(m,[(0,4.48,0),(.12,5.2,0),(.55,5.72,0),(1.4,5.95,0),(4.1,6.05,0)] if level==0 else [(0,4.48,0),(.55,5.72,0),(4.1,6.05,0)],.075,.045,GALVANISED,METAL,(7,3)[level])
    head(m,3.85,5.52,-.16,(206,146,22),level); head(m,.02,3.15,-.26,(206,146,22),level); return m
def post(level):
    "traffic lights on a short post"
    m=oc.Mesh(); lathe(m,[(.17,-.1,.6),(.17,.05,.8),(.062,.06),(.055,3.75)] if level==0 else [(.062,-.1,.8),(.055,3.75)],(8,4)[level],(74,82,80),METAL); head(m,0,3.2,-.19,(30,31,32),level); m.box((.05,1.05,-.09),(.05,.07,.04),0,(206,146,22),PAINT); return m
def record(m):
    o=m.arrays(); return codec.mesh(**codec.tidy(o['xyz'],o['n'],o['finish'],o['tri']))
def quat(yaw,pitch=0.):
    "turn about y by yaw (from +x towards +z), after a tilt about z"
    a,b=-yaw/2,pitch/2; return (np.sin(a)*np.sin(b),np.sin(a)*np.cos(b),np.cos(a)*np.sin(b),np.cos(a)*np.cos(b))
def main():
    a=sys.argv[1:]; opt=lambda k: a[a.index(k)+1] if k in a else None
    out=next((v for i,v in enumerate(a) if not v.startswith('--') and (i==0 or not a[i-1].startswith('--'))),WEB+'/public/outer/props')
    LEVELS=[('lantern',.36,None,[(lantern(0),26,14),(lantern(1),85,40),(lantern(2),330,150)],3),('hydrant',.45,None,[(hydrant(0),22,10),(hydrant(1),95,45)],1),('bin',.6,None,[(bin_(0,(44,82,52)),24,12),(bin_(1,(44,82,52)),130,55)],2),('binb',.6,None,[(bin_(0,(60,64,70)),24,12),(bin_(1,(60,64,70)),130,55)],2),
      ('parking',.3,None,[(sign('parking',0),20,10),(sign('parking',1),90,40)],1),('stop',.4,None,[(sign('stop',0),28,14),(sign('stop',1),130,60)],1),('bend',.42,None,[(sign('bend',0),26,14),(sign('bend',1),120,55)],1),('pole',1.2,None,[(pole(0,False),30,0),(pole(1,False),420,200)],2),('polecan',1.2,None,[(pole(0,True),30,0),(pole(1,True),420,200)],2),('wires',5.2,5.,[(wires(0),45,0),(wires(1),170,0)],0),
      ('trolley',4.6,None,[(trolley(0),34,0),(trolley(1),300,60)],2),('span',11.2,11.,[(span(0),60,0),(span(1),190,0)],0),('hang',1.,None,[(hang(0),26,0),(hang(1),220,60)],1),('davit',2.9,None,[(davit(0),40,0),(davit(1),420,0)],2),('signal',4.2,None,[(signal(0),34,0),(signal(1),260,60)],2),('post',.6,None,[(post(0),28,0),(post(1),170,45)],1)]
    # behind the houses: seen through a gap from the street, whole only from above
    from yard import YARD
    LEVELS+=[(k,r,None,[(f(0),n_,8),(f(1),fa,ph)],1) for k,f,r,n_,fa,ph in((k,YARD[k],*v) for k,v in dict(table=(1.3,20,75,26),trampoline=(1.75,22,110,40),woodpile=(.9,20,75,26),planter=(.9,20,70,24),grill=(.6,20,65,22),parasol=(1.2,22,90,32)).items())]
    rec=[];parts=[]
    for name,rad,half,lv,cast in LEVELS:
        p=dict(id=PARTS[name],name=name,radius=rad,cast=cast,levels=[])
        if half: p['half']=half
        for m,d,ph in lv: p['levels'].append(dict(record=len(rec),desktop=d,phone=ph,triangles=m.triangles)); rec.append(record(m))
        parts.append(p)
    os.makedirs(out,exist_ok=True); at=codec.write(out+'/meshes.bin',rec)
    for p in parts:
        for l in p['levels']: l['record']=at[l['record']]
        # the sphere for culling is about the foot
        p['size']={'lantern':5.1,'pole':10.2,'polecan':10.2,'wires':11.,'stop':3.,'bend':2.9,'parking':2.5,'table':1.5,'trampoline':3.2,'woodpile':1.75,'parasol':2.75,'trolley':8.6,'span':13.,'hang':5.4,'davit':9.4,'signal':7.4,'post':4.2}.get(p['name'],1.1)
    json.dump(dict(file='props/meshes.bin',parts=parts,glass=dict(low=[.115,4.165],high=[.205,4.665]),glow=[[PARTS['lantern'],0],[PARTS['hang'],OFF]]),open(out+'/manifest.json','w'),separators=(',',':'))
    T=json.load(open(CACHE+'/things.json')); n=len(T); xz=np.array([t['at'] for t in T],float); y=drawn(xz[:,0],xz[:,1]); y=np.where(np.isfinite(y),y,[t.get('y',np.nan) for t in T]).astype(float); assert np.isfinite(y).all()
    y=np.where([t['what'] in('wires','span') for t in T],[t.get('y') if t['what'] in('wires','span') else 0 for t in T],y).astype(float)
    H=np.array([{'lantern':2.6,'pole':5.,'polecan':5.,'wires':9.,'trolley':5.,'span':5.7,'hang':4.6,'davit':5.,'signal':4.,'post':2.4,'stop':2.2,'bend':2.2,'parking':1.8,'trampoline':1.,'parasol':2.1}.get(t['what'],.6) for t in T])
    if opt('--points'):
        d=np.array([(1,.15,0),(-1,.15,0),(0,.15,1),(0,.15,-1),(0,1,0)],float); d/=np.linalg.norm(d,axis=1)[:,None]; p=np.stack([xz[:,0],y+H,xz[:,1]],1); np.savez(opt('--points'),p=(p[:,None]+d*.35).reshape(-1,3).astype('f4'),n=np.repeat(d[None],n,0).reshape(-1,3).astype('f4')); print(5*n,'points'); return
    if opt('--light'): l=np.load(opt('--light'))['light'].astype(float).reshape(n,5,10); light=np.c_[l[:,:,0].mean(1),np.sqrt((l[:,:,1:]**2).mean(1))]
    else: light=np.zeros((n,10)); light[:,0]=150; light[:,1:]=[120,112,100,92,84,74,48,46,48]
    q=np.array([quat(t.get('yaw',0.),t.get('pitch',0.)) for t in T]); s=np.array([t.get('scale',(1,1,1)) for t in T],float); tint=np.array([t.get('tint',(1,1,1)) for t in T],float)
    b=codec.write_rows(out+'/rows.bin',x=xz[:,0],y=y,z=xz[:,1],quaternion=q,scale=s,part=np.array([PARTS[t['what']] for t in T]),tint=tint,flags=np.zeros(n,int),light=np.round(light).astype(int))
    lamps=[[round(float(x),3),round(float(h+4.42),3),round(float(z),3),4.42,1.] for (x,z),h,t in zip(xz,y,T) if t['what']=='lantern']; lamps+=[[round(float(x+OFF*np.cos(t['yaw'])),3),round(float(h+4.42),3),round(float(z+OFF*np.sin(t['yaw'])),3),4.42,1.15] for (x,z),h,t in zip(xz,y,T) if t['what']=='hang']; json.dump(lamps,open(FOLDER+'/lamps.json','w'))
    occ=opt('--occ')
    if occ:                                                      # what the trace of the light should know of them: a slim box each
        m=oc.Mesh(); B={'lantern':[(.055,0,4.2),(.15,4.15,4.8)],'pole':[(.13,0,9.8)],'trolley':[(.10,0,8.4)],'davit':[(.09,0,7.6)],'signal':[(.10,0,5.4)],'post':[(.06,0,3.7)],'polecan':[(.13,0,9.8),(.22,7.5,8.5)],'bin':[(.29,.05,1.05)],'binb':[(.29,.05,1.05)],'hydrant':[(.14,0,.75)],'stop':[(.03,0,2.9),(.22,2.3,2.8)],'parking':[(.03,0,2.3)],'bend':[(.03,0,2.8),(.25,2.25,2.7)],'table':[(.45,.68,.73)],'trampoline':[(1.45,.72,.78)],'woodpile':[(.42,0,1.3)],'planter':[(.45,0,.5)],'grill':[(.28,0,1.)],'parasol':[(.85,2.,2.3)]}
        for (x,z),h,t in zip(xz,y,T):
            for r,a0,a1 in B.get(t['what'],[]): m.box((x,h+(a0+a1)/2,z),(r,(a1-a0)/2,r),0,(60,62,60),PLAIN)
        o=m.arrays(); np.savez_compressed(occ,xyz=o['xyz'].astype('f4'),tri=o['tri'].astype('i4'),rgb=o['finish'][:,:3].astype('u1')); print('blockers',len(o['tri']),'triangles')
    from collections import Counter
    print(n,'rows',b,'bytes; meshes',os.path.getsize(out+'/meshes.bin'),'bytes',dict(Counter(t['what'] for t in T)))
    for p in parts: print('  ',p['name'],[(l['triangles'],l['desktop'],l['phone']) for l in p['levels']])
if __name__=='__main__': main()
