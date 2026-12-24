"""Where every hedge, wall, fence, gate and opening of the outer map stands.

    python layout.py [picture.png]      -> work/layout.json, parts/edges/openings.json, parts/edges/fronts.json

Lot by lot along each street of the homes: what the 2016 height survey shows on
the lot line decides between hedge, low hedge, wall, rails and open lawn. The
pieces of the hedge survey that are not on a lot line become side and back
hedges. Everything keeps clear of road and path lines, paving, houses and the
drives; every lot has an open way of 1.3 m or more.
"""
import json, sys, os
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from streets import *
from terrain import ground, paved as paved_, CACHE
from noise import noise, cell
from folders import PARTS as OUT, EDGE, OUTER
import seen as by_hand
import gardens as behind
VILLAGE=EDGE+'/village/village.json'
# lot line from the road line: right hand, left hand of the walk. None: no lots there (median, wood).
FACE={'acadia_north':(8.2,6.7),'newton':(6.7,7.5),'kingston':(6.7,7.4),'western_crescent':(7.2,6.8),'wesbrook_cres_north':(12.,10.7),
 'wesbrook_cres_south':(7.4,8.2),'western_pkwy':(13.6,6.8),'allison':(6.8,6.9),'knox':(6.8,6.6),'acadia_south':(8.,7.4),'campus':(6.6,6.8),
 'wycliffe':(6.8,6.8),'college_highroad':(11.5,11.),'mcmaster':(6.5,6.6),'chancellor_w':(7.4,None),'chancellor_e':(8.3,None)}
NORTH={'acadia_north','newton','kingston','western_crescent','wesbrook_cres_north'}
R=lambda *k: float(cell(*[np.int64(v) for v in k]))                      # a dice that always falls the same way
def pick(u,table):
    for w,v in table:
        if u<w: return v
        u-=w
    return table[-1][1]
L=lines(); HOUSES=[]
for b in json.load(open(SURVEY+'houses.json'))['buildings']:
    if not b['region'].startswith(('uel','point_grey')) or b['x']>1500: continue
    p=unary_union([Polygon(q['corners']).buffer(.01) for q in b['parts']]); HOUSES.append(dict(id=b['id'],x=b['x'],z=b['z'],poly=p,region=b['region']))
SOLID=[h['poly'] for h in HOUSES]
for b in places['buildings']:
    for q in b['polygons']:
        q=q[0] if isinstance(q[0][0],(list,tuple)) else q
        if len(q)>3: SOLID.append(Polygon(q).buffer(0))
for v in json.load(open(VILLAGE,encoding='utf8')):
    a=np.radians(v['turn']); u=np.array([np.cos(a),np.sin(a)])*v['w']/2; w=np.array([-np.sin(a),np.cos(a)])*v['d']/2; c=np.array([v['x'],v['z']]); SOLID.append(Polygon([c+u+w,c+u-w,c-u-w,c-u+w]))
if os.path.exists(OUTER+'/parts/homes/solid.json'): SOLID+=[Polygon([q[:2] for q in o]).buffer(0) for o in json.load(open(OUTER+'/parts/homes/solid.json'))['outlines'] if len(o)>2]      # the homes as they are built, chimneys and wings too
SOLID=[s for s in SOLID if not s.is_empty]; TS=STRtree(SOLID)
ROADS=[LineString(r) for r in places['roads'] if len(r)>1]; PATHS=[LineString(r) for r in places['paths'] if len(r)>1]
TR,TP=STRtree(ROADS),STRtree(PATHS)
WAYS=[]                                                                    # steps of doors and forecourts of garages, once the homes are built
if os.path.exists(OUTER+'/parts/homes/homes.json'):
    for h in json.load(open(OUTER+'/parts/homes/homes.json')):
        for d in h['doors']: q,o=[np.array(d[k],float)[[0,-1]] for k in('foot','out')]; WAYS.append(LineString([q-o*.6,q+o*1.1]).buffer(.5,cap_style='flat'))
        for d in h['garages']: q,o=np.array([d['x'],d['z']],float),np.array(d['out'],float)[[0,-1]]; WAYS.append(LineString([q+o*.3,q+o*4.5]).buffer(d['width']/2-.1,cap_style='flat'))
TW=STRtree(WAYS)
def free(x,z,road=4.75,path=1.15,wall=.75,half=.55,paved=True):
    "which points a hedge may stand on"
    x=np.asarray(x,float); z=np.asarray(z,float); P=[Point(a,b) for a,b in zip(x,z)]; ok=np.ones(len(x),bool)
    for t,g,d in((TR,ROADS,road),(TP,PATHS,path+half-.5),(TS,SOLID,max(.06,wall+half-.5)),(TW,WAYS,half)):
        i,_=t.query(P,predicate='dwithin',distance=d); ok[i]=False
    if paved:
        ok&=~paved_(x,z,half+.2)
    return ok
def runs(m):
    d=np.diff(np.concatenate([[0],np.asarray(m,int),[0]])); return list(zip(np.flatnonzero(d==1),np.flatnonzero(d==-1)))
# ---- frontages ---------------------------------------------------------------
items=[]; openings=[]; fronts=[]; stats={}; covered=[]; LOTS=[]
def off(l,s,o,side):
    p,t=l.at(s); n=np.stack([-t[:,1],t[:,0]],1)*side; return p+n*o,n
_d={n:np.abs(l.near([h['x'] for h in HOUSES],[h['z'] for h in HOUSES])[1]) for n,l in L.items()}
nearest={}
for i,h in enumerate(HOUSES):
    b=min((_d[n][i],n) for n in L)
    if b[0]<62: nearest[h['id']]=b[1]
def span(l,poly):
    c=np.array((poly if poly.geom_type=='Polygon' else poly.convex_hull).exterior.coords); q=l.near(c[:,0],c[:,1])[0]; return q.min(),q.max()
