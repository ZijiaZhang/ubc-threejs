"""On the water: log booms, piles, buoys and the freighters at anchor in English Bay."""
from world import *
from lines import W,west
def freighter(L,seed,hull,deck='#7A3B30',house='#E6E4DC',load=.5,kind='bulk'):
    """Ship at anchor, bow to +x, y 0 = water. Seen from 2.5 km: outline, hatch covers, cranes, the white house aft."""
    s=Soup(); B=L*.16; D=L*.088; dr=D*(.35+.4*(1-load)); top=dr; rng=np.random.default_rng(seed); X=np.array([-.5,-.47,-.40,-.2,.1,.30,.40,.46,.497])*L; Wd=np.array([.62,.82,1,1,1,1,.84,.5,.04])*B/2; Y=np.array([0,0,0,0,0,0,0,L*.004,L*.012])+top; red=rgb('#8A3A2E'); h=rgb(hull)
    for sg in (-1,1):
        for y0,y1,c in ((-2.,min(D*.34*(1-load)+1.,top*.45),red),(min(D*.34*(1-load)+1.,top*.45),None,h)):
            V=np.array([(x,(y0 if k==0 else (y1 if y1 is not None else y)),sg*(wd*(.94 if k==0 else 1))) for k in (0,1) for x,wd,y in zip(X,Wd,Y)]); G=grid(2,len(X)); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,2].sum()*sg>0 else G[:,::-1]; NN=np.zeros_like(V); np.add.at(NN,G.reshape(-1),np.repeat(np.cross(V[G][:,1]-V[G][:,0],V[G][:,2]-V[G][:,0]),3,0)); s.add(V,unit(NN),mix(c*(1+.07*fbm(V,L*.08,seed))[:,None],rgb('#7A4A33'),.35*smooth(.2,.7,fbm(V*[1,2,1],L*.05,seed+2))),'painted',G)
    V=np.array([(x,y,sg*wd) for x,wd,y in zip(X,Wd,Y) for sg in (-1,1)]); G=grid(len(X),2); q=V[G]; fn=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]); G=G if fn[:,1].sum()>0 else G[:,::-1]; s.add(V,(0,1,0),rgb(deck),'painted',G); s.put(box((-L*.5,top*.5,0),(.4,top+1.,B*.6),color=h*.9,mat='painted',faces='x')); p=lambda c,z,col,f='xXYzZ',mat='painted':s.put(box(c,z,color=rgb(col),mat=mat,faces=f,vary=.03))
    n=5 if kind=='bulk' else 6
    for i in range(n):
        x=-L*.27+i*L*.66/n
        if kind=='bulk': p((x+L*.02,top+1.6,0),(L*.085,3.2,B*.58),['#9A8468','#7D8A7E','#8A4A3A'][seed%3])
        else:
            for t in range(int(rng.integers(3,6))):
                for r in range(3): p((x+L*.02,top+2.7+2.6*t,(r-1)*B*.31),(L*.093,2.5,B*.29),['#8E3B30','#3E5F7C','#A98B4E','#5D6E5B','#B9B6AC','#70463A'][rng.integers(0,6)],'xXYzZ')
        if kind=='bulk' and i<n-1:
            xc=x+L*.066; p((xc,top+7.5,0),(2.2,15,2.4),'#D9C27A'); a=rng.uniform(.25,.5)*(1 if rng.random()<.6 else -1); e=np.array([xc+math.cos(a)*L*.085,top+15+math.sin(abs(a))*9,rng.normal(0,2)]); s.put(beam((xc,top+14.8,0),e,1.,1.2,seg=1,bevel=.05,mat='painted',color=lambda P,N:np.repeat(rgb('#D9C27A')[None],len(P),0),crown=False,grain=0))
    xh=-L*.385; H=L*.105; p((xh,top+H*.42,0),(L*.062,H*.84,B*.78),house); p((xh+L*.004,top+H*.92,0),(L*.05,H*.18,B*1.02),house,'xXyYzZ'); p((xh+L*.0295,top+H*.93,0),(.3,H*.07,B*.98),'#26303A','X'); p((xh-L*.045,top+H*.55,0),(L*.026,H*1.1,B*.26),hull); p((xh-L*.045,top+H*.95,0),(L*.0265,H*.18,B*.262),'#C9A23C'); p((xh,top+H*1.18,0),(.7,H*.36,.7),'#CFCBC0'); p((L*.43,top+8,0),(.8,14,.8),'#CFCBC0')
    for k in range(5):
        for sg in (-1,1): p((xh+L*.0315,top+H*(.12+.14*k),sg*B*.18),(.2,H*.035,B*.26),'#3A444C','X'); p((xh,top+H*(.12+.14*k),sg*(B*.39+.1)),(L*.045,H*.035,.2),'#3A444C','Z' if sg>0 else 'z')
    for q,(x,y,z) in enumerate(((L*.43,top+15.5,0),(xh,top+H*1.38,0),(xh+L*.036,top+H*.5,B*.3),(xh+L*.036,top+H*.5,-B*.3),(0,top+3.8,B*.36),(L*.2,top+3.8,B*.36),(-L*.2,top+3.8,B*.36),(0,top+3.8,-B*.36),(L*.2,top+3.8,-B*.36),(-L*.2,top+3.8,-B*.36))): e=3.8 if q<4 else 2.4; s.put(box((x,y,z),(e,e,e),color=rgb('#FFE2B0'),mat='lamp'))
    return s
