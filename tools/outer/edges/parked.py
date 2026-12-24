"""Cars at the curb of the homes and the village, nose with the traffic, in loose rows as people leave them.

    python parked.py [picture.png]      after layout.py, village/lanterns.py and ground/plan.py + mesh.py; then build.py

Adds the entries kerbNNN and the two bus shelters of the boulevard to work/layout.json (and takes its own old ones out first). Nothing is parked before a drive, a
corner, a crossing, a hydrant or a stop sign, on a painted line, or where a tile of the page would become too heavy.
"""
import json, os, pickle, sys
import numpy as np, shapely
from shapely.geometry import Polygon, LineString, Point
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); ARGS=sys.argv[1:]; sys.argv=sys.argv[:1]; sys.path[:0]=[HERE,HERE+'/../ground']
from folders import OUTER, WEB
from terrain import CACHE
from noise import cell
from roads import lines, VILLAGE, STREETS, HALF, places
from plan import WORK
from cars import FORMS
# share of the free curb that is taken: right hand and left hand of the walk; guessed from what stands there in pictures of the street
SHARE=dict(kings=(.80,.36),toronto=(.38,.26),dalhousie=(.34,.22),allison_s=(.34,.26),western_pkwy_s=(.30,.18),acadia_e=(.36,.14),acadia_w=(.28,.14),university_n=(.15,.15),university_s=(.17,.17),
 knox=(.24,.16),allison=(.19,.14),wycliffe=(.22,.14),campus=(.24,.14),wesbrook_cres_south=(.15,.09),acadia_south=(.14,.10),western_pkwy=(.13,.05),college_highroad=(.08,.06),newton=(.05,.03),kingston=(.05,.04),western_crescent=(.06,.04),acadia_north=(.04,.03))
ONEWAY=dict(university_n=-1,university_s=1)                      # carriageways of the boulevard: west and east bound, parked at the outer curb only
STOPS=(('university_s',240),('university_n',352))                 # shelters: street, metres along it
SLOT=6.15; NEAR=1500; ROOM=17600; FULL=dict(kings=19000)                                 # metres for one car, triangles of one, and of a tile
PAINTS=[(.25,(214,215,214)),(.21,(150,154,158)),(.16,(64,67,72)),(.15,(42,44,49)),(.10,(48,64,92)),(.06,(112,26,28)),(.04,(70,86,78)),(.03,(166,152,128))]
R=lambda *k: float(cell(*[np.int64(v) for v in(k if len(k)<4 else (k[0]*16+k[1],*k[2:]))]))
def pick(u,table):
    for w,v in table:
        if u<w: return v
        u-=w
    return table[-1][1]
