"""Where every tree of the outer map stands, how big it is and what kind -> b/rows.npz, b/sheet inputs, parts/woods/trunks.json for the other tools.
Street trees follow the rows seen in street view, garden trees and forest the 2016 height survey. python rows.py"""
import os; os.environ.setdefault('OMP_NUM_THREADS','4')
import sys,json
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from places import *
import domain as dm
from domain import cell,along,places,BLOCKF
sys.path.insert(0,WEB+'tools/outer/edges')
import streets
KINDS=['maple_a','maple_b','alder','bush','cedar_a','cedar_b','fir_a','fir_b','fir_c','snag','plum','cherry','magnolia','maple_s','maple_red','young','young_red','birch','spruce','spruce_blue','column','rhodo','laurel','azalea','azalea_red','heap']
K={k:i for i,k in enumerate(KINDS)}
SIZE={'maple_a':(22,6.6),'maple_b':(13,5.6),'alder':(16,3.8),'bush':(4,2.6),'cedar_a':(28,4.6),'cedar_b':(17,4.3),'fir_a':(36,5.2),'fir_b':(24,4.8),'fir_c':(42,6.),'snag':(21,2.),'plum':(6.3,3.3),'cherry':(6.8,3.9),'magnolia':(6.8,3.9),'maple_s':(15,5.4),'maple_red':(15,5.4),'young':(7,1.9),'young_red':(7,1.9),'birch':(14,3.3),'spruce':(16,3.7),'spruce_blue':(16,3.7),'column':(11,1.35),'rhodo':(1.7,1.15),'laurel':(1.7,1.15),'azalea':(1.25,1.05),'azalea_red':(1.25,1.05),'heap':(1.6,2.6)}
RAD={'maple_a':.34/22,'maple_b':.24/13,'alder':.19/16,'cedar_a':.40/28,'cedar_b':.28/17,'fir_a':.40/36,'fir_b':.29/24,'fir_c':.52/42,'snag':.36/21,'plum':.175/6.3,'cherry':.17/6.8,'magnolia':.17/6.8,'maple_s':.29/15,'maple_red':.29/15,'young':.058/7,'young_red':.058/7,'birch':.135/14,'spruce':.24/16,'spruce_blue':.24/16,'column':.16/11,'bush':.02,'rhodo':.02,'laurel':.02,'azalea':.02,'azalea_red':.02,'heap':0}
BROAD={K[k] for k in('maple_a','maple_b','alder','bush','plum','cherry','magnolia','maple_s','maple_red','young','young_red','birch')}
IN_THE_WAY=((295.4,-665.),(303.4,-668.),(746.8,90.1))      # trunks on a line people walk
LOW=[K[k] for k in('bush','rhodo','laurel','azalea','azalea_red','heap')]
rng=np.random.default_rng(2026)
Dm=dict(np.load(OUT+'domain.npz')); G=np.load(OUT+'ground.npz'); HH=G['h'].copy(); bad=~np.isfinite(HH); HH[bad]=HH[tuple(i[bad] for i in nd.distance_transform_edt(bad,return_distances=False,return_indices=True))]; GK=G['kind']
def height(x,z,g=None):
    g=HH if g is None else g; u=np.clip(np.asarray(x,float)-X0,0,NX-1.001); v=np.clip(np.asarray(z,float)-Z0,0,NZ-1.001); i,j=u.astype(int),v.astype(int); a,b=u-i,v-j; return g[j,i]*(1-a)*(1-b)+g[j,i+1]*a*(1-b)+g[j+1,i]*(1-a)*b+g[j+1,i+1]*a*b
pix=lambda x,z:((np.asarray(z)-Z0).astype(int).clip(0,NZ-1),(np.asarray(x)-X0).astype(int).clip(0,NX-1))
# ---------------------------------------------------------------- what no trunk may stand on
HARD=np.isin(GK,(11,12,13,14,15,16,17,18,21,22,23)); GRAVEL=GK==10
def obstacles():
    "points with the room a trunk leaves: drives and garden paths, hedges and walls, houses, lamps and what stands at the curb"
    O=[]
    for o in json.load(open(S+'outer/parts/edges/openings.json'))['openings']:
        x,z=o['x'],o['z']; dx,dz=o['dir']; t=np.arange(-7,9,.7); O.append(np.c_[x+dx*t,z+dz*t,np.full(len(t),o['width']/2+(.75 if o['kind']=='drive' else .45))])
    for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']:
        q=along([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])],.8); O.append(np.c_[q,np.full(len(q),w['r']+.42)])
    for f,room in(('homes',1.5),('village',1.6)):
        for o in json.load(open(S+f'outer/parts/{f}/solid.json'))['outlines']: q=along(list(o)+[o[0]],.8); O.append(np.c_[q,np.full(len(q),room)])
    for b in places['buildings']:
        for ring in b['polygons'][:1]:
            if ring[0][0]>250: q=along(list(ring)+[ring[0]],1.); O.append(np.c_[q,np.full(len(q),1.8)])
    for f in('edges','village','homes'):
        p=S+f'outer/parts/{f}/lamps.json'
        if os.path.exists(p): O.append(np.array([[l[0],l[2],1.5] for l in json.load(open(p))]))
    for d in json.load(open(S+'outer/parts/village/doors.json')): t=np.arange(0,6,.7); O.append(np.c_[d['x']+d['out'][0]*t,d['z']+d['out'][1]*t,np.full(len(t),d['width']/2+.6)])
    return np.concatenate(O)
OB=obstacles(); OT=cKDTree(OB[:,:2]); RMAX=OB[:,2].max()
def blocked(x,z,extra=0.):
    "by how much each trunk stands too close to an obstacle, and the way out"
    p=np.c_[x,z]; out=np.zeros(len(p)); way=np.zeros((len(p),2))
    for a,near in enumerate(OT.query_ball_point(p,RMAX+np.max(extra))):
        if near:
            q=OB[near]; d=p[a]-q[:,:2]; l=np.hypot(*d.T); e=q[:,2]+(extra if np.ndim(extra)==0 else extra[a])-l; k=e.argmax()
            if e[k]>0: out[a]=e[k]; way[a]=d[k]/max(l[k],1e-3)
    return out,way