def build(w):
    rng=np.random.default_rng(2023); R=west['log_booms']['rafts']; k=0
    for group,h in (('nw_cluster',None),('chain',130),('three',130),('pair',130)):
        for i,(x,z) in enumerate(R[group]):
            head=math.radians((h if h else 130+rng.normal(0,9))+rng.normal(0,2.5)); y=max(0.,float(np.mean([live(x+a,z+b) for a in (-7,0,7) for b in (-7,0,7)])))+.0; flip=(k%2)*math.pi; w.rows.add(90+(k*7%3>0),(x,y+.02,z),turn(-head+math.pi/2+flip)@np.diag([1,1,1]),(1.,1.,1.),rng.uniform(.86,1.12),floats=True); k+=1
    P=west['piles']
    for x,z in P['at']: h=rng.uniform(2,4); w.rows.add(87+(rng.random()<.6),(x,h-3.3,z),turn(rng.uniform(0,6.3)),(1,1,1),rng.uniform(.8,1.15)); w.walk.append(dict(type=0,a=(x,-3,z),b=(0,h,0),r=.4))
    for x,z in P['big']: w.rows.add(89,(x,rng.uniform(-.8,.8),z),turn(rng.uniform(0,6.3)),1.,rng.uniform(.85,1.1)); w.walk.append(dict(type=0,a=(x,-3,z),b=(0,5,0),r=.9))
    for x,z in west['swim_buoys']['at_guess']: w.rows.add(92,(x,.0,z),tilt((.05,1,.03),0),1.,1.,floats=True)
    # Six ships in the anchorage. At anchor they turn with the tide: now they lie across the view from the beaches. Bearings and metres from Acadia.
    ships,glow=Soup(),Soup(); ox,oz=858,-1427; rng=np.random.default_rng(5)
    for i,(b,d,L,hull,load,kind,turned) in enumerate(((22,2080,226,'#6F3528',.30,'bulk',-7),(40,1800,212,'#1F2023',.55,'bulk',9),(33,2950,196,'#2A3A48',.10,'bulk',2),(56,2350,205,'#7A3A2C',.75,'bulk',-12),(350,2050,218,'#74362A',.20,'bulk',11),(338,2700,199,'#23282B',.65,'box',-4))):
        a=math.radians(b); at=np.array([ox+math.sin(a)*d,0,oz-math.cos(a)*d]); m=turn(math.radians(180+turned)); ships.put(freighter(L,i+1,hull,load=load,kind=kind),m,at)
        # What two of its lamps draw on the water towards the beach: broken streaks under the ship, only shown at night.
        for x,h in ((.43*L,L*.10),(-.385*L,L*.16)):
            p=at+m@np.array([x,0,0]); y=-1.
            while y>-h*1.5: l=rng.uniform(.8,2.6); w_=(2.2+rng.uniform(-.6,1.4))*(1-.25*y/h)*.5; dx=rng.normal(0,.7); k=.30*(1+y/(h*1.7)); glow.put(plate([(p[0]+dx-w_,y,p[2]+20),(p[0]+dx+w_,y,p[2]+20),(p[0]+dx+w_*.8,y-l,p[2]+20),(p[0]+dx-w_*.8,y-l,p[2]+20)],(0,0,1),rgb('#FFD9A0')*k**.45,'lamp')); y-=l+rng.uniform(.3,1.6)
    w.piece('sea','ships',None,ships,far_to=(6000,6000),cast=False,kind='ship'); w.piece('sea','ship lights on the water',None,glow,far_to=(6000,6000),cast=False,kind='ship',sky='night'); print('ships',ships.tris,'glow',glow.tris)
