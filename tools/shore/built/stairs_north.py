"""Stairs of Trails 3, 4 and 7: the same timber treads, plainer than Trail 6, a rail only where the slope falls away beside them."""
from world import *
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
def lower(c,reach=2.6):
    """Which side falls away: how much lower the ground lies left and right of the course (metres below the steps)."""
    d=c.dir(c.s); r=np.stack([-d[:,2],d[:,0]],1); p=np.stack([c.x,c.z],1); q=[c.y-live(p[:,0]+k*r[:,0]*reach,p[:,1]+k*r[:,1]*reach) for k in (-1,1)]; return [gaussian_filter1d(v,14) for v in q]
def build(w):
    D=json.load(open(SCR+'/stairs.json'))
    for k,(name,label) in enumerate((('trail3','Trail 3'),('trail4','Trail 4'),('trail7','Trail 7'))):
        if name not in D: print('no course',name); continue
        c=Course(name,D[name]); low=lower(c); near,far=Soup(),Soup(); on=np.zeros(len(c.s),bool)
        for f in c.flights: on|=(c.s>f['a']-.6)&(c.s<f['b']+.6)
        def sides(s,c=c,low=low,on=on):
            i=min(len(c.s)-1,int(round(s/.25))); a,b=low[0][i],low[1][i]
            if not on[i]: return None,None
            return ('rail' if a>.55 and a>=b else None),('rail' if b>.55 and b>a else None)
        stair(c,w.rows,w.walk,near,far,seed=30+k,sides=sides,leaves=.55,grit='#857B6C',timber=.92,rail_tint=.94,gap=[(0,1.),(c.length-1,c.length+1)],fine=False)
        tree=cKDTree(np.stack([c.x,c.z],1)); w.split('trails',label,near,far,lambda q:c.s[tree.query(q[:,[0,2]])[1]]//48,near_to=(75,32),far_to=(320,150),lift=.30)
    # A few planks over the ditch at the foot of Trail 7.
    c=Course('trail7',D['trail7']); near,far=Soup(),Soup(); e=c.at(c.length); d=c.dir(c.length); m=np.stack([np.cross((0,1,0),-d),(0,1,0),-d],1); y=float(max(live(*(e+d*t)[[0,2]]) for t in (.3,3.6)))+.16
    for i in range(18): t=.35+i*.185; p=e+d*t; near.put(beam((-.62,.05,0),(.62,.05,0),.165,.05,key='board',seed=i,chip=.006,bend=.004),m@turn(np.random.default_rng(i).normal(0,.02)),(p[0],y,p[2]))
    for x in (-.45,.45): a=e+d*.2+m[:,0]*x; b=e+d*3.7+m[:,0]*x; near.put(beam((a[0],y-.0,a[2]),(b[0],y,b[2]),.14,.2,seed=3)); 
    far.put(box((0,0,0),(1.24,.1,3.4),color=rgb('#857862'),mat='timber'),m,(e+d*2.)*[1,0,1]+[0,y,0]); w.piece('trails','plank bridge',near,far,near_to=(60,28),far_to=(200,90)); p=e+d*.3; q=e+d*3.7; w.walk.append(dict(type=3,floor=0,a=(p[0],y+.05,p[2]),b=(q[0],y+.05,q[2]),r=.62))
