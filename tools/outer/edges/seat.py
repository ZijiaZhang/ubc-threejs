"""Lanterns, signs, hydrants, bins and poles that ended up on asphalt, on a drive or in the middle of a walk go to the nearest
free piece of grass or paving beside it. Last step over work/things.json, after layout.py, lanterns.py and furniture.py and
after the plan of the streets, before things.py. Can run any number of times.

    python seat.py
"""
import json, os, pickle
import numpy as np, shapely
from folders import *
from shapely.geometry import Point, Polygon
from terrain import CACHE, ground
GROUND=os.environ.get('GROUND_WORK',OUTER+'/c/work'); MOVES={'lantern','hydrant','bin','binb','parking','stop','bend','pole','polecan','trolley','hang','davit','signal','post'}
def main():
    f=CACHE+'/things.json'; T=json.load(open(f)); P=pickle.load(open(GROUND+'/plan.pkl','rb')); u=shapely.union_all
    road=u([P['carriage'],P['asphalt']]+[d['apron'] for d in P['drives'] if d['apron'] is not None]); drive=u([d['poly'] for d in P['drives'] if d['poly'] is not None]+[p['poly'] for p in P['paths']]); walk=u([w['poly'] for w in P['walks']])
    layout=json.load(open(CACHE+'/layout.json')); body=u([Polygon([q[:2] for q in o]).buffer(0) for k in('homes','village') for o in json.load(open(OUTER+f'/parts/{k}/solid.json'))['outlines'] if len(o)>2]+[shapely.LineString(i['line']).buffer(i.get('thick',.3)/2) for i in layout if 'line' in i]+[Point(i['at']).buffer(i.get('radius',.3)*.8 if i['type']!='car' else 1.1) for i in layout if 'at' in i])
    rows=np.load(OUTER+'/b/rows.npz'); tall=rows['h']>1.2; plants=shapely.STRtree(shapely.points(rows['x'][tall],rows['z'][tall])); [shapely.prepare(g) for g in(road,drive,walk,body)]
    at={}
    for i,t in enumerate(T):
        if t['what'] in MOVES: at.setdefault(tuple(t['at']),[]).append(i)
    where=np.array(list(at)); moved=[]
    def wrong(p,r=.08): g=Point(p); return road.distance(g)<r or drive.distance(g)<r or walk.distance(g)<=0 and walk.boundary.distance(g)>.22
    def free(p,wide,own): g=Point(p); return road.distance(g)>.15+wide and drive.distance(g)>.05+wide and (walk.distance(g)>wide or 0<walk.boundary.distance(g)<.18 and walk.contains(g) and wide<.2) and body.distance(g)>.12+wide and not len(plants.query(g,predicate='dwithin',distance=.5+wide)) and np.hypot(*(where-p).T)[np.arange(len(where))!=own].min()>.35+wide and np.isfinite(ground(*p))
    for k,(p,who) in enumerate(at.items()):
        if not wrong(p): continue
        wide=.33 if T[who[0]]['what'] in('bin','binb') else .20 if T[who[0]]['what'] in('lantern','hydrant') else .12; best=None
        wire=min((t for t in T if t['what']=='span'),key=lambda t:np.hypot(t['at'][0]-p[0],t['at'][1]-p[1]))['yaw'] if T[who[0]]['what']=='trolley' else None      # a pole of the bus goes along its wires, or its arm would hold nothing
        for r in np.arange(.1,12,.1):
            for a in np.arange(0,2*np.pi,min(.5,.25/r)) if wire is None else (0,1,2,3,4,5):
                q=np.array(p)+r*np.array([np.cos(a),np.sin(a)]) if wire is None else np.array(p)+(r if a%2 else -r)*np.array([np.cos(wire),np.sin(wire)])+(0,.35,-.35)[a//2]*np.array([-np.sin(wire),np.cos(wire)])
                if free(q,wide,k): best=q; break
            if best is not None: break
        if best is None: print('no place for',T[who[0]]['what'],p); continue
        where[k]=best; moved.append((T[who[0]]['what'],p,best))
        for i in who: T[i]['at']=[round(float(v),3) for v in best]
    json.dump(T,open(f,'w'))
    for w,a,b in moved: print('%-8s %.1f %.1f -> %.1f %.1f  %.1f m'%(w,*a,*b,np.hypot(*(b-np.array(a)))))
    print(len(moved),'things off the roads, drives and walks')
if __name__=='__main__': main()
