"""Places set by hand as they stand there today (kinds and sizes only, looked up on the street), and what grows out of
the rules of the lots: the block round Knox Road, the long hedge of Wesbrook Crescent, the bank at Wesbrook Mall, the
beds in the middle of University Boulevard, rear fences and garden things. layout.py hands its own names over."""
import numpy as np
from shapely.geometry import Point, LineString, Polygon
from shapely import STRtree
from shapely.ops import unary_union

class Side:
    "one side of one street, in metres along it"
    def __init__(s,G,name,side):
        s.G=G; s.name=name; s.side=side; s.l=G['L'][name]; s.o=G['FACE'][name][0 if side>0 else 1]; s.tag=name+('r' if side>0 else 'l')
    def pts(s,a,b,o,step=3.):
        q=np.linspace(a,b,max(2,int(abs(b-a)/step)+1)); return s.G['off'](s.l,q,s.o+o,s.side)[0]
    def where(s,i): p=np.asarray(i.get('line') or [i['at']],float).mean(0); q,d=s.l.near(*p); return float(q[0]),float(d[0]*s.side)
    def wipe(s,a,b):
        "take away what the rules put on the lot line between a and b"
        I=s.G['items']
        for i in [i for i in I if i['id'].startswith(s.tag)]:
            q,d=s.where(i)
            if a<=q<=b: I.remove(i)
    def openings(s): return [(float(s.l.near(o['x'],o['z'])[0][0]),o) for o in s.G['openings'] if o['street']==s.name and s.l.near(o['x'],o['z'])[1][0]*s.side>0]
    def way(s,at,kind,house,width,gate=False):
        "an opening more, or another width or gate for the one that is there"
        for q,o in s.openings():
            if o['house']==house and o['kind']==kind and abs(q-at)<4: o['gate']=bool(gate); return
        p,n=s.G['off'](s.l,[at],s.o,s.side); s.G['openings'].append(dict(house=house,street=s.name,kind=kind,x=round(float(p[0,0]),2),z=round(float(p[0,1]),2),dir=[round(float(v),3) for v in n[0]],width=width,gate=bool(gate)))
    def free(s,a,b,o,half,cut=True):
        "the parts of a..b where something may stand: off paving and houses, off the openings"
        q=np.arange(a,b+.01,.25); p,_=s.G['off'](s.l,q,s.o+o,s.side); ok=s.G['free'](p[:,0],p[:,1],half=half)
        for at,w in s.cuts() if cut else (): ok&=np.abs(q-at)>w
        return [(q[i],q[j-1]) for i,j in s.G['runs'](ok) if q[j-1]-q[i]>.7]
    def cuts(s): return [(q,o['width']/2+(.45 if o['kind']=='drive' else .12)) for q,o in s.openings()]
    def add(s,kind,a,**k): s.G['items'].append(dict(k,type=kind,id='%s%s%04d%s'%(s.tag,'x',int(round(a*10)),k.pop('sub','') if 'sub' in k else kind[0])))
    def hedge(s,a,b,leaf,height,thick=1.,o=0.,**k):
        for a,b in s.free(a,b,o+thick/2+.05,thick/2):
            if b-a<1.: continue
            p=s.pts(a,b,o+thick/2+.05); i=dict(dict(loose=.1,skirt=0,hem=0,old=.35,face=-s.side,seed=int(a*7)+(500 if s.side<0 else 0)),**k); s.add('hedge',a,line=p.round(3).tolist(),height=height,thick=thick,leaf=leaf,**i); s.cover(p)
    def cover(s,p,r=1.7): s.G['covered'].append(LineString(p).buffer(r,cap_style='flat'))
    def wall(s,a,b,look,height,o=0.):
        for a,b in s.free(a,b,o+.2,.2):
            p=s.pts(a,b,o+.2); s.add('wall',a,line=p.round(3).tolist(),height=height,look=look,seed=int(a*7),side=-s.side,ends=[True,True]); s.cover(p,1.3)
    def wire(s,a,b,height=1.2,o=0.):
        for a,b in s.free(a,b,o+.1,.1): p=s.pts(a,b,o+.1); s.add('fence',a,line=p.round(3).tolist(),height=height,look='wire',seed=int(a*7),side=-s.side); s.cover(p,1.3)
    def post(s,at,look,height,o=.25):
        p,n=s.G['off'](s.l,[at],s.o+o,s.side)
        if s.G['free'](p[:,0],p[:,1],half=.2)[0]: s.add('pillar',at,look=look,at=p[0].round(3).tolist(),dir=n[0].round(4).tolist(),height=height,seed=int(at*9))
    def gate(s,a,b,look,height,o=.25): s.add('gate',a,line=s.pts(a,b,o,9.).round(3).tolist(),height=height,look=look,seed=int(a*3)+(0 if look!='iron' else 1),side=-s.side)
    def bush(s,at,o,radius,height,leaf,**k):
        p,_=s.G['off'](s.l,[at],s.o+o,s.side)
        if s.G['free'](p[:,0],p[:,1],half=radius*.8)[0] and not any(abs(at-q)<w+radius*.8 for q,w in s.cuts()): s.add('shrub',at,at=p[0].round(3).tolist(),radius=radius,height=height,leaf=leaf,seed=int(at*11)+int(o*10),sub='s%02d'%int(o*10),**k)
    def bed(s,a,b,o,width,height,mix,plant,**k):
        for a,b in s.free(a,b,o,width/2): 
            if b-a>1.5*plant: p=s.pts(a,b,o,2.5); s.add('bed',a,line=p.round(3).tolist(),width=width,height=height,mix=mix,plant=plant,seed=int(a*5),thick=width*.8,**dict(dict(loose=.5),**k))
    def back(s,at,o0,o1,leaf,height,thick=1.,**k):
        "a hedge between two lots, from the lot line inwards"
        q=np.linspace(o0,o1,max(2,int((o1-o0)/3)+1)); p=np.array([s.G['off'](s.l,[at],s.o+v,s.side)[0][0] for v in q]); ok=s.G['free'](*np.array([p[0]+(p[-1]-p[0])*u for u in np.linspace(0,1,80)]).T,half=thick/2); R=s.G['runs'](ok); 
        if not R: return
        a,b=max(R,key=lambda r:r[1]-r[0]); u0,u1=a/79,(b-1)/79; p=np.array([p[0]+(p[-1]-p[0])*u for u in np.linspace(u0,u1,max(2,int((o1-o0)*(u1-u0)/3)+1))])
        i=dict(dict(loose=.15,skirt=0,hem=0,old=.4,face=2,seed=int(at*7)+77),**k); s.add('hedge',at,line=p.round(3).tolist(),height=height,thick=thick,leaf=leaf,sub='b',**i); s.cover(p)

