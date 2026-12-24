"""What stands on the grass behind the houses, as instances: mesh of each part at two levels, metres, foot at 0.

    table, trampoline, woodpile, planter, grill, parasol      f(level) -> Mesh, level 0 near, 1 far
"""
import numpy as np
import folders, codec  # folders finds the codec
from masonry import oc, bar, shade
M={n:i for i,n in enumerate(codec.MATERIALS)}; PAINT,PLAIN,TIMBER,METAL,CANVAS,CUT,BARK=[M[k] for k in('painted','plain','timber','metal','canvas','cut','bark')]
def ring(m,prof,n,rgb,kind,turn=0.,at=(0,0,0)):
    from things import lathe
    q=oc.Mesh(); lathe(q,prof,n,rgb,kind,turn=turn); o=q.arrays(); o['xyz']=(o['xyz']+np.array(at)).astype('f4'); m.add(o)
def table(level):
    "a round metal table with four chairs, one of them pushed back"
    m=oc.Mesh(); g=(74,78,76); n=(12,7)[level]
    ring(m,[(.0,.70,.7),(.56,.70,.7),(.56,.725),(.0,.727)] if level==0 else [(.56,.70,.7),(.56,.725),(0,.727)],n,(150,154,148),PAINT); ring(m,[(.24,.0,.8),(.22,.03),(.03,.06,.8),(.03,.70,.8)],(7,4)[level],g,PAINT)
    for k,(a,r) in enumerate(((.3,.86),(1.95,.80),(3.35,.98),(4.95,.83))):
        c,s=np.cos(a),np.sin(a); o=np.array([c*r,0,s*r]); yaw=a+(.35 if k==2 else 0); col=shade((168,160,140),(1,.92,1.06,.97)[k]); u=np.array([np.cos(yaw),0,np.sin(yaw)]); w=np.array([-u[2],0,u[0]])
        m.box(o+[0,.43,0],(.22,.018,.22),yaw,col,CANVAS,skip='' if level==0 else 'b'); m.box(o+u*.235+[0,.70,0],(.014,.20,.21),yaw,col,CANVAS,skip='b')
        if level==0:
            for e in(-1,1): bar(m,o+w*e*.21-u*.20,o+w*e*.21-u*.20+[0,.43,0],.012,g,PAINT,sides=3); bar(m,o+w*e*.21+u*.24,o+w*e*.21+u*.235+[0,.92,0],.012,g,PAINT,sides=3)
        else:
            for e in(-1,1): bar(m,o+w*e*.2,o+w*e*.2+[0,.43,0],.014,g,PAINT,sides=3)
    return m
def trampoline(level):
    m=oc.Mesh(); n=(14,8)[level]; R=1.72; y=.78
    ring(m,[(0,y-.02,1),(R-.26,y,1)][::-1],n,(30,32,36),CANVAS); ring(m,[(R-.26,y+.015),(R-.03,y+.02),(R,y-.05,.8),(R,y-.07,.7)] if level==0 else [(R-.26,y+.01),(R,y+.01),(R,y-.06,.8)],n,(38,70,122),CANVAS)
    if level==0: ring(m,[(R-.02,y-.06,.6),(.0,y-.045,.6)],n,(26,27,30),CANVAS)
    for k in range((6,4)[level]):
        a=k*2*np.pi/(6,4)[level]+.2; p=np.array([np.cos(a),0,np.sin(a)])*(R-.03); bar(m,p,p+[0,y-.05,0],.022,(140,144,146),METAL,sides=(4,3)[level]); bar(m,p*1.03+[0,y-.1,0],p*1.03+[0,2.55,0],.017,(60,62,66),PAINT,sides=3)
        if level==0: b=a+.32; q=np.array([np.cos(b),0,np.sin(b)])*(R-.03); bar(m,p,q,.02,(140,144,146),METAL,sides=3)
    a=np.linspace(0,2*np.pi,(18,8)[level]+1); P=np.stack([np.cos(a)*R*1.0,np.full(len(a),2.52),np.sin(a)*R*1.0],1)
    for p,q in zip(P[:-1],P[1:]): bar(m,p,q,.012,(44,46,50),PAINT,sides=3)
    return m