LEAVES=[(.52,'cedar'),(.24,'laurel'),(.12,'box'),(.12,'yew')]
def frontage(name,side,a,b,house):
    "one lot between arc lengths a and b"
    l=L[name]; key=(house['id'] if house else int(a)+7000, 1 if side>0 else 2); o=FACE[name][0 if side>0 else 1]; north=name in NORTH
    s=np.arange(a,b+.01,.5)
    if len(s)<4: return
    prof=[]
    for d in(-.2,.3,.8,1.3):
        p,_=off(l,s,o+d,side); prof.append(height(p[:,0],p[:,1]))
    prof=np.array(prof); hs=prof.max(0); low=prof.min(0)                    # tallest and lowest thing on a strip across the lot line
    p,n=off(l,s,o+.5,side); ok=free(p[:,0],p[:,1])
    tree=hs>=4.6; hedge=(hs>=1.1)&~tree; f=hedge[~tree].mean() if (~tree).sum()>5 else (.55 if north else .4); H=np.median(hs[hedge]) if hedge.sum()>5 else (2.4 if north else 1.7)
    u=R(*key,1); W=b-a
    # openings: the drive beside the house where the survey is lowest, the garden path before the door
    cut=[]
    if house:
        h0,h1=span(l,house['poly']); mid=(h0+h1)/2
        w=(4.6 if north else 3.6)+.5*R(*key,2); best=None
        for q in np.arange(a+w/2+.9,b-w/2-.9,.5):
            m=np.abs(s-q)<w/2; 
            if not ok[m].all(): continue
            beside=max(0,min(q+w/2,h1)-max(q-w/2,h0))/w; e=np.clip(hs[m],0,4).mean()*.55+beside*.9+.4*R(*key,int(q*2))
            if best is None or e<best[0]: best=(e,q)
        if best: cut.append(dict(kind='drive',s=best[1],w=w,gate=north and R(*key,3)<(.75 if name in('newton','acadia_north') else .35)))
        q=np.clip(mid+(R(*key,4)-.5)*3,a+2.2,b-2.2); shared=f>.52 and cut and not cut[0]['gate'] and R(*key,23)<.55     # the drive is also the way to the door
        for step in () if shared else(0,1.5,-1.5,3,-3,4.5,-4.5,6,-6):
            if a+1.5<q+step<b-1.5 and all(abs(q+step-c['s'])>c['w']/2+2.3 for c in cut) and ok[np.abs(s-q-step)<.8].all(): cut.append(dict(kind='path',s=float(q+step),w=1.35+.25*R(*key,5),gate=False)); break
        for c in cut:
            pt,nn=off(l,[c['s']],o,side); openings.append(dict(house=house['id'],street=name,kind=c['kind'],x=round(float(pt[0,0]),2),z=round(float(pt[0,1]),2),dir=[round(float(v),3) for v in nn[0]],width=round(c['w'],2),gate=bool(c['gate'])))
    elif W>22: cut.append(dict(kind='gap',s=(a+b)/2+(R(*key,6)-.5)*W*.4,w=1.6,gate=False))
    blocked=~ok
    for c in cut: blocked|=np.abs(s-c['s'])<c['w']/2+(.45 if c['kind']=='drive' else .1)
    # what stands on the line
    share_low=((hs>=.42)&(hs<1.)).sum()/max(1,(~tree).sum())
    if f>.84 or (f>.62 and u<.4): mode='hedge'
    elif f>.3: mode='part'
    elif share_low>.35 or u<.42: mode='low'
    else: mode='open'
    if not house and f<.3: mode='open' if share_low<.3 else 'low'
    leaf=pick(R(*key,7),LEAVES if not (north or name.startswith('wesbrook')) else [(.72,'cedar'),(.14,'laurel'),(.14,'yew')]); loose=[.08,.15,.3,.55][int(4*R(*key,8)**1.4)]
    Hh=float(np.clip(H*.96,1.05,3.3 if north else 2.7)); 
    if name=='wesbrook_cres_south' and side>0: leaf,loose,Hh='shaggy',1.,3.4
    if name=='newton': Hh=float(np.clip(H*1.02,2.0,3.0))
    if not north and not name.startswith('wesbrook') and (H<1.9 or R(*key,51)<.6):         # most front hedges of the east are laurel or box to the hip
        Hh=1.0+.24*R(*key,52); leaf=pick(R(*key,53),[(.46,'laurel'),(.30,'box'),(.14,'yew'),(.10,'cedar')])
    if leaf=='box': Hh=min(Hh,1.3)
    if leaf=='laurel' and not north: Hh=min(Hh,2.2)
    wall=None; v=R(*key,9)
    if mode in('hedge','part'):
        pw=.62 if name=='newton' else .34 if north else .16
        if v<pw and not leaf=='shaggy': wall=pick(R(*key,10),[(.5,'field'),(.25,'block'),(.25,'render')]); wh=.45+.4*R(*key,11)
        if name=='newton' and wall: wall,wh=('boulder',.72+.22*R(*key,11)) if n[:,1].mean()>0 else ('render',.55+.3*R(*key,11))     # stones as they came out of the fields on the south side, plaster opposite
    if mode=='low': kind=pick(v,[(.40,'lowhedge'),(.22,'field'),(.16,'block'),(.10,'render'),(.12,'rail')])
    elif mode=='open': kind=pick(v,[(.12,'field'),(.10,'rail'),(.78,'none')])
    # stretches between the openings
    for i,j in runs(~blocked):
        if j-i<6: continue
        pieces=[(i,j,'hedge')] if mode=='hedge' else []
        if mode=='part':
            g=hs[i:j]; m=((g>=1.)&(g<6)).astype(float)                      # a hedge along the whole stretch, along one end of a long one, or a wall and nothing
            if m.mean()>.68: pieces=[(i,j,'hedge')]
            elif j-i>24 and max(m[:14].mean(),m[-14:].mean())>.6: e=max(12,int(m.sum())); pieces=[(i,i+e,'hedge')] if m[:14].mean()>m[-14:].mean() else [(j-e,j,'hedge')]
            elif wall: pieces=[(i,j,wall)]
            elif u<.55: pieces=[(i,j,'lowhedge')]
            if wall and pieces and pieces[0][:2]!=(i,j): e,q,_=pieces[0]; pieces.append((q,j,wall) if e==i else (i,e,wall))
        if mode in('low','open') and kind!='none': pieces=[(i,j,kind)]
        for e,q,k in pieces:
            S0,S1=s[e],s[q-1]; n_=max(2,int((S1-S0)/3)+1); line=np.linspace(S0,S1,n_)
            if k in('hedge','lowhedge'):
                hh=Hh if k=='hedge' else .65+.35*R(*key,12); th=(1.0+.25*R(*key,13)) if k=='hedge' else .75; lf=leaf if k=='hedge' else pick(R(*key,14),[(.5,'box'),(.2,'laurel'),(.3,'yew')])
                back=.08 if wall and k=='hedge' else 0
                pts,_=off(l,line,o+th/2+back+(.05 if not wall else .1),side)
                items.append(dict(type='hedge',id='%s%s%04d'%(name,'r' if side>0 else 'l',int(S0*2)),line=pts.round(3).tolist(),height=round(hh,2),thick=round(th,2),leaf=lf,loose=loose if k=='hedge' else .12,face=-side,seed=int(house['id'] if house else a)+int(S0)*3+(500 if side<0 else 0),skirt=round(wh,2) if wall and k=='hedge' else 0,hem=(.35 if R(*key,15)>.8 and not wall and hh>1.6 else 0),old=R(*key,16)))
                covered.append(LineString(pts).buffer(1.7,cap_style='flat'))
                stats[k]=stats.get(k,0)+S1-S0
            if k in('field','block','render','rail','boulder') or (wall and k=='hedge'):
                w_=wall if k=='hedge' else k; hw=wh if k=='hedge' or mode=='part' else (.45+.35*R(*key,17) if k!='rail' else 1.1); pts,_=off(l,line,o+.2,side)
                items.append(dict(type='rail' if w_=='rail' else 'wall',look=w_,id='%s%s%04dw'%(name,'r' if side>0 else 'l',int(S0*2)),line=pts.round(3).tolist(),height=round(hw,2),seed=int(house['id'] if house else a)*7+int(S0),side=-side,ends=[bool(e==i),bool(q==j)])); stats[w_]=stats.get(w_,0)+S1-S0
                if k!='hedge': covered.append(LineString(pts).buffer(1.3,cap_style='flat'))
    # pillars and gates of closed drives
    for c in cut:
        if c['kind']!='drive': continue
        pil=c['gate'] or (mode!='open' and R(*key,18)<(.6 if wall else .16))
        if pil:
            hp=1.85+.35*R(*key,19) if c['gate'] else min(1.45,Hh) if mode=='hedge' else .9+.3*R(*key,19); look=wall or pick(R(*key,20),[(.45,'field'),(.3,'block'),(.25,'render')])
            for e in(-1,1):
                pt,nn=off(l,[c['s']+e*(c['w']/2+.28)],o+.25,side)
                if free(pt[:,0],pt[:,1],half=.25)[0]: items.append(dict(type='pillar',look=look,id='%s%s%04dp'%(name,'r' if side>0 else 'l',int(c['s']*4)+e),at=pt[0].round(3).tolist(),dir=nn[0].round(4).tolist(),height=round(hp,2),seed=int(key[0])))
        if c['gate']:
            pts,nn=off(l,[c['s']-c['w']/2,c['s']+c['w']/2],o+.25,side); items.append(dict(type='gate',id='%s%s%04dg'%(name,'r' if side>0 else 'l',int(c['s']*4)),line=pts.round(3).tolist(),height=round(1.6+.35*R(*key,21),2),look=pick(R(*key,22),[(.4,'bars'),(.35,'panel'),(.25,'slats')]),seed=int(key[0]),side=-side))
        c['mode']=mode