def block(G):
    "Knox Road from the first bend to the highroad, both sides, as seen in May 2022"
    e,w=Side(G,'knox',-1),Side(G,'knox',1); e.wipe(164,345); w.wipe(164,345)
    iron=dict(look='bars')
    # east side, going south. Low box round a planted bed, back along the drive
    e.hedge(166,181.2,'box',.42,.45); e.back(181.4,.5,6.5,'box',.42,.45); e.bed(167.5,180.2,1.35,1.3,.55,{'heather':.4,'gold':.3,'rhodo':.3},.38)
    e.wire(192.4,203.,1.15); e.hedge(203.2,208.4,'yew',1.95,1.1,old=.95,loose=.3)
    e.hedge(213.4,216.4,'box',.8,.8)
    e.wall(221.5,229.,'render',.55); e.hedge(221.5,229.,'box',.85,.7,o=.42)
    for q in(221.35,229.05,231.0): e.post(q,'field',1.25)
    # three laurels shorn as round columns, cypresses between them
    for a,b in((231.5,235.4),(240.5,243.7),(248.3,250.5),(251.4,253.3)): e.hedge(a,b,'laurel',3.0 if a<240 else 2.85,1.6,o=.15)
    for q in(247.8,250.95): e.bush(q,.9,.42,3.7,'yew')
    # a garden path between two stone posts, rhododendrons beside it
    e.way(254.4,'path',244,1.35)
    for q in(253.45,255.35): e.post(q,'block',1.3)
    e.bed(255.9,262.6,1.5,2.4,1.75,{'rhodo':.6,'laurel':.2,'shaggy':.2},.95); e.hedge(262.8,267.3,'laurel',1.45,1.1); e.back(264.9,1.0,20.,'yew',2.9,1.3,old=.5)
    # clipped yew between brick pillars, a small iron gate and a double one
    e.way(278.5,'path',254,1.2,True); e.way(293.,'drive',255,3.94,True)
    e.hedge(272.6,277.4,'yew',1.8,1.05); e.hedge(279.7,286.6,'yew',1.8,1.05); e.hedge(289.3,290.4,'yew',1.75,1.0)
    for q in(277.72,279.28,287.,289.,290.72,295.28): e.post(q,'brick',1.95 if q>290 else 1.75)
    e.gate(277.95,279.05,'iron',1.35); e.gate(291.0,295.0,'iron',1.75)
    # ivy and laurel, brick posts, the black double gate
    e.hedge(295.7,301.9,'laurel',2.05,1.15,loose=.55); e.hedge(304.2,314.3,'laurel',2.0,1.15,loose=.6); e.hedge(319.7,324.,'laurel',2.1,1.2,loose=.6)
    e.way(317.,'drive',264,4.01,True)
    for q in(302.0,304.0,314.65,319.35): e.post(q,'brick',1.9 if q>310 else 1.5)
    e.gate(314.95,319.05,'iron',1.8)
    e.bed(324.6,333.,1.6,2.8,2.1,{'laurel':.6,'rhodo':.2,'shaggy':.2},1.05,loose=.7)
    # west side, going south. Old laurel with bare stems, pale stone posts and an iron gate
    w.wire(166,180.2,1.2); w.hedge(180.5,186.8,'laurel',1.3,1.05,loose=.5,hem=.32,old=.7); w.way(188.,'path',227,1.5,True)
    for q in(187.05,188.95): w.post(q,'render',1.45)
    w.gate(187.3,188.7,'iron',1.3); w.hedge(189.2,192.6,'laurel',1.3,1.05,loose=.5,hem=.3,old=.7)
    w.hedge(202.9,225.6,'cedar',2.75,1.35,o=.1,loose=.12,old=.3)
    w.bush(229.6,2.1,1.55,2.3,'rhodo'); w.bush(232.3,2.8,1.05,1.6,'rhodo')
    w.hedge(257.1,263.8,'box',1.08,1.0,loose=.12); w.hedge(253.3,254.8,'box',1.08,1.0,loose=.12); w.back(268.6,9.,24.,'cedar',2.0,1.1)
    w.hedge(269.4,281.,'box',.68,.65); w.hedge(283.1,290.6,'box',.68,.65); w.bed(270.4,280.4,1.75,1.7,.8,{'rust':.35,'gold':.3,'rhodo':.35},.48); w.bed(283.8,289.9,1.75,1.7,.8,{'rust':.3,'heather':.35,'rhodo':.35},.48)
    w.back(298.6,1.,19.,'cedar',2.2,1.15)
    w.wall(304.5,322.2,'field',.68)
    for k in range(16): q=305.3+k*1.08; w.bush(q,.95,.40,.92+.05*(k%3),'box',ball=True)
    w.bed(323.4,340.5,1.9,3.3,2.65,{'shaggy':.4,'laurel':.3,'yew':.15,'maple':.15},1.25,loose=.8)