def woodpile(level):
    "split wood between posts under a bit of roof"
    m=oc.Mesh(); w,h,d=.72,1.12,.19; post=(120,104,84); rng=np.random.default_rng(8)
    m.box((0,h/2+.08,0),(w,h/2-.03,d-.02),0,(70,54,40),BARK,skip='b')
    for s in(-1,1): m.box((s*(w+.04),.68,0),(.035,.68,.05),0,post,TIMBER,skip='b')
    A=np.array([(-w-.16,1.30,.30),(w+.16,1.30,.30),(w+.16,1.44,-.28),(-w-.16,1.44,-.28)]); m.poly(A,(96,92,88),TIMBER); m.poly((A-[0,.03,0])[::-1],(70,62,52),TIMBER); m.poly([A[0]-[0,.05,0],A[1]-[0,.05,0],A[1],A[0]],(110,100,86),TIMBER)
    if level==0:
        for sg in(1,-1):
            y=.16; row=0
            while y<h+.02:
                x=-w+.07+.05*(row%2)
                while x<w-.04:
                    r=rng.uniform(.052,.078); k=5; t=np.arange(k)*2*np.pi/k+rng.random()*6; q=np.stack([x+r*np.cos(t)*rng.uniform(.85,1.1),y+r*np.sin(t),np.full(k,sg*(d+rng.uniform(.0,.035)))],1); m.poly(q if sg>0 else q[::-1],shade((196,158,112),rng.uniform(.62,1.12)),CUT); x+=.15
                y+=.135; row+=1
    else:
        for sg in(1,-1): q=np.array([(-w,.1,sg*(d+.01)),(w,.1,sg*(d+.01)),(w,h+.05,sg*(d+.01)),(-w,h+.05,sg*(d+.01))]); m.poly(q if sg>0 else q[::-1],(140,110,78),CUT)
    return m
def _blade(m,root,way,length,rise,droop,half,col):
    "one leaf that bends outward, seen from both sides, lighter to its tip"
    t=np.array([np.cos(way),0,np.sin(way)]); s=np.array([-t[2],0,t[0]]); p=root+t*length*.55+[0,rise,0]; e=root+t*length+[0,rise*droop,0]; v=np.array([root,p-s*half,e,p+s*half]); N=t*.45+[0,1,0]; N=np.repeat((N/np.linalg.norm(N))[None],4,0)
    T=np.array([(0,1,2),(0,2,3)]); f=np.cross(v[2]-v[1],v[3]-v[1]); T=T if f[1]>0 else T[:,::-1]; C=np.array([shade(col,k) for k in(.55,.98,1.16,1.)]); m.tris(v,T,C,PLAIN,N); m.tris(v-[0,.002,0],T[:,::-1],C*.74,PLAIN,N)
def planter(level):
    "a raised bed of boards with rows of greens in it, some missing"
    m=oc.Mesh(); w,d,h=.72,.42,.38; wood=(140,112,80); rng=np.random.default_rng(4); soil=(112,90,68); y=h-.045
    for sg in(-1,1): m.box((0,h/2,sg*d),(w+.02,h/2,.02),0,shade(wood,.95+.05*sg),TIMBER,skip='b'); m.box((sg*w,h/2,0),(.02,h/2,d-.02),0,shade(wood,.9),TIMBER,skip='b')
    m.poly([(-w,y,d),(w,y,d),(w,y,-d),(-w,y,-d)],soil,PLAIN); row=[(104,132,58),(74,98,46),(128,140,70)]
    for j in range(3):
        for k in range((5,3)[level]):
            if level==0 and (j,k) in((0,3),(1,0),(2,4)): continue
            x=(k-2)*.27+rng.uniform(-.04,.04) if level==0 else (k-1)*.42+(j-1)*.10; z=(j-1)*.255+rng.uniform(-.03,.03); g=shade(row[j],rng.uniform(.88,1.14)); r=rng.uniform(.8,1.2); a=rng.random()*6.283; o=np.array([x,y-.01,z])
            if level:                                                                       # a low mound of each
                n=5; q=a+np.arange(n)*2*np.pi/n; R=.19*rng.uniform(.75,1.2,n); E=np.stack([x+R*np.cos(q),np.full(n,y-.01),z+np.minimum(R,.13)*np.sin(q)],1); top=np.array([x+rng.uniform(-.04,.04),y+(.10,.15,.07)[j]*r,z]); V=np.concatenate([E,top[None]]); N=V-(o-[0,.08,0]); N/=np.linalg.norm(N,axis=1)[:,None]; T=np.array([(i,n,(i+1)%n) for i in range(n)]); f=np.cross(V[T[0,1]]-V[T[0,0]],V[T[0,2]]-V[T[0,0]]); m.tris(V,T if f[1]>0 else T[:,::-1],np.array([shade(g,.62)]*n+[shade(g,1.12)]),PLAIN,N); continue
            if j==1:                                                                        # upright, narrow
                for i in range(6): _blade(m,o,a+i*2.4,rng.uniform(.07,.13)*r,rng.uniform(.15,.24)*r,.93,.017,shade(g,rng.uniform(.88,1.12)))
            else:                                                                           # broad heads of salad and chard
                for i in range(8): q=i>4; _blade(m,o,a+i*(1.257 if not q else 2.1)+rng.uniform(-.25,.25),(.055 if q else rng.uniform(.105,.155))*r,(.095 if q else rng.uniform(.045,.075))*r*(1.5 if j==0 else 1),.8 if q else .62,(.032 if q else .047)*r,shade(g,(1.12 if q else rng.uniform(.84,1.08))))
    return m