# walks, drives and paths as package C lays them, and its curbs
import shapely
from shapely.geometry import Polygon,Point,LineString
_G=json.load(open(S+'outer/gate/ground-lines.json')); PAVED=shapely.unary_union([Polygon(r).buffer(0) for k in('walks','drives','paths') for e in _G[k] for r in(e['rings'] if isinstance(e,dict) else [e]) if len(r)>3]); CURB=shapely.multilinestrings([LineString(c) for c in _G['curb'] if len(c)>1])
_P=shapely.STRtree(list(PAVED.geoms)); _C=shapely.STRtree(shapely.segmentize(CURB,4.).geoms); _E=shapely.STRtree([g.boundary for g in PAVED.geoms])
def paved(x,z):
    "distance to the next walk, drive or path (below 0 inside), and the way out"
    p=shapely.points(x,z); (_,b),d=_E.query_nearest(p,return_distance=True,all_matches=False); inside=np.zeros(len(p),bool); inside[_P.query(p,predicate='within')[0]]=True
    q=shapely.line_interpolate_point(_E.geometries[b],shapely.line_locate_point(_E.geometries[b],p)); w=np.c_[shapely.get_x(q)-x,shapely.get_y(q)-z]*np.where(inside,1,-1)[:,None]/np.maximum(d,1e-6)[:,None]; return np.where(inside,-d,d),w
def curb(x,z): return _C.query_nearest(shapely.points(x,z),return_distance=True,all_matches=False)[1]
_R=None
def in_road(x,z):
    "between the curbs: no curb is crossed on the way to the middle of the next road"
    global _R
    if _R is None: q=np.concatenate([along(l,1.) for l in places['roads']]); _R=(q,cKDTree(q))
    d,i=_R[1].query(np.c_[x,z]); out=(d<9)&(curb(x,z)<8); k=np.flatnonzero(out)
    if len(k): a=_C.query(shapely.linestrings(np.stack([np.c_[x,z][k],_R[0][i[k]]],1)),predicate='intersects')[0]; out[k[np.unique(a)]]=False
    return out
inside_solid=lambda x,z:Dm['solid'][cell(x,z)]
def off_road(x,z,h,r):
    "a big crown over the curb has its trunk behind it: up to .7 of its radius away from the lane"
    q=cell(x,z); d=Dm['dr'][q]; gz,gx=np.gradient(nd.gaussian_filter(Dm['dr'].astype(float),1.)); a,b=gx[q],gz[q]; l=np.hypot(a,b); s=np.where((d<5.4)&(h>7.5)&(l>.2),np.minimum(5.6-d,.7*r),0.)/np.maximum(l,.2); return x+a*s,z+b*s
def settle(x,z,girth,reach=3.,only=None):
    "roots off hard ground and obstacles within reach metres; returns x, z, keep"
    x0,z0=x.copy(),z.copy(); hard=HARD|GRAVEL; n1=nd.binary_dilation(hard,iterations=1); d,(jj,ii)=nd.distance_transform_edt(n1,return_indices=True)
    for _ in range(5):
        j,i=pix(x,z); on=hard[j,i] if only is None else hard[j,i]&~only
        x=np.where(on,ii[j,i]+X0+.5+rng.uniform(-.2,.2,len(x)),x); z=np.where(on,jj[j,i]+Z0+.5+rng.uniform(-.2,.2,len(x)),z)
        e,w=blocked(x,z,girth); m=e>0; x=x+w[:,0]*(e+.05)*m; z=z+w[:,1]*(e+.05)*m
        d,w=paved(x,z); e=girth+.35-d; m=e>0; x=x+w[:,0]*(e+.05)*m; z=z+w[:,1]*(e+.05)*m
    j,i=pix(x,z); on=hard[j,i] if only is None else hard[j,i]&~only; on|=(paved(x,z)[0]<girth+.12)|(curb(x,z)<girth+.12); e,_=blocked(x,z,girth*.8); moved=np.hypot(x-x0,z-z0); keep=~on&(e<.12)&(moved<reach)&~inside_solid2(x,z); return x,z,keep
from PIL import Image,ImageDraw
def inside_solid2(x,z):
    global _S
    if '_S' not in globals():
        k=2; im=Image.new('L',(NX*k,NZ*k)); d=ImageDraw.Draw(im)
        for f in('homes','village'):
            for o in json.load(open(S+f'outer/parts/{f}/solid.json'))['outlines']: d.polygon([((a-X0)*k,(b-Z0)*k) for a,b in o],fill=1)
        for b in places['buildings']:
            for ring in b['polygons'][:1]: d.polygon([((a-X0)*k,(q-Z0)*k) for a,q in ring],fill=1)
        for p in BLOCKF: d.polygon([((a-X0)*k,(b-Z0)*k) for a,b in p],fill=1)
        _S=np.array(im)>0
    return _S[((np.asarray(z)-Z0)*2).astype(int).clip(0,NZ*2-1),((np.asarray(x)-X0)*2).astype(int).clip(0,NX*2-1)]
# ---------------------------------------------------------------- street trees
# kinds with shares, height, spread by height, metres between trees left and right, metres from the centre line, height range of the survey crowns that belong to the row
ROWS={'allison':((('magnolia',.86),('young',.14)),(6.8,.8),.50,(20,24),5.3,(4,9.5)),'knox':((('plum',1.),),(6.3,.55),.50,(27,27),5.2,(3.6,9.8)),'wycliffe':((('plum',.7),('cherry',.3)),(8.1,.6),.50,(16,16),5.2,(5.5,11)),
 'acadia_south':((('cherry',.9),('young',.1)),(6.7,.7),.55,(38,38),5.4,(3.6,9.5)),'wesbrook_cres_south':((('maple_s',1.),),(15.8,1.4),.36,(12,12),5.8,(9.5,21)),'college_highroad':((('maple_s',.8),('young',.2)),(15,1.8),.38,(24,24),7.4,(9,20)),
 'western_crescent':((('maple_red',.85),('maple_s',.15)),(15.8,1.2),.38,(14,14),5.4,(11,21)),'campus':((('magnolia',.8),('young',.2)),(6.2,.5),.52,(21,21),5.2,(4,9)),'mcmaster':((('plum',.5),('young',.5)),(6.2,.8),.46,(24,30),5.0,(3.6,9.5)),
 'acadia_north':((('young',.5),('cherry',.5)),(5.4,.8),.46,(60,60),5.6,(3.4,8)),'newton':((('young',.4),('cherry',.6)),(6.4,.8),.46,(90,70),5.4,(4.4,8.5)),'kingston':((('cherry',.7),('birch',.3)),(6.6,.7),.46,(90,90),5.4,(4.5,9))}
