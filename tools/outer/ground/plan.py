"""Plan of the streets of the outer map: asphalt, curbs, verges, sidewalks, drives and garden paths as polygons.

    python plan.py [picture.png [x0 z0 x1 z1]]     -> work/plan.pkl, S/outer/gate/drives.json

Everything lies in web metres (x east, z south). The page's own roads are 5.9 m
wide, the real ones 7.6: the missing strip, the curb and all behind it is ours.
Openings of the lots come from the hedges (parts/edges/openings.json), doors and
garages from the homes (parts/homes/homes.json).
"""
import json, math, os, pickle, sys
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE+'/../edges']
from roads import lines, HALF, VILLAGE, RISE, MALL, places
from terrain import ground
from folders import OUTER
import shapely, shapely.affinity
from shapely import STRtree
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union, substring
WORK=os.environ.get('GROUND_WORK',OUTER+'/c/work'); os.makedirs(WORK,exist_ok=True)
CURB=.15                                                                    # width of its top
# Sidewalks seen in street view: right, left of the walk along the line. width and surface; None: grass up to the lot line.
W=lambda w=1.3,m='slab': (w,m)
WALKS={'acadia_north':(W(1.3,'bark'),None),'newton':(W(),W()),'kingston':(None,W(1.35,'tar')),'western_crescent':(W(1.4),W(1.1,'dirt')),
 'wesbrook_cres_north':(W(1.2,'tar'),None),'wesbrook_cres_south':(None,W()),'western_pkwy':(None,W()),'allison':(W(1.3),W(1.2)),
 'knox':(W(1.25),W(1.25)),'acadia_south':(W(1.3),W(1.3)),'campus':(W(1.1),None),'wycliffe':(None,W(1.3,'dirt')),
 'college_highroad':(W(1.35),W(1.35)),'mcmaster':(W(1.2),None),'chancellor_w':(None,None),'chancellor_e':(None,None)}
FACE={'acadia_north':(8.2,6.7),'newton':(6.7,7.5),'kingston':(6.7,7.4),'western_crescent':(7.2,6.8),'wesbrook_cres_north':(12.,10.7),
 'wesbrook_cres_south':(7.4,8.2),'western_pkwy':(13.6,6.8),'allison':(6.8,6.9),'knox':(6.8,6.6),'acadia_south':(8.,7.4),'campus':(6.6,6.8),
 'wycliffe':(6.8,6.8),'college_highroad':(11.5,11.),'mcmaster':(6.5,6.6),'chancellor_w':(7.4,None),'chancellor_e':(8.3,None)}
ROAD={11,13,14,15,21,22,23}
def dice(*k):
    h=2166136261
    for v in k:
        for c in str(v).encode(): h=(h^c)*16777619&0xffffffff
    h^=h>>13; h=h*0x5bd1e995&0xffffffff; h^=h>>15
    return h/4294967296
def pick(u,table):
    for w,v in table:
        if u<w: return v
        u-=w
    return table[-1][1]
def polys(g,least=.02):
    if g is None or g.is_empty: return []
    if g.geom_type=='Polygon': return [g] if g.area>least else []
    return [p for q in getattr(g,'geoms',[]) for p in polys(q,least)]
def strands(g):
    if g.is_empty: return []
    if g.geom_type in('LineString','LinearRing'): return [LineString(g.coords)]
    return [p for q in getattr(g,'geoms',[]) for p in strands(q)]
def side(line,a,b):
    "band between two offsets on one side of a line; positive offsets to the right of the walk (z south)"
    lo,hi=sorted((abs(a),abs(b))); s=1 if a+b>0 else -1
    big=line.buffer(s*hi,single_sided=True,join_style='round',quad_segs=6); small=line.buffer(s*lo,single_sided=True,join_style='round',quad_segs=6) if lo>.01 else None
    g=big if small is None else big.difference(small)
    return g.buffer(0)
def bezier(p,a,b,q,n=14):
    t=np.linspace(0,1,n)[:,None]; p,a,b,q=map(np.asarray,(p,a,b,q))
    return (1-t)**3*p+3*(1-t)**2*t*a+3*(1-t)*t*t*b+t**3*q
def ribbon(c,w):
    "polygon along points with a width per point"
    c=np.asarray(c,float); w=np.broadcast_to(np.asarray(w,float),(len(c),)); d=np.gradient(c,axis=0); d/=np.maximum(np.hypot(*d.T),1e-9)[:,None]; n=np.stack([-d[:,1],d[:,0]],1)
    q=Polygon(np.vstack([c+n*w[:,None]/2,(c-n*w[:,None]/2)[::-1]])); return q if q.is_valid else q.buffer(0)
def page_kinds(kinds):
    "ground of the page near our streets with these kinds, joined from its own triangles"
    import terrain; terrain.ground(0.,0.); _,t,k=terrain._scene(); q=t[np.isin(k,list(kinds))][:,:,[0,2]].astype(float)
    q=q[(q[:,:,0].max(1)>200)&(q[:,:,0].min(1)<1400)&(q[:,:,1].max(1)>-1250)&(q[:,:,1].min(1)<520)]
    u,v=q[:,1]-q[:,0],q[:,2]-q[:,0]; q=q[np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>1e-5]
    return shapely.union_all(shapely.set_precision(shapely.polygons(np.concatenate([q,q[:,:1]],1)),.002),grid_size=.002)
def page_roads(): return page_kinds(ROAD)
def page_paths(): return page_kinds([9,10,12,16,17])
def flat_things():
    from fields import slabs, WORK as W, soil
    slabs(); t=np.fromfile(W+'/slabs.f32','f4').reshape(-1,3,3).astype(float); m=t.mean(1); return t[:,:,[0,2]],m[:,1]-soil(m[:,0],m[:,2]),np.fromfile(W+'/slabs.f32.kind','u4')
