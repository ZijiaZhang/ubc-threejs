"""State of the lawns round the new houses on a grid of 4 m -> work/lawns.bin and a picture.

    python states.py [picture.png]

Four planes: sky left by the new things (tools/outer/load/trace.py --shade <work>/shade.bin), green 0 dry meadow .. 1 mown and watered,
litter under trees and along hedges, wear. 255 0 0 0 = the campus as it was. OLS1: magic, w h u2, x0 z0 i2, step u1.
"""
import glob, gzip, json, os, pickle, struct, sys
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../edges']
from plan import WORK, dice, OUTER
from streets import height
from scipy import ndimage as nd
from fields import ease
from scipy.spatial import cKDTree
import shapely
from shapely.geometry import Polygon
def shade():
    raw=open(WORK+'/shade.bin','rb').read(); raw=gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw
    _,w,h,x0,z0,step=struct.unpack_from('<4sHHhhB3x',raw); d=np.frombuffer(raw,'u1',w*h,16).reshape(h,w); return np.cumsum(d,axis=1).astype('u1'),x0,z0,step
def main():
    sky,x0,z0,step=shade(); H,W=sky.shape; X,Z=np.meshgrid(x0+step*(np.arange(W)+.5),z0+step*(np.arange(H)+.5)); P=np.stack([X.ravel(),Z.ravel()],1)
    homes=json.load(open(OUTER+'/parts/homes/homes.json')); homes=homes if isinstance(homes,list) else list(homes.values())
    out={p:[Polygon(o) for o in json.load(open(OUTER+f'/parts/{p}/solid.json'))['outlines'] if len(o)>2] for p in('homes','village')}
    pts=shapely.points(P); d={}
    for k,l in out.items(): t=shapely.STRtree(l); d[k]=shapely.distance(pts,np.array(l,object)[t.nearest(pts)]).reshape(H,W)
    # who keeps the lawn: the nearest house; three sorts of owners
    c=np.array([[h['x'],h['z']] for h in homes]); near=cKDTree(c).query(P)[1]
    def kept(i):
        u,v=dice(homes[i]['id'],'lawn'),dice(homes[i]['id'],'lawn2'); return .36+.14*v if u<.10 else .55+.18*v if u<.32 else .78+.22*v
    keep=np.array([kept(i) for i in range(len(homes))]); green=keep[near].reshape(H,W); green=nd.gaussian_filter(green,.45)
    worn=np.array([.08+.42*dice(h['id'],'worn')**2 for h in homes])[near].reshape(H,W)
    # trees of the survey drop leaves and keep the ground bare
    tall=np.zeros(H*W)
    for dx,dz in((0,0),(-1.3,-1.3),(1.3,-1.3),(-1.3,1.3),(1.3,1.3)):
        try: tall+=np.nan_to_num(height(P[:,0]+dx,P[:,1]+dz))>4.5
        except Exception as e: print('no heights',e); break
    tall=(tall/5).reshape(H,W); inside=np.minimum(d['homes'],d['village'])<.5; tall[inside]=0; crown=nd.gaussian_filter(tall,.8); print('under trees %.2f'%tall[d['homes']<30].mean())
    litter=.10+.62*crown+.10*nd.gaussian_filter((inside).astype(float),.8); wear=worn+.42*crown**1.5
    green=green*(1-.30*crown)
    v=np.clip((d['homes']-d['village'])/12+.5,0,1); green=green*(1-v)+v*(.72+.12*nd.gaussian_filter(np.random.default_rng(5).random((H,W)),2)); wear=wear*(1-v)+v*(.10+.3*crown); litter=litter*(1-v)+v*(.06+.5*crown)
    edge=np.minimum(d['homes'],d['village']); on=1-np.clip((edge-26)/18,0,1)
    from roads import lines, MALL
    road=shapely.STRtree([shapely.LineString(l.p) for l in lines().values()]); far=road.query_nearest(pts,return_distance=True,all_matches=False)[1].reshape(H,W); on=np.maximum(on,1-np.clip((far-17)/9,0,1))>.5
    # the lawns of the campus across the Mall stay as they were, with their blades
    other=shapely.STRtree([shapely.LineString(l.p) for n,l in lines().items() if n!=MALL]); across=(lines()[MALL].near(P[:,0],P[:,1])[1].reshape(H,W)<-3)&(Z>-640)&(Z<-150)&(other.query_nearest(pts,return_distance=True,all_matches=False)[1].reshape(H,W)>23)&(edge>30); on&=~across; print('campus side of the Mall %.2f ha'%(across.sum()*step*step/1e4))
    # a lawn that is ours in part is ours up to the next road or path, so that no seam runs through the grass
    from terrain import paved
    known=(X>4)&(X<1296)&(Z>-1416)&(Z<416); hard=np.zeros((H,W),bool); hard[known]=paved(X[known],Z[known],2.1); lab,n=nd.label(known&~hard); size=np.bincount(lab.ravel(),minlength=n+1); ours=np.bincount(lab.ravel(),on.ravel(),minlength=n+1)
    take=(ours>3)&(size*step*step<45000)&(ours>.12*size); take[0]=False; more=take[lab]&(lines()[MALL].near(P[:,0],P[:,1])[1].reshape(H,W)>-2)
    # between Marine Drive and the gardens the ground is not kept, but it is not the red straw of the campus either
    from roads import places
    faces=shapely.get_parts(shapely.polygonize([g for g in shapely.get_parts(shapely.node(shapely.multilinestrings([shapely.LineString(np.array(r,float)[:,:2]) for r in places['roads'] if len(r)>1])))])); wild=np.zeros((H,W),bool)
    for f in faces:
        c=f.centroid
        if f.area<150000 and c.y<-640 and -60<c.x<700: shapely.prepare(f); wild|=shapely.contains(f,pts).reshape(H,W)
    wild&=(on==0)&(X>-70); print('unkept %.1f ha'%(wild.sum()*step*step/1e4))
    # the grass round the loop beyond Acadia Road, up to the woods
    park=(X>846)&(X<1165)&(Z>-905)&(Z<-655); on|=park
    on|=wild; green=np.where(wild,.40+.16*nd.gaussian_filter(np.random.default_rng(6).random((H,W)),1.5),green); litter=np.where(wild,np.maximum(litter,.34),litter); wear=np.where(wild,.22,wear)
    on|=more; on|=nd.binary_dilation(on,iterations=1)&hard; on=on.astype(float); print('lawns taken whole: %.1f ha more'%((more&(edge>35)).sum()*step*step/1e4))
    # grass beside the walks is watered with the gardens or gets the rain of the road: green in every photograph
    front=np.clip((13-far)/3,0,1)*(1-v); green=np.maximum(green,front*(.74+.14*nd.gaussian_filter(np.random.default_rng(8).random((H,W)),1.)))
    # nothing grows under the decks
    under=shapely.union_all([Polygon(h['deck']).buffer(0) for h in homes if h.get('deck')]); shapely.prepare(under); hid=sum(shapely.contains(under,shapely.points(P+np.array(o))) for o in((0,0),(1,1),(-1,1),(1,-1),(-1,-1))).reshape(H,W)/5; wear=np.maximum(wear,np.clip(1.3*hid,0,1))
    # the median of the boulevard is not watered; under the new woods lie needles, leaves and soil
    plan=pickle.load(open(WORK+'/plan.pkl','rb')); m=shapely.union_all(plan['median']).buffer(1.); shapely.prepare(m); mid=nd.gaussian_filter(shapely.contains(m,pts).reshape(H,W).astype(float),.4)>.4; green=np.where(mid,.46+.12*np.random.default_rng(3).random((H,W)),green); wear=np.where(mid,.20,wear)
    l=lines()[MALL]; e=l.near(P[:,0],P[:,1])[1].reshape(H,W); bank=nd.gaussian_filter(((e>0)&(e<7)&(Z>-640)&(Z<-150)).astype(float),.4); green=green*(1-bank)+.20*bank; wear=wear*(1-bank)+.42*bank          # the strip along the Mall is straw by summer
    c=np.abs(lines()['wesbrook_cres_south'].near(P[:,0],P[:,1])[1].reshape(H,W)); q=(c<9)&(e>6)&(Z>-640)&(Z<-150); green=np.where(q,np.maximum(green,.70),green); wear=np.where(q,np.minimum(wear,.10),wear); litter=np.where(q,np.minimum(litter,.22),litter)      # but the verge of the Crescent behind the hedge is mown and green
    f=OUTER+'/b/domain.npz'
    if os.path.exists(f):
        z=np.load(f); wood=z['wood']; wx=(X+1280)/2; wz=(Z+1536)/2; wood=nd.map_coordinates(nd.uniform_filter(wood.astype('f4'),3),[wz-.5,wx-.5],order=1); wood=np.where((X>300)&(d['homes']>3)&(far>9),wood,0); wood=np.clip(wood*1.6-.3,0,1); deep=nd.binary_dilation(nd.binary_opening(wood>.5,np.ones((5,5))),np.ones((5,5))); wood=wood*nd.gaussian_filter(deep.astype(float),.6); green=green*(1-wood); litter=litter*(1-wood)+.95*wood; wear=wear*(1-wood)+.95*wood; on=np.maximum(on,wood); print('forest floor %.1f ha'%(wood.sum()*step*step/1e4))
    # the two boulevards east of the homes: mown medians and shoulders, as in the south (src/outer-ground.js)
    from roads import verges
    t=shapely.STRtree([shapely.LineString(np.reshape(l,(-1,2))) for l in verges(('chancellor','university'))]); q=t.query_nearest(pts,return_distance=True,all_matches=False)[1].reshape(H,W); q=np.clip((24-q)/6,0,1)*(X>868); mow=np.random.default_rng(4).random((H,W)); mow=.60+.16*nd.gaussian_filter(mow,1.2)
    green=np.where(q>0,mow*q,green); litter=np.where(q>0,0,litter); wear=np.where(q>0,.11*q,wear); on=np.maximum(on,q>0)
    from roads import pale
    from terrain import ground as page
    q=shapely.distance(shapely.intersection(pale(),shapely.box(430,-930,1300,90)),pts).reshape(H,W); beside=(q>=6.5)&(q<16); q=q<6.5
    for a in(-3.6,0,3.6):      # and their asphalt at the mouths of side roads, as far as a cell reaches: litter beside it would leave a dark wedge
        for b in(-3.6,0,3.6): x_,z_=X[beside]+a,Z[beside]+b; q[beside]|=(page(x_,z_,True)[1]==11)&shapely.contains(plan['asphalt'],shapely.points(x_,z_))
    green=np.where(q,.64,green); litter=np.where(q,0,litter); wear=np.where(q,.11,wear); on=np.maximum(on,q)
    # the road along the beaches is as grey; west of the homes it turns dark like the campus over 60 m
    from roads import big, SHORE
    l=big('shore')[0]; q=shapely.distance(shapely.LineString(l),pts).reshape(H,W)<SHORE; g=.64*ease(620,690,X); q&=g>.03; green=np.where(q,np.maximum(g,.12),green); litter=np.where(q,0,litter); wear=np.where(q,.11,wear); on=np.maximum(on,q)
    # towards the roundabout old grey turns into the dark asphalt of the campus, over 70 m and not at a line
    line=lambda i: shapely.LineString(np.array(places["roads"][i],float)[:,:2])
    fade=shapely.distance(shapely.union(line(320),line(328)),pts).reshape(H,W)<7.; q=fade&(X<486)
    green=np.where(q,.64-.52*ease(400,478,-X+878),green); litter=np.where(q,0,litter); wear=np.where(q,.11,wear); on=np.maximum(on,q)
    # the Mall beside the homes is half as grey as their streets, and as dark as ever where it leaves them
    mall=shapely.union_all([line(i) for i in(335,353,365,369)]); q=(shapely.distance(mall,pts).reshape(H,W)<9.)&(Z>-592)&(Z<-104); near_=np.zeros((H,W),bool); near_[known]=paved(X[known],Z[known],1.); q&=near_; g=.32*ease(-590,-530,Z)*(1-ease(-170,-108,Z)); q&=g>.03; green=np.where(q,np.maximum(g,.10),green); litter=np.where(q,0,litter); wear=np.where(q,.11,wear); on=np.maximum(on,q)
    print('boulevards %.1f ha'%((q>0).sum()*step*step/1e4))
    A=[np.where(on>0,sky,255),np.round(255*np.clip(green,.02,1)*on),np.round(255*np.clip(litter,0,1)*on),np.round(255*np.clip(wear,0,1)*on)]
    img=np.stack([np.round(a/q)*q for a,q in zip(A,(8,12,17,17))],-1).clip(0,255).astype('u1')
    raw=struct.pack('<4sHHhhB3x',b'OLS1',W,H,int(x0),int(z0),int(step))+b''.join(np.diff(img[:,:,k],axis=1,prepend=np.uint8(0)).astype('u1').tobytes() for k in range(4))
    open(WORK+'/lawns.raw','wb').write(raw); print('lawns',W,H,'from',x0,z0,len(gzip.compress(raw,9)),'bytes')
    if len(sys.argv)>1:
        from PIL import Image
        Image.fromarray(np.concatenate([img[:,:,0],img[:,:,1],img[:,:,2],img[:,:,3]],1)).save(sys.argv[1])
if __name__=='__main__': main()