def street_rows(T):
    "survey crowns over the verge become the trees of the row, gaps are filled at the spacing seen"
    L=streets.lines(); out=[]; used=np.zeros(len(T['x']),bool); homes=Dm['homes'][cell(T['x'],T['z'])]
    for name,(mix,(hm,hs),wide,gap,off,(h0,h1)) in ROWS.items():
        l=L[name]; s,o=l.near(T['x'],T['z']); m=homes&~used&(np.abs(o)<off+2.2)&(T['h']>h0)&(T['h']<h1)&(s>3)&(s<l.length-3)
        near=homes&(np.abs(o)<off+2.2)&~used
        for side in(0,1):
            sg=1 if side==0 else -1; pick=np.flatnonzero(m&((o*sg>.8)|(np.abs(o)<=.8)&(rng.random(len(o))<.5))); pick=pick[~used[pick]]; pick=pick[np.argsort(s[pick])]; have=[]; used[pick]=True
            for a in pick:
                if have and s[a]-have[-1][0]<gap[side]*.42: continue
                have.append((s[a],float(np.clip(T['h'][a],hm-2.5*hs,hm+2.5*hs))))
            # gaps: other big trees over the verge count as well
            big=np.sort(s[near&(o*sg>0)&(T['h']>=h1)]); at=[q for q,_ in have]+list(big); at=np.sort(np.r_[6-gap[side]*.6,at,l.length-6+gap[side]*.6])
            for a,b in zip(at[:-1],at[1:]):
                n=int((b-a)/gap[side]*1.02-.35); 
                for k in range(1,n+1): have.append((a+(b-a)*k/(n+1)+rng.normal(0,1.),float(np.clip(rng.normal(hm,hs),hm-2*hs,hm+2*hs))))
            for q,h in have:
                P,t=l.at(q); x,z=P[0]+np.array([-t[0][1],t[0][0]])*sg*(off+rng.normal(0,.12)); k=rng.choice([a for a,_ in mix],p=[b for _,b in mix]); 
                if k.startswith('young'): h=min(h,rng.uniform(4.6,7.2)); r=h*rng.uniform(.24,.32)
                else: r=h*wide*rng.uniform(.88,1.1)
                out.append((x,z,h,r,K[k],q,sg,name))
    return out,used
def slide(rows):
    "along its verge every street tree finds a place free of drives, lamps and paths"
    L=streets.lines(); keep=[]; placed=[]; n0=0
    for x,z,h,r,k,q,sg,name in rows:
        l=L[name]; off=ROWS[name][4]; best=None
        for d in(0,1.2,-1.2,2.4,-2.4,3.6,-3.6,5,-5,6.5,-6.5,8,-8):
            for o in(off,off+.3,off-.3,off+.6,off-.6,off+.9,off-.9):
                P,t=l.at(np.clip(q+d,2,l.length-2)); p=P[0]+np.array([-t[0][1],t[0][0]])*sg*o; e,_=blocked(p[:1],p[1:],RAD[KINDS[k]]*h+.1); j,i=pix(*p)
                g=RAD[KINDS[k]]*h
                if e[0]<=0 and paved(p[:1],p[1:])[0][0]>g+.12 and curb(p[:1],p[1:])[0]>g+.2 and not in_road(p[:1],p[1:])[0] and not HARD[max(j-1,0):j+2,max(i-1,0):i+2].any() and all(np.hypot(p[0]-a,p[1]-b)>max(3.4,.55*(r+c)) for a,b,c in placed[-60:]): best=p; break
            if best is not None: break
        if best is None: n0+=1; continue
        placed.append((best[0],best[1],r)); keep.append((best[0],best[1],h,r,k))
    print('  street trees',len(keep),'no room for',n0); return keep
# ---------------------------------------------------------------- garden and village trees
def pick(rows,p): return rng.choice([K[k] for k,_ in rows],p=np.array([v for _,v in rows],float)/sum(v for _,v in rows))
def garden(h,r,con):
    "kind of a garden tree from its height, spread and how much the survey takes it for a conifer"
    narrow=r/h
    if h<4.6: return pick((('bush',.52),('plum',.10),('magnolia',.14),('column',.10),('young',.08),('young_red',.06)) if con<.7 else (('bush',.45),('column',.35),('spruce',.12),('spruce_blue',.08)),0)
    if h<8: return pick((('cherry',.20),('magnolia',.20),('plum',.12),('young',.14),('maple_b',.14),('birch',.08),('young_red',.05),('bush',.07)) if con<.6 else (('column',.34),('spruce',.30),('spruce_blue',.10),('cedar_b',.26)),0)
    if h<13: return pick((('maple_s',.24),('maple_b',.22),('birch',.26),('maple_red',.10),('cherry',.12),('alder',.06)) if con<.55 else (('spruce',.40),('cedar_b',.30),('spruce_blue',.12),('column',.18)),0)
    if h<20: return pick((('maple_s',.44),('birch',.22),('maple_red',.10),('maple_a',.24)) if con<.45 else (('spruce',.42),('cedar_b',.34),('fir_b',.14),('spruce_blue',.05),('column',.05)),0)
    return pick((('maple_a',.55),('maple_s',.10),('fir_b',.20),('cedar_a',.15)) if con<.35 else (('fir_b',.34),('spruce',.22),('cedar_a',.24),('cedar_b',.12),('fir_a',.08)),0)
def fit(k,h,r):
    H,R=SIZE[KINDS[k]]; sy=h/H; return float(np.clip(r/R,sy*.66,sy*1.42)*R)
