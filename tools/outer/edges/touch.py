"""Last touches to work/layout.json by hand, after parked.py and before build.py. Can run any number of times.

    python touch.py

- Of 249 cars 126 were the same small SUV. Where two of them stand in one view every other one becomes a hatchback or a saloon, and no two neighbours
  share form and paint. Every car gets a size of its own within three percent (cars.py).
- Two cars stand in the lanes behind the shops, where vans and staff park.
- One gate gets the post on its other side.
- A round bush stood on the lawn of the college at Western Parkway where the street has none.
"""
import json, os
import numpy as np
from folders import *
from terrain import CACHE
from noise import cell
GONE={'shrub470'}
POSTS=[('acadia_northr1001p','acadia_northr1000p',[688.81,-1073.43])]     # the gate had a post on one side only: name, its twin, place
MOVE={}                                                           # id: ([x,z],yaw)
LANE=[('lane0',[753.8,70.96],2.673,'hatch',(150,154,158)),('lane2',[817.0,49.2],1.102,'saloon',(214,215,214))]
PAINTS=[(214,215,214),(150,154,158),(64,67,72),(42,44,49),(48,64,92),(112,26,28),(70,86,78),(166,152,128)]
def main():
    f=CACHE+'/layout.json'; items=[i for i in json.load(open(f)) if i['id'] not in GONE and not i['id'].startswith('lane')]; items+=[dict(type='car',id=n,at=p,yaw=y,form=f_,paint=list(c),seed=4600+k,curb=True) for k,(n,p,y,f_,c) in enumerate(LANE)]; items+=[dict(next(i for i in items if i['id']==b),id=a,at=p) for a,b,p in POSTS if not any(i['id']==a for i in items)]; cars=[i for i in items if i['type']=='car']
    for i in cars:
        i.setdefault('first',[i['form'],i['paint']]); i['form'],i['paint']=i['first']
        if i['id'] in MOVE: i['at'],i['yaw']=MOVE[i['id']]
    P=np.array([i['at'] for i in cars]); d=np.hypot(P[:,None,0]-P[None,:,0],P[:,None,1]-P[None,:,1]); np.fill_diagonal(d,1e9); R=lambda k,s: float(cell(np.int64(cars[k]['seed']),np.int64(s)))
    # along a row, in the order of the names: an SUV after an SUV within 26 m changes three times out of four
    n=0
    for k in range(len(cars)):
        if cars[k]['form']=='suv' and any(cars[j]['form']=='suv' for j in np.flatnonzero(d[k]<26) if j<k) and R(k,71)<.75: cars[k]['form']='saloon' if R(k,72)<.42 else 'hatch' if R(k,72)<.86 else 'mini'; n+=1
    for k in range(len(cars)):
        for j in np.flatnonzero(d[k]<32):
            if j<k and cars[j]['form']==cars[k]['form'] and cars[j]['paint']==cars[k]['paint']:
                used=[cars[q]['paint'] for q in np.flatnonzero(d[k]<32) if cars[q]['form']==cars[k]['form']]; free=[list(p) for p in PAINTS if list(p) not in used] or [list(p) for p in PAINTS]; cars[k]['paint']=free[int(R(k,73)*len(free)*.999)]
    json.dump(items,open(f,'w')); c={}
    for i in cars: c[i['form']]=c.get(i['form'],0)+1
    print(n,'cars of another form;',c,len(items),'things')
if __name__=='__main__': main()