def marks(carriage):
    "white paint of the page on the streets it built new round the shops: centre, direction, length and width of every bar and line"
    t,h,k=flat_things(); m=t.mean(1); shapely.prepare(carriage); s=np.isin(k,[0xa9aeab,0xa2a7a9])&(h<.035)&shapely.contains_xy(carriage,m[:,0],m[:,1]); out=[]
    for w in polys(shapely.union_all(shapely.buffer(shapely.polygons(np.concatenate([t[s],t[s][:,:1]],1)),.03)),.05):
        e=np.array(w.minimum_rotated_rectangle.exterior.coords); a,b=e[1]-e[0],e[2]-e[1]; a,b=(a,b) if np.hypot(*a)>np.hypot(*b) else (b,a); L_,W_=np.hypot(*a)-.06,np.hypot(*b)-.06
        if L_>1 and W_>.08 and w.area>.8*(L_+.06)*(W_+.06): out.append((np.array(w.minimum_rotated_rectangle.centroid.coords[0]),a/np.hypot(*a),(L_,W_)))
    return out
def kerbs(streets):
    "where the page has raised curbs of its own (round the shops) the road is as wide as they stand: what goes, what comes"
    t,h,_=flat_things(); u,v=t[:,1]-t[:,0],t[:,2]-t[:,0]; big=np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>.004; t=t[(h>.05)&(h<.16)&big]; less=[]; more=[]
    for s in streets.values():
        if not s.village: continue
        q=np.concatenate([t[:,i]*(1-f)+t[:,(i+1)%3]*f for i in range(3) for f in(0,.25,.5,.75)]); at,off=s.l.near(q[:,0],q[:,1])
        for sg in(1,-1):
            k=(off*sg>s.h-1.7)&(off*sg<s.h+4.2)&(at>.1)&(at<s.l.length-.1); n=int(s.l.length)+1; w=np.full(n,99.)
            np.minimum.at(w,np.clip(at[k].astype(int),0,n-1),off[k]*sg)
            w-=.045; i=np.flatnonzero(w<90)                # our curb leans back a little: its top stands where their face does
            if len(i)<3: continue
            for run in np.split(i,np.flatnonzero(np.diff(i)>4)+1):
                if len(run)<3: continue
                a=np.concatenate([[run[0]-2.5],run+.5,[run[-1]+3.5]]); d=np.concatenate([[s.h+.02],w[run],[s.h+.02]]); a=np.clip(a,0,s.l.length); P,T=s.l.at(a); N=np.stack([-T[:,1],T[:,0]],1); o_=np.sign(s.l.near(*(P[1:2]+N[1:2]*.5).T)[1][0])*sg
                band=lambda a_,b_: Polygon(np.vstack([P+N*(o_*np.broadcast_to(a_,len(P)))[:,None],(P+N*(o_*np.broadcast_to(b_,len(P)))[:,None])[::-1]])).buffer(0)
                less.append(band(np.minimum(d,s.h+.6),s.h+.6)); more.append(band(s.h-1.8,np.maximum(d,s.h-1.8)))
    print('streets as wide as the curbs of the page:',len(less),'pieces, less',round(sum(g.area for g in less)),'more',round(sum(g.area for g in more)),'m2'); return unary_union(less),unary_union(more)
_P=None
def page_plazas():
    global _P
    if _P is None: _P=cached('plazas',lambda: page_kinds([12,16]))
    return _P
def cached(name,make):
    f=WORK+'/'+name+'.pkl'
    if os.path.exists(f): return pickle.load(open(f,'rb'))
    g=make(); pickle.dump(g,open(f,'wb')); return g
class Street:
    def __init__(s,name,line):
        s.name=name; s.l=line; s.h=HALF[name]; s.village=name in VILLAGE; s.line=LineString(line.p).simplify(.03)
        s.walk={}
        for k,sg in((0,1),(1,-1)):
            f=FACE[name][k] if name in FACE else None; w=WALKS[name][k] if name in WALKS else None
            if w: s.walk[sg]=(f-.35-w[0],f-.35,w[1])
        s.face={1:FACE[name][0],-1:FACE[name][1]} if name in FACE else {1:s.h+1.9,-1:None} if name==MALL else {1:s.h+RISE,-1:s.h+RISE}