def pkwy_fence():
    "the board fences behind the lawn strip on the west side of Western Parkway"
    l=L['western_pkwy']; o=FACE['western_pkwy'][0]; s=np.arange(30,l.length-60,.5); p,n=off(l,s,o,1); ok=free(p[:,0],p[:,1],half=.2,wall=.4); x=0
    for i,j in runs(ok):
        q=s[i]
        while q<s[j-1]-3:                                                     # one neighbour after the other
            w=min(17+9*R(int(q),31),s[j-1]-q); 
            if s[j-1]-q-w<4: w=s[j-1]-q
            u=R(int(q),32); a,b=q+(.05 if u<.8 else .8),q+w-1.4*(R(int(q),35)<.7)
            pts,_=off(l,np.linspace(a,b,max(2,int((b-a)/6)+1)),o,1)
            if u<.80: items.append(dict(type='fence',id='pkwy%04d'%int(q*2),line=pts.round(3).tolist(),height=round(1.65+.25*R(int(q),33),2),look='new' if u<.24 else 'old' if u<.6 else 'brown',seed=int(q),side=-1)); stats['fence']=stats.get('fence',0)+b-a
            else: items.append(dict(type='hedge',id='pkwy%04d'%int(q*2),line=pts.round(3).tolist(),height=round(1.8+.8*R(int(q),33),2),thick=1.1,leaf='laurel' if u<.9 else 'cedar',loose=.7,face=-1,seed=int(q),skirt=0,hem=0,old=.5)); stats['hedge']=stats.get('hedge',0)+b-a
            covered.append(LineString(pts).buffer(1.7,cap_style='flat')); q+=w
def streets_():
    for name,l in L.items():
        for side in(1,-1):
            o=FACE[name][0 if side>0 else 1]
            if o is None: continue
            s=np.arange(0,l.length+.1,2.); p,n=off(l,s,o,side); fronts.append(dict(street=name,side='right' if side>0 else 'left',face=p[::2].round(2).tolist()))
            if name=='western_pkwy' and side>0: continue
            hs=[]
            for h in HOUSES:
                if nearest.get(h['id'])!=name: continue
                q,d=l.near(h['x'],h['z'])
                if np.sign(d[0])!=side: continue
                hs.append((*span(l,h['poly']),h))
            hs.sort(key=lambda t:t[0]); lots=[]; first,last=5.,l.length-5.
            for i,(a,b,h) in enumerate(hs):
                lo=max(a-(9 if name in NORTH else 6),first) if i==0 else (hs[i-1][1]+a)/2; hi=min(b+(9 if name in NORTH else 6),last) if i==len(hs)-1 else (b+hs[i+1][0])/2
                if i and a-hs[i-1][1]>26: lo=a-(9 if name in NORTH else 6)
                if i<len(hs)-1 and hs[i+1][0]-b>26: hi=b+(9 if name in NORTH else 6)
                if hi-lo>7: lots.append((lo,hi,h))
            e=first
            for lo,hi,h in lots+[(last,last,None)]:
                if lo-e>6: frontage(name,side,e,lo,None)
                if h: frontage(name,side,lo,hi,h); LOTS.append((name,side,lo,hi,h))
                e=max(e,hi)