def corners(G):
    "three places more: Acadia Road before the white ranch, Kingston Road and Allison Road at their middle"
    a=Side(G,'acadia_south',1); a.wipe(371,402.2)
    a.hedge(388.6,401.9,'laurel',1.12,1.1,loose=.42,old=.25)                   # bright cherry laurel to the hip, open lawn north of it
    a.bed(379.2,386.8,4.9,2.7,[1.0,1.5,1.7,1.35,1.55,.95],{'rhodo':.72,'laurel':.12,'heather':.16},1.15); a.bush(387.6,5.7,.62,.85,'heather')
    k=Side(G,'kingston',-1); k.wipe(114.6,128.6)
    k.bush(116.3,1.1,.95,2.1,'yew',ball=True); k.bush(118.5,1.7,1.25,1.75,'rhodo'); k.hedge(120.4,121.9,'box',.72,1.15); k.wall(122.6,129.9,'field',.45); k.bed(122.9,129.7,1.35,1.5,.85,{'heather':.35,'gold':.25,'rhodo':.4},.5)
    e=Side(G,'allison',-1); w=Side(G,'allison',1); e.wipe(478,503); w.wipe(471.8,498)
    e.hedge(481.5,489.4,'box',.68,.75); e.bed(482.2,489.,1.5,1.5,.7,{'rust':.25,'heather':.35,'rhodo':.4},.45)
    for q in(490.1,491.9): e.post(q,'field',1.45)
    e.gate(490.4,491.6,'iron',1.25); e.hedge(492.6,502.4,'yew',.85,.9)
    w.wall(472.2,497.2,'field',.5); w.hedge(472.4,484.,'laurel',1.0,1.,o=.42,loose=.4); w.bed(485.,497.,1.75,2.2,1.15,{'rhodo':.5,'laurel':.2,'gold':.3},.7)

