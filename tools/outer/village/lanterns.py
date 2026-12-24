"""Street lanterns of the village: the same post as round the homes, every 48 m or so on one side, in the grass behind the curb.
Writes them into the list of things of tools/outer/edges (work/things.json, marked village), from which things.py makes rows and lamps.
The page has room for 832 live lamps, 32 in a row of its shadow map: build.py leaves out every second lamp under the shop roofs for these."""
import json,os,pickle,sys
import numpy as np, shapely
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE+'/../ground',HERE+'/../edges']; sys.argv=sys.argv[:1]
from roads import lines,VILLAGE
from plan import WORK
from folders import OUTER
from terrain import CACHE
STREETS=dict(toronto=1,kings=1,acadia_e=-1,acadia_w=1,dalhousie=1,western_pkwy_s=-1,allison_s=1); STEP=48.
def main():
    P=pickle.load(open(WORK+'/plan.pkl','rb')); green=shapely.union_all([v['poly'] for v in P['verge']]); hard=shapely.union_all([w['poly'] for w in P['walks']+P['plazas']]+[d['poly'] for d in P['drives'] if d['poly'] is not None]+[p['poly'] for p in P['paths']]+[P['asphalt'],P['paving']]); shapely.prepare(hard)
    R=np.load(OUTER+'/b/rows.npz'); tall=R['h']>2.6; tree=shapely.STRtree(shapely.points(R['x'][tall],R['z'][tall])); bush=shapely.STRtree(shapely.points(R['x'][~tall],R['z'][~tall]).tolist()); body=shapely.union_all([shapely.Polygon([q[:2] for q in o]).buffer(0) for o in json.load(open(OUTER+'/parts/village/solid.json'))['outlines'] if len(o)>2]); shapely.prepare(body)
    f=CACHE+'/things.json'; T=[t for t in json.load(open(f)) if not t.get('village')]; other=[t['at'] for t in T if t['what']=='lantern']; n0=len(T); L=lines()
    for name,side in STREETS.items():
        l=L[name]; o=VILLAGE[name][1]+.78; n=max(1,int(round((l.length-20)/STEP))); got=0
        for i in range(n+1):
            s0=10+(l.length-20)*i/n; best=None
            for step in np.arange(0,15,1.):
                for s in({s0+step,s0-step}):
                    if not 4<s<l.length-4: continue
                    for sd in(side,-side):
                        p,t=l.at([s]); p,t=p[0],t[0]; at=p+np.array([-t[1],t[0]])*o*sd; g=shapely.Point(at)
                        bad=hard.distance(g)<.32 or body.distance(g)<1.6 or len(tree.query(g,predicate='dwithin',distance=2.6)) or len(bush.query(g,predicate='dwithin',distance=1.)) or any(np.hypot(*(at-q))<26 for q in other)
                        cost=step+4*(sd!=side)+(0 if green.distance(g)<.05 else 6)
                        if not bad and (best is None or cost<best[0]): best=(cost,at,t)
            if best: got+=1; other.append(best[1].tolist()); T.append(dict(what='lantern',at=best[1].round(3).tolist(),yaw=round(float(np.arctan2(best[2][1],best[2][0])),4),tint=(1,1,1),village=True))
        print(' ',name,round(l.length),'m',got,'of',n+1)
    json.dump(T,open(f,'w')); print(len(T)-n0,'lanterns in the village;',sum(t['what']=='lantern' for t in T),'on all streets')
main()