# ---- side and back hedges of the survey ---------------------------------------
def rest():
    H=json.load(open(SURVEY+'hedges.json'))['hedges']; H=[h for h in H if h['area'] in('uel_west','uel_north','uel_middle','village') and h['kind']!='tree row']; tot=0; on=0; use=[]
    U=unary_union(covered); drives=unary_union([LineString([(o['x'],o['z']),(o['x']+o['dir'][0]*16,o['z']+o['dir'][1]*16)]).buffer(o['width']/2+.35,cap_style='flat') if o['kind']=='drive' else LineString([(o['x'],o['z']),(o['x']+o['dir'][0]*4,o['z']+o['dir'][1]*4)]).buffer(.75,cap_style='flat') for o in openings])
    stand=unary_union([LineString(i['line']).buffer(.8) for i in items if 'line' in i])
    for h in H:
        g=LineString([h['a'],h['b']]); tot+=g.length; c=g.intersection(U).length
        if c>.55*g.length: on+=g.length; continue
        
        if g.length>.5: use.append(h)
    # end to end
    P=[[np.array(h['a'],float),np.array(h['b'],float),h['height'],h['width'],h['area']] for h in use]
    def joined(a,b):
        if min(abs(a[i]-b[j]).max() for i in(0,1) for j in(0,1))>3.2 or a[4]!=b[4]: return None
        la,lb=np.hypot(*(a[1]-a[0])),np.hypot(*(b[1]-b[0])); ua,ub=(a[1]-a[0])/la,(b[1]-b[0])/lb
        if abs(ua@ub)<.955: return None
        d,s,t=min((np.hypot(*(p-q)),s,t) for s,p in((0,a[0]),(1,a[1])) for t,q in((0,b[0]),(1,b[1]))); far=b[1-t]
        if d>=3.2 or abs((far-a[0])@np.array([-ua[1],ua[0]]))>=1.6: return None
        return [a[0] if s==1 else a[1],far,(a[2]*la+b[2]*lb)/(la+lb),(a[3]*la+b[3]*lb)/(la+lb),a[4]]
    i=0
    while i<len(P):
        for j in range(i+1,len(P)):
            q=joined(P[i],P[j])
            if q: P[i]=q; P.pop(j); break
        else: i+=1
    kept=0; touch=[LineString(i['line']).buffer(i.get('thick',.4)/2) for i in items if 'line' in i]
    for k,(a,b,h,w,area) in enumerate(P):
        n=max(3,int(np.hypot(*(b-a))/.5)+1); q=np.linspace(0,1,n)[:,None]; p=a+(b-a)*q; key=(int(a[0]*10),int(a[1]*10)); th=.95+.3*R(*key,41); ok=free(p[:,0],p[:,1],road=5.2 if area!='village' else 4.4,half=th/2)
        P_=[Point(*v) for v in p]; ok&=np.array([not drives.dwithin(v,th/2) and not stand.dwithin(v,th/2-.3) for v in P_])
        ln=np.hypot(*(b-a))
        if ln>17: g0=.3+.4*R(*key,42); ok&=np.abs(q[:,0]-g0)*ln>.8                       # a way through long ones
        for i,j in runs(ok):
            m=(j-i-1)*.5
            if m<3.: continue
            pts=np.array([p[i],p[j-1]]); u_=(pts[1]-pts[0])/np.hypot(*(pts[1]-pts[0])); hold=0
            for e,sg in((0,-1),(1,1)):                                        # grow each end until it meets a hedge, a wall or a house
                for g_ in np.arange(0,4.6,.25):
                    q_=pts[e]+u_*sg*g_; v=Point(q_)
                    if any(k_.dwithin(v,.55) for k_ in touch): pts[e]=pts[e]+u_*sg*max(0,g_-.05); hold+=1; break
                    if not free([q_[0]],[q_[1]],half=th/2)[0]:
                        if len(TS.query(v,predicate='dwithin',distance=1.35)): pts[e]=pts[e]+u_*sg*max(0,g_-.25); hold+=1
                        break
                    if drives.dwithin(v,th/2): break
            m=float(np.hypot(*(pts[1]-pts[0])))
            if m<6. and not hold: continue
            if m>6.5: n_=int(m/4)+1; pts=pts[0]+(pts[1]-pts[0])*np.linspace(0,1,n_+1)[:,None]
            touch.append(LineString(pts).buffer(th/2)); mid=pts.mean(0); near=min(((abs(l.near(*mid)[1][0]),n_) for n_,l in L.items()),key=lambda t:t[0]); l=L[near[1]]; face=0 if near[0]<15 else 2
            hh=float(np.clip((h-.15)*(.9 if h>3.6 else 1),1.1,3.3 if l is not None and near[1] in NORTH|{'wesbrook_cres_south'} else 2.4)); lf=pick(R(*key,43),[(.55,'cedar'),(.25,'laurel'),(.1,'shaggy'),(.1,'yew')]); 
            items.append(dict(type='hedge',id='side%03d_%d'%(k,i),line=pts.round(3).tolist(),height=round(hh,2),thick=round(th,2),leaf=lf,loose=1. if lf=='shaggy' else [.1,.2,.4,.7][int(4*R(*key,44))],face=face,seed=k+3000,skirt=0,step=1.6,hem=.4 if R(*key,45)>.8 and hh>1.6 else 0,old=R(*key,46))); kept+=m
    stats['survey']=round(tot); stats['survey on lot lines']=round(on); stats['survey as side hedges']=round(kept)
def mall():
    "east side of Wesbrook Mall: where the paving ends, and what stands behind the curb (seen.bank)"
    Z=np.arange(-662,-138,2.); line=np.array([(380,-655),(399,-589),(413,-531),(432,-440),(437,-415),(440,-398),(446,-341),(457,-273),(466,-230),(472,-204),(490,-152),(497,-141)],float); edge=[]
    for z in Z:
        x0=np.interp(z,line[:,1],line[:,0]); xs=np.arange(x0,x0+16,.25); _,k=ground(xs,np.full(len(xs),z),True); m=(k>=10)&(k<=17); j=np.flatnonzero(~m); edge.append(xs[j[0]] if len(j) else np.nan)
    edge=np.array(edge); g=np.isfinite(edge); edge=np.interp(Z,Z[g],edge[g]); from scipy.ndimage import median_filter,uniform_filter1d
    edge=uniform_filter1d(median_filter(edge,11,mode='nearest'),9,mode='nearest'); E=np.stack([edge,Z],1); fronts.append(dict(street='wesbrook_mall',side='east curb',face=E[::4].round(2).tolist())); by_hand.bank(globals(),E,Z)