def long(G,name,p,pieces,**k):
    "one hedge over many tiles: every piece knows the whole line and shows its own metres"
    p=np.asarray(p,float); d=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(p,axis=0).T))]); n=max(1,int(round(d[-1]/pieces))); q=np.linspace(0,d[-1],n+1); whole=p.round(3).tolist()
    for i in range(n):
        a,b=q[i],q[i+1]; s=np.unique(np.concatenate([[a,b],d[(d>a+.5)&(d<b-.5)]])); line=np.stack([np.interp(s,d,p[:,0]),np.interp(s,d,p[:,1])],1)
        G['items'].append(dict(k,id='%s%02d'%(name,i),line=line.round(3).tolist(),whole=whole,cut=[round(float(a),3) if i else -1.,round(float(b),3) if i<n-1 else 1e6]))
    G['covered'].append(LineString(p).buffer(2.,cap_style='flat')); return d[-1]
def crescent(G):
    """West side of Wesbrook Crescent: one clipped cedar hedge as high as two men from the first bend to the last, five
    metres of grass and maples before it, one gap with a wooden rail."""
    s=Side(G,'wesbrook_cres_south',1); s.wipe(0,560); on=s.l.at(np.arange(0,560,.5))[0]; z=lambda v: .5*int(np.abs(on[:,1]-v).argmin()); a,gap,b=z(-652),z(-300),z(-178); total=0
    for i,(u,v) in enumerate(((a,gap-.75),(gap+.75,b))):
        q=np.linspace(u,v,int((v-u)/2)+1); p=G['off'](s.l,q,s.o+.95,1)[0]; ok=G['free'](p[:,0],p[:,1],half=.7)
        for j,(c,d) in enumerate(G['runs'](ok)):
            if d-c>4: total+=long(G,'crescent%d%d_'%(i,j),p[c:d],30.,type='hedge',height=3.65,thick=1.6,leaf='cedar',loose=.42,seed=431,face=-1,skirt=0,hem=.12,old=.5)
    p=G['off'](s.l,[gap-.72,gap+.72],s.o+.7,1)[0]; G['items'].append(dict(type='fence',id='crescent_rail',line=p.round(3).tolist(),height=1.05,look='rails',seed=5,side=-1)); G['stats']['crescent']=total