def build():
    L=lines(); streets={n:Street(n,l) for n,l in L.items()}
    asphalt=cached('roads',page_roads); paving=cached('paths',page_paths)
    homes=json.load(open(OUTER+'/parts/homes/homes.json')); homes={h['id']:h for h in (homes if isinstance(homes,list) else homes.values())}
    solid=[Polygon(o) for p in('homes','village') for o in json.load(open(OUTER+f'/parts/{p}/solid.json'))['outlines'] if len(o)>2]
    solid=[p if p.is_valid else p.buffer(0) for p in solid]; tree=STRtree(solid)
    near=lambda g,r=0: [solid[i] for i in tree.query(g.buffer(r) if r else g)]
    ops=json.load(open(OUTER+'/parts/edges/openings.json'))['openings']
    # ---- carriageway: our wider asphalt joined with the page's roads, corners rounded by 4 m where two of them meet
    ours=unary_union([s.line.buffer(s.h,cap_style='flat',quad_segs=6) for s in streets.values() if s.name!=MALL]); mall=streets[MALL].line.buffer(1.,cap_style='flat',quad_segs=6)
    reach=unary_union([s.line.buffer(16) for s in streets.values()])
    others=asphalt.intersection(reach.buffer(12))
    less,more=kerbs(streets); ours=ours.difference(less).union(more); carriage=unary_union([ours,others.difference(less),mall]).buffer(.02).buffer(-.02)
    # little gaps between our strip and other roads
    t,h,_=flat_things(); u,v=t[:,1]-t[:,0],t[:,2]-t[:,0]; t=t[(h>.05)&(h<.16)&(np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>.004)]; stones=unary_union(shapely.polygons(np.concatenate([t,t[:,:1]],1))).intersection(reach); shapely.prepare(stones)
    ends=[Point(p) for s in streets.values() for p in(s.l.p[0],s.l.p[-1])]
    cross=[]
    names=list(streets)
    for i,a in enumerate(names):
        for b in names[i+1:]:
            g=streets[a].line.intersection(streets[b].line)
            if not g.is_empty: cross+= [Point(q.coords[0]) for q in getattr(g,'geoms',[g])]
    knots=unary_union([p.buffer(17) for p in ends+cross])
    fil=[]                                                 # as round as the curbs of the page leave room for
    for r in(4.,3.,2.2,1.5,.9):
        for p in polys(carriage.buffer(r,quad_segs=7).buffer(-r,quad_segs=7).difference(carriage),.02):
            if p.intersects(knots) and p.area<45 and not any(p.intersects(q) and p.intersection(q).area>.01 for q in fil) and stones.intersection(p).area<.02: fil.append(p)
    carriage=unary_union([carriage]+fil).buffer(.01).buffer(-.01)
    # the noses of the median of University Blvd are round, not cut square
    both=Polygon(np.vstack([streets['university_n'].l.p,streets['university_s'].l.p])).buffer(0); median=polys(both.difference(carriage),4.)
    nose=[]
    for r in(2.4,1.6,.9):
        for m in median:
            for q in polys(m.difference(m.buffer(-r).buffer(r,quad_segs=8)),.02):
                if stones.intersection(q).area<.02 and not any(q.intersection(o).area>.01 for o in nose): nose.append(q)
    carriage=unary_union([carriage]+[q.buffer(.004) for q in nose]).buffer(.01).buffer(-.01); fil+=nose
    # ends of the page's curbs that still reach into the crossing: the corner comes out to them
    out=[]
    for q in polys(stones.intersection(carriage.buffer(-.04)),.006):
        far=max(Point(c).distance(carriage.boundary) for c in q.exterior.coords)
        if far<3.4: out.append(unary_union([q.buffer(.10),carriage.boundary.intersection(q.buffer(far+.25))]).convex_hull)
        else: print('curb of the page in the road',[round(v,1) for v in q.centroid.coords[0]])
    if out: out=unary_union(out).buffer(.5).buffer(-.5); carriage=max(polys(carriage.difference(out),1.),key=lambda g:g.area) if carriage.geom_type=='Polygon' else unary_union(polys(carriage.difference(out),1.)); fil=[g for f in fil for g in polys(f.difference(out),.01)]; ours=ours.difference(out)
    pocket=unary_union([p for p in polys(carriage.difference(carriage.buffer(-1.3).buffer(1.32,quad_segs=8)).intersection(stones.buffer(3.)),.05) if p.area<9]+[Point(0,0).buffer(.01)]); carriage=unary_union(polys(carriage.difference(pocket),1.)); fil=[g for f in fil for g in polys(f.difference(pocket),.01)]; ours=ours.difference(pocket)
    # paths of the page that cross a street of the village: bars of worn paint
    zebra=[]; busy=unary_union([s.line.buffer(s.h+.4,cap_style='flat') for s in streets.values() if s.village])
    for r in places['paths']:
        if len(r)<2: continue
        for c in strands(LineString(np.array(r,float)[:,:2]).intersection(busy)):
            a,b=np.array(c.coords[0]),np.array(c.coords[-1]); L_=np.hypot(*(b-a))
            if not 6.5<L_<13 or any(np.hypot(*((a+b)/2-(z[0]+z[1])/2))<4.5 for z in zebra): continue
            s=min((s for s in streets.values() if s.village),key=lambda s:s.line.distance(Point((a+b)/2))); q,_=s.l.near(*((a+b)/2)); t=s.l.at(q)[1][0]
            if abs(np.dot(t,(b-a)/L_))<.5: zebra.append((a,b,t))
    paint=marks(carriage); bars=np.array([c for c,_,(_,w) in paint if w>.3]); zebra=[z for z in zebra if np.hypot(*(bars-(z[0]+z[1])/2).T).min()>9]
    road_lines=unary_union([s.line for s in streets.values()])
    # ---- sidewalks
    walks=[]
    for s in streets.values():
        for sg,(a,b,m) in s.walk.items():
            g=side(s.line,sg*a,sg*b).difference(carriage.buffer(CURB+.02)).difference(paving)
            for p in polys(g,1.): walks.append(dict(street=s.name,side=sg,poly=p,mat=m,a=a,b=b))
    # a walk ends at the walk of the street it crosses
    allwalk=[]; seen=None
    for w in sorted(walks,key=lambda w:-w['poly'].area):
        g=w['poly'] if seen is None else w['poly'].difference(seen)
        for p in polys(g,.6): allwalk.append({**w,'poly':p})
        seen=w['poly'] if seen is None else seen.union(w['poly'])
    # in the village the walks lie where the page has them: slabs along its own paths, raised beside the curb
    rows=[LineString(np.array(r,float)[:,:2]) for r in places['paths'] if len(r)>1]
    # beside the homes the page's walks stop some metres before a crossing: the missing piece up to the curb
    town=unary_union([s.line for s in streets.values() if s.village]); road=carriage.buffer(CURB+.02); links=0; walls=unary_union([LineString([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])]).buffer(w['r']) for w in json.load(open(OUTER+'/parts/edges/solid.json'))['walls'] if w['a']!=w['b']])
    for k,r in enumerate(rows):
        if not r.intersects(carriage) or r.distance(town)<30: continue
        for c in strands(r.intersection(carriage.buffer(11)).difference(paving).difference(road)):
            if not .25<c.length<10 or c.distance(paving)>.05 or c.distance(road)>.05: continue
            a,b=[np.array(c.interpolate(t,normalized=True).coords[0]) for t in(0,1)]; g=LineString([a+(a-b)/c.length*.4,*c.coords,b+(b-a)/c.length*.4]).buffer(.875,cap_style='flat')
            for p in polys(g.difference(road).difference(paving).difference(unary_union([w['poly'] for w in allwalk])),.3):
                if p.distance(c)<.05 and p.intersection(walls).area<.05: allwalk.append(dict(street=None,side=1,poly=p.simplify(.02),mat='slab',a=.875,b=.875,line=np.asarray(r.simplify(.05).coords),n=k)); links+=1
    print('walks of the page led to the curb:',links)
    region=unary_union([s.line.buffer(75) for s in streets.values() if s.village]).difference(unary_union([s.line.buffer(26) for s in streets.values() if not s.village and s.name!=MALL]).difference(unary_union([s.line.buffer(12.5) for s in streets.values() if s.village])))
    # the shops: paved from the curb to the glass, a band of brick at the curb with the trees in pits; asphalt lanes behind
    plazas=[]; block=next(p for p in polys(box(640,-40,940,200).difference(carriage.buffer(CURB-.02))) if p.contains(Point(770,60)) ); body=unary_union(near(block)).buffer(-.42,join_style='mitre'); free=block.difference(body)   # the glass of the shops stands back behind the outline
    belt=free.difference(block.buffer(-12.)); brick=free.difference(block.buffer(-1.1)); pits=[]
    trees=np.load(OUTER+'/b/rows.npz') if os.path.exists(OUTER+'/b/rows.npz') else None
    if trees is not None: pits=[shapely.affinity.rotate(box(x-.62,z-.62,x+.62,z+.62),28) for x,z in zip(trees['x'],trees['z']) if block.contains(Point(x,z))]
    pit=unary_union(pits) if pits else Point(1e6,1e6).buffer(.1)
    four=['university_s','allison_s','dalhousie','western_pkwy_s']; dots=[(n,Point(q)) for n in four for q in streets[n].l.at(np.arange(0,streets[n].l.length,1.5))[0] if block.distance(Point(q))<12]
    cells=shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint([q for _,q in dots]),extend_to=block.buffer(60))); tr_=STRtree(cells); where=tr_.query([q for _,q in dots],predicate='intersects'); own_={int(c):dots[int(i)][0] for i,c in zip(*where)}
    round_={n:unary_union([cells[c] for c,k in own_.items() if k==n]) for n in four}
    for g,m in((brick.difference(pit),'brick'),(belt.difference(brick).difference(pit),'concrete'),(free.difference(belt).difference(pit),'tar'),(pit.intersection(free),'bark')):
        # every street has its own courses, they meet in a mitre at the corner
        for n,zone in (round_.items() if m in('brick','concrete') else [(None,g)]):
            for p in polys(g.intersection(zone) if n else g,.05): plazas.append(dict(poly=p.buffer(.006,join_style='mitre') if n else p,mat=m,raised=m!='tar',street=n))
    own=polys(page_plazas().intersection(region).difference(carriage.buffer(CURB+.02)).difference(block),.5); own=unary_union(own); seen=unary_union([w['poly'] for w in allwalk]); body=unary_union(near(region)).buffer(.02)
    for k,r in enumerate(rows):
        if not r.intersects(region): continue
        g=r.simplify(.05).buffer(2.7,cap_style='round').intersection(own).difference(seen).difference(body)
        for p in polys(g.buffer(-.12).buffer(.12),1.2): allwalk.append(dict(street=None,side=1,poly=p.simplify(.02),mat='slab',a=1.,b=3.,line=np.asarray(r.simplify(.05).coords),n=k))
        seen=seen.union(g)
    # the square between the houses of Block F is paved in grey, with a lane to it from the east
    square=unary_union([Polygon([(1266,111),(1287,125),(1282,136),(1265,163),(1289,180),(1278,192),(1257,200),(1233,211),(1229,181),(1207,140),(1201,122),(1252,145),(1261,128)]).buffer(0),LineString([(1296,190),(1306,236)]).buffer(3.),LineString([(1284,184),(1297,193)]).buffer(3.)])
    square=square.difference(unary_union(near(square)).buffer(.02)).difference(carriage.buffer(CURB+.05)).difference(unary_union([w['poly'] for w in allwalk])).difference(asphalt)
    for p in polys(square,2.): plazas.append(dict(poly=p.simplify(.03),mat='paver',raised=False,street=None))
    # beside some streets the walk of the page is a grey plate without a joint, as wide as a lane, that waves through its paving: concrete of ours goes over it
    t,h,kind=flat_things(); on=np.isin(kind,[75267970,76453787])&(np.abs(t.mean(1)[:,0]-900)<330)&(np.abs(t.mean(1)[:,1]-180)<330); plate=shapely.union_all(shapely.set_precision(shapely.polygons(np.concatenate([t[on],t[on][:,:1]],1)),.005)); plate=plate.buffer(.35).buffer(-.3).union(plate.buffer(3.2).buffer(-3.15).intersection(paving))
    for n in ('toronto','kings','acadia_e','acadia_w','dalhousie','allison_s','western_pkwy_s','university_n','university_s'):
        g=plate.intersection(streets[n].line.buffer(HALF[n]+9.,cap_style='flat')).difference(carriage.buffer(CURB+.02)).difference(unary_union([w['poly'] for w in allwalk]+[w['poly'] for w in plazas])).difference(unary_union(near(streets[n].line.buffer(20))).buffer(.02)).difference(asphalt)
        g=[p.simplify(.03) for p in polys(g.buffer(-.3).buffer(.3),4.)]; print('  plates of the page beside',n,round(sum(p.area for p in g)),'m2'); plazas+=[dict(poly=p,mat='concrete',raised=False,street=n) for p in g]
    walks=allwalk; walkset=unary_union([w['poly'] for w in walks]); plazaset=unary_union([w['poly'] for w in plazas])
    # ---- drives
    drives=[]; paths=[]; notes=[]; hedge=[]
    for w in json.load(open(OUTER+'/parts/edges/solid.json'))['walls']:
        a,b=(np.array(w[k])[[0,2]] for k in 'ab')
        if w['h']>.5 and not 1.4<w['h']<1.6: hedge.append((LineString([a,b]) if (a!=b).any() else Point(a)).buffer(w['r']))
    hedgetree=shapely.STRtree(hedge)
    for o in ops:
        s=streets[o['street']]; p=np.array([o['x'],o['z']]); d=np.array(o['dir'],float); d/=np.hypot(*d)
        q,off=s.l.near(*p); at=float(q[0]); sg=1 if off[0]>0 else -1; off=abs(off[0]); P,t=s.l.at(q); n=np.array([-t[0][1],t[0][0]])*sg
        h=homes.get(o['house']); o['sg']=sg; seed=(o['house'],o['kind'],o['street'])
        edge=P[0]+n*(s.h-.1); w=s.walk.get(sg); face=s.face[sg] or off
        if o['kind']=='drive':
            wide=min(3.7,max(2.9,o['width']-.75-.45*dice(*seed,1)))
            mat=pick(dice(*seed,2),((.36,'tar'),(.27,'concrete'),(.30,'brick'),(.07,'pebble')))
            apron=pick(dice(*seed,3),((.55,'tar'),(.45,'concrete')))
            # the walk runs through a crossing; a path of soil or bark ends at it
            through=bool(w) and w[2] not in('bark','dirt'); stop=(w[1]-.02 if w else face+.05)
            foot=P[0]+n*stop; shift=np.dot(p-(P[0]+n*off),t[0])  # the opening is on the normal through q, so ~0
            ap=ribbon(np.linspace(edge,P[0]+n*(w[0]+.03) if through else foot,4),np.linspace(wide+.5,wide+.15,4))
            best=None
            if h:
                for g in h['garages']:
                    G=np.array([g['x'],g['z']]); v=G-p; L_=np.hypot(*v); out=np.array(g['out'],float)
                    if L_<45 and np.dot(v,d)>1.5 and np.dot(out,-d)>-.35: best=(L_,G,out,g['width']) if best is None or L_<best[0] else best
            if best:
                L_,G,out,gw=best; G=G+out*.06; k=min(9.,L_*.45); c=np.vstack([[foot],bezier(p,p+d*k,G+out*k,G)]); r=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(c,axis=0).T))]); left=r[-1]-r
                ww=np.where(left<6.5,np.maximum(wide,wide+(gw+.5-wide)*np.clip((6.5-left)/3.5,0,1)),wide)
                g=ribbon(c,ww)
            else:
                # beside the house to its back, or up to the wall it leads to
                Lmax=34.; ray=LineString([p,p+d*Lmax]); lane=ray.buffer(wide/2,cap_style='flat'); hit=[q for q in near(lane) if q.intersects(lane)]
                front=abs(np.dot(np.array([h['x'],h['z']])-p,d)) if h else 16.
                free=min([lane.intersection(q).distance(Point(p)) for q in hit] or [99.])
                # a hedge or wall between the gardens ends it; what stands at the opening itself is moved by the edges
                thin=ray.buffer(wide*.3,cap_style='flat'); free=min([free]+[thin.intersection(hedge[i]).distance(Point(p)) for i in hedgetree.query(thin,predicate='intersects') if hedge[i].distance(Point(p))>2.2])
                Lgo=min(free-.35,front+4+7*dice(*seed,4),Lmax); Lgo=max(Lgo,4.)
                c=np.vstack([[foot],p+d*np.linspace(0,Lgo,max(3,int(Lgo/2.5)))[:,None]]); g=ribbon(c,wide)
            for q in near(g,.3): g=g.difference(q.buffer(.12,join_style='mitre'))
            g=max(polys(g.difference(ap)),key=lambda q:q.area,default=None)
            drives.append(dict(house=o['house'],street=s.name,side=sg,apron=ap,poly=g,line=c,width=float(wide),mat=mat,apron_mat=apron,gate=o['gate'],q=at,start=foot.tolist()))
    byhouse={}
    for d_ in drives: byhouse.setdefault(d_['house'],[]).append(d_)
    pathop={o['house']:o for o in ops if o['kind']=='path'}
    MAT=((.40,'slab'),(.20,'brick'),(.14,'flag'),(.12,'pebble'),(.14,'steps'))
    for id,h in homes.items():
        door=next((q for q in h['doors'] if q['main']),None)
        if not door: continue
        F=np.array(door['foot'],float); out=np.array(door['out'],float); out/=np.hypot(*out); seed=(id,'path'); wide=1.05+.45*dice(*seed,1); mat=pick(dice(*seed,2),MAT)
        o=pathop.get(id); c=None
        body=unary_union(near(Point(F),25) or [Point(1e6,1e6)])
        tries=[]
        if o:
            s=streets[o['street']]; p=np.array([o['x'],o['z']]); d=np.array(o['dir'],float); q,off=s.l.near(*p); sg=1 if off[0]>0 else -1; P,t=s.l.at(q); n=np.array([-t[0][1],t[0][0]])*sg
            w=s.walk.get(sg); foot=P[0]+n*((w[1]+.02) if w else s.h+CURB)
            v=np.hypot(*(F-p)); wide=min(wide,o['width']-.1)
            for k in(.45,.3,.15,.02): tries.append(np.vstack([[foot],bezier(p,p+d*v*k,F+out*v*k,F-out*.05)]))
            across=w and dice(*seed,3)<.35
        elif id in byhouse:
            g=byhouse[id][0]; line=LineString(g['line']); across=False
            for e in(1.3,2.,.8,3.):
                A=F+out*e; at=line.interpolate(line.project(Point(A))); at=np.array([at.x,at.y]); v=np.hypot(*(at-A))
                if v<26: k=min(1.2,v*.3); u=(at-A)/max(v,1e-6); tries.append(np.vstack([[F-out*.05],[F+out*e*.5],bezier(F+out*e*.55,A,A+u*k,at,8)]))
        else: notes.append(('no way to the door',id)); continue
        for c_ in tries:
            g=ribbon(c_,wide); bad=g.buffer(-.1).intersection(body).area
            if bad<.12: c=c_; break
        if c is None: notes.append(('path meets a house',id)); continue
        for q in near(g,.3): g=g.difference(q.buffer(.02))
        for d_ in byhouse.get(id,[]):
            if d_['poly'] is not None: g=g.difference(d_['poly'].buffer(.01))
        g=max(polys(g),key=lambda q:q.area,default=None)
        if g is None: continue
        e=dict(house=id,poly=g,line=c,width=float(wide),mat=mat)
        if o and across:
            e['street']=o['street']; w=streets[o['street']].walk[sg]
            e['across']=ribbon(np.linspace(P[0]+n*(s.h+CURB-.01),P[0]+n*(w[0]+.03),3),wide)
        paths.append(e)
    # the doors of the village: straight to the walk before them, or in a bend to the next one
    goal=unary_union([w['poly'] for w in walks]+[w['poly'] for w in plazas]+[carriage]); hardwalk=unary_union([w['poly'] for w in walks]+[w['poly'] for w in plazas]); shapely.prepare(goal); count=0
    for i,o in enumerate(json.load(open(OUTER+'/parts/village/doors.json'))):
        F=np.array(o['foot'],float); out=np.array(o['out'],float); out/=np.hypot(*out); wide=float(np.clip(o['width'],1.25,2.4)); seed=('v',o['id'],i)
        if goal.contains(Point(F)) or not o['main'] and dice(*seed)<.3: continue
        ray=LineString([F,F+out*22]).intersection(goal); c=None; body=unary_union(near(Point(F),25) or [Point(1e6,1e6)])
        ends=[]
        if not ray.is_empty and ray.distance(Point(F))<19: k=ray.distance(Point(F))+.25; ends.append(np.vstack([F-out*.05,F+out*k*.5,F+out*k]))
        g=shapely.ops.nearest_points(Point(F+out*2.5),hardwalk)[1]; G=np.array([g.x,g.y]); v=np.hypot(*(G-F))
        if v<20: u=(G-F-out*2.5); u=u/max(np.hypot(*u),1e-6); ends.append(np.vstack([[F-out*.05],bezier(F,F+out*v*.55,G-u*v*.3,G+u*.2,9)]))
        for c_ in ends:
            if ribbon(c_,wide).buffer(-.1).intersection(body).area<.12: c=c_; break
        if c is None: notes.append(('village door without a path',o['id'])); continue
        g=ribbon(c,wide).difference(goal.buffer(.0)); 
        for q in near(g,.3): g=g.difference(q.buffer(.02))
        g=max(polys(g),key=lambda q:q.area,default=None)
        if g is not None: count+=1; paths.append(dict(house=f"{o['id']}/{i}",poly=g,line=c,width=wide,mat=pick(dice(*seed,2),((.62,'concrete'),(.2,'brick'),(.18,'slab')))))
    print('village doors with a path',count)
    # ---- the verge opens for the drives with round curbs of 1 to 1.4 m
    zone=unary_union([side(s.line,sg*.5,sg*((s.walk[sg][0]+.02) if sg in s.walk else (s.face[sg] or s.h+3))) for s in streets.values() for sg in(1,-1)])
    aprons=[]
    for d_ in drives:
        a=d_['apron']; r=min(1.35,.55*max(.9,(streets[d_['street']].walk[d_['side']][0] if d_['side'] in streets[d_['street']].walk else 6.2)-streets[d_['street']].h))
        m=unary_union([a,carriage.intersection(a.buffer(6))]); f=m.buffer(r,quad_segs=5).buffer(-r,quad_segs=5).difference(m).intersection(a.buffer(r*1.45)).intersection(zone)
        f=unary_union([q for q in polys(f,.01) if q.distance(a)<.02 and q.area<2.5]+[a]); d_['apron']=f.difference(carriage).buffer(.004).buffer(-.004); aprons.append(f)
    soft=unary_union(aprons).buffer(.02)
    for w in walks:
        if w['mat'] in('bark','dirt'): w['poly']=max(polys(w['poly'].difference(soft)),key=lambda q:q.area,default=w['poly']) if len(polys(w['poly'].difference(soft)))<2 else unary_union(polys(w['poly'].difference(soft),.3))
    walkset=unary_union([w['poly'] for w in walks]); pave=unary_union([carriage]+aprons)
    ours_zone=unary_union([side(streets[MALL].line,.4,4.)]+[s.line.buffer(max(s.face.values() if None not in s.face.values() else [q or s.h+2.5 for q in s.face.values()])+.9,cap_style='flat') for s in streets.values() if s.name!=MALL]+[box(838,-795,884,-688)])       # and round the crossing where the boulevard of highways.py begins
    bnd=pave.boundary
    curbs=bnd.intersection(ours_zone).difference(walkset.buffer(.12))
    # no curb where the drive runs on past a street without sidewalk, nor inside the page's own paving
    curbs=curbs.difference(unary_union([d_['poly'].buffer(.12) for d_ in drives if d_['poly'] is not None])).difference(paving.buffer(.1)).difference(asphalt.buffer(-.15))      # the end of what we look at is no edge of a road
    curbs=[c.simplify(.012) for c in strands(shapely.line_merge(curbs)) if c.length>.5]
    curbset=unary_union([c.buffer(CURB,single_sided=False,cap_style='flat') for c in curbs]).difference(pave) if curbs else None
    # ---- verge: grass at the height of the curb between it and .9 m behind the lot line
    hard=unary_union([pave,curbset,walkset,plazaset]+[d_['poly'] for d_ in drives if d_['poly'] is not None]+[q[k] for q in paths for k in('poly','across') if q.get(k) is not None and q['mat']!='steps'])
    verge=[]; theirs=paving.difference(own.buffer(.3)).buffer(-.05).buffer(.25)          # paving of the campus side stays as it is
    for s in streets.values():
        for sg in(1,-1):
            if s.face[sg] is None: continue
            g=side(s.line,sg*(s.h-(1.8 if s.village else .2)),sg*(s.face[sg]+.9)).difference(hard)
            g=g.difference(paving.buffer(.3) if not s.village else theirs)
            for q in near(g): g=g.difference(q)
            verge.append(dict(street=s.name,side=sg,poly=g.buffer(-.005).buffer(.005)))
    # the same grass must not lie twice at a corner
    seen=None
    for v in verge:
        if seen is not None: v['poly']=v['poly'].difference(seen)
        seen=v['poly'] if seen is None else seen.union(v['poly'])
    strip=ours.union(unary_union(fil)).difference(asphalt.buffer(-.4))
    return dict(streets={n:dict(h=s.h,walk=s.walk,face=s.face,line=np.asarray(s.l.p)) for n,s in streets.items()},carriage=carriage,strip=strip,pave=pave,curbs=curbs,walks=walks,plazas=plazas,zebra=zebra,marks=paint,median=[m for m in median],drives=drives,paths=paths,verge=verge,asphalt=asphalt,paving=paving,notes=notes)