def seen():
    """Three places as they stand there today, where the survey of 2016 or the rule of the lots said something else
    (kinds and sizes only, looked up on the street): the clipped cedar hedge on Chancellor Boulevard that runs from drive
    to drive, the green wall along the north side of University Boulevard, the beds in its median."""
    def row(id,line,**kw):
        kw=dict(dict(type='hedge',loose=.08,face=1,skirt=0,hem=0,old=.35),**kw); p=np.array(line,float); items.append(dict(kw,id=id,line=p.round(3).tolist())); covered.append(LineString(p).buffer(1.7,cap_style='flat')); stats['seen']=stats.get('seen',0)+LineString(p).length
    out=[i for i in items if i['type']=='hedge' and i['id'].startswith('chancellor_wr') and 556<np.mean(i['line'],0)[0]<588]
    for i in out: items.remove(i)
    openings[:]=[o for o in openings if not(o['street']=='chancellor_w' and o['kind']=='path' and 562<o['x']<576)]
    p=np.array([i['line'][e] for i in sorted(out,key=lambda i:i['line'][0][0]) for e in(-1,0)],float); p=p[np.argsort(p[:,0])]; q=np.linspace(560.4,588.1,6); q=np.stack([q,np.interp(q,p[:,0],p[:,1])-.25],1); t=(p[-1]-p[0])/np.hypot(*(p[-1]-p[0])); q[-1]=p[-1]+t*(588.1-p[-1,0])/t[0]-[0,.25]
    row('chancellor_long',q,height=3.5,thick=1.5,leaf='cedar',seed=104)
    for k,(x,z,rad,h,lf) in enumerate(((546.4,-750.,1.45,3.0,'laurel'),(554.2,-750.7,.72,3.5,'yew'))): items.append(dict(type='shrub',id='chancellor_corner%d'%k,at=[x,z],radius=rad,height=h,leaf=lf,seed=140+k))
    # University Boulevard: beside the far sidewalk, whose middle runs along these points
    way=Line(np.array([(760,1.2),(815,-10.),(826,-13.5),(860,-19.6),(880,-22.9),(920,-26.4),(940,-27.5)],float))
    def beside(x0,x1,o,step=5.):
        a,b=[way.near(np.array([x]),np.array([np.interp(x,way.p[:,0],way.p[:,1]) if hasattr(way,'p') else -20.]))[0][0] for x in(x0,x1)]; s_=np.linspace(a,b,max(2,int((b-a)/step)+1)); q,t=way.at(s_); n=np.stack([t[:,1],-t[:,0]],1); n*=np.sign(-n[:,1])[:,None]; return q+n*o
    row('university_a',beside(834.5,870.6,2.35),height=3.1,thick=1.5,leaf='cedar',seed=211)
    row('university_b',beside(877.4,926.5,2.0),height=1.9,thick=1.0,leaf='yew',loose=.35,seed=223)
    row('university_c',beside(775.,809.,2.2),height=3.2,thick=1.4,leaf='shaggy',loose=.7,old=.8,seed=237,hem=.2)
    w=beside(768.6,773.6,1.8); items.append(dict(type='wall',look='render',id='university_cw',line=w.round(3).tolist(),height=1.3,seed=239,side=1,ends=[True,True])); covered.append(LineString(w).buffer(1.3,cap_style='flat'))
    g=beside(928.2,932.4,2.0,9.); d=(g[-1]-g[0])/np.hypot(*(g[-1]-g[0])); n=[d[1],-d[0]]; items.append(dict(type='gate',id='university_g',line=g.round(3).tolist(),height=1.35,look='panel',seed=241,side=1))
    for k,e in enumerate((g[0]-d*.35,g[-1]+d*.35)): items.append(dict(type='pillar',look='block',id='university_p%d'%k,at=e.round(3).tolist(),dir=[round(float(v),4) for v in n],height=1.5,seed=242))
def shrubs():
    U=unary_union([LineString(i['line']).buffer(.9) for i in items if 'line' in i]); drives=unary_union([LineString([(o['x']-o['dir'][0]*3,o['z']-o['dir'][1]*3),(o['x']+o['dir'][0]*18,o['z']+o['dir'][1]*18)]).buffer(o['width']/2+.2,cap_style='flat') for o in openings]); n=0
    H=json.load(open(SURVEY+'hedges.json'))['shrubs']
    for i,(x,z,r,h) in enumerate(H):
        r=float(np.clip(r*.8,.45,1.6)); h=float(np.clip(h*.92,.6,2.6)); q=Point(x,z).buffer(r*.8)
        if x>1400 or not free([x],[z],half=r,wall=.35)[0] or U.intersects(q) or drives.intersects(q): continue
        if any(l.near(x,z)[0][0]>2 and l.near(x,z)[0][0]<l.length-2 and abs(l.near(x,z)[1][0])<6.4+r*.5 for l in L.values()): continue      # between curb and lot line stand trees
        items.append(dict(type='shrub',id='shrub%03d'%i,at=[round(x,2),round(z,2)],radius=round(r,2),height=round(h,2),leaf=pick(R(i,81),[(.34,'rhodo'),(.2,'laurel'),(.16,'box'),(.12,'yew'),(.08,'maple'),(.10,'heather')]),seed=i)); n+=1
    stats['shrubs']=n
things=[]
def boxes(at,yaw,half):
    c,s=np.cos(yaw),np.sin(yaw); u=np.array([c,s])*half[0]; w=np.array([-s,c])*half[1]; a=np.asarray(at,float); return Polygon([a+u+w,a+u-w,a-u-w,a-u+w])
