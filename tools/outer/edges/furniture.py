"""Poles of the big streets, as street view shows them: writes them into work/things.json (marked furniture, its own old ones go first).

    python furniture.py        after layout.py, village/lanterns.py, ground/plan.py and woods/rows.py; then things.py

- University Boulevard: steel poles in the grass at the outer curb of both carriageways, each with an arm over the lane, two trolley wires and a lantern hung
  at the pole. The lanterns burn between the village gate and Acadia Road, as far as the page has live lamps to give.
- West 16th Avenue and South West Marine Drive: grey davit lamps at the outer edge, about 60 m apart, one carriageway half a step after the other. They stay dark.
- Traffic lights where Allison Road and Acadia Road cross the boulevard; wooden poles with wires along Western Parkway before the college.
- The page has room for 832 live lamps. Chancellor Boulevard had a lantern left and right at every place; now they stand in turns, which pays for the new ones.
"""
import json, os, pickle, sys
import numpy as np, shapely
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../ground']; sys.argv=sys.argv[:1]
from folders import OUTER
from terrain import CACHE, ground
from noise import cell
from roads import lines, HALF, places, big
from plan import WORK
from streets import Line
LIVE=18; STEP=46.; SPAN=(3.42,4.02)                                         # lanterns that burn; metres between poles; the two wires, from the pole
R=lambda *k: float(cell(*[np.int64(v) for v in k]))
right=lambda t: np.array([-t[1],t[0]])
def main():
    f=CACHE+'/things.json'; T=[t for t in json.load(open(f)) if not t.get('furniture')]; n0=len(T); L=lines(); out=[]
    # one lantern of every pair, left and right in turns
    at=np.array([t['at'] for t in T]); lamp=[i for i,t in enumerate(T) if t['what']=='lantern']; gone=set(); k=0
    for a in sorted(lamp,key=lambda i:T[i]['at'][0]):
        for b in lamp:
            if a<b and not {a,b}&gone and np.hypot(*(at[a]-at[b]))<11: k+=1; pair=sorted((a,b),key=lambda i:T[i]['at'][1]); gone.add(pair[k%2])
    T=[t for i,t in enumerate(T) if i not in gone]; print('lanterns gone',len(gone),'left',sum(t['what']=='lantern' for t in T))
    P=pickle.load(open(WORK+'/plan.pkl','rb')); flags=shapely.union_all([w['poly'] for w in P['walks']+P['plazas']]); shapely.prepare(flags); hard=shapely.union_all([d['poly'] for d in P['drives'] if d['poly'] is not None]+[p['poly'] for p in P['paths']]+[P['asphalt']]); shapely.prepare(hard)
    rows=np.load(OUTER+'/b/rows.npz'); tall=rows['h']>2.6; tree=shapely.STRtree(shapely.points(rows['x'][tall],rows['z'][tall])); lanes=shapely.MultiLineString([shapely.LineString(np.array(p,float)[:,:2]) for p in places['paths'] if len(p)>1]); shapely.prepare(lanes)
    body=shapely.union_all([shapely.Polygon([q[:2] for q in o]).buffer(0) for k in('homes','village') for o in json.load(open(OUTER+f'/parts/{k}/solid.json'))['outlines'] if len(o)>2]); shapely.prepare(body); other=[t['at'] for t in T if t['what'] in('lantern','hydrant','stop','parking')]
    def free(p,trunk=1.5,pave=.18): g=shapely.Point(p); return hard.distance(g)>pave and lanes.distance(g)>.9 and body.distance(g)>1.4 and not len(tree.query(g,predicate='dwithin',distance=trunk)) and all(np.hypot(p[0]-a,p[1]-b)>.9 for a,b in other)
    add=lambda what,p,yaw,**k: out.append(dict(what=what,at=[round(float(v),3) for v in p],yaw=round(float(yaw),4),furniture=True,**k))
    from highways import edges,Ground
    G=Ground()
    def level(p): v=float(ground(p[0],p[1])); return v if np.isfinite(v) else float(G(np.array([p[0]]),np.array([p[1]]))[0][0])
    def spans(what,W):
        "wires from pole to pole; W: points of the wire's middle"
        for a,b in zip(W[:-1],W[1:]):
            d=b-a; D=float(np.hypot(*d)); ya,yb=(level(p) for p in(a,b))
            if D>104 or D<8 or not np.isfinite(ya+yb): continue
            add(what,(a+b)/2,np.arctan2(d[1],d[0]),y=round((ya+yb)/2,3),pitch=round(float(np.arctan2(yb-ya,D)),4),scale=[round(D/22,3),1,1])
    # ---------------------------------------------------------------- the boulevard
    burn=[]
    carriage=[(n,L[n],HALF[n],0.,1e9) for n in('university_n','university_s')]
    for k,(p,) in enumerate(((big('university')[0],),(big('university')[1],))): l=Line(p); carriage.append(('golf%d'%k,l,None,1300.,2330.))
    for name,l,half,x0,x1 in carriage:
        wire=[]; seat=[]
        if half is None:
            q,Q,N,E,twin=edges(G,l)
        for s0 in np.arange(9.,l.length-6,STEP):
            best=None
            for d in np.arange(0,17,1.):
                for s in {s0+d,s0-d}:
                    if not 2<s<l.length-2: continue
                    p,t=l.at([s]); p,t=p[0],t[0]
                    if not x0<p[0]<x1: continue
                    if half is None:
                        i=int(np.argmin(np.abs(q-s))); sd=0 if twin[max(0,i-20):i+20,1].mean()>.5 else 1; e=E[i,sd]
                        if not np.isfinite(e): continue
                        n=right(t)*(1 if sd else -1); h=abs(e)
                    else: n=right(t); h=half
                    for o in(1.05,1.3,.85,1.6,1.9):
                        c=p+n*(h+o)
                        if free(c): cost=d+3*abs(o-1.05)+7*(flags.distance(shapely.Point(c))<.15); best=min(best or (1e9,),(cost,c.tolist(),t.tolist(),n.tolist(),float(s)),key=lambda v:v[0])
            if best is None: wire.append(None); continue
            _,c,t,n,s=best; c,t,n=map(np.array,(c,t,n)); yaw=np.arctan2(-n[1],-n[0]); add('trolley',c,yaw,tint=[round(.92+.16*R(int(c[0]),int(c[1]),5),3)]*3); wire.append(c-n*(SPAN[0]+SPAN[1])/2); seat.append((c,yaw))
            if half is not None: burn.append((abs(c[0]-905),c,yaw))
        W=[]
        for w in wire:
            if w is not None: W.append(w)
        spans('span',W); print(' ',name,round(l.length),'m',len(seat),'poles')
    for _,c,yaw in sorted(burn,key=lambda b:b[0])[:LIVE]: add('hang',c,yaw)
    # ---------------------------------------------------------------- the two big roads
    for name,(x0,x1),step in(('w16',(1345,2330),62.),('marine',(480,1300),64.)):
        n1=0
        for j,p in enumerate(big(name)):
            l=Line(p); q,Q,N,E,twin=edges(G,l)
            for s0 in np.arange(20+step*.5*(j%2),l.length-10,step):
                done=False
                for d in np.arange(0,14,2.):
                    for s in(s0+d,s0-d):
                        i=int(np.argmin(np.abs(q-s))); seen=twin[max(0,i-20):i+21]; sd=0 if seen[:,1].mean()>seen[:,0].mean() else 1; e=E[i,sd]
                        if done or not np.isfinite(e) or not x0<Q[i,0]<x1: continue
                        c=Q[i]+N[i]*(e+(1.5 if sd else -1.5)); g=shapely.Point(c)
                        if lanes.distance(g)<1.1 or len(tree.query(g,predicate='dwithin',distance=1.4)): continue
                        n=N[i]*(1 if sd else -1); add('davit',c,np.arctan2(-n[1],-n[0])+.06*(R(int(c[0]),int(c[1]),7)-.5),tint=[round(.9+.2*R(int(c[0]),int(c[1]),5),3)]*3); done=True; n1+=1
        print(' ',name,n1,'lamps')
    # ---------------------------------------------------------------- two crossings of the boulevard
    def curbside(name,x,o=.95):
        l=L[name]; s=np.arange(0,l.length,.5); p,t=l.at(s); i=int(np.argmin(np.abs(p[:,0]-x))); return p[i]+right(t[i])*(HALF[name]+o),t[i],p[i]
    def seek(name,x,reach=9,o=(.95,1.3,.75,1.7)):
        for d in np.arange(0,reach,.75):
            for v in(x+d,x-d):
                for a in o:
                    c,t,m=curbside(name,v,a)
                    if free(c,1.2,.1): return c,t,m
        return None
    for x_w,x_e,near_w,near_e in((797,851,842,812),(1062,1131,1105,1068)):
        for name,x,near in(('university_n',x_w,near_w),('university_s',x_e,near_e)):
            for what,v in(('signal',x),('post',near)):
                a=seek(name,v)
                if a is None: print('   no room for',what,name,v); continue
                c,t,_=a; n=right(t); add(what,c,np.arctan2(-n[1],-n[0])); other.append(c.tolist())
    for x in(817,): # two lamps back to back on the nose of the median
        a,b=(curbside(n,x)[2] for n in('university_n','university_s')); c=(a+b)/2; d=(b-a)/np.hypot(*(b-a)); add('davit',c,np.arctan2(d[1],d[0])); add('davit',c,np.arctan2(-d[1],-d[0]))
    # ---------------------------------------------------------------- wooden poles at Western Parkway
    l=L['western_pkwy_s']; W=[]
    for s0 in(28,70,112,154):
        for d in(0,2,-2,4,-4,6,-6):
            p,t=l.at([s0+d]); p,t=p[0],t[0]; c=next((p+right(t)*(HALF['western_pkwy_s']+o) for o in(1.1,1.5,2.,2.6) if free(p+right(t)*(HALF['western_pkwy_s']+o),1.3)),None)
            if c is not None: add('polecan' if s0==70 else 'pole',c,np.arctan2(t[1],t[0])+np.pi/2); W.append(c); break
    for a,b in zip(W[:-1],W[1:]):
        d=b-a; D=float(np.hypot(*d)); ya,yb=(float(ground(p[0],p[1])) for p in(a,b))
        if 12<D<51: add('wires',(a+b)/2,np.arctan2(d[1],d[0]),y=round((ya+yb)/2,3),pitch=round(float(np.arctan2(yb-ya,D)),4),scale=[round(D/10,3),1,1])
    for t in out:                                                # beyond the terrain of the homes the page's own ground counts
        if 'y' not in t: v=float(ground(*t['at'])); t.update({} if np.isfinite(v) else dict(y=round(float(G(*[np.array([a]) for a in t['at']])[0][0]),3)))
    T+=out; json.dump(T,open(f,'w')); c={}
    for t in out: c[t['what']]=c.get(t['what'],0)+1
    print(c,len(T),'things')
main()