def own_curbs():
    "stretches (metres along the Mall) where the page has a raised curb of its own beside the lots"
    f=WORK+'/slabs_mall.f32'
    if not os.path.exists(f):
        import subprocess; from folders import CAMPUS; subprocess.run(['node',HERE+'/slabs.mjs',CAMPUS+'/public',f,'360','520','-670','-130'],check=True)
    t=np.fromfile(f,'f4').reshape(-1,3,3).astype(float); m=t.mean(1); h=m[:,1]-ground(m[:,0],m[:,2]); u,v=t[:,1]-t[:,0],t[:,2]-t[:,0]; t=t[(h>.04)&(h<.3)&(np.abs(u[:,0]*v[:,2]-u[:,2]*v[:,0])>.004)]
    q=np.concatenate([t[:,i]*(1-f_)+t[:,(i+1)%3]*f_ for i in range(3) for f_ in np.linspace(0,.9,10)]); l=lines()[MALL]; a,o=l.near(q[:,0],q[:,2]); a=np.unique(a[(o>.4)&(o<1.3)&(a>.1)&(a<l.length-.1)].astype(int))
    return [(r[0]-1.,r[-1]+2.) for r in np.split(a,np.flatnonzero(np.diff(a)>12)+1) if len(r)>5]
def mend(P):
    "what the rules above leave wrong in single places; the last step of the plan"
    solid=[Polygon(o) for p in('homes','village') for o in json.load(open(OUTER+f'/parts/{p}/solid.json'))['outlines'] if len(o)>2]; solid=[p if p.is_valid else p.buffer(0) for p in solid]; tree=STRtree(solid); near=lambda g,r=0: [solid[i] for i in tree.query(g.buffer(r) if r else g)]
    L=lines(); note=[]
    # a slit of lawn between two streets that nearly touch is road
    c=P['carriage']; slit=unary_union([g for g in polys(c.buffer(.35,quad_segs=6).buffer(-.35,quad_segs=6).difference(c),.1)])
    if not slit.is_empty:
        P['carriage']=unary_union([c,slit.buffer(.004)]).buffer(.01).buffer(-.01); P['pave']=unary_union([P['pave'],slit]); note.append('slits %.1f m2'%slit.area)
        for v in P['verge']: v['poly']=v['poly'].difference(slit.buffer(.02))
        P['curbs']=[k for q in P['curbs'] for k in strands(q.difference(slit.buffer(.03)))  if k.length>.3]
    # a walk goes round the corner of a house that stands in it, on the side of the street
    for w in P['walks']:
        if not w['street']: continue
        hit=[q for q in near(w['poly']) if q.intersection(w['poly']).area>.03]
        if not hit: continue
        h=unary_union(hit); s=P['streets'][w['street']]; line=LineString(s['line']); lane=side(line,w['side']*max(s['h']+CURB+.22,w['a']-1.1),w['side']*w['b']).difference(P['carriage'].buffer(CURB+.2)); wide=min(1.15,w['b']-w['a'])
        g=w['poly'].union(h.buffer(.18+wide,quad_segs=3).intersection(lane)).buffer(.6,quad_segs=3).buffer(-.6,quad_segs=3).difference(h.buffer(.18,join_style='mitre')); g=unary_union(polys(g.buffer(-.1).buffer(.1,join_style='mitre'),.5)); note.append('walk of %s round a house %s'%(w['street'],np.round(h.intersection(w['poly']).centroid.coords[0]).tolist())); w['poly']=g.simplify(.02)
    walk=unary_union([w['poly'] for w in P['walks']])
    # a garden path ends at the walk
    keep=[]
    for q in P['paths']:
        g=q['poly']
        if g is not None and g.intersection(walk).area>.3:
            s=min((n for n in L if n!=MALL),key=lambda n:LineString(L[n].p).distance(g)); a=next((w['a'] for w in P['walks'] if w['street']==s and w['poly'].distance(g)<.1),0); left=[k for k in polys(g.difference(walk.buffer(.004)),.6) if abs(L[s].near(*np.array(k.centroid.coords[0]))[1][0])>a]
            note.append('path of %s %.1f of %.1f m2 left'%(q['house'],sum(k.area for k in left),g.area)); q['poly']=unary_union(left) if left else None
            lawn=polys(g.difference(walk).difference(unary_union(left+[P['pave'].buffer(CURB+.01)]+near(g,.2))),.05); of=[v for v in P['verge'] if v['street']==s]
            for k in lawn:
                v=min(of,key=lambda v:v['poly'].distance(k)); v['poly']=unary_union([v['poly'],k.buffer(.02)]).difference(walk)
        if q['poly'] is not None: keep.append(q)
    P['paths']=keep
    # a drive starts square at its apron or walk, whatever way it goes on
    n=0; aprons=unary_union([d['apron'] for d in P['drives'] if d['apron'] is not None]); body=lambda g: unary_union([q.buffer(.12,join_style='mitre') for q in near(g,.3)])
    for d in P['drives']:
        if d['poly'] is None: continue
        c=LineString(d['line']); t=L[d['street']].at(d['q'])[1][0]; foot=np.array(d['start']); u=np.array([-t[1],t[0]])*d['side']; e=min(2.4,c.length*.5); a=np.array(c.interpolate(e).coords[0]); b=np.array(c.interpolate(e+.2).coords[0])-a; b/=max(np.hypot(*b),1e-9); r=np.array([-b[1],b[0]]); w=d['width']/2
        g=shapely.MultiPoint([foot+t*w-u*.03,foot-t*w-u*.03,a+r*w,a-r*w]).convex_hull; more=g.difference(d['poly'].buffer(.004)).difference(aprons).difference(walk).difference(P['carriage']).difference(body(g))
        if more.area>.08: more=unary_union(polys(more.buffer(.006),.02)); d['poly']=max(polys(d['poly'].union(more).buffer(.01).buffer(-.01)),key=lambda q:q.area); P['curbs']=[k for q in P['curbs'] for k in (strands(q.difference(more.buffer(.13))) if q.distance(more)<.13 else [q]) if k.length>.3]; n+=1
    note.append('%d drives squared at the foot'%n); drive=unary_union([d['poly'] for d in P['drives'] if d['poly'] is not None])
    for v in P['verge']: v['poly']=v['poly'].difference(walk).difference(drive)
    # where the Mall has a curb of its own there is no second one behind it
    l=L[MALL]; bare=unary_union([substring(LineString(l.p),max(0,a),min(l.length,b)).buffer(2.,cap_style='flat',single_sided=True) for a,b in own_curbs()]); P['bare']=bare; m=sum(q.length for q in P['curbs']); P['curbs']=[k for q in P['curbs'] for k in strands(q.difference(bare)) if k.length>.3]; note.append('curbs beside those of the page %.0f m less'%(m-sum(q.length for q in P['curbs'])))
    print('\n'.join(note)); return P
