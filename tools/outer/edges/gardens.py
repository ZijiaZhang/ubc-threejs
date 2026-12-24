"""Behind the houses: board fences or hedges on the rear and side lines of the lots, garden sheds, and what people leave
standing on the grass. The lot of a house reaches as far back as halfway to the next house.

    lots(globals of layout.py)            adds to its items and things
    near, far = shed(x, z, yaw, ground, size, look, seed)
"""
import numpy as np
from shapely.geometry import Point, LineString, Polygon, box
from shapely import STRtree
from folders import THRIFT
from masonry import oc, K, ink, shade
FENCES=('greynew','cedar','brown')
KIND=(('table','trampoline','planter'),('woodpile','parasol','grill'))
def lots(G):
    R,off,free,runs,items,things=G['R'],G['off'],G['free'],G['runs'],G['items'],G['things']; T=STRtree(G['SOLID']); W=G['TW']; stat=dict(rear=0,side=0,sheds=0,garden=0); placed=[]
    drives=STRtree([LineString([(o['x'],o['z']),(o['x']+o['dir'][0]*15,o['z']+o['dir'][1]*15)]).buffer(o['width']/2+.3,cap_style='flat') for o in G['openings'] if o['kind']=='drive'])
    def stands(): return STRtree([LineString(i['line']).buffer(i.get('thick',.3)/2) for i in items if 'line' in i]+[Point(i['at']).buffer(i.get('radius',.3)) for i in items if 'at' in i])
    S=stands(); mine=[]
    def line(name,p,k,what):
        "one straight fence or hedge, only where nothing stands and never near another"
        p=np.asarray(p,float); L=float(np.hypot(*(p[-1]-p[0])))
        if L<4: return
        q=np.linspace(0,1,int(L/.4)+1)[:,None]; q=p[0]+(p[-1]-p[0])*q; ok=free(q[:,0],q[:,1],road=5.2,path=1.2,wall=.35,half=.12 if what!='hedge' else .5)
        for i,v in enumerate(q):
            if ok[i]:
                g=Point(v)
                if len(S.query(g,predicate='dwithin',distance=.55)) or len(W.query(g,predicate='dwithin',distance=.2)) or len(drives.query(g,predicate='intersects')) or any(m.dwithin(g,1.6) for m in mine): ok[i]=False
        for a,b in runs(ok):
            if (b-a)*.4<4.2: continue
            c=np.array([q[a],q[b-1]]); m=int(np.hypot(*(c[1]-c[0]))/5)+1; c=c[0]+(c[1]-c[0])*np.linspace(0,1,m+1)[:,None]; mine.append(LineString(c)); stat[name]+=(b-a)*.4
            id_='%s%04d_%d'%(name,k,a)
            if what=='hedge': items.append(dict(type='hedge',id=id_,line=c.round(3).tolist(),height=round(1.6+.7*R(k,a,91),2),thick=.95,leaf=('cedar','laurel','yew')[int(3*R(k,a,92))],loose=.25,face=2,step=1.6,seed=k+4000,skirt=0,hem=0,old=.4))
            else: items.append(dict(type='fence',id=id_,line=c.round(3).tolist(),height=round(1.5+.3*R(k,a,93),2),look=what,seed=k+a,side=1 if R(k,94)<.5 else -1))
    use=[]
    for i,(name,side,lo,hi,h) in enumerate(G['LOTS']):
        l=G['L'][name]; k=int(h['id']); c=np.array((h['poly'] if h['poly'].geom_type=='Polygon' else h['poly'].convex_hull).exterior.coords); d=l.near(c[:,0],c[:,1])[1]*side; front,back=d.min(),d.max(); mid=(lo+hi)/2; depth=back+13
        for v in np.arange(back+1.5,back+40,1.):                               # the next house behind, or a road
            q=Point(off(l,[mid],v,side)[0][0])
            if any(not G['SOLID'][j].equals(h['poly']) for j in T.query(q,predicate='dwithin',distance=5.)): depth=(back+v+5)/2; break
            if len(G['TR'].query(q,predicate='dwithin',distance=9.)): depth=v-1; break
        depth=float(np.clip(depth,back+3.5,back+17)); use.append((i,name,side,l,lo,hi,h,k,front,back,depth))
        u=R(k,95); what=FENCES[int(3*R(k,96))]
        if u<.48: line('rear',off(l,np.array([lo+.2,hi-.2]),depth,side)[0],k,what)
        elif u<.72: line('rear',off(l,np.array([lo+.2,hi-.2]),depth,side)[0],k,'hedge')
        u=R(k,97); d0=min(front+3.+3*R(k,98),back-1)
        if u<.62: line('side',np.array([off(l,[hi],v,side)[0][0] for v in(d0,depth-.1)]),k+1000,what if u<.40 else 'hedge')
    S=stands(); full=[]
    def clear(g,wall=.5):
        return not(len(S.query(g,predicate='intersects')) or len(T.query(g,predicate='dwithin',distance=wall)) or len(W.query(g,predicate='intersects')) or len(G['TR'].query(g,predicate='dwithin',distance=5.5)) or len(G['TP'].query(g,predicate='dwithin',distance=1.)) or len(drives.query(g,predicate='intersects')) or any(m.dwithin(g,.25) for m in mine) or any(q.dwithin(g,.5) for q in full))
    size=dict(table=1.35,trampoline=1.75,planter=.85,woodpile=.85,parasol=1.2,grill=.45)
    for i,name,side,l,lo,hi,h,k,front,back,depth in use:
        t=l.at([(lo+hi)/2])[1][0]; yaw=float(np.arctan2(t[1],t[0]))
        if R(k,101)<.40:                                                       # a shed in a rear corner
            w,b,hh=2.2+1.*R(k,102),1.7+.8*R(k,103),1.85+.25*R(k,104)
            for q in((lo+w/2+.9,hi-w/2-.9) if R(k,105)<.5 else (hi-w/2-.9,lo+w/2+.9)):
                p=off(l,[q],depth-b/2-.65,side)[0][0]; c,s=np.cos(yaw),np.sin(yaw); g=Polygon([p+np.array([c,s])*a*w/2+np.array([-s,c])*e*b/2 for a,e in((-1,-1),(1,-1),(1,1),(-1,1))])
                if clear(g.buffer(.25),.9) and np.ptp(G['ground'](*np.array(g.exterior.coords).T))<.7:
                    items.append(dict(type='shed',id='shed%03d'%k,at=p.round(3).tolist(),yaw=round(yaw+(np.pi if side>0 else 0),4),size=[round(w,2),round(b,2),round(hh,2)],look=int(4*R(k,106)),seed=k)); full.append(g); stat['sheds']+=1; break
        pool=KIND[i%2]; n=2+(R(k,107)<.45); order=sorted(range(3),key=lambda j:R(k,j,108))[:n]
        for j in order:
            what=pool[j]; r=size[what]
            for e in range(16):
                p=off(l,[lo+1.2+r+(hi-lo-2.4-2*r)*R(k*16+j,e,109)],back+1.2+r*.6+(max(.5,depth-back-2.2-1.2*r))*R(k*16+j,e,110)**1.3,side)[0][0]; g=Point(p).buffer(r)
                if what=='woodpile': g=g.buffer(-.15)
                if hi-lo>4+2*r and clear(g,.35):
                    sc=float(.90+.2*R(k,j,111)); q=.82+.36*R(k,j,112); tint=(q*(1+.10*(R(k,j,113)-.5)),q,q*(1-.12*(R(k,j,113)-.5))); things.append(dict(what=what,at=p.round(3).tolist(),yaw=round(yaw+(np.pi/2 if what=='woodpile' and R(k,115)<.5 else 0)+(.25 if what in('woodpile','planter') else 6.28)*(R(k,j,114)-.5),3),scale=(sc,sc,sc),tint=[round(v,3) for v in tint])); full.append(g); stat['garden']+=1; break
    G['stats'].update({k:round(v) for k,v in stat.items()})