def grill(level):
    "a gas grill under its lid, side shelves, on two wheels"
    m=oc.Mesh(); k=(40,42,44); n=(9,5)[level]
    m.box((0,.40,0),(.30,.36,.22),0,k,PAINT,skip='b'); m.box((0,.80,0),(.62,.018,.24),0,(120,122,122),METAL,skip='' if level==0 else 'b')
    a=np.linspace(0,np.pi,n+1); V=np.array([(sx*.32,.82+.24*np.sin(t),.25*np.cos(t)) for sx in(-1,1) for t in a]); i=np.arange(n); T=np.concatenate([np.stack([i,i+1,i+n+2],1),np.stack([i,i+n+2,i+n+1],1)]); N=np.array([(0,np.sin(t),np.cos(t)) for sx in(-1,1) for t in a]); f=np.cross(V[T[0,1]]-V[T[0,0]],V[T[0,2]]-V[T[0,0]]); m.tris(V,T if f@N[T[0]].sum(0)>0 else T[:,[0,2,1]],shade(k,1.2),PAINT,N)
    for sx in(-1,1): p=V[:n+1] if sx<0 else V[n+1:]; f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if f[0]*sx>0 else p[::-1],k,PAINT)
    bar(m,(-.22,.93,.27),(.22,.93,.27),.013,(168,170,170),METAL,sides=(5,3)[level])
    if level==0:
        for s in(-1,1): ring(m,[(.0,-.02),(.09,-.02),(.09,.02),(0,.02)],8,(24,24,25),PLAIN,at=(s*.26,.09,.20)) if False else m.box((s*.31,.08,.18),(.02,.08,.08),0,(24,24,25),PLAIN)
        for s in(-.18,0,.18): m.box((s,.735,.235),(.022,.022,.018),0,(150,152,152),METAL)
    return m
def parasol(level):
    "a garden umbrella, half the time the only colour in a garden"
    m=oc.Mesh(); n=8; R=1.18; c=(186,172,140); ring(m,[(.24,0,.8),(.23,.07,.9),(.03,.10,.7)],(8,4)[level],(96,96,94),PLAIN); bar(m,(0,.05,0),(0,2.38,0),.021,(150,126,96),TIMBER,sides=(6,3)[level]); a=np.arange(n)*2*np.pi/n+.2; top=np.array([0,2.42,0]); E=np.stack([R*np.cos(a),np.full(n,1.98),R*np.sin(a)],1)
    for i in range(n):
        j=(i+1)%n; q=[(E[i],top,E[j])] if level else [(E[i],(E[i]+top)/2+[0,-.03,0],(E[j]+top)/2+[0,-.03,0],E[j]),((E[i]+top)/2+[0,-.03,0],top,(E[j]+top)/2+[0,-.03,0])]
        for p in q: p=np.array(p); m.poly(p,shade(c,.96+.06*(i%2)),CANVAS); m.poly((p-[0,.006,0])[::-1],shade(c,.55),CANVAS)
        if level==0: d=np.array([0,-.15,0]); p=np.array([E[i]+d,E[i],E[j],E[j]+d]); f=np.cross(p[1]-p[0],p[2]-p[0]); o=E[i]+E[j]; p=p if f@(o*[1,0,1])>0 else p[::-1]; m.poly(p,shade(c,.88),CANVAS); m.poly((p*[.995,1,.995])[::-1],shade(c,.6),CANVAS)
    return m
YARD=dict(table=table,trampoline=trampoline,woodpile=woodpile,planter=planter,grill=grill,parasol=parasol)
if __name__=='__main__':
    for k,f in YARD.items(): a,b=f(0),f(1); print(k,a.triangles,b.triangles,oc.check(a.arrays()),oc.check(b.arrays()),a.arrays()['xyz'].min(0).round(2),a.arrays()['xyz'].max(0).round(2))