def picture(p,f,b,k=None):
    from PIL import Image,ImageDraw
    x0,z0,x1,z1=b; k=k or min(3000/(x1-x0),3000/(z1-z0)); im=Image.new('RGB',(int((x1-x0)*k),int((z1-z0)*k)),(168,160,110)); d=ImageDraw.Draw(im)
    X=lambda c:[((x-x0)*k,(z-z0)*k) for x,z in np.asarray(c)[:,:2]]
    def fill(g,c):
        for q in polys(g,0):
            d.polygon(X(q.exterior.coords),fill=c)
            for h in q.interiors: d.polygon(X(h.coords),fill=(168,160,110))
    near=box(*b)
    for v in p['verge']: fill(v['poly'].intersection(near),(120,160,80))
    fill(p['pave'].intersection(near),(120,120,125)); fill(p['asphalt'].intersection(near),(95,95,100)); fill(p['paving'].intersection(near),(190,170,190))
    C=dict(paver=(170,165,158),tar=(110,110,112),concrete=(190,188,180),brick=(190,140,110),pebble=(175,165,150),slab=(205,203,196),flag=(160,165,170),steps=(150,155,160),bark=(120,90,60),dirt=(135,110,80))
    for q in p['drives']:
        fill(q['apron'],C[q['apron_mat']]); fill(q['poly'],C[q['mat']])
    for w in p['plazas']: fill(w['poly'].intersection(near),C[w['mat']])
    for w in p['walks']: fill(w['poly'].intersection(near),C[w['mat']])
    for q in p['paths']: fill(q['poly'],C[q['mat']]); fill(q.get('across'),C[q['mat']])
    for c in p['curbs']: d.line(X(c.coords),fill=(255,255,255),width=max(1,int(.15*k)))
    for n in('homes','village'):
        for o in json.load(open(OUTER+f'/parts/{n}/solid.json'))['outlines']: d.polygon(X(o),fill=(90,70,70))
    for w in json.load(open(OUTER+'/parts/edges/solid.json'))['walls']: d.line(X([[w['a'][0],w['a'][2]],[w['b'][0],w['b'][2]]]),fill=(30,80,30),width=max(1,int(2*w['r']*k)))
    im.save(f); print(f,im.size)