# ---------------------------------------------------------------- the forest
def forest(T):
    wood,dl,de,can=Dm['wood'],Dm['dl'],Dm['open'],Dm['can']; near=(dl<=40)|(de<=13); q=cell(T['x'],T['z']); m=wood[q]&near[q]&(T['h']>4)
    x,z,h,r,con=(T[k][m].astype(float) for k in('x','z','h','r','conifer')); print('  forest crowns of the survey',m.sum())
    chm=Dm['chm']; X,Z,Hh,R,C=[list(a) for a in(x,z,h,r,con)]; n0=len(X); sub=near&wood; hole=np.kron(sub&((dl<=26)|(de<=13)),np.ones((2,2),bool)); banned=np.zeros_like(hole); w=HARD|GRAVEL; g=nd.binary_dilation(w,iterations=1); ox,oz=X0-dm.GX,0; banned[:,ox:ox+NX]=g
    lines=np.ones(hole.shape,bool)
    for l in places['roads']+places['paths']: p=along(l,.7); a=(p[:,1]-dm.GZ).astype(int); b=(p[:,0]-dm.GX).astype(int); ok=(a>=0)&(b>=0)&(a<lines.shape[0])&(b<lines.shape[1]); lines[a[ok],b[ok]]=False
    dline=nd.distance_transform_edt(lines); banned|=dline<2.1
    def stamp(x,z,r):
        i,j=x-dm.GX,z-dm.GZ; k=int(r)+1; a,b=int(i),int(j); v,u=np.ogrid[b-k:b+k+1,a-k:a+k+1]; sl=np.s_[max(b-k,0):b+k+1,max(a-k,0):a+k+1]; t=hole[sl]; w=((u-i)**2+(v-j)**2<=r*r)[max(k-b,0):,max(k-a,0):]; t&=~w[:t.shape[0],:t.shape[1]]
    for a in zip(X,Z,R): stamp(a[0],a[1],a[2]*.86)
    for least in(5,4,3.3,2.8,2.6,2.6):
        e=nd.distance_transform_edt(hole); e_=np.where(banned,0,e); pj,pi=np.nonzero((e_==nd.maximum_filter(e_,size=7))&(e_>=least)); o=np.argsort(-e_[pj,pi]); added=0
        for f in o:
            jj,ii=pj[f],pi[f]
            if not hole[jj,ii]: continue
            hh=chm[max(jj//2-1,0):jj//2+2,max(ii//2-1,0):ii//2+2].max()
            if hh<4.5: hole[jj,ii]=False; continue
            hh*=rng.uniform(.58,.90); r_=float(np.clip(hh*.24+1.5,2.2,6.)*rng.uniform(.9,1.1)); x_=ii+dm.GX+rng.uniform(-.3,.3)+.5; z_=jj+dm.GZ+rng.uniform(-.3,.3)+.5; X.append(x_);Z.append(z_);Hh.append(hh);R.append(r_);C.append(rng.random()*.8); stamp(x_,z_,r_*.9); added+=1
        print('   holes over',least,'m:',added)
    x,z,h,r,con=(np.array(a,float) for a in(X,Z,Hh,R,C)); low=np.arange(len(x))>=n0; q=cell(x,z); edge=(de[q]<9)|(dl[q]<11)
    # wild parts: the south and the golf side are fir and cedar over maple, the north has more alder and maple at the roads
    k=np.zeros(len(x),int); u=rng.random(len(x)); v=rng.random(len(x)); south=z>430; need=np.where(south,.42,.50)-np.where(edge,-.10,0.)
    fir=(con>need)&(h>9); cedar=fir&(u<np.where(h>30,.30,np.where(edge,.62,.48))); f=fir&~cedar
    k[cedar]=np.where((h[cedar]>20)&~edge[cedar],K['cedar_a'],K['cedar_b']); k[f]=np.where((h[f]>38)&(v[f]<.25),K['fir_c'],np.where((h[f]>28)&~edge[f],K['fir_a'],K['fir_b'])); b=~fir
    k[b]=np.where(h[b]<5.5,K['bush'],np.where(u[b]<.38,K['alder'],np.where((h[b]>15)&~edge[b],K['maple_a'],K['maple_b']))); t=b&(h>27); k[t]=np.where(v[t]<.6,K['fir_a'],K['cedar_a'])
    return x,z,h,r,k,low
def main():
    t=np.load(S+'edge/survey/trees.npz'); T={k:t[k] for k in('x','z','h','r','conifer','zone','hedge')}; ok=~T['hedge']&(T['h']>2.9); T={k:v[ok] for k,v in T.items()}; q=cell(T['x'],T['z']); mine=Dm['mine'][q]&(Dm['dshore'][q]>8); homes=Dm['homes'][q]&mine; village=Dm['village'][q]&(Dm['dshore'][q]>8)
    R=[] # x z h r kind src(0 street,1 garden,2 village,3 forest,4 low forest,5 bush,6 brush,7 row)
    st,used=street_rows(T); st=slide(st); R+=[(*a,0) for a in st]; S_=cKDTree(np.array([[a[0],a[1]] for a in st]))
    g=homes&~used&~Dm['wood'][q]; x,z,h,r,con=(T[k][g].astype(float) for k in('x','z','h','r','conifer')); k=np.array([garden(*a) for a in zip(h,r,con)]); girth=np.array([RAD[KINDS[a]] for a in k])*h
    x,z=off_road(x,z,h,r); x,z,keep=settle(x,z,girth,np.maximum(3.,.75*r)); d=S_.query(np.c_[x,z])[0]; dr=Dm['dr'][cell(x,z)]; keep&=(d>3.2)&(dr>4.6); print('garden trees',g.sum(),'kept',keep.sum()); R+=[(*a,1) for a in zip(x[keep],z[keep],h[keep],[fit(*a) for a in zip(k[keep],h[keep],r[keep])],k[keep])]
    R+=[(*a,2) for a in village_trees({a:b[village] for a,b in T.items()})]
    R+=[(*a,7) for a in tree_rows(np.array([a[:2] for a in R]))]
    R+=[(*a,8) for a in single_trees({a:b[mine&~homes&~village&~Dm['wood'][q]&((Dm['dl'][q]<70)|(Dm['open'][q]<1))] for a,b in T.items()})]
    # south of the campus the page has hardly any trees beside its big roads: those of the survey nobody has planted yet
    import gzip; b=np.frombuffer(gzip.decompress(open(PAGE+'trees/cells/trunks.bin','rb').read()),'u1').reshape(35,-1); old=b[5:17].T.copy().view('<f4')[(b[4]&127)!=127]; sh=np.load(S+'shore/e/rows.npz')
    far=lambda P,d: cKDTree(P).query(np.c_[T['x'],T['z']],distance_upper_bound=d)[0]>=d
    south=(T['zone']==4)&(T['z']>560)&(T['x']>540)&(Dm['dr'][q]<20)&~mine&far(old[:,[0,2]],4.5)&far(np.c_[sh['x'],sh['z']],4.5)&(nd.distance_transform_edt(~Dm['solid'])[q]*2>5)
    R+=[(*a,8) for a in single_trees({a:b[south] for a,b in T.items()})]
    F={a:b[mine&~Dm['village'][q]] for a,b in T.items()}; x,z,h,r,k,low=forest(F); girth=np.array([RAD[KINDS[a]] for a in k])*h; x,z=off_road(x,z,h,r); x,z,keep=settle(x,z,girth,np.maximum(3.,.7*r)); need=np.where(Dm['dr'][cell(x,z)]<9,4.6,0); keep&=(Dm['dr'][cell(x,z)]>need)
    # no trunk in a trail
    keep&=Dm['dl'][cell(x,z)]>1.9; o=cKDTree(np.array([a[:2] for a in R])); keep&=o.query(np.c_[x,z])[0]>2.2
    print('forest trees',len(x),'kept',keep.sum()); R+=[(a,b,c,fit(e,c,d),e,4 if f else 3) for a,b,c,d,e,f in zip(x[keep],z[keep],h[keep],r[keep],k[keep],low[keep])]
    R+=[(*a,9) for a in wall_shrubs(np.array([a[:2] for a in R]))]
    R+=[(*a,8) for a in mall_bank()]
    R+=[(*a,2) for a in parkway_cherries(np.array([a[:2] for a in R]))]
    R+=[(*a,10) for a in front_gardens(np.array([a[:2] for a in R]))]
    # no wall of columns before the doors of the village
    doors=json.load(open(S+'outer/parts/village/doors.json')); hides=lambda a: a[5]==7 and any(0<(a[0]-d['x'])*d['out'][0]+(a[1]-d['z'])*d['out'][1]<9 and abs((a[0]-d['x'])*d['out'][1]-(a[1]-d['z'])*d['out'][0])<15 for d in doors); n=len(R); R=[a for a in R if not hides(a)]; print('columns before doors',n-len(R))
    finish(R)
def single_trees(T):
    "trees alone on lawns, medians and fairways"
    x,z,h,r,con=(T[k].astype(float) for k in('x','z','h','r','conifer')); m=(h>3.6)&~Dm['blockf'][cell(x,z)]; x,z,h,r,con=(a[m] for a in(x,z,h,r,con)); k=np.zeros(len(x),int); narrow=Dm['dr'][cell(x,z)]<13
    for a in range(len(x)): k[a]=pick((('maple_s',.8),('young',.2)) if h[a]<14 else (('maple_a',.5),('maple_s',.5)),0) if narrow[a] and con[a]<.7 else garden(h[a],r[a],con[a]) if h[a]>5 else K['bush']
    x,z=off_road(x,z,h,r); x,z,keep=settle(x,z,np.array([RAD[KINDS[a]] for a in k])*h,np.maximum(4.,.8*r)); keep&=(Dm['dr'][cell(x,z)]>4.4)&(Dm['dl'][cell(x,z)]>1.9); print('single trees',len(x),'kept',keep.sum()); return [(a,b,c,fit(e,c,d),e) for a,b,c,d,e in zip(x[keep],z[keep],h[keep],r[keep],k[keep])]
def village_trees(T):
    x,z,h,r,con=(T[k].astype(float) for k in('x','z','h','r','conifer')); k=np.zeros(len(x),int)
    for a in range(len(x)):
        X,Z=x[a],z[a]
        if h[a]>13 and con[a]<.62: k[a]=pick((('maple_s',.7),('maple_red',.1),('birch',.2)),0)
        elif 860<X<1010 and 165<Z<240 and h[a]>8: k[a]=pick((('maple_s',.6),('birch',.4)),0)
        else: k[a]=garden(h[a],r[a],con[a])
        s,o=(X-733)*.471+(Z-85)*.882,(Z-85)*.471-(X-733)*.882
        if k[a]==K['bush'] and abs(s)<48 and 6<o<17: h[a]=0; continue      # no round bushes on the lawn of the college
        if Z<45 and h[a]<11: k[a]=pick((('plum',.75),('cherry',.25)),0)      # the dark red plums before the shops
    girth=np.array([RAD[KINDS[a]] for a in k])*h; x0,z0=x.copy(),z.copy(); x,z=off_road(x,z,h,r); x,z,keep=settle(x,z,girth,np.maximum(4.,.8*r)); keep&=(Dm['dr'][cell(x,z)]>3.6)&(h>0); out=[(a,b,c,fit(e,c,d),e) for a,b,c,d,e in zip(x[keep],z[keep],h[keep],r[keep],k[keep])]; print('village trees',len(x0),'kept',keep.sum()); return out
def tree_rows(P):
    "rows of columnar cedars the survey calls tree rows, where no crown stands yet"
    T=cKDTree(P); out=[]; L=json.load(open(S+'edge/survey/hedges.json'))['hedges']; n=0
    hedge=np.array([[w['a'][0],w['a'][2]] for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']]+[[w['b'][0],w['b'][2]] for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']]); HT=cKDTree(hedge)
    for e in L:
        if e['kind']!='tree row': continue
        a,b=np.array(e['a']),np.array(e['b']); j,i=cell(*((a+b)/2)); 
        if not(Dm['homes'][j,i]|Dm['village'][j,i]) or not Dm['mine'][j,i]: continue
        step=max(1.5,.62*e['width']); m=max(1,int(e['length']/step)); t=(np.arange(m)+.5)/m; p=a+(b-a)*t[:,None]; free=(T.query(p)[0]>2.2)&(HT.query(p)[0]>1.5); n+=1
        for q in p[free]: h=e['height']*rng.uniform(.88,1.1); out.append((q[0]+rng.normal(0,.12),q[1]+rng.normal(0,.12),h,min(e['width']*.5,2.)*rng.uniform(.9,1.1),K['column'] if h>4 else K['column']))
    if out:
        o=np.array(out); x,z,keep=settle(o[:,0],o[:,1],o[:,2]*.015,1.5); keep&=Dm['dr'][cell(x,z)]>4.6; out=[(a,b,c,fit(int(e),c,d),int(e)) for a,b,c,d,e in zip(x[keep],z[keep],o[keep,2],o[keep,3],o[keep,4])]
    print('tree rows',n,'columns',len(out)); return out
def wall_shrubs(P):
    "rhododendron, laurel and azalea in groups at the foot of the houses, most at the fronts, below the sills, off doors, drives, paths, decks and hedges"

    beds=json.load(open(S+'outer/parts/homes/beds.json')); homes={str(h['id']):h for h in json.load(open(S+'outer/parts/homes/homes.json'))}; g=np.random.default_rng(77); O=[]
    for o in json.load(open(S+'outer/parts/edges/openings.json'))['openings']: t=np.arange(-7,9,.5); O.append(np.c_[o['x']+o['dir'][0]*t,o['z']+o['dir'][1]*t,np.full(len(t),o['width']/2+.1)])
    for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']: q=along([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])],.5); O.append(np.c_[q,np.full(len(q),w['r']+.05)])
    for h in homes.values():      # the steps before a door stay free
        for d in h['doors']: a,b=np.array([d['x'],d['z']]),np.array(d.get('foot') or [d['x']+d['out'][0]*1.5,d['z']+d['out'][1]*1.5]); t=np.linspace(0,1.15,9)[:,None]; O.append(np.c_[a+(b-a)*t,np.full(9,1.15 if d.get('main') else .8)])
    O.append(np.array([[l[0],l[2],.3] for l in json.load(open(S+'outer/parts/edges/lamps.json'))])); O=np.concatenate(O); near=cKDTree(O[:,:2]); hard=nd.distance_transform_edt(~(HARD|GRAVEL)); tree=cKDTree(P); out=[]; runs=0
    for i,B in beds.items():
        home=homes[i]; fx,fz=home['front']; ring=home.get('deck'); deck=Polygon([p[:2] for p in ring]).buffer(.3) if ring and len(ring)>2 else None; taste=g.dirichlet([1.6,1.,1.4,.35]); full=g.uniform(.45,.95); on=g.random()<full; last=None
        for x0,z0,x1,z1,y,high,ox,oz in B:
            l=np.hypot(x1-x0,z1-z0); face=ox*fx+oz*fz; share=full if face>.7 else .38*full if face>-.3 else .20; runs+=1
            if last is None or np.hypot(x0-last[0],z0-last[1])>.4 or g.random()<.45: on=g.random()<.85*share
            last=(x1,z1)
            if not on or high<.55: continue
            t=g.uniform(.1,.7)
            while t<l-.05:
                k=['rhodo','laurel','azalea','azalea_red'][g.choice(4,p=taste)]; h=min(high*g.uniform(.85,1.08),g.uniform(1.1,2.3) if k in('rhodo','laurel') else g.uniform(.65,1.35)); r=float(np.clip(h*g.uniform(.62,.95),.42,1.45)); off=r*.72+g.uniform(.05,.35); x=x0+(x1-x0)*t/l+ox*off; z=z0+(z1-z0)*t/l+oz*off; t+=r*g.uniform(1.15,1.9)
                j,a=pix(x,z); room=min(hard[j,a]-.3,2.); e,b=near.query((x,z),k=6); room=min(room,float((e-O[b,2]).min()),float(paved(np.array([x]),np.array([z]))[0][0])+.1)
                if room<.42 or tree.query((x,z))[0]<.7 or inside_solid2(x,z) or (deck is not None and deck.contains(Point(x,z))) or not Dm['mine'][cell(x,z)]: continue
                if room<r*.9: h*=max(.6,room/(r*.9)); r=room/.9
                out.append((x,z,h,r,K[k]))
    print('wall shrubs',len(out),'on',runs,'runs of',len(beds),'homes'); return out
def front_gardens(P):
    """What the gardens at the street are full of: shrubs in twos and threes beside the walk to the door, along a drive, at the corners of the front, and on
    some lawns a small tree with low bushes at its foot. By their own dice, so that no other plant moves. Phones do not load them (rank 2)."""
    beds=json.load(open(S+'outer/parts/homes/beds.json')); homes={str(h['id']):h for h in json.load(open(S+'outer/parts/homes/homes.json'))}; g=np.random.default_rng(1951); O=[]; doors={}
    openings=json.load(open(S+'outer/parts/edges/openings.json'))['openings']
    for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']: q=along([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])],.5); O.append(np.c_[q,np.full(len(q),w['r']+.05)])
    for h in homes.values():
        for d in h['doors']: a,b=np.array([d['x'],d['z']]),np.array(d.get('foot') or [d['x']+d['out'][0]*1.5,d['z']+d['out'][1]*1.5]); t=np.linspace(0,1.3,9)[:,None]; O.append(np.c_[a+(b-a)*t,np.full(9,1.15 if d.get('main') else .8)])
    O.append(np.array([[l[0],l[2],.4] for l in json.load(open(S+'outer/parts/edges/lamps.json'))])); O=np.concatenate(O); near=cKDTree(O[:,:2]); hard=nd.distance_transform_edt(~(HARD|GRAVEL)); tree=cKDTree(P); out=[]; new=[]
    def put(x,z,k,h,wide):
        r=float(np.clip(h*wide,.34,1.7)); j,a=pix(x,z); room=min(hard[j,a]-.2,2.2); e,b=near.query((x,z),k=6); room=min(room,float((e-O[b,2]).min()),float(paved(np.array([x]),np.array([z]))[0][0])+.05,float(curb(np.array([x]),np.array([z]))[0])-.3)
        if room<.38 or tree.query((x,z))[0]<.75 or in_road(np.array([x]),np.array([z]))[0] or inside_solid2(x,z) or not Dm['homes'][cell(x,z)] or any(np.hypot(x-a,z-b)<.52*(r+c) for a,b,c in new[-40:]): return False
        if room<r*.85: s=room/(r*.85); h*=max(.62,s); r*=s
        new.append((x,z,r)); out.append((x,z,h,r,K[k])); return True
    low=lambda: (g.choice(['azalea','azalea_red','rhodo','laurel'],p=[.42,.10,.26,.22]),g.uniform(.55,1.05),g.uniform(.60,.85)); high=lambda: (g.choice(['rhodo','laurel'],p=[.55,.45]),g.uniform(1.2,2.1),g.uniform(.55,.80)); n=[0,0,0,0]
    def group(x,z,m,first=True):
        "one tall, the others low round it"
        c=0
        if first and g.random()<.6: c+=put(x,z,*high())
        for _ in range(m): a=g.uniform(0,2*np.pi); q=g.uniform(.7,1.7); c+=put(x+np.cos(a)*q,z+np.sin(a)*q,*low())
        return c
    for o in openings:
        d=np.array(o['dir']); d=d/np.hypot(*d); m=np.array([-d[1],d[0]]); c=np.array([o['x'],o['z']]); lush=g.random()
        if lush<.22: continue
        if o['kind']=='path':
            for sg in(1,-1):
                if g.random()<.68: q=c-d*g.uniform(.7,1.6)+m*sg*(o['width']/2+g.uniform(.7,1.1)); n[0]+=group(*q,g.integers(1,4))
                if g.random()<.40:
                    k,_,w=low(); h=g.uniform(.5,.85); t=g.uniform(2.6,3.6)
                    for _ in range(g.integers(2,5)): q=c-d*t+m*sg*(o['width']/2+h*w+g.uniform(.12,.3)); n[1]+=put(*q,k,h*g.uniform(.85,1.15),w); t+=h*w*g.uniform(1.7,2.6)
        elif o['kind']=='drive' and g.random()<.55:
            sg=g.choice([1,-1]); t=g.uniform(.6,1.6); k,h,w=low() if g.random()<.6 else high(); h=min(h,1.5)
            for _ in range(g.integers(2,6)): q=c-d*t+m*sg*(o['width']/2+h*w+g.uniform(.15,.5)); n[1]+=put(*q,k if g.random()<.75 else low()[0],h*g.uniform(.8,1.2),w); t+=h*w*g.uniform(1.6,2.8)
    for i,B in beds.items():
        f=np.array(homes[i]['front']); s=np.array([-f[1],f[0]]); F=[b for b in B if b[6]*f[0]+b[7]*f[1]>.7]
        if not F: continue
        e=np.array([p for b in F for p in(b[:2],b[2:4])],float)[:,:2]; u=e@s; a,b=e[u.argmin()],e[u.argmax()]
        for c,sg in((a,-1),(b,1)):
            if g.random()<.62: q=c+f*g.uniform(1.1,1.9)+s*sg*g.uniform(-.6,.9); n[2]+=group(*q,g.integers(1,4))
        if g.random()<.34:      # a small tree on the lawn, bushes at its foot
            q=(a+b)/2+f*g.uniform(4.,6.5)+s*g.uniform(-.3,.3)*np.hypot(*(b-a)); k=g.choice(['cherry','plum','magnolia','young_red','spruce_blue'],p=[.30,.18,.22,.18,.12]); h=g.uniform(2.7,4.2)
            if put(*q,k,h,dict(young_red=.27,spruce_blue=.24).get(k,.42)): n[3]+=1; group(*q,g.integers(1,4),False)
    print('front gardens',len(out),'plants: walks',n[0],'edges',n[1],'corners',n[2],'lawns',n[3]); return out
def parkway_cherries(P):
    "Western Parkway before the college: a row of low cherries on the lawn over the parked cars"
    g=np.random.default_rng(1988); u=np.array([np.cos(1.08),np.sin(1.08)]); m=np.array([-u[1],u[0]]); T=cKDTree(P); out=[]
    for s in np.arange(-39,40,6.6):
        for o in(3.6,4.2,3.0,4.8):
            x,z=np.array([733,85])+u*(s+g.uniform(-.5,.5))+m*o; h=g.uniform(4.1,5.2)
            if T.query((x,z))[0]>2.4 and blocked(np.array([x]),np.array([z]),.15)[0][0]<=0 and not inside_solid2(x,z) and curb(np.array([x]),np.array([z]))[0]>1.2 and paved(np.array([x]),np.array([z]))[0][0]>.4: out.append((x,z,h,h*g.uniform(.44,.52),K['cherry'])); break
    print('cherries at Western Parkway',len(out)); return out
def mall_bank():
    """The slope at Wesbrook Mall is a wild belt: maples, alders and bushes with leaves down to the dry grass, none like its neighbour. They stand
    in the low mass of the package edges (bank*), which is the dark between them."""
    from folders import WORK; g=np.random.default_rng(1938); out=[]; W={}
    for i in json.load(open(WORK+'/layout.json')):
        if i['id'].startswith('bank') and i['type']=='bed': W[json.dumps(i['whole'])]=i
    for i in W.values():
        q=np.array(i['whole'],float); s=np.r_[0,np.cumsum(np.hypot(*np.diff(q,axis=0).T))]; w=np.interp(s,np.linspace(0,s[-1],len(i['width'])),i['width'])/.72; at=lambda v:np.array([np.interp(v,s,q[:,0]),np.interp(v,s,q[:,1])])
        for row,(gap,near) in enumerate(((2.7,-.40),(3.7,.12))):      # towards the street, on the crest
            v=1.+g.uniform(0,2)
            while v<s[-1]-1:
                a,b=at(max(v-1,0)),at(v+1); t=(b-a)/np.hypot(*(b-a)); n=np.array([-t[1],t[0]]); n*=np.sign(n[0]); c=at(v)+n*(np.interp(v,s,w)*near+g.normal(0,.45)); u=g.random()
                if row==0: k,h,r=('bush',g.uniform(2.3,4.1),0) if u<.60 else ('maple_b',g.uniform(3.4,5.6),0) if u<.84 else ('laurel',g.uniform(1.7,2.5),0) if u<.92 else ('alder',g.uniform(4.,6.5),0)
                else: k,h,r=('maple_b',g.uniform(5.5,9.),0) if u<.55 else ('alder',g.uniform(6.,9.5),0) if u<.85 else ('bush',g.uniform(3.6,5.),0)
                r=h*{'bush':.60,'maple_b':.40,'laurel':.66,'alder':.30}[k]*g.uniform(.88,1.12); out.append((c[0],c[1],h,fit(K[k],h,r),K[k])); v+=gap*g.uniform(.65,1.4)
    print('wild belt at the Mall',len(out)); return out
def off_walks(x,z,rad,big,row):
    "trunks off the page's own sidewalks, which are thinner than a cell of ground.npz: to the nearest free grass, or away; the trees in the pits of the shops stay"
    import pickle; f=S+'outer/c/work/paths.pkl'; P=pickle.load(open(f,'rb')) if os.path.exists(f) else shapely.MultiPolygon(); far=[LineString(np.array(l,float)[:,:2]).buffer(.88) for l in places['paths'] if len(l)>1]
    P=shapely.union_all([P]+[g for g in far if g.intersects(shapely.box(1390,-1300,2400,3000)) or g.intersects(shapely.box(300,515,1400,3000))]); parts=shapely.STRtree(shapely.get_parts(P)); room=lambda u,v: np.nan_to_num(parts.query_nearest(shapely.points(u,v),return_distance=True,all_matches=False)[1],nan=99.)
    x,z=x.copy(),z.copy(); keep=np.ones(len(x),bool); shops=(x>640)&(x<940)&(z>-40)&(z<200); d=np.full(len(x),99.); i=np.flatnonzero(big&~shops); d[i]=room(x[i],z[i]); bad=np.flatnonzero(d<.9*rad); moved=0
    r_,a_=np.meshgrid(np.arange(.3,4.6,.2),np.arange(24)*np.pi/12,indexing='ij'); r_,a_=r_.ravel(),a_.ravel()
    for i in bad:
        u,v=x[i]+r_*np.cos(a_),z[i]+r_*np.sin(a_); j,k=pix(u,v); ok=(room(u,v)>rad[i]+.3)&~(HARD|GRAVEL)[j,k]&(paved(u,v)[0]>rad[i]+.2)&(curb(u,v)>rad[i]+.25)&~in_road(u,v)&(blocked(u,v,rad[i])[0]<=0)
        if ok.any(): m=np.flatnonzero(ok)[0]; x[i],z[i]=u[m],v[m]; moved+=1
        else: keep[i]=False
    i=np.flatnonzero(big&keep); near=cKDTree(np.c_[x[i],z[i]]).query_pairs(1.4); close=0      # never two trunks in one hole: the thinner one goes
    for a,b in near:
        a,b=i[a],i[b]
        if keep[a]&keep[b]&~(row[a]&row[b]): keep[a if rad[a]<rad[b] else b]=False; close+=1
    print('off the sidewalks of the page',moved,'moved',int((~keep).sum())-close,'gone, trunks in the foot of another',close); return x,z,keep
def finish(R):
    A=np.array(R,float); x,z,h,r=A[:,:4].T; k=A[:,4].astype(int); r=np.where(k==K['plum'],np.minimum(r,.44*h),r); src=A[:,5].astype(int)
    # beside streets and houses a form is not stretched far beyond its own proportions
    k0=k.copy(); town=np.isin(src,(0,1,2,7,8)); is_=lambda *n: town&np.isin(k0,[K[a] for a in n])
    k[is_('birch')&(r/h>.29)&(r>2.4)]=K['maple_s']; big=is_('birch','maple_s','maple_red','maple_a')&(h>21); k[big]=np.where(h[big]>34,K['fir_a'],K['maple_a']); k[is_('spruce','spruce_blue')&(h>26)]=K['fir_a']; k[is_('cedar_b')&(h>28)]=K['cedar_a']; k[is_('fir_b')&(h>32)]=K['fir_a']; k[is_('fir_b')&(h<=27)]=K['spruce'] # alone on a lawn the outer sprays of fir_b hang in the air from 17 m on
    tight=blocked(x,z,np.array([RAD[a] for a in KINDS])[k]*h)[0]>.05; k[tight]=k0[tight]; new=np.flatnonzero(k!=k0); r[new]=[fit(int(k[i]),h[i],r[i]) for i in new]; print('other forms',len(new)); gone=np.zeros(len(x),bool)
    for a,b in IN_THE_WAY: gone|=np.hypot(x-a,z-b)<1.
    x,z,dry=off_walks(x,z,np.array([RAD[a] for a in KINDS])[k]*h,(h>3)&~np.isin(k,LOW),k==K['column']); dry&=~gone; src=A[:,5].astype(int); y=height(x,z); q=cell(x,z); e=2.; g=nd.gaussian_filter(HH,2.); nx=-(height(x+e,z,g)-height(x-e,z,g))/(2*e); nz=-(height(x,z+e,g)-height(x,z-e,g))/(2*e); slope=np.hypot(nx,nz)
    broad=np.isin(k,list(BROAD)); f=(src>=3)&(src<=4); can=nd.gaussian_filter(Dm['can'].astype(float),3.); gx=-nd.sobel(can,1)[q]; gz=-nd.sobel(can,0)[q]; l=np.hypot(gx,gz)+1e-6; edge=np.clip(1-Dm['open'][q]/14,0,1)*f
    lx=(nx*.30*f+gx/l*edge*.24)*broad+rng.normal(0,.022,len(x)); lz=(nz*.30*f+gz/l*edge*.24)*broad+rng.normal(0,.022,len(x)); a=np.hypot(lx,lz); m=np.minimum(1,.13/np.maximum(a,1e-6)); lx*=m; lz*=m
    # leaves end above heads over paths, above a van over the lanes
    dl,dr=Dm['dl'][q],Dm['dr'][q]; clear=np.where((dr<r+4.3)&~np.isin(k,LOW),2.9,np.where((dl<r+1.6)&~np.isin(k,LOW),2.45,0.)); deep=f&(Dm['open'][q]>16)&(dl>7); hd=nd.distance_transform_edt(~HARD)[pix(x,z)]; clear=np.where((hd<r+.2)&~np.isin(k,LOW),np.maximum(clear,2.25),clear); clear=np.where(deep,np.maximum(clear,np.minimum(2.2,h*.3)),clear); pruned=np.isin(src,(0,1,2,8))&broad&~np.isin(k,LOW)&(h>5.5)&(dr<14)&~((x>440)&(x<512)&(z>-408)&(z<-145)); clear=np.where(pruned,np.maximum(clear,np.minimum(2.2,.32*h)),clear); over=np.isin(src,(0,1,2,7,8))&~np.isin(k,LOW)&(h>4.5); clear[over]=np.maximum(clear[over],np.where(paved(x[over],z[over])[0]<r[over]+.3,2.5,0.)); clear=np.minimum(clear,h*.5); small=np.isin(k,LOW); room=np.maximum(dl-1.6,.7); s=np.where(small,np.minimum(1,room/r),1); r=r*s; h=h*np.maximum(s,.6)
    rad=np.array([RAD[a] for a in KINDS])[k]*h; ring=np.min([height(x+(1.3*rad+.05)*np.cos(b),z+(1.3*rad+.05)*np.sin(b)) for b in np.arange(8)*np.pi/4],0)-.07; y=np.where(k==K['heap'],y-.1-.5*slope*np.minimum(r,1.5),np.where(np.isin(k,LOW),y-.08-.3*slope,np.minimum(y-.04,ring)))
    d=np.minimum(dl,Dm['open'][q]+6.); rank=np.where(src==10,2,np.where(src==9,np.where(h>1.05,1,2),np.where(src<=2,np.where(dl<22,0,1),np.where(src>=7,np.where(dl<30,0,1),np.where(d<=15,0,np.where(d<=25,1,np.where(d<=40,2,3)))))))
    ok=dry&np.isfinite(y)&(Dm['dshore'][q]>6)&~(in_road(x,z)&~np.isin(k,LOW)); o=dict(x=x,y=y,z=z,h=h,r=r,kind=k,src=src,lx=lx,lz=lz,clear=clear,rank=rank,rad=rad,slope=slope,dl=dl,dr=dr); o={a:b[ok] for a,b in o.items()}; o['form']=o['kind']; np.savez(OUT+'rows.npz',**o,kinds=np.array(KINDS)); n=ok.sum(); print('rows',n,'by rank',np.bincount(o['rank']),'by source',np.bincount(o['src'])); print({KINDS[a]:int((o['kind']==a).sum()) for a in range(len(KINDS))})
if __name__=='__main__': main()