def box(p,t,a,b): n=np.array([-t[1],t[0]]); return Polygon([p+t*a+n*b,p+t*a-n*b,p-t*a-n*b,p-t*a+n*b])
def main():
    f=CACHE+'/layout.json'; items=[i for i in json.load(open(f)) if not i['id'].startswith(('kerb','busstop'))]
    # the old rows at the curb stood on the wrong side of the road; they go
    items=[i for i in items if not(i['type']=='car' and i.get('lift'))]
    P=pickle.load(open(WORK+'/plan.pkl','rb')); L=lines(); openings=json.load(open(OUTER+'/parts/edges/openings.json')); openings=openings if isinstance(openings,list) else openings['openings']; things=json.load(open(CACHE+'/things.json'))
    index=json.load(open(WEB+'/public/outer/index.json')); n=np.array(index['near'],float).reshape(-1,9); load={(int(a[0]),int(a[1])):a[2] for a in n}
    base=CACHE+'/tiles-without.json'                               # triangles of the tiles before the first rows were set
    if os.path.exists(base): load={tuple(map(int,k.split('_'))):v for k,v in json.load(open(base)).items()}
    else: json.dump({'%d_%d'%k:v for k,v in load.items()},open(base,'w'))
    shut=[d['apron'].buffer(.7) for d in P['drives']]+[d['poly'].buffer(.7) for d in P['drives'] if d['poly'] is not None]
    for o in openings:
        if o['kind']=='drive': c=np.array([o['x'],o['z']]); u=np.array(o['dir'][:2]); shut.append(LineString([c-u*8,c+u*2]).buffer(o['width']/2+.7,cap_style='flat'))
    shut+=[LineString([a,b]).buffer(5.5) for a,b,_ in P['zebra']]+[box(np.asarray(c),np.asarray(t),s[0]/2+.2,s[1]/2+.2) for c,t,s in P['marks']]
    shut+=[Point(t['at']).buffer(4. if t['what']=='hydrant' else 8.) for t in things if t['what'] in('hydrant','stop')]
    shut+=[shapely.LineString(np.array(p,float)[:,:2]).buffer(1.1) for p in places['paths'] if len(p)>1]
    shut+=[LineString(i['line']).buffer(i.get('thick',.4)/2+.1,cap_style='flat') for i in items if 'line' in i]+[Point(i['at']).buffer(i.get('radius',.5)) for i in items if 'at' in i]
    body=shapely.STRtree([Polygon([q[:2] for q in o]).buffer(0) for k in('homes','village') if os.path.exists(OUTER+f'/parts/{k}/solid.json') for o in json.load(open(OUTER+f'/parts/{k}/solid.json'))['outlines'] if len(o)>2]); stops=[]
    walks=shapely.MultiLineString([LineString(np.array(p,float)[:,:2]) for p in places['paths'] if len(p)>1]); rows=np.load(OUTER+'/b/rows.npz'); plants=shapely.STRtree(shapely.points(rows['x'],rows['z'])); lamps=[Point(t['at']) for t in things]
    for name,at in STOPS:
        l=L[name]; best=None
        for q in np.arange(at-14,at+14.1,1.):
            p,t=l.at([q]); p,t=p[0],t[0]; s=1 if name=='university_s' else -1; n_=np.array([-t[1],t[0]]); n_=n_ if n_[1]*s>0 else -n_
            for o in np.arange(3.3,5.6,.25):
                # the open side to the curb: along the curb so that the right hand is the road
                c=p+n_*(HALF[name]+o); u=np.array([-n_[1],n_[0]]); g=box(c,u,2.,.85); pole=c+u*2.85-n_*1.0
                if len(body.query(g,predicate='dwithin',distance=.35)) or walks.distance(g)<.62 or walks.distance(Point(pole))<.5 or len(plants.query(g,predicate='dwithin',distance=.55)) or any(g.distance(a)<.5 for a in lamps): continue
                cost=abs(q-at)*.12+abs(o-4.)
                if best is None or cost<best[0]: best=(cost,c,u,p,n_)
        if best is None: print('no room for a shelter',name,at); continue
        _,c,u,p,n_=best; stops.append(dict(type='shelter',id='busstop%d'%len(stops),at=[round(float(v),2) for v in c],yaw=round(float(np.arctan2(u[1],u[0])),4),seed=1)); shut.append(box(p+n_*HALF[name],u,13.,3.)); print('shelter',name,stops[-1]['at'])
    shut=shapely.STRtree(shut); body=shapely.STRtree([Polygon([q[:2] for q in o]).buffer(0) for k in('homes','village') if os.path.exists(OUTER+f'/parts/{k}/solid.json') for o in json.load(open(OUTER+f'/parts/{k}/solid.json'))['outlines'] if len(o)>2])
    lane=P['carriage'].buffer(.04); shapely.prepare(lane); curb=shapely.MultiLineString([LineString(c) for c in P['curbs']]); shapely.prepare(curb); roads=[LineString(np.array(r,float)[:,:2]) for r in places['roads'] if len(r)>1]; ids=[i for i,r in enumerate(places['roads']) if len(r)>1]
    middle=shapely.MultiLineString(roads); shapely.prepare(middle); out=[]; why={}
    for k,(name,(right,left)) in enumerate(SHARE.items()):
        l=L[name]; own=set((STREETS.get(name) or VILLAGE.get(name))[0]); twin=set(VILLAGE['university_s'][0]+VILLAGE['university_n'][0]) if name in ONEWAY else own
        # what else is a road here: corners stay free
        other=shapely.MultiLineString([r for i,r in zip(ids,roads) if i not in own and i not in twin and r.distance(LineString(l.p))<14]); got=0
        for side,share in((1,right),(-1,left)):
            if name in ONEWAY:
                t=l.at([l.length/2])[1][0]; n_=np.array([-t[1],t[0]])*side
                if n_[1]*(1 if name=='university_s' else -1)<=0: continue
            shift=SLOT*R(k,side+3,71)
            for j in range(int((l.length-18-shift)//SLOT)):
                q=9+shift+(j+.5)*SLOT
                # people park beside others: stretches that fill and stretches that stay empty
                stretch=R(k,side+3,int((q+7*k)//24),72); chance=np.clip(share*(1.75 if stretch<.5 else .25),0,.94)
                if R(k,side+3,j,73)>chance: continue
                q+=.7*(R(k,side+3,j,74)-.5); p,t=l.at([q]); p,t=p[0],t[0]; n_=np.array([-t[1],t[0]])*side
                # the curb itself says how far out
                ray=LineString([p,p+n_*7]); hit=curb.intersection(ray); d=min([np.hypot(*(np.array(g.coords[0])-p)) for g in getattr(hit,'geoms',[hit]) if not g.is_empty] or [HALF[name]])
                if abs(d-HALF[name])>.9: why['curb']=why.get('curb',0)+1; continue
                seed=int(1000*k+10*j+side+5); form=pick(R(seed,75),[(.46,'suv'),(.24,'saloon'),(.20,'hatch'),(.10,'mini')]); half=FORMS[form]['L']/2+.05; paint=pick(R(seed,76),PAINTS)
                last=[o for o in out[-6:] if np.hypot(o['at'][0]-p[0],o['at'][1]-p[1])<16]
                for e in range(5):
                    if not any(tuple(o['paint'])==tuple(paint) for o in last): break
                    paint=pick(R(seed,77+e),PAINTS)
                axis=lambda c: LineString([c-t*(half-.4),c+t*(half-.4)]); c=p+n_*(d-1.13+.10*(R(seed,82)-.5)); off=n_@(c-p); miss=2.83-axis(c).distance(middle)
                if miss>0: c=c+n_*miss                                    # solid_test.py: the middle of the road and 1.6 m on either side stay free
                g=box(c,t,half,.95); tile=(int(c[0]//64),int(c[1]//64))
                reason=None
                if not lane.contains(g) or off+max(0,miss)>d-.955: reason='lane'
                elif len(shut.query(g,predicate='intersects')): reason='kept free'
                elif len(body.query(g,predicate='dwithin',distance=.5)): reason='house'
                elif not other.is_empty and other.distance(g)<8.5: reason='corner'
                elif load.get(tile,0)+NEAR>FULL.get(name,ROOM): reason='tile full'
                elif any(np.hypot(o['at'][0]-c[0],o['at'][1]-c[1])<o['half']+half+.55 for o in out): reason='beside'
                if reason: why[reason]=why.get(reason,0)+1; continue
                load[tile]=load.get(tile,0)+NEAR; along=1 if side>0 else -1
                if name in ONEWAY: along=1 if t[0]*ONEWAY[name]>0 else -1
                yaw=float(np.arctan2(t[1],t[0])+(np.pi if along<0 else 0)+.022*(R(seed,83)-.5)); got+=1
                out.append(dict(type='car',id='kerb%03d'%len(out),at=[round(float(v),2) for v in c],yaw=round(yaw,4),form=form,paint=list(paint),seed=seed,curb=True,street=name,half=half))
        print(' ',name,round(l.length),'m',got)
    for o in out: del o['half']
    json.dump(items+out+stops,open(f,'w')); print(len(out),'cars at the curb; not there because of',why,'; with those in the drives',sum(i['type']=='car' for i in items+out))
    if ARGS:
        from PIL import Image, ImageDraw
        s=3; X0,Z0=440,-1180; im=Image.new('RGB',(620*s,1440*s),(60,72,52)); d=ImageDraw.Draw(im); q=lambda c:[((x-X0)*s,(z-Z0)*s) for x,z in c]
        for g in getattr(P['carriage'],'geoms',[P['carriage']]): d.polygon(q(g.exterior.coords),fill=(110,110,112)); [d.polygon(q(r.coords),fill=(60,72,52)) for r in g.interiors]
        for v in P['drives']:
            for g in(v['apron'],v['poly']):
                if g is not None: [d.polygon(q(a.exterior.coords),fill=(170,150,120)) for a in getattr(g,'geoms',[g]) if a.geom_type=='Polygon' and len(a.exterior.coords)]
        for i in items+out:
            if i['type']=='car':
                u=np.array([np.cos(i['yaw']),np.sin(i['yaw'])]); c=np.array(i['at']); d.polygon(q(box(c,u,2.3,.95).exterior.coords),fill=tuple(i['paint'])); a=c+u*2; d.ellipse([*(((a[0]-.5-X0)*s,(a[1]-.5-Z0)*s)),*(((a[0]+.5-X0)*s,(a[1]+.5-Z0)*s))],fill=(255,230,60))
        im.save(ARGS[0])
main()