def report(p):
    A=lambda k,**q: sum(e[k].area for e in p['drives' if k=='apron' else 'paths'] if e.get(k) is not None)
    print('curb %.0f m in %d pieces'%(sum(c.length for c in p['curbs']),len(p['curbs'])),'sidewalk %.0f m2'%sum(w['poly'].area for w in p['walks']),'drives',len(p['drives']),'%.0f m2'%sum(d['poly'].area for d in p['drives'] if d['poly'] is not None),'paths',len(p['paths']),'%.0f m2'%sum(d['poly'].area for d in p['paths']),'verge %.0f m2'%sum(v['poly'].area for v in p['verge']))
    from collections import Counter; print(Counter(n[0] for n in p['notes']),p['notes'][:60])
def lists(p,f):
    "what others need: where asphalt, walks, drives and paths lie"
    r=lambda c: [[round(float(x),2),round(float(z),2)] for x,z in np.asarray(c)[:,:2]]; ring=lambda g: [r(q.exterior.coords) for q in polys(g.simplify(.03))]
    d=dict(note='polygons in web metres. curb: street edge of the curb. drives, paths, walks: hard ground, no trunk, hedge or post on it.',
        curb=[r(c.simplify(.03).coords) for c in p['curbs']],walks=[q for w in p['walks'] for q in ring(w['poly'])]+[q for w in p['plazas'] if w['mat']!='bark' for q in ring(w['poly'])],
        drives=[dict(house=q['house'],street=q['street'],width=round(q['width'],2),rings=ring(q['apron'])+(ring(q['poly']) if q['poly'] is not None else [])) for q in p['drives']],
        paths=[dict(house=q['house'],width=round(q['width'],2),rings=ring(q['poly'])+(ring(q['across']) if q.get('across') is not None else [])) for q in p['paths']])
    json.dump(d,open(f,'w'),separators=(',',':')); print(f,os.path.getsize(f))
if __name__=='__main__':
    p=mend(build()); pickle.dump(p,open(WORK+'/plan.pkl','wb')); report(p); lists(p,OUTER+'/gate/ground-lines.json')
    if len(sys.argv)>1: picture(p,sys.argv[1],[float(v) for v in sys.argv[2:6]] or (300,-1200,1120,20))