PAINTS=[(.24,(214,215,214)),(.20,(150,154,158)),(.17,(64,67,72)),(.15,(42,44,49)),(.09,(48,64,92)),(.07,(112,26,28)),(.05,(70,86,78)),(.03,(166,152,128))]
def street_things():
    "parked cars, lanterns, hydrants, bins, signs, and the power line of the back gardens"
    stand=[LineString(i['line']).buffer(i.get('thick',.4)/2+.12,cap_style='flat') for i in items if 'line' in i]+[Point(i['at']).buffer(i.get('radius',.3)*.9) for i in items if 'at' in i]; ts=STRtree(stand); used=[]
    drives=[(o,LineString([(o['x']-o['dir'][0]*5,o['z']-o['dir'][1]*5),(o['x']+o['dir'][0]*14,o['z']+o['dir'][1]*14)]).buffer(o['width']/2)) for o in openings if o['kind']=='drive']; dt=STRtree([d for _,d in drives]); ways=STRtree([LineString([(o['x']-o['dir'][0]*4,o['z']-o['dir'][1]*4),(o['x']+o['dir'][0]*5,o['z']+o['dir'][1]*5)]).buffer(.6) for o in openings])
    def clear(g,road,path=.35,wall=.35,walls=True,own=True):
        return not(len(TR.query(g,predicate='dwithin',distance=road)) or len(TP.query(g,predicate='dwithin',distance=path)) or len(TS.query(g,predicate='dwithin',distance=wall)) or (walls and len(ts.query(g,predicate='intersects'))) or any(g.dwithin(u,.5) for u in used))
    cars=0
    def park(at,yaw,k,road):
        nonlocal cars
        form=pick(R(k,1,51),[(.44,'suv'),(.26,'saloon'),(.20,'hatch'),(.10,'mini')]); g=boxes(at,yaw,(dict(suv=2.29,saloon=2.37,hatch=2.09,mini=2.51)[form],.98))
        if cars>=41 or not clear(g,road): return False
        items.append(dict(type='car',id='car%03d'%cars,at=[round(float(v),2) for v in at],yaw=round(float(yaw),4),form=form,paint=pick(R(k,2,51),PAINTS),seed=k)); used.append(g); cars+=1; return True
    # in every fifth drive, whole on its paving (gate/ground-lines.json, made from the openings): behind the lot line, off the sidewalk
    paving={}
    if os.path.exists(OUTER+'/gate/ground-lines.json'):
        for d in json.load(open(OUTER+'/gate/ground-lines.json'))['drives']: paving[d['house']]=unary_union([Polygon(r).buffer(0) for r in d['rings']]).buffer(.04)
    for k,(o,_) in sorted(enumerate(drives),key=lambda t: R(t[0],3,51)):
        if cars>=26 or o['house'] not in paving: continue
        lane=paving[o['house']]; d_=np.array(o['dir']); n_=np.array([-d_[1],d_[0]]); y_=np.arctan2(d_[1],d_[0]); turn=np.pi if R(k,5,51)<.35 else 0; done=False
        for d in(4.2+3.5*R(k,4,51),3.2,5.,6.5,8.,10.,12.):
            for w in(0,.25,-.25,.55,-.55):
                for a in(0,.10,-.10,.22,-.22,.4,-.4):
                    c=np.array([o['x'],o['z']])+d_*d+n_*(w+d*np.tan(a)*.5)
                    if lane.contains(boxes(c,y_+a,(2.3,.90))) and park(c,y_+a+turn+.02*(R(k,6,51)-.5),k,3.5): done=True; break
                if done: break
            if done: break
    # those at the curb: parked.py, which knows the village and the crossings too
    # lanterns: one side of every street, .6 m behind the curb
    for name,l in L.items():
        side=1 if name in('acadia_north','kingston','allison','acadia_south','campus','mcmaster','wesbrook_cres_north') else -1; o=STREETS[name][1]+.75; n=max(1,int(round((l.length-16)/45)))
        for i in range(n+1):
            s0=8+(l.length-16)*i/n
            for step in(0,2,-2,4,-4,6,-6,8,-8):
                q=np.clip(s0+step,4,l.length-4); done=False
                for sd in(side,-side):
                    pt,nn=off(l,[q],o,sd); g=Point(pt[0]).buffer(.25)
                    if clear(g,3.6,path=.5) and not len(ways.query(g,predicate='dwithin',distance=.8)) and not len(dt.query(g,predicate='dwithin',distance=.6)): t=l.at([q])[1][0]; things.append(dict(what='lantern',at=pt[0].round(3).tolist(),yaw=round(float(np.arctan2(t[1],t[0])),4),tint=(1,1,1) if not name.startswith('chancellor') else (.42,.40,.38))); used.append(g); done=True; break
                if done: break
    # hydrants, two seen in the pictures
    H=[(506,-628),(456,-930)]
    for name,l in L.items():
        for k in range(int(l.length//165)+1): q=min(l.length-9,30+165*k+40*R(len(name),k,57)); pt,_=off(l,[q],STREETS[name][1]+1.0,1 if R(len(name),k,58)<.5 else -1); H.append(tuple(pt[0]))
    for k,h in enumerate(H):
        g=Point(h).buffer(.3)
        if clear(g,3.7) and not len(dt.query(g,predicate='intersects')): things.append(dict(what='hydrant',at=[round(float(v),3) for v in h],yaw=6.28*R(k,59))); used.append(g)
    # bins on the verge beside a drive
    for k,(o,_) in enumerate(drives):
        if R(k,61)>.24: continue
        l=L[o['street']]; s_,d_=l.near(o['x'],o['z']); side=1 if d_[0]>0 else -1
        pair=[]
        for e in range(1+(R(k,62)<.7)):
            pt,nn=off(l,[s_[0]+(o['width']/2+.75+.74*e)*(1 if R(k,63)<.5 else -1)],STREETS[o['street']][1]+.48+.10*R(k,e,64),side); g=Point(pt[0]).buffer(.36)
            if clear(g,3.8) and not len(ways.query(g,predicate='dwithin',distance=.12)): pair.append((dict(what='bin' if e==0 else 'binb',at=pt[0].round(3).tolist(),yaw=round(float(np.arctan2(nn[0,1],nn[0,0])-np.pi/2+.35*(R(k,e,65)-.5)),3)),g))
        things.extend(q for q,_ in pair); used.extend(g for _,g in pair)
    # parking signs, and a stop sign where a lane meets a wider street
    for name,l in L.items():
        for k in range(int(l.length//120)):
            pt,nn=off(l,[60+120*k+30*R(len(name),k,66)],STREETS[name][1]+.7,1 if k%2 else -1); g=Point(pt[0]).buffer(.2)
            if clear(g,3.6) and not len(ways.query(g,predicate='dwithin',distance=.5)): t=l.at([60+120*k])[1][0]*(1 if k%2 else -1); things.append(dict(what='parking',at=pt[0].round(3).tolist(),yaw=round(float(np.arctan2(t[1],t[0])-np.pi/2),4))); used.append(g)
    for name,end in(('allison',0),('knox',1),('knox',0),('mcmaster',0),('mcmaster',1),('campus',0),('campus',1),('wycliffe',0),('wycliffe',1),('newton',0),('kingston',0),('western_crescent',0),('western_crescent',1),('college_highroad',0)):
        l=L[name]; q=6.8 if end==0 else l.length-6.8; t=l.at([q])[1][0]; to=-t if end==0 else t; r=np.array([-to[1],to[0]]); p=l.at([q])[0][0]+r*(STREETS[name][1]+.7); g=Point(p).buffer(.2)
        if clear(g,3.3): things.append(dict(what='stop',at=p.round(3).tolist(),yaw=round(float(np.arctan2(-to[1],-to[0])-np.pi/2),4))); used.append(g)
    # a yellow diamond where a street bends or ends
    for name,q,to_ in(('knox',34,-1),('knox',-34,1),('allison',30,-1),('wesbrook_cres_south',150,1),('acadia_south',120,1),('kingston',40,-1),('newton',60,1),('western_crescent',45,1),('mcmaster',-36,1)):
        l=L[name]; best=None
        for v in(0,3,-3,6,-6,9,-9):
            q_=(q if q>0 else l.length+q)+v
            if best is None and 4<q_<l.length-4: t=l.at([q_])[1][0]*to_; r=np.array([-t[1],t[0]]); p=l.at([q_])[0][0]+r*(STREETS[name][1]+.75); g=Point(p).buffer(.25); best=(p,t,g) if clear(g,3.4) and not len(dt.query(g,predicate='intersects')) else None
        if best: p,t,g=best; things.append(dict(what='bend',at=p.round(3).tolist(),yaw=round(float(np.arctan2(-t[1],-t[0])-np.pi/2),4))); used.append(g)
    # the power line halfway between the parallel streets
    for a,b in(('allison','knox'),('knox','acadia_south')):
        la,lb=L[a],L[b]; P=[]
        for q in np.arange(38,la.length-30 if a=='knox' else 590,42.):
            p=la.at([q])[0][0]; s_,_=lb.near(*p); m=(p+lb.at(s_)[0][0])/2; best=None
            if np.hypot(*(p-lb.at(s_)[0][0]))>150: continue
            for dx in(0,1.5,-1.5,3,-3,4.5,-4.5):
                for dz in(0,3,-3,6,-6):
                    g=Point(m+[dx,dz]).buffer(.25)
                    if best is None and clear(g,3.6,path=1.): best=m+[dx,dz]
            if best is not None: P.append(best)
        P=np.array(P)[np.argsort([p[1] for p in P])]; y=ground(P[:,0],P[:,1])
        for i,p in enumerate(P):
            t=P[min(i+1,len(P)-1)]-P[max(i-1,0)]; yaw=float(np.arctan2(t[1],t[0])); things.append(dict(what='polecan' if i%3==1 else 'pole',at=p.round(3).tolist(),yaw=round(yaw+np.pi/2,4)))
            if i+1<len(P): d=P[i+1]-p; D=float(np.hypot(*d)); dy=float(y[i+1]-y[i]); 
            if i+1<len(P) and D<51 and D>12: things.append(dict(what='wires',at=((p+P[i+1])/2).round(3).tolist(),y=round(float(y[i]+y[i+1])/2,3),yaw=round(float(np.arctan2(d[1],d[0])),4),pitch=round(float(np.arctan2(dy,D)),4),scale=(round(float(np.hypot(D,dy))/10,3),1,1)))
    json.dump(things,open(CACHE+'/things.json','w')); stats['cars']=cars
PAVED=[]
def give_way():
    """Nothing stands on the paving of the lots (gate/ground-lines.json, made from the openings of the last round and from
    the doors and garages of the homes): hedges, walls and fences end beside a drive, a garden path, and before the
    sidewalk of the street they meet at a corner."""
    f=OUTER+'/gate/ground-lines.json'
    if not os.path.exists(f): return
    d=json.load(open(f)); hard=[]
    for kind,k in(('drives','drive'),('paths','path')): hard+=[Polygon(r).buffer(0) for q in d[kind] if q['house']!=366 for r in q['rings']]
    walks=[Polygon(r).buffer(0) for r in d['walks'] if len(r)>3]; th,tw=STRtree(hard),STRtree(walks); PAVED[:]=[th,tw]; n=0; out=[]
    for i in items:
        if 'line' in i and i['type'] in('hedge','wall','rail','fence') and np.isscalar(i['height']) and 'whole' not in i:
            l=LineString(i['line']); half=i.get('thick',.24)/2; near=[hard[k] for k in th.query(l,predicate='dwithin',distance=half+.02)]; at=[walks[k] for k in tw.query(l,predicate='intersects')]
            if near or at:
                cut=l.difference(unary_union([g.buffer(half+.06) for g in near]+[g.buffer(half+.15) for g in at if g.intersection(l.buffer(.05)).area>.03]))
                parts=[g for g in getattr(cut,'geoms',[cut]) if g.length>(.9 if i['type']=='hedge' else .7)]
                if not cut.equals(l):
                    for e,g in enumerate(parts):
                        q=dict(i,id=i['id']+('' if e==0 else 'x%d'%e),line=[[round(v,3) for v in p] for p in g.coords])
                        if 'ends' in q: q['ends']=[True,True]
                        out.append(q)
                    n+=1; continue
        elif 'at' in i and i['type'] in('shrub','pillar'):
            g=Point(i['at']); r=i['radius']*.8 if i['type']=='shrub' else .22
            if len(th.query(g,predicate='dwithin',distance=r)) or len(tw.query(g,predicate='dwithin',distance=r)):
                if i['type']=='pillar' or r>.5 and len(th.query(g,predicate='dwithin',distance=.4)) or r<=.5: n+=1; continue
                i=dict(i,radius=round(i['radius']*.62,2),height=round(i['height']*.8,2))
        out.append(i)
    items[:]=out; stats['gave way']=n
def taper():
    """Hedges between the gardens that end in the open grass come down there, as people leave them; a short one that
    touches nothing at either end is a row of shrubs that grew together, not a block cut out of a hedge."""
    lines=[(i['id'],LineString(i['line'])) for i in items if 'line' in i and i['type'] in('hedge','wall','fence')]; t=STRtree([l for _,l in lines]); n=w=0
    for i in items:
        if i['type']!='hedge' or not i['id'].startswith(('side','rear')) or 'whole' in i or not np.isscalar(i['height']): continue
        l=LineString(i['line']); m=l.length; key=(i['seed'],int(m*10)); free_=[]
        for e in(0,-1):
            p=Point(i['line'][e]); free_.append(not any(lines[j][0]!=i['id'] for j in t.query(p,predicate='dwithin',distance=1.1)) and not len(TS.query(p,predicate='dwithin',distance=1.9)))
        if not any(free_): continue
        wild=all(free_) and m<13 and i['height']>1.5; x=np.linspace(0,m,max(4,int(m/1.1)+1)); lift=np.ones(len(x)); run,low=(2.6,.56) if wild else (2.,.68)
        for f,d in zip(free_,(x,m-x)):
            if f: v=np.clip(d/min(run,m*.45),0,1); lift*=low+(1-low)*v*v*(3-2*v)
        if wild:
            if m<3.2:                                                    # one bush, not a row
                c=l.interpolate(m/2).coords[0]; k=dict(type='shrub',id=i['id'],at=[round(c[0],2),round(c[1],2)],radius=round(float(np.clip(m*.45,.62,1.15)),2),height=round(float(min(i['height']*.80,2.2)),2),leaf=i['leaf'] if i['leaf'] in('yew','laurel','box') else 'rhodo',seed=i['seed']); i.clear(); i.update(k); w+=1; continue
            p=np.array([l.interpolate(v).coords[0] for v in x]); room=not any(len(q.query(l,predicate='dwithin',distance=1.25)) for q in PAVED) and free(p[:,0],p[:,1],road=5.2,path=1.2,half=1.2).all()
            slim=0. if room else .95                                     # beside a path the row is as narrow as the hedge was: cut to a point at both ends it looked like a stone
            if slim and m>3: p=np.array([l.interpolate(.8+(m-1.6)*v/m).coords[0] for v in x])
            w+=1; other=pick(R(*key,49),[(.4,'thicket'),(.3,'rhodo'),(.3,'laurel')]); mix_={i['leaf']:.62}; mix_[other]=mix_.get(other,0)+.38; h=np.maximum(np.minimum(i['height'],2.7)*(.60+.40*lift)*(.96+.10*np.sin(x*1.9+6*R(*key,47))),.8)
            i.update(type='bed',width=[round(2.1-slim+(.35-.27*slim)*float(np.sin(v*1.7+6*R(*key,48))),2) for v in x],height=[round(float(v),2) for v in h],mix=mix_,plant=1.05 if room else .78,step=.52,rows=7 if room else 6,loose=.9 if room else .6,line=p.round(3).tolist(),thick=1.7 if room else 1.05); continue
        i['height']=[round(float(v),2) for v in np.maximum(i['height']*lift,.75)]; n+=1
    stats['come down at an end']=n; stats['rows of shrubs']=w
def build():
    streets_(); pkwy_fence(); by_hand.crescent(globals()); mall(); seen(); by_hand.boulevard(globals()); by_hand.block(globals()); by_hand.corners(globals()); rest(); behind.lots(globals()); shrubs(); openings[:]=[o for o in openings if not(o['house']==366 and o['kind']=='path')]; items[:]=[i for i in items if i['id']!='side386_0']; give_way(); taper(); street_things()
    front=tuple(L)
    for i in items:
        i['id']=i['id'].replace('.','')
        # the grass behind the curb lies a hand above the ground that everything here stands on: low things would drown
        if i['id'].startswith(front) and i['type'] in('hedge','wall','pillar','fence','gate','rail','bed') and np.isscalar(i['height']) and i['height']<2.: i['height']=round(float(i['height'])+.11,2)
    os.makedirs(OUT,exist_ok=True); json.dump(items,open(CACHE+'/layout.json','w'),default=lambda v: v.item()); 
    json.dump(dict(note='where drives and garden paths cross the lot line: x, z on the lot line, dir points to the house, width clear of hedges and pillars, gate = closed double gate in it',openings=openings),open(OUT+'/openings.json','w'))
    json.dump(dict(note='street face of hedges and walls, nothing of mine stands nearer to the road line',fronts=fronts),open(OUT+'/fronts.json','w'))
    return items
if __name__=='__main__':
    build(); print({k:round(v) for k,v in stats.items()}); from collections import Counter; print(Counter(i['type'] for i in items),Counter(i.get('leaf') for i in items if i['type']=='hedge'),len(openings),Counter(o['kind'] for o in openings),sum(o['gate'] for o in openings))
    without=[h['id'] for h in HOUSES if h['id'] in nearest and not any(o['house']==h['id'] for o in openings)]; print('houses on a street without an opening',without)
    if len(sys.argv)>1:
        from PIL import Image,ImageDraw,ImageFont
        from view import base
        x0,x1,z0,z1,k=[float(v) for v in sys.argv[2:7]] if len(sys.argv)>2 else (200,1110,-1160,30,1.6)
        im=base(x0,x1,z0,z1,k); d=ImageDraw.Draw(im); f=lambda p:[((x-x0)*k,(z-z0)*k) for x,z in p]
        for r in places['roads']: d.line(f(r),fill=(255,70,70),width=max(1,int(k)))
        for r in places['paths']: d.line(f(r),fill=(255,170,80),width=1)
        for h in SOLID: 
            g=h if h.geom_type=='Polygon' else h.convex_hull; d.line(f(g.exterior.coords),fill=(255,255,255),width=1)
        C={'hedge':(80,255,60),'wall':(255,255,255),'rail':(40,40,255),'fence':(255,200,60),'gate':(255,0,255),'bed':(200,120,255)}
        for i in items:
            if 'at' in i: x,z=f([i['at']])[0]; q=1.5 if i['type']=='pillar' else i.get('radius',2)*k; d.ellipse([x-q,z-q,x+q,z+q],fill=dict(pillar=(255,0,255),car=(255,60,60),shed=(120,70,40)).get(i['type'],(170,255,90))); continue
            d.line(f(i['line']),fill=C[i['type']],width=max(2,int(k*(1.1 if i['type']=='hedge' else 2.5 if i['type']=='bed' else .5))))
        for o in openings: x,z=f([(o['x'],o['z'])])[0]; d.ellipse([x-3,z-3,x+3,z+3],outline=(255,255,0) if o['kind']=='drive' else (0,255,255))
        for t in things:
            x,z=f([t['at']])[0]; d.rectangle([x-2,z-2,x+2,z+2],fill={'lantern':(255,255,255),'hydrant':(255,0,0),'bin':(0,120,60),'binb':(0,0,0),'stop':(255,0,0),'bend':(255,220,0),'parking':(200,200,255)}.get(t['what'],(160,110,60)))
        im.save(sys.argv[1]); print(im.size)