WALLS=[((150,120,88),3),((128,140,132),0),((176,170,156),1),((104,74,58),0)]
def shed(x,z,yaw,ground,size,look,seed):
    "a garden shed: boards, a door with a cross, a low gable roof of shingles or tin"
    w,b,h=size; near,far=oc.Mesh(),oc.Mesh(); rng=np.random.default_rng(seed); u=np.array([np.cos(yaw),0,np.sin(yaw)]); v=np.array([-u[2],0,u[0]]); q=np.array([[x,z]]+[[x+u[0]*a*w/2+v[0]*e*b/2,z+u[2]*a*w/2+v[2]*e*b/2] for a in(-1,1) for e in(-1,1)]); g=ground(q[:,0],q[:,1]); y0=float(np.nanmax(g))+.06; low=float(np.nanmin(g))-.15; o=np.array([x,0,z]); P=lambda a,y,e: o+u*a+v*e+np.array([0,y,0])
    rgb,k=WALLS[look]; rgb=shade(rgb,rng.uniform(.85,1.1)); rise=.42*b/2+.12; roof=((92,86,80),13,2) if look%2==0 else ((126,132,130),2,None); A,B=w/2,b/2; r0,r1=.16,.13
    def face(m,p,c,kind):
        p=np.array(p); f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if f@(p.mean(0)-P(0,y0+h/2,0))>0 else p[::-1],c,kind)
    for m in(near,far):
        c=ink(rgb,k)
        for e in(-1,1): face(m,[P(-A,y0,e*B),P(A,y0,e*B),P(A,y0+h,e*B),P(-A,y0+h,e*B)],c,12)
        for a in(-1,1): face(m,[P(a*A,y0,-B),P(a*A,y0,B),P(a*A,y0+h,B),P(a*A,y0+h+rise,0),P(a*A,y0+h,-B)],c,12)
        for e in(-1,1): face(m,[P(-A-r0,y0+h-.10,e*(B+r1)),P(A+r0,y0+h-.10,e*(B+r1)),P(A+r0,y0+h+rise+.05,0),P(-A-r0,y0+h+rise+.05,0)],ink(shade(roof[0],rng.uniform(.9,1.1)),roof[2]) if roof[1]==13 else roof[0],roof[1])
        if m is far: continue
        for e in(-1,1):                                                      # the soffit, seen when the shed stands higher
            p=np.array([P(-A-r0,y0+h-.13,e*(B+r1)),P(A+r0,y0+h-.13,e*(B+r1)),P(A+r0,y0+h+rise+.02,0),P(-A-r0,y0+h+rise+.02,0)]); f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if f[1]<0 else p[::-1],shade(rgb,.5),K['timber'])
            face(m,[P(-A-r0,y0+h-.13,e*(B+r1)),P(A+r0,y0+h-.13,e*(B+r1)),P(A+r0,y0+h-.03,e*(B+r1)),P(-A-r0,y0+h-.03,e*(B+r1))],(196,192,184),K['timber'])
        for a in(-1,1):
            for e in(-1,1): p=np.array([P(a*(A+r0),y0+h-.13,e*(B+r1)),P(a*(A+r0),y0+h+.0,e*(B+r1)),P(a*(A+r0),y0+h+rise+.05,0),P(a*(A+r0),y0+h+rise-.08,0)]); f=np.cross(p[1]-p[0],p[2]-p[0]); m.poly(p if (f@u)*a>0 else p[::-1],(196,192,184),K['timber'])
        dw=min(.42,w*.2); da=(-.25+.5*rng.random())*w*.6; dc=shade((206,202,192) if look!=2 else (72,96,84),1.); s=-1
        face(m,[P(da-dw,y0+.02,s*(B+.02)),P(da+dw,y0+.02,s*(B+.02)),P(da+dw,y0+1.78,s*(B+.02)),P(da-dw,y0+1.78,s*(B+.02))],dc,K['timber'])
        for a0,a1,h0,h1 in((-dw,-dw+.09,.02,1.78),(dw-.09,dw,.02,1.78),(-dw,dw,.02,.12),(-dw,dw,1.68,1.78),(-dw,dw,.86,.96)): face(m,[P(da+a0,y0+h0,s*(B+.035)),P(da+a1,y0+h0,s*(B+.035)),P(da+a1,y0+h1,s*(B+.035)),P(da+a0,y0+h1,s*(B+.035))],shade(dc,.86),K['timber'])
        a=1 if rng.random()<.5 else -1; near.pane(*[P(a*(A+.02),y0+1.0+hh,ee*a) for ee,hh in((-.32,0),(.32,0),(.32,.5),(-.32,.5))][::-1],(36,42,44),dusk=False,night=False)
    for m in(near,far): m.box(P(0,(y0+low)/2,0),(A-.04,(y0-low)/2,B-.04),yaw,(96,94,90),K['plaster'],skip='bt')
    return near,far
if __name__=='__main__':
    from terrain import ground
    for k in range(4): a,b=shed(815,-350,.4,ground,(2.6,2.,1.95),k,k); print(a.triangles,b.triangles,oc.check(a.arrays()),oc.check(b.arrays()))
