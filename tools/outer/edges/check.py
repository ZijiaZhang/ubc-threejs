"""Hedges, walls and cars against the finished homes: nothing in a wall, on the steps of a door or across a garage. After homes.py and layout.py."""
import json, sys
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon, LineString, Point
from folders import OUTER, WORK, PARTS
import outer_codec as oc
items=json.load(open(WORK+'/layout.json')); H=json.load(open(OUTER+'/parts/homes/homes.json')); H=H if isinstance(H,list) else H['homes']; S=oc.read_solid(OUTER+'/parts/homes/solid.json')
rings=[Polygon(r).buffer(0) for r in S['outlines']]; tree=STRtree(rings); bad=0
def shape(i):
    if 'line' in i: return LineString(i['line']).buffer(i.get('thick',.4)/2,cap_style='flat')
    if i['type']=='car':
        c,s=np.cos(i['yaw']),np.sin(i['yaw']); a=np.array(i['at']); u=np.array([c,s])*2.35; w=np.array([-s,c])*.95; return Polygon([a+u+w,a+u-w,a-u-w,a-u+w])
    return Point(i['at']).buffer(i.get('radius',.25)*.9)
G=[shape(i) for i in items]; T=STRtree(G); out=set()
for i,g in zip(items,G):
    for k in tree.query(g,predicate='intersects'):
        if g.intersection(rings[k]).area>.04: print('IN A HOUSE',i['id'],i['type'],'%.1f %.1f'%tuple(np.mean(i.get('line') or [i['at']],0)),'%.2f m2'%g.intersection(rings[k]).area); out.add(i['id'])
for h in H:
    for d in h['doors']:
        f=d['foot']; q=np.array([f[0],f[-1]],float); o=np.array(d['out'],float); o=o[[0,-1]] if len(o)>2 else o; way=LineString([q-o*.6,q+o*1.1]).buffer(.45,cap_style='flat')
        for k in T.query(way,predicate='intersects'): print('ON THE STEPS',items[k]['id'],items[k]['type'],'home',h['id'],'main' if d.get('main') else 'side','%.1f %.1f'%tuple(q)); out.add(items[k]['id'])
    for d in h['garages']:
        q=np.array([d['x'],d['z']],float); o=np.array(d['out'],float); o=o[[0,-1]] if len(o)>2 else o; way=LineString([q+o*.3,q+o*4.5]).buffer(d['width']/2-.25,cap_style='flat')
        for k in T.query(way,predicate='intersects'):
            if items[k]['type']!='car': print('BEFORE A GARAGE',items[k]['id'],items[k]['type'],'home',h['id'],'%.1f %.1f'%tuple(q)); out.add(items[k]['id'])
json.dump(sorted(out),open(WORK+'/clash.json','w')); print(len(out),'pieces of',len(items),'in the way')