def bank(G,E,Z):
    "the slope at Wesbrook Mall: a tall hedge close behind the curb in the north, then grass and a closed belt of what sowed itself"
    l=G['Line'](E); X=lambda z: np.interp(z,Z,E[:,0])
    def at(z0,z1,o):
        z=np.arange(z0,z1+.1,2.); s,_=l.near(X(z),z); p,t=l.at(s); n=np.stack([-t[:,1],t[:,0]],1); n*=np.sign(n[:,0])[:,None]; w=o if np.isscalar(o) else np.interp(z,*o); return p+n*np.reshape(w,(-1,1)),z
    p,_=at(-650,-404,2.55); ok=G['free'](p[:,0],p[:,1],road=4.4,path=1.3,half=.75); tot=0
    for j,(a,b) in enumerate(G['runs'](ok)):
        if b-a>3: tot+=long(G,'mallh%d_'%j,p[a:b],32.,type='hedge',height=3.4,thick=1.5,leaf='shaggy',loose=.9,seed=977,face=-1,skirt=0,hem=.3,old=.9)
    # the belt grows on the slope before the back of the long hedge of the crescent, a third of it inside that hedge
    back=np.array(sorted([q for i in G['items'] if i['id'].startswith('crescent') and i['type']=='hedge' for q in i['line']],key=lambda q:q[1])); zz=np.arange(-404,-148,4.); room=np.interp(zz,back[:,1],back[:,0])-X(zz)-2.6
    p,z=at(-403,-150,(zz,np.minimum(np.interp(zz,[-404,-380,-300,-230,-150],[4.2,8.6,12.6,11.6,8.6]),np.clip(room,3.6,99)))); ok=G['free'](p[:,0],p[:,1],road=4.6,path=1.4,half=2.); w=4.5+1.1*np.sin(z*.11)+.8*np.sin(z*.29+1); wave=.70*np.sin(z*.083+.6)+.62*np.sin(z*.31)+.35*np.sin(z*.71+2); h=3.35+wave
    # The mass is only the dark inside: maples, alders and bushes of tools/outer/woods/rows.py stand in it and before it.
    # and nowhere shows the straight top of the hedge behind it
    hx=np.interp(z,back[:,1],back[:,0]); top=G['ground'](hx,z)+np.interp(z,back[:,1],[next(np.max(i['height']) for i in G['items'] if i['id'].startswith('crescent') and i['type']=='hedge' and list(q) in [list(v) for v in i['line']]) for q in back]); h=np.clip(np.maximum(h,top-G['ground'](p[:,0],p[:,1])+.75+.55*wave),2.2,7.); print('bank',h.min().round(2),h.mean().round(2),h.max().round(2))
    for j,(a,b) in enumerate(G['runs'](ok)):
        if b-a<4: continue
        q=p[a:b]; d=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(q,axis=0).T))]); n=max(1,int(round(d[-1]/26))); c=np.linspace(0,d[-1],n+1); tot+=d[-1]
        for i in range(n):
            s=np.linspace(c[i],c[i+1],8); line=np.stack([np.interp(s,d,q[:,0]),np.interp(s,d,q[:,1])],1)
            G['items'].append(dict(type='bed',id='bank%d_%02d'%(j,i),line=line.round(3).tolist(),whole=q.round(3).tolist(),cut=[round(float(c[i]),3) if i else -1.,round(float(c[i+1]),3) if i<n-1 else 1e6],width=(.72*w[a:b]).round(2).tolist(),height=(.52*h[a:b]).round(2).tolist(),core=True,mix={'thicket':.44,'shaggy':.22,'laurel':.18,'rhodo':.16},plant=1.35,loose=.9,wild=True,seed=613+j,thick=3.6))
        G['covered'].append(LineString(q).buffer(2.5,cap_style='flat'))
        # bushes in front of the belt, a third of each inside it
        t=np.stack([np.gradient(q[:,0]),np.gradient(q[:,1])],1); t/=np.hypot(*t.T)[:,None]; nn=np.stack([-t[:,1],t[:,0]],1); nn*=np.sign(nn[:,0])[:,None]; k=0; v=4.
        while v<d[-1]-4:
            m=int(np.abs(d-v).argmin()); r=.75+.75*G['R'](k,77,j)**1.5; o=-(w[a:b][m]/2+r*.30); x,zz=q[m]+nn[m]*o
            if G['free']([x],[zz],road=4.4,path=1.3,half=r*.8)[0]: G['items'].append(dict(type='shrub',id='bankbush%d_%02d'%(j,k),at=[round(float(x),2),round(float(zz),2)],radius=round(r,2),wild=True,height=round(r*(1.05+.5*G['R'](k,78,j)),2),leaf=G['pick'](G['R'](k,79,j),[(.45,'thicket'),(.25,'laurel'),(.3,'shaggy')]),seed=5000+k))
            v+=3.2+6.5*G['R'](k,80,j); k+=1
    G['stats']['mall']=tot
def boulevard(G):
    "the planted strip in the middle of University Boulevard: one low mass of rust, yellow green and straw, taller at its ends"
    p=np.array([(829.5,.2),(836,-.6),(843,-2.1),(851,-3.9),(858,-5.2),(862.5,-6.)]); q=LineString(p); s=np.arange(0,q.length+.01,.5); c=np.array([q.interpolate(v).coords[0] for v in s]); ok=G['free'](c[:,0],c[:,1],road=.9,path=.6,half=1.15)
    for j,(a,b) in enumerate(G['runs'](ok)):
        if b-a<5: continue
        G['items'].append(dict(type='bed',id='median%02d'%j,line=c[a:b:4].round(3).tolist(),width=[2.0,2.7,2.5,2.9,2.4,2.1],height=[1.05,.84,.78,.86,.80,1.0],mix={'rust':.40,'gold':.33,'straw':.17,'box':.10},plant=.50,loose=.75,seed=303+j,thick=2.2))
    for k,(x,z,r,h) in enumerate(((831.2,-.1,.75,1.5),(861.3,-5.7,.8,1.6))):
        if G['free']([x],[z],road=.9,path=.6,half=.6)[0]: G['items'].append(dict(type='shrub',id='medianend%d'%k,at=[x,z],radius=r,height=h,leaf='rhodo',seed=340+k))
    c=np.array([(933.6,-12.6),(937,-13.),(940.6,-13.4)])
    if G['free'](c[:,0],c[:,1],road=.9,path=.6,half=.8).all(): G['items'].append(dict(type='bed',id='medianb',line=c.tolist(),width=1.7,height=.72,mix={'rust':.4,'gold':.3,'rhodo':.3},plant=.45,loose=.7,seed=331,thick=1.4))
