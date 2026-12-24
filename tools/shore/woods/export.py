"""Everything of the cliff woods the page loads: public/shore/woods. Needs e/crowns.npz (crowns.py), e/models.npz (trees.py),
e/leaves.png (leaves.py), e/cards.png (cards.py). python export.py [models] [rows] [light] [textures]   (nothing = all)
light runs the trace tool of the ground package (about a minute, takes the machine lock itself)."""
import gzip,json,math,os,shutil,struct,subprocess,sys,time
os.environ.setdefault('OMP_NUM_THREADS','4')
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
HERE=Path(__file__).resolve().parent; sys.path[:0]=[str(HERE),str(HERE.parent/'load')]
import codec
from crowns import Ground,SH,ED,OUT,P,X0,Z0,cellof,poly,blockers
WEB=HERE.parents[2]; PUBLIC=WEB/'public/shore/woods'; DST=OUT/'stage'; TILE=128      # written aside, moved over at the end, the manifest last
FORMS=['maple_a','maple_b','alder','bush','cedar_a','cedar_b','fir_a','fir_b','fir_c','snag','heap']; HEAP=len(FORMS)-1; NEAR=8
FLORA={1:'fern floor',2:'salmonberry and thimbleberry',3:'blackberry and salal',4:'dune grass',5:'reeds and sedge',6:'brush and tall grass',7:'grass edge',8:'open bank',9:'fern floor with fallen trunks',10:'grass in patches',11:'fern bank',12:'ferns beside a way',13:'brambles beside a way',14:'between the first blocks',15:'between the blocks',16:'tongues of the bare cliff',17:'banks of the creek',18:'weeds by the creek'}
def pack(path,data): path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(gzip.compress(data,9,mtime=0)); print(' ',path.name,len(data),'->',path.stat().st_size)
def plane(a,delta=False):
    """Bytes of an array one significance after the other, small when neighbours are alike."""
    a=np.ascontiguousarray(a).reshape(-1)
    if delta: a=np.diff(a,prepend=a[:1]*0).astype(a.dtype)
    b=a.view('u1').reshape(len(a),-1); return b.T.tobytes()
def octa(n):
    n=n/np.abs(n).sum(-1,keepdims=True); x,z=n[:,0].copy(),n[:,2].copy(); m=n[:,1]<0; x[m],z[m]=(1-np.abs(n[m,2]))*np.where(n[m,0]<0,-1,1),(1-np.abs(n[m,0]))*np.where(n[m,2]<0,-1,1); return np.round(np.stack([x,z],1)*127).astype('i1')
def models():
    D=dict(np.load(OUT/'models.npz')); buf=bytearray(); table=[]
    for g in 'tu':
        for i,name in enumerate(D[g+'_names']):
            H,R=(float(v) for v in D[g+'_size'][i]); unit=max(H,R)*1.3/32767; L=[]
            for lev in range(3):
                k=f'{g}{i}_{lev}_'; e={}
                if k+'c' in D:
                    q={a:D[k+a] for a in('c','a','n','out','size','width','cell','sub','tint','flex','sky')}; n=len(q['c']); o=np.lexsort((q['c'][:,0],np.floor(q['c'][:,1]/H*12),q['cell'])); q={a:v[o] for a,v in q.items()}; c=np.round(q['c']/unit).clip(-32767,32767).astype('<i2')
                    e['quads']=[len(buf),n]; u8=lambda v,s=255.:np.round(np.clip(v*s,0,255)).astype('u1')
                    for a in range(3): buf+=plane(c[:,a],True)
                    for v in(octa(q['a']),octa(q['n']),octa(q['out'])): buf+=plane(v[:,0])+plane(v[:,1])
                    for v in(u8(q['size'],80.),u8(q['width'],80.),(q['cell'].astype(int)|q['sub'].astype(int)<<4).astype('u1'),u8(q['tint']),u8(q['flex']),u8(q['sky'][:,0]),u8(q['sky'][:,1])): buf+=v.tobytes()
                if k+'wv' in D:
                    v=np.round(D[k+'wv']/unit).clip(-32767,32767).astype('<i2'); f=D[k+'wf']; uv=np.round(D[k+'wuv']*65535).clip(0,65535).astype('<u2'); e['wood']=[len(buf),len(v),int(f.size)]
                    for a in range(3): buf+=plane(v[:,a],True)
                    nn=octa(D[k+'wn']); buf+=plane(nn[:,0])+plane(nn[:,1])+plane(uv[:,0],True)+plane(uv[:,1],True)+np.round(D[k+'wsky']*255).clip(0,255).astype('u1').tobytes()+np.ceil(D[k+'wtop']/H*255).clip(0,255).astype('u1').tobytes(); buf+=plane(f.reshape(-1).astype('<u2'),True)
                e['triangles']=2*e.get('quads',[0,0])[1]+e.get('wood',[0,0,0])[2]//3; L.append(e)
            table.append(dict(name=str(name)+('_b' if name=='fern' and i==1 else ''),set='tree' if g=='t' else 'low',height=H,radius=R,unit=unit,levels=L))
    pack(DST/'models.bin',bytes(buf)); return dict(file='woods/models.bin',plants=table,cards=json.loads((OUT/'cards.json').read_text()))
# ------------------------------------------------------------------ rows
def zones():
    """Outlines of the two beach studies by name or kind; a line with a width becomes an outline."""
    from shapely.geometry import LineString
    west,north=[json.load(open(ED/f'beach/{w}/beach.json',encoding='utf-8')) for w in('west','north')]; F={}
    for z in west['zones']:
        if 'polygon' in z: F.setdefault(z['id'],[]).append([(p[0],p[-1]) for p in z['polygon']])
        elif 'line' in z: w=z.get('width',4); w=sum(w)/len(w) if isinstance(w,list) else w; F.setdefault(z['id'],[]).append(list(LineString([(p[0],p[-1]) for p in z['line']]).buffer(w/2,cap_style=2).exterior.coords))
    for z in north['zones']: F.setdefault(z['kind'],[]).append([(p[0],p[-1]) for p in z['poly']])
    return F
def scatter(mask,step,rng,cell=2.):
    """Jittered points about step metres apart on a 2 m mask."""
    j,i=np.nonzero(mask); 
    if not len(j): return np.zeros((0,2))
    n=np.maximum(1,int(round((cell/step)**2*4))); p=np.repeat(np.c_[i,j],n,0)+rng.random((len(j)*n,2)); p=p*cell+[X0,Z0]; o=rng.permutation(len(p)); p=p[o]; T=cKDTree(p); alive=np.ones(len(p),bool); near=T.query_ball_point(p,step,workers=4)
    for a,b in enumerate(near):
        if alive[a]:
            for c in b:
                if c>a: alive[c]=False
    return p[alive]
def stairs():
    """The centre lines of what package d has built to walk on, stairs, ramps and decks: x, z, half width. They leave the old trail lines by up to a few metres."""
    f=SH/'d/stair-ground.json'; out=[np.zeros((0,3))]
    if f.exists(): out+=[np.array([[q[0],q[-1],s['half']] for q in s['points']],float) for s in json.loads(f.read_text('utf-8')).values()]
    f=WEB/'public/shore/built/walk.bin'
    if f.exists():
        for r in codec.read_walk(codec.load(str(f))):
            if r['type']==3: a,b=np.array(r['a'],float),np.array(r['b'],float); n=max(2,int(np.hypot(*(b-a)[[0,2]])/.5)+1); t=np.linspace(0,1,n)[:,None]; out.append(np.c_[(a+(b-a)*t)[:,[0,2]],np.full(n,r['r'])])
    return np.concatenate(out)
def blocks():
    """What package d has built to stand there: points along it and the room the plants leave, more in front of the toilets."""
    f=WEB/'public/shore/built/walk.bin'; out=[np.zeros((0,3))]
    if f.exists():
        for r in codec.read_walk(codec.load(str(f))):
            # the anchor on its bank and other single round things: seen from all sides, so nothing high within a good step
            if r['type']==0 and .5<r['r']<6: out.append(np.array([[r['a'][0],r['a'][2],r['r']+1.7]])); continue
            if r['type']==2 and .2<r['r']<6: a,b=np.array(r['a'],float),np.array(r['b'],float); n=max(2,int(np.hypot(*(b-a)[[0,2]])/1.)+1); t=np.linspace(0,1,n)[:,None]; out.append(np.c_[(a+(b-a)*t)[:,[0,2]],np.full(n,r['r']+(2.4 if abs(r['r']-1.22)<.02 and abs(r['h']-2.4)<.06 else .9))])
    return np.concatenate(out)
def paths():
    """Metres to the nearest trail or stair on the 1 m grid."""
    t=np.array(np.load(OUT/'trail.npy')); q=stairs()
    if len(q): m=np.ones(t.shape,bool); m[np.rint(q[:,1]-Z0).astype(int),np.rint(q[:,0]-X0).astype(int)]=False; t=np.minimum(t,nd.distance_transform_edt(m))
    return t
def cliff():
    """The bare cliff as package a cut it: tongues of old slope between the cones of sand, the cones, the steep face; on the 2 m grid."""
    f=SH/'a/slide-mask.npz'; out={k:np.zeros((2432,1792),bool) for k in('tongue','sfan','sface')}
    if f.exists():
        q=np.load(f); j0,i0=int(q['z0'])-Z0,int(q['x0'])-X0
        for k,n,lim in(('tongue','tongue',110),('sfan','fan',128),('sface','face',128)): a=np.zeros((4864,3584),'f4'); b=q[n]; a[int(j0):int(j0)+b.shape[0],int(i0):int(i0)+b.shape[1]]=b; out[k]=a.reshape(2432,2,1792,2).mean((1,3))>lim
    return out
# The creek at Spanish Banks, gate heights6: the tops of its banks, its middle, and the view from the beach up to the bridge.
BANKS=(((1696.4,-1292),(1696.7,-1296),(1697.8,-1303),(1698,-1310),(1700.5,-1318),(1701.7,-1322),(1706,-1326.4),(1708.7,-1330),(1714,-1333)),((1707.3,-1286),(1709.3,-1290.6),(1708.7,-1296),(1708.7,-1300.6),(1708.4,-1305),(1708,-1306),(1711.3,-1313),(1716.4,-1315),(1720.5,-1319),(1725.7,-1322.7),(1732,-1329)))
MIDDLE=((1702.6,-1284),(1702.6,-1288.6),(1702.2,-1296),(1702.7,-1300),(1703.8,-1308),(1706.9,-1315),(1711.9,-1322),(1717.5,-1326.7),(1723,-1332.4),(1727.8,-1339.3),(1729.7,-1346.8))
def along(l,step=.5): l=np.array(l,float); s=np.r_[0,np.cumsum(np.hypot(*np.diff(l,axis=0).T))]; t=np.arange(0,s[-1],step); return np.c_[np.interp(t,s,l[:,0]),np.interp(t,s,l[:,1])]
def creek_at(x,z):
    """Metres to the tops of the banks (0 between them), to the middle of the water, and whether a place stands in the view up to the bridge."""
    x,z=np.asarray(x,float),np.asarray(z,float); p=np.c_[x.ravel(),z.ravel()]; bank=cKDTree(np.concatenate([along(l) for l in BANKS])).query(p,distance_upper_bound=30)[0]; mid=cKDTree(along(MIDDLE)).query(p,distance_upper_bound=30)[0]
    west,east=(along(l) for l in BANKS); i=np.interp(p[:,1],west[::-1,1],west[::-1,0]) if west[0,1]<west[-1,1] else np.interp(-p[:,1],-west[:,1],west[:,0]); e=np.interp(-p[:,1],-east[:,1],east[:,0]); inside=(p[:,1]>-1333)&(p[:,1]<-1284)&(p[:,0]>i)&(p[:,0]<e); bank=np.where(inside,0,bank)
    f=(p[:,1]+1340)/53; see=(f>-.05)&(f<1)&(p[:,0]>1735+(1693-1735)*f-1.2)&(p[:,0]<1735+(1712-1735)*f+1.2); return bank.reshape(x.shape),mid.reshape(x.shape),see.reshape(x.shape)
def yard(x,z,grow=0.):
    """The trodden place at the head of Trail 6 with its boards, bins and racks: 24 by 6 m behind the pavement."""
    a,b=np.asarray(x)+402.4,np.asarray(z)-385.; return (abs(a*.797+b*.604)<12.2+grow)&(abs(a*-.604+b*.797)<3.+grow)
def creek(xx,zz,y): b,m,s=creek_at(xx,zz); return dict(bank=b,brook=m,upview=s,weeds=(xx>1640)&(xx<1800)&(zz<-1270)&(zz>-1350))
def masks(G,c):
    can,bare,slide,open_=c['can'],c['bare'],c['slide'],c['open']; zn=np.load(ED/'beach/ground/zone.npz'); lab,_=nd.label(zn['zone']); main=lab==lab[(1200-Z0)//2,(-90-X0)//2]; sea=zn['sea']; land=main&~sea; xx,zz=np.meshgrid(np.arange(1792)*2+X0+1.,np.arange(2432)*2+Z0+1.); y=G.at(xx,zz); g=nd.gaussian_filter(G.h,1.5); slope=np.hypot(G.at(xx+2,zz,g)-G.at(xx-2,zz,g),G.at(xx,zz+2,g)-G.at(xx,zz-2,g))/4
    trail=paths(); td=np.minimum.reduce([trail[a:a+4864,b:b+3584][::2,::2][:2432,:1792] for a in(0,1) for b in(0,1)]); kd=np.load(OUT/'kind.npy'); way=(np.isin(kd,(5,7,8,11,12,13,14,15,16,17,18,19))&~G.ins)[:4864,:3584].reshape(2432,2,1792,2).any((1,3)); pl=json.loads((P/'places.json').read_text('utf-8'))
    from PIL import Image,ImageDraw
    im=Image.new('L',(1792,2432)); d=ImageDraw.Draw(im)
    for b in pl['buildings']:
        for ring in b['polygons']: d.polygon([((ring[i]-X0)/2,(ring[i+1]-Z0)/2) for i in range(0,len(ring),2)] if not isinstance(ring[0],(list,tuple)) else [((x-X0)/2,(z-Z0)/2) for x,z in ring],fill=1)
    hard=nd.binary_dilation(np.array(im)>0,iterations=1); Z=zones(); pol=lambda *k:np.logical_or.reduce([poly(r) for a in k for r in Z.get(a,[])]+[np.zeros_like(sea)]); cut=cliff(); near=creek(xx,zz,y)
    return dict(can=can,bare=bare,slide=slide,**cut,**near,open=open_,sea=sea,land=land,y=y,slope=slope,trail=td,way=way,hard=hard,pol=pol,xx=xx,zz=zz,zones=Z)
# Where people stand or start: nothing hangs into the first 2.5 m within 4 m. The deciding views of the plan and the page's starting points.
EYES=((-566,509),(-431,445),(-655,778),(-672,788),(-572,623),(-135,1228),(-766,150),(-672,-250),(-588,-450),(-222,-766),(70,-975),(330,-1262),(480,-1378),(858,-1427),(845,-1437),(1520,-1366),(2212,-1203),(1735,-1340),(-603,-436),(834,-1443))
def courses(WT=None):
    """The middle of every way a metre from point to point: x, z, half width. Lines of the trails, the stairs of package d and its decks."""
    out=[]
    def add(l,half): l=np.array(l,float); d=np.r_[0,np.cumsum(np.hypot(*np.diff(l[:,:2],axis=0).T))]; q=np.arange(0,d[-1]+.9,.9); out.append(np.c_[np.interp(q,d,l[:,0]),np.interp(q,d,l[:,1]),np.full(len(q),half)])
    f=SH/'d/stair-ground.json'; st=[(np.array([[q[0],q[-1]] for q in s['points']],float),s['half']) for s in json.loads(f.read_text('utf-8')).values()] if f.exists() else []
    T=cKDTree(np.concatenate([p for p,_ in st])) if st else None
    for p,h in st: add(p,h+.10)
    for l in json.load(open(ED/'beach/ground/out/trails.json')):
        l=np.array(l,float)[:,:2]
        if T is None or (T.query(l)[0]<2).mean()<.7: add(l,.80)       # the old line of a stair is not walked any more
    # the paths of grit a drew through the heads of the trails
    import ast
    for l in (HERE.parent/'ground/places.py').read_text('utf-8').splitlines():
        if l.startswith('GRIT='):
            for line,wide in ast.literal_eval(l[5:]): add(line,wide/2+.15)
    f=WEB/'public/shore/built/walk.bin'
    if f.exists():
        for r in codec.read_walk(codec.load(str(f))):
            if r['type']==3 and r['r']>.7: a,b=np.array(r['a'],float)[[0,2]],np.array(r['b'],float)[[0,2]]; add([a,b],r['r']) if np.hypot(*(b-a))>.1 else None
    return np.concatenate(out)
def ways(G):
    """Points every metre along the trails and at the eyes: x, z, ground, free reach."""
    west=json.load(open(ED/'beach/west/beach.json',encoding='utf-8')); out=[]
    for l in json.load(open(ED/'beach/ground/out/trails.json'))+[[(q[0],q[-1]) for q in next(b for b in west['built'] if b['id']=='trail6_stairs')['line_xyz']]]:
        l=np.array(l,float)[:,:2]; d=np.r_[0,np.cumsum(np.hypot(*np.diff(l,axis=0).T))]; q=np.arange(0,d[-1]+.5,1.); out.append(np.c_[np.interp(q,d,l[:,0]),np.interp(q,d,l[:,1]),np.full(len(q),1.4)])
    q=stairs(); out.append(np.c_[q[::2,:2],np.full(len(q[::2]),1.6)]); out.append(np.c_[np.array(EYES,float),np.full(len(EYES),4.)]); p=np.concatenate(out); return np.c_[p[:,:2],G.at(p[:,0],p[:,1]),p[:,2]]
RAD={0:.34/22,1:.24/13,2:.19/16,4:.40/28,5:.28/17,6:.40/36,7:.29/24,8:.52/42,9:.36/21}      # trunk radius by height
def head_wood(G,c):
    """The new ground at the top of Trail 3 had no tree: closed wood up to the path, as in the real place."""
    X_,Z_=(-94,-29),(-580,-488); r7=np.random.default_rng(23); soil=np.asarray(np.load(SH/'a/f/forest.npy',mmap_mode='r'),'f4') if (SH/'a/f/forest.npy').exists() else None; c={k:c[k] for k in c}
    if soil is None: return c
    jj,ii=np.mgrid[Z_[0]:Z_[1],X_[0]:X_[1]]; p=paths(); j,i=(jj-Z0).ravel(),(ii-X0).ravel(); ok=G.ins[j,i]&(soil[j,i]>200)&(p[j,i]>2.4); C=np.c_[ii.ravel()[ok],jj.ravel()[ok]]+.5; r7.shuffle(C); got=[]; T=cKDTree(np.c_[c['x'],c['z']]); C=C[T.query(C)[0]>4]
    for a in C:
        if all((a[0]-b[0])**2+(a[1]-b[1])**2>27 for b in got): got.append(a)
    P_=np.array(got)+r7.uniform(-.45,.45,(len(got),2)); n=len(P_); s=r7.choice(4,n,p=[.34,.14,.30,.22]).astype(c['species'].dtype); h=np.where(s>=2,r7.uniform(19,34,n),r7.uniform(13,24,n)); rr=h*np.select([s==0,s==1],[.29,.21],.145)*r7.uniform(.85,1.15,n); y=G.at(P_[:,0],P_[:,1]); new=dict(x=P_[:,0],z=P_[:,1],y=y,h=h,r=rr,species=s,kind=np.full(n,c['kind'][0]),lx=r7.normal(0,.05,n),lz=r7.normal(0,.05,n))
    for k,v in new.items(): c[k]=np.r_[c[k],v.astype(c[k].dtype)]
    f=np.zeros_like(c['can']); f[cellof(P_[:,0],P_[:,1])]=True; j,i=cellof(*np.meshgrid(np.arange(*X_,2.),np.arange(*Z_,2.))); box=np.zeros_like(f); box[j,i]=True; c['can']=c['can']|(nd.binary_dilation(f,iterations=2)&box); print('  wood at the top of Trail 3',n,'trees'); return c
# The coast beyond the east line of the map, the same lines as in src/shore-east.js: how far it has moved south so many metres past the line.
EAST=2304.; COAST=((0,0),(11,2),(407,76),(762,300))
def east_shift(t,z):
    s=lambda a,b,x:(lambda u:u*u*(3-2*u))(np.clip((x-a)/(b-a),0,1)); wander=(3.2*np.sin(t/41)+1.7*np.sin(t/15.3+.6)-.96)*s(6,60,t)*s(-1330,-1262,z)
    return np.interp(t,*np.array(COAST,float).T)+wander+7*s(-1186,-1150,z)*(1-np.exp(-t/30))
def east(G,size):
    """Trees on the ground that src/shore-east.js carries on past the map: single ones on the lawn, brush at the foot of the bank, closed wood on it.
    x, z, height, radius, form, y."""
    r=np.random.default_rng(304); got=[]; s=lambda a,b,x:(lambda u:u*u*(3-2*u))(min(1,max(0,(x-a)/(b-a))))
    def put(t,z,form,h,wide,near):
        if any((t-q[0])**2+(z-q[1])**2<near**2 for q in got): return
        hill=s(-1127,-1100,z); y=float(G.at(EAST-1,z))+s(4,40,t)*hill*5*math.sin(t/67)-(.35 if form<9 else .15)-.5*hill; got.append((t,z,form,h,h*wide,y))
    for _ in range(700): t=r.uniform(4,620); z=r.uniform(-1176,-1141); put(t,z,int(r.choice([1,1,1,2,5])),r.uniform(8,15),r.uniform(.34,.44),r.uniform(13,30))
    a=len(got)
    for _ in range(2600):
        t=620*r.random()**1.25+3; z=-1125+75*r.random()**1.4; low=z<-1118
        f=int(r.choice([0,1,2,2,4,5,6,7,7],p=[.13,.10,.20,.12,.09,.08,.09,.10,.09])); h={0:r.uniform(17,25),1:r.uniform(9,15),2:r.uniform(12,20),4:r.uniform(22,31),5:r.uniform(12,20)}.get(f,r.uniform(22,37)); put(t,z,f,h*(.72 if low else 1),{0:.27,1:.36,2:.23,4:.17,5:.19}.get(f,.125)*r.uniform(.9,1.1),r.uniform(5.2,8.5)+t*.008)
    b=len(got)
    for _ in range(1500): t=r.uniform(2,420); z=r.uniform(-1128,-1117) if r.random()<.75 else r.uniform(-1176,-1168); got.append((t,z,3,r.uniform(1.8,3.6),r.uniform(1.2,2.),float(G.at(EAST-1,z))-.35)) if all((t-q[0])**2+(z-q[1])**2>3.4**2 for q in got if abs(q[0]-t)<4) else None
    q=np.array(got); print('  trees past the east line: lawn',a,'wood',b-a,'bushes',len(q)-b); return EAST+q[:,0],q[:,1]+east_shift(q[:,0],q[:,1]),q[:,3],q[:,4],q[:,2].astype(int),q[:,5]
def rows():
    rng=np.random.default_rng(77); G=Ground(); c=head_wood(G,np.load(OUT/'crowns.npz')); M=masks(G,c); can,open_,y,td=M['can'],M['open'],M['y'],M['trail']; x,z,h,r,sp=(c[k] for k in('x','z','h','r','species')); y0=G.at(x,z); q=cellof(x,z); edge=open_[q]<13
    form=np.select([sp==0,sp==1,sp==2],[np.where(h<6.5,3,np.where((h>15)&~edge|(h>18),0,1)),np.where(h>6.5,2,3),np.where((h>21)&~edge,4,5)],np.where((h>30)&(rng.random(len(x))<.20),8,np.where((h>27)&~edge,6,7))); dead=(rng.random(len(x))<.008)&(x<300)&(h>11)&(h<30)&(edge|(open_[q]<60)); form[dead]=9; D=np.load(OUT/'models.npz'); size=np.concatenate([D['t_size'],[[1.6,2.6]]])
    # R17: against the sky stand firs, narrow spires 4 to 11 m over their neighbours, a few with dead tops, and holes between the round crowns
    ground_=M['y']; crest_=((nd.maximum_filter(ground_,17)-ground_<5)&(ground_-nd.minimum_filter(ground_,27)>13))[q]&(h>9); tops=cKDTree(np.c_[x,z]); r7=np.random.default_rng(17); take=np.zeros(len(x),bool); w_=np.flatnonzero(crest_)
    for a in r7.permutation(w_):
        if not take[tops.query_ball_point((x[a],z[a]),r7.uniform(8,19))].any(): take[a]=True
    s_=np.flatnonzero(take); tall=np.array([(y0[n_]+h[n_]).max() for n_ in tops.query_ball_point(np.c_[x[s_],z[s_]],11)])-y0[s_]; h[s_]=np.clip(tall+r7.uniform(3.5,10,len(s_)),16,46); r[s_]=h[s_]*r7.uniform(.082,.115,len(s_)); sp[s_]=3; form[s_]=np.where(h[s_]>30,6,7); d_=r7.random(len(s_)); form[s_[d_<.10]]=8; s9=s_[(d_>.955)]; form[s9]=9; h[s9]=np.minimum(h[s9]*.8,30); r[s9]=1.6
    near_=nd.zoom(r7.random((203,150)),12,order=1)[:2432,:1792][q]; thin_=crest_&~take&(near_>.70)&(r7.random(len(x))<.45); print('  spires on the edge',len(s_),'dead',len(s9),'holes',int(thin_.sum()),'of',len(w_))
    # brush along the open edge, along the trails, on the terrace of the bare cliff, in the creek meadow and at the root of the breakwater
    lots=M['pol']('asphalt','lawn','gravel'); clear=M['land']&~M['hard']&~M['way']&~nd.binary_dilation(lots,iterations=1)&(td>2.2)&(y>4.1); nearcan=nd.distance_transform_edt(~can)*2; terrace=M['tongue']&(y>2.8); meadow=M['pol']('bushes and tall grass','oasis_grove'); blot=np.zeros_like(can)
    for bx,bz in((-588,702),(-620,738)): j,i=cellof(bx,bz); blot[j-1:j+2,i-1:i+2]=True
    hidden=~M['bare']|terrace; edgeband=clear&hidden&((nearcan<7)&(nearcan>0)|(can&(open_<9))); noisy=lambda s,seed:nd.zoom(np.random.default_rng(seed).random((2432//s+2,1792//s+2)),s,order=1)[:2432,:1792]
    A=scatter(edgeband&(noisy(6,1)>.30)|terrace&(noisy(4,2)>.44)|meadow&(noisy(5,3)>np.where(M['weeds'],.84,.66))&~lots|blot,3.3,rng); B=scatter((clear&hidden&((nearcan<5)&(nearcan>0)|can&(open_<6))&(noisy(5,4)>.2))|(clear&can&(td<7)&(noisy(5,5)>.42))|terrace&(noisy(4,8)>.22)|(meadow&~lots&(noisy(5,6)>np.where(M['weeds'],.68,.35))),2.5,rng); C=scatter(clear&hidden&~can&(nearcan>=5)&(nearcan<40)&(open_>4)&(M['slope']>.28),3.6,rng)
    W=ways(G); eyes=cKDTree(np.array(EYES,float)); free=lambda p,d:eyes.query(p)[0]>d
    # The survey sees crowns, and at the foot of the cliff these hang out over the sand. The root stands in the bank behind it: the trunk leans out and the crown stays.
    f=SH/'a/f/forest.npy'; W_=np.load(f).astype('f4') if f.exists() else np.full(G.h.shape,255.,'f4'); W_=nd.gaussian_filter(W_/max(1.,W_.max()),1.); low_=nd.gaussian_filter(G.h,1.); good=(W_>.5)|(low_>4.2); d_,(jb,ib)=nd.distance_transform_edt(~good,return_indices=True); jj=np.rint(z-Z0).astype(int).clip(0,G.h.shape[0]-1); ii=np.rint(x-X0).astype(int).clip(0,G.h.shape[1]-1); out_=d_[jj,ii]; sand=(out_>0)&(low_[jj,ii]<4.2); r2=np.random.default_rng(5); more=.6+r2.random(len(x))*(.8+.12*np.minimum(h,18)); vx=ib[jj,ii]+X0-x; vz=jb[jj,ii]+Z0-z; l_=np.maximum(np.hypot(vx,vz),.01); go=l_+more; mx,mz=vx/l_*go,vz/l_*go
    off0=sand&(l_>4.5+.28*h); m=sand&~off0; x[m]+=mx[m]; z[m]+=mz[m]; s_=1/np.maximum(.60*h[m],2.); lx0,lz0=c['lx'].copy(),c['lz'].copy(); lx0[m]=lx0[m]*.35-mx[m]*s_; lz0[m]=lz0[m]*.35-mz[m]*s_; q_=np.hypot(lx0,lz0); q_=np.minimum(1,np.where(sp>=2,.10,.28)/np.maximum(q_,1e-6)); c={k:c[k] for k in c}; c['lx'],c['lz']=lx0*q_,lz0*q_; print('  roots taken off the open beach',int(m.sum()),'median metres',round(float(np.median(go[m])),1),'left out, no bank near',int(off0.sum()))
    # the view from the bank to the North Shore stays open: nothing that hangs low stands in it
    for ex,ez,yaw,far_,half in((858,-1427,-1.222,24,.21),): u_,v_=x-ex,z-ez; fw=-np.sin(yaw)*u_-np.cos(yaw)*v_; sd_=np.cos(yaw)*u_-np.sin(yaw)*v_; see_=(fw>.5)&(fw<far_)&((np.abs(sd_)<fw*half+.8)|(np.hypot(u_,v_)<5)); off0|=see_; print('  trees out of the view',int(see_.sum()))
    # the foot of the bank must not become a fence: the smaller of two trunks that now touch goes
    o_=np.argsort(-h); T_=cKDTree(np.c_[x,z]); off0|=m&(paths()[np.rint(z-Z0).astype(int),np.rint(x-X0).astype(int)]<1.6); gone_=off0.copy()
    for a in o_:
        if gone_[a]: continue
        for b in T_.query_ball_point((x[a],z[a]),1.1+.055*h[a]):
            if b!=a and m[b] and not gone_[b] and h[b]<=h[a]: gone_[b]=True
    print('  too close at the foot',int((gone_&~off0).sum())); off0=gone_|thin_; q9=cellof(x,z); b9,m9,s9_=creek_at(x,z); cliff_=M['slide'][q9]&(M['sface']|M['sfan']|M['tongue'])[q9]; wet_=(b9<4.2)|(m9<5)|s9_; off0|=cliff_|wet_|(yard(x,z,-.4)&(np.hypot(x+400.1,z-388)>1.5)); print('  trees gone from the cliff',int(cliff_.sum()),'from the creek',int(wet_.sum()))
    # nor on a gravel path or a car park: the root moves to the grass beside it
    way_=[SH/f'a/f/{n}.npy' for n in('sdA','sdG')]
    if all(f.exists() for f in way_):
        hard_=np.maximum(*(np.asarray(np.load(f,mmap_mode='r'),'f4') for f in way_)); put_=(hard_<-1.1)&(low_>2.3); d_,(jb,ib)=nd.distance_transform_edt(~put_,return_indices=True); jj=np.rint(z-Z0).astype(int).clip(0,hard_.shape[0]-1); ii=np.rint(x-X0).astype(int).clip(0,hard_.shape[1]-1); on_=~off0&(hard_[jj,ii]>-.5); mv=on_&(d_[jj,ii]<7); x[mv]=(ib[jj,ii]+X0)[mv]; z[mv]=(jb[jj,ii]+Z0)[mv]
        T_=cKDTree(np.c_[x,z][~off0]); near_=T_.query(np.c_[x[mv],z[mv]],k=2)[0][:,1]<1.6; w_=np.flatnonzero(mv); off0[w_[near_]]=True; off0|=on_&~mv; print('  trees taken off the paths',int(mv.sum()),'left out',int(near_.sum()+(on_&~mv).sum()))
    # no trunk stands on the built stairs
    q=stairs()
    for _ in range(3 if len(q) else 0):
        d,i=cKDTree(q[:,:2]).query(np.c_[x,z]); need=q[i,2]+.45+.030*h; near=np.flatnonzero(d<need); away=np.c_[x,z][near]-q[i[near],:2]; along=q[np.minimum(i[near]+1,len(q)-1),:2]-q[np.maximum(i[near]-1,0),:2]; side=np.c_[-along[:,1],along[:,0]]/np.maximum(np.hypot(*along.T),.01)[:,None]; side*=np.where((side*away).sum(1)<0,-1,1)[:,None]; x[near]+=side[:,0]*(need[near]-d[near]+.05); z[near]+=side[:,1]*(need[near]-d[near]+.05); print('  trunks moved off the stairs',len(near))
    d,i=cKDTree(q[:,:2]).query(np.c_[x,z]) if len(q) else (np.full(len(x),9.),np.zeros(len(x),int)); off=d<(q[i,2] if len(q) else 0)+.35+.022*h; print('  trees left out between ramps',int(off.sum()))      # several ramps side by side leave no room
    # nor in the elbow of a landing, where it would stand in the middle of the view down the next flight
    if len(q):
        n0_=int(off.sum()); TQ=cKDTree(q[:,:2])
        for k_ in np.flatnonzero((d-q[i,2]<2.2)&(h>5)&~off):
            v_=q[TQ.query_ball_point([x[k_],z[k_]],4.2),:2]-[x[k_],z[k_]]; w_=np.sort(np.arctan2(v_[:,1],v_[:,0]))
            if len(w_)>2 and max(np.diff(w_).max(),w_[0]+2*np.pi-w_[-1])<3.3: off[k_]=True
        print('  trees left out in an elbow of the stairs',int(off.sum())-n0_)
    # and none leans across them: beside a stair a trunk grows upright or away from it
    if len(q):
        to_=q[i,:2]-np.c_[x,z]; to_/=np.maximum(np.hypot(*to_.T),.01)[:,None]; lx_,lz_=c['lx'],c['lz']; much=np.maximum(0,lx_*to_[:,0]+lz_*to_[:,1])*(d<7); c['lx'],c['lz']=lx_-much*to_[:,0],lz_-much*to_[:,1]; print('  trunks set upright by the stairs',int((much>.03).sum()))
    keep=((form!=3)|free(np.c_[x,z],7))&~off&~off0; x,z,h,r,sp,form=(a[keep] for a in(x,z,h,r,sp,form)); c={k:c[k][keep] if k in('lx','lz') else c[k] for k in c}; T=cKDTree(np.c_[x,z]); A=A[(T.query(A)[0]>1.3)&free(A,6)]; B=B[(T.query(B)[0]>.9)&free(B,5)]; C=C[free(C,5)]; # single bushes on the rest of the bare cliff, never on the face
    lone_=np.argwhere(M['slide']&~M['tongue']&~nd.binary_dilation(M['sface'],iterations=1)&(y>8)&(y<27)); r9=np.random.default_rng(5); r9.shuffle(lone_); L_=[]
    for j_,i_ in lone_:
        p_=np.array([i_*2+X0+1.,j_*2+Z0+1.])
        if len(L_)<8 and all(np.hypot(*(p_-b_))>13 for b_ in L_): L_.append(p_)
    # the creek: nothing higher than half a metre on its banks, nothing over 1.2 m in the view up to the bridge
    calm=lambda p,far:(lambda a:(a[0]>far)&(a[1]>5))(creek_at(p[:,0],p[:,1])) if len(p) else np.zeros(0,bool); A=A[calm(A,4.5)&~M['upview'][cellof(*A.T)]]; B=B[calm(B,4)]; C=C[calm(C,4)]; A=np.concatenate([A]+[b_[None] for b_ in L_]); print('  bushes alone on the cliff',len(L_))
    weed_=lambda p:M['weeds'][cellof(*p.T)]&meadow[cellof(*p.T)]; ah=rng.uniform(1.9,4.6,len(A))*np.where(M['slide'][cellof(*A.T)],.40,1)*np.where(weed_(A),.42,1)*np.where(blot[cellof(*A.T)],.5,1); bh=rng.uniform(.8,1.75,len(B))*np.where(M['slide'][cellof(*B.T)]|weed_(B),.70,1)*np.where(M['upview'][cellof(*B.T)],.62,1); ch=rng.uniform(.9,2.3,len(C))
    X=np.r_[x,A[:,0],B[:,0],C[:,0]]; Z=np.r_[z,A[:,1],B[:,1],C[:,1]]; Hh=np.r_[h,ah,bh,ch]; R=np.r_[r,ah*rng.uniform(.55,.8,len(A)),bh*rng.uniform(1.3,2.,len(B)),ch*rng.uniform(1.1,1.7,len(C))]; F=np.r_[form,np.full(len(A),3),np.full(len(B)+len(C),HEAP)]; lx=np.r_[c['lx'],np.zeros(len(X)-len(x))]; lz=np.r_[c['lz'],np.zeros(len(X)-len(x))]; Y=G.at(X,Z)
    # no bush grows through a bench, a table, a hut or the anchor: it stays off by its own width
    q_=blocks(); small_=np.flatnonzero((F==3)|(F==HEAP)); d_=np.min([cKDTree(q_[q_[:,2].round(1)==v][:,:2]).query(np.c_[X[small_],Z[small_]],distance_upper_bound=16)[0]-v for v in np.unique(q_[:,2].round(1))],0) if len(q_) else np.full(len(small_),9.); hit_=d_<R[small_]*.95; keep_=np.ones(len(X),bool); keep_[small_[hit_]]=False; tree_=(np.arange(len(X))<len(x))[keep_]; X,Z,Hh,R,F,lx,lz,Y=(a[keep_] for a in(X,Z,Hh,R,F,lx,lz,Y)); print('  bushes taken off built things',int(hit_.sum()))
    # a crown is wider than its model by at most 1.7, never needle thin; slopes put the lower side of a bush in the air, so sink it a little
    sy=Hh/size[F,0]; sx=np.clip(R*1.08/size[F,1],sy*.62,sy*1.45); R=sx*size[F,1]; sl=M['slope'][cellof(X,Z)]
    # a bush never reaches over the trail: it stays smaller there
    small=(F==3)|(F==HEAP); room=np.maximum(M['trail'][cellof(X,Z)]-1.3,.8); k=np.where(small,np.minimum(1,room/R),1); R=R*k; Hh=Hh*np.maximum(k,.6); ok=~(~free(np.c_[X,Z],2.5)&tree_); X,Z,Hh,R,F,lx,lz,Y,sl=(a[ok] for a in(X,Z,Hh,R,F,lx,lz,Y,sl))
    Y=Y-np.where(F==HEAP,.12+.5*sl*np.minimum(R,1.5),np.where(F==3,.10+.3*sl,.06+sl*np.clip(.030*Hh,.25,1.2))); print('trees',len(x),'bushes',len(A),'brush',len(B),'+',len(C),{FORMS[k]:int((F==k).sum()) for k in range(len(FORMS))})
    # the whole foot of a trunk is in the ground, also on the lower side of a bank and of a path cut into it
    rt=np.array([RAD.get(int(f),0) for f in F])*Hh; t_=np.flatnonzero(rt>0); a_=np.arange(8)*np.pi/4; ring=np.min([G.at(X[t_]+(1.35*rt[t_]+.06)*np.cos(b_),Z[t_]+(1.35*rt[t_]+.06)*np.sin(b_)) for b_ in a_],0)-.09; deep_=np.maximum(0,Y[t_]-ring); Y[t_]-=np.minimum(deep_,1.4); print('  trunks set deeper',int((deep_>.03).sum()),'median',round(float(np.median(deep_[deep_>.03])),2),'most',round(float(deep_.max()),2))
    i,j=np.floor(X/TILE).astype(int),np.floor(Z/TILE).astype(int); code=lambda a:sum(((a>>b)&1)<<(2*b) for b in range(5)); mu,mv=((X-i*TILE)//4).astype(int),((Z-j*TILE)//4).astype(int); o=np.lexsort((code(mu)|code(mv)<<1,i,j)); X,Z,Y,Hh,R,F,lx,lz,i,j=(a[o] for a in(X,Z,Y,Hh,R,F,lx,lz,i,j)); n=len(X); key=np.c_[i,j]; first=np.flatnonzero(np.r_[True,(np.diff(key,axis=0)!=0).any(1)]); cnt=np.diff(np.r_[first,n])
    # leaves and twigs of a crown end above the heads of those who walk below it
    clear=np.zeros(n); big=np.flatnonzero((F!=3)&(F!=HEAP)); WT=cKDTree(W[:,:2])
    # and where a crown hangs out over the sand
    sj,si=np.nonzero((open_<=0)&M['land']&(y>1)&(nd.distance_transform_edt(open_>0)<=5)); S_=np.c_[si*2+X0+1.,sj*2+Z0+1.]; S_=np.c_[S_,G.at(S_[:,0],S_[:,1]),np.full(len(S_),.3)]; W=np.concatenate([W,S_]); WT=cKDTree(W[:,:2])
    for a,near in zip(big,WT.query_ball_point(np.c_[X[big],Z[big]],R[big]*1.15+4.2,workers=4)):
        if near:
            w=W[near]; d=np.hypot(w[:,0]-X[a],w[:,1]-Z[a]); w=w[d<R[a]*1.15+w[:,3]]
            if len(w): clear[a]=min((w[:,2]+2.55).max()-Y[a],Hh[a]*.62)
    # a maple that forks low would put a bough across the way: there stands one with a stem
    lowfork=np.flatnonzero((F==1)&(clear>.17*Hh)); d,_=cKDTree(ways(G)[:,:2]).query(np.c_[X[lowfork],Z[lowfork]]); lowfork=lowfork[d<R[lowfork]+1.5]; low_=lowfork[Hh[lowfork]<13]; F[lowfork]=0; F[low_]=2; Hh[low_]=np.clip(Hh[low_]*1.5,8.5,14); R[low_]=np.maximum(R[low_]*.8,Hh[low_]*.21)      # a tall model made small would be a bonsai
    print('  low maples changed for tall ones by the ways',len(lowfork))
    # inside the closed wood the lower branches are dead and gone, also above the higher ground beside the trunk
    deep=big[(open_[cellof(X[big],Z[big])]>9)&(M['trail'][cellof(X[big],Z[big])]<90)]; clear[deep]=np.maximum(clear[deep],np.minimum(2.3+.55*M['slope'][cellof(X[deep],Z[deep])]*R[deep],Hh[deep]*.40))
    clear=np.clip(clear,0,25.5); print('  crowns cut free over ways',int((clear>0).sum()),'median',round(float(np.median(clear[clear>0])),1))
    home=(X,Y,Z,Hh,R,F,lx,lz,clear)      # what stands on the map; the rest is only looked at
    e_=east(G,size); m_=len(e_[0]); X,Z,Hh,R,F,Y=(np.r_[a,b.astype(a.dtype)] for a,b in zip((X,Z,Hh,R,F,Y),e_)); lx,lz=(np.r_[a,rng.normal(0,.03,m_)] for a in(lx,lz)); clear=np.r_[clear,np.where((e_[4]<9)&(e_[4]!=3),e_[2]*np.where(e_[1]-east_shift(e_[0]-EAST,e_[1])<-1138,.16,.24),0)]
    i,j=np.floor(X/TILE).astype(int),np.floor(Z/TILE).astype(int); mu,mv=((X-i*TILE)//4).astype(int),((Z-j*TILE)//4).astype(int); o=np.lexsort((code(mu)|code(mv)<<1,i,j)); X,Z,Y,Hh,R,F,lx,lz,clear,i,j=(a[o] for a in(X,Z,Y,Hh,R,F,lx,lz,clear,i,j)); n=len(X); key=np.c_[i,j]; first=np.flatnonzero(np.r_[True,(np.diff(key,axis=0)!=0).any(1)]); cnt=np.diff(np.r_[first,n])
    lean=np.hypot(lx,lz); la=np.round(np.arctan2(lz,lx)/(2*np.pi)*16).astype(int)%16; lm=np.round(np.clip(lean/.45,0,1)*15).astype(int); u8=lambda v:np.round(np.clip(v,0,255)).astype('u1'); rr=np.random.default_rng(9)
    head=struct.pack('<4I',0x32544853,n,len(first),13)+b''.join(struct.pack('<hhII',key[f,0],key[f,1],f,c_) for f,c_ in zip(first,cnt)); ux=np.round((X-i*TILE)/.002).clip(0,65535).astype('<u2'); uz=np.round((Z-j*TILE)/.002).clip(0,65535).astype('<u2'); uy=np.round(Y/.005).astype('<i2')
    body=plane(ux)+plane(uz)+plane(uy,True)+u8(Hh/.25).tobytes()+u8(R/.1).tobytes()+F.astype('u1').tobytes()+rr.integers(0,256,n).astype('u1').tobytes()+u8(rr.normal(128,42,n)).tobytes()+(la|lm<<4).astype('u1').tobytes()+u8(clear*10).tobytes()
    np.savez(OUT/'rows.npz',x=X,y=Y,z=Z,h=Hh,r=R,form=F,lx=lx,lz=lz,clear=clear,head=np.frombuffer(head+body,'u1'))
    X,Y,Z,Hh,R,F,lx,lz,clear=home; sheet(G,M,X,Z,Hh,F,R); flora(G,M); old(G,c); walk(M,X,Y,Z,Hh,F)
    t_=(F<HEAP)&((F!=3)|(Hh>3)); blockers(X[t_],Y[t_],Z[t_],Hh[t_],R[t_],np.array([0,0,1,0,2,2,3,3,3,3,0])[F[t_]],lx[t_],lz[t_],clear[t_],F[t_]==9)
def sheet(G,M,X,Z,Hh,F,R):
    """The dark inside of the wood: an 8 m grid at .72 of the canopy, falling to the ground at every edge, crowns as humps."""
    chm=np.zeros((2432,1792)); q=cellof(X,Z); np.maximum.at(chm,q,np.where(F<HEAP,Hh,0)); chm=nd.maximum_filter(chm,3); full=nd.uniform_filter(M['can'].astype(float),5); H=nd.gaussian_filter(chm,2.2)*.80; H=np.minimum(H,nd.gaussian_filter(nd.minimum_filter(np.where(M['can'],H,0),5),1.5)); y=M['y']; S=4; m=lambda a:a.reshape(2432//S,S,1792//S,S).mean((1,3)); top=m(H); yy=m(y); use=(m(M['can'].astype(float))>.55)&(top>2.5); use&=nd.binary_opening(use,iterations=1)|(top>6); use&=~(M['trail'].reshape(2432//S,S,1792//S,S).min((1,3))<3); use&=~nd.binary_dilation(m((M['bare']&~M['can']).astype(float))>.1)      # a trail keeps its tunnel through the wood, a bare slope its face
    ys,xs=np.nonzero(nd.binary_dilation(use,np.ones((3,3)))); idx=np.full(use.shape,-1); idx[ys,xs]=np.arange(len(ys)); h=np.where(use,top,-1.2)[ys,xs]; x=xs*8+X0+4.; z=ys*8+Z0+4.; Y=np.where(use,yy,nd.minimum_filter(y.reshape(2432//S,S,1792//S,S).min((1,3)),3))[ys,xs]+h; a,b,c_,d=idx[:-1,:-1],idx[:-1,1:],idx[1:,:-1],idx[1:,1:]; ok=(a>=0)&(b>=0)&(c_>=0)&(d>=0)&(use[:-1,:-1]|use[:-1,1:]|use[1:,:-1]|use[1:,1:]); f=np.stack([a[ok],c_[ok],b[ok],b[ok],c_[ok],d[ok]],1).reshape(-1,3)
    used=np.unique(f); re=np.full(len(x),-1); re[used]=np.arange(len(used)); f=re[f]; V=np.c_[xs[used],ys[used]].astype('<u2'); hy=np.round(Y[used]/.05).astype('<i2'); lum=np.clip(top[ys,xs][used]/30,0,1); head=struct.pack('<4I4f',0x31435853,len(used),f.size,0,X0+4.,Z0+4.,8.,.05); pack(DST/'canopy.bin',head+plane(V[:,0],True)+plane(V[:,1],True)+plane(hy,True)+np.round(lum*255).astype('u1').tobytes()+plane(f.reshape(-1).astype('<u4'),True)); print('  canopy',len(used),'points',len(f),'triangles')
def soil_():
    """Where the ground says forest floor, on the 2 m grid: also on the plateau above the strip."""
    f=SH/'a/f/forest.npy'
    if not f.exists(): return np.zeros((2432,1792),bool)
    return np.asarray(np.load(f,mmap_mode='r')[:4864,:3584],'f4').reshape(2432,2,1792,2).min((1,3))>200
def flora(G,M):
    can,open_,y,td=M['can'],M['open'],M['y'],M['trail']; lots=M['pol']('asphalt','lawn','gravel'); base=M['land']&~M['hard']&~M['way']; rng=np.random.default_rng(3); no=lambda s,seed:nd.zoom(np.random.default_rng(seed).random((2432//s+2,1792//s+2)),s,order=1)[:2432,:1792]; K=np.zeros_like(can,'u1'); inner=nd.distance_transform_edt(can)*2; outer=nd.distance_transform_edt(~can)*2; a=no(6,11); b=no(9,12)
    base|=can&~M['hard']&~M['way']&~lots&~M['sea']&(nd.distance_transform_edt(~M['land'])*2<=60); wood=base&can&(y>3.9)&~M['bare'];      # the wood goes on a little behind the strip
    K[wood]=1; K[wood&((a>.70)|(td<5)&(a>.38))]=2; K[wood&(y<10)&(a>.52)]=2; K[wood&((inner<5)|(open_<10))&(b>.45)]=3; K[wood&((inner<5)|(open_<10))&(b<=.45)]=2; high=~base&~M['hard']&~M['way']&~lots&~M['sea']&(y>30)&(nd.distance_transform_edt(~M['land'])*2<=110)&soil_(); K[high]=np.where(a[high]>.62,3,np.where(b[high]>.5,2,1)); base|=high; gap=base&~can&(outer<16)&(y>4.3)&~M['bare']&~lots&((M['slope']>.16)|(outer<5)); K[gap]=np.where(b[gap]>.55,2,3); K[M['tongue']&(y>2.8)]=16
    K[M['pol']('bushes and tall grass')&base]=6; K[(K==6)&M['weeds']]=18; K[M['weeds']&(M['bank']<4)&~M['hard']&(y>.9)&~lots]=17; K[(K==17)&(.6*no(3,51)+.4*no(7,52)<.45)]=0; K[(K==18)&(.5*no(4,53)+.5*no(9,54)<.40)]=0; K[M['weeds']&(M['brook']<2.3)]=0; K[M['pol']('dune_grass')&(y>1.7)]=4; K[M['pol']('marsh','swale','reeds_river','reeds_oasis_south','reeds_strip')]=5; K[M['pol']('oasis_grove')&base]=2; K[M['pol']('sand_court')]=0
    ring=nd.binary_dilation(lots,iterations=1)&~nd.binary_erosion(M['pol']('asphalt','gravel'),iterations=1)&~nd.binary_erosion(M['pol']('lawn'),iterations=1); K[ring&(K==0)&M['land']&(y>3.6)&~M['hard']&~nd.binary_erosion(M['pol']('asphalt'),iterations=1)]=7; K[M['pol']('asphalt','gravel')&(K!=7)]=0; # whatever a calls wood floor and is still empty: the open banks at the foot and the edges behind the sand
    f=SH/'a/f/forest.npy'
    if f.exists(): w=np.load(f,mmap_mode='r'); w=np.asarray(w[:4864,:3584],'f4'); w/=max(1.,w.max()); w=w.reshape(2432,2,1792,2).min((1,3)); K[(K==0)&base&(w>.45)&~lots&~M['bare']&(y>2.6)]=8
    mid=G.at(M['xx'],M['zz'],paths()); K[(mid<3.2)&((K==2)|(K==3))]=1; K[(mid<2.3)|M['hard']]=0; K[(K==1)&(mid>5.5)&(M['slope']<.8)]=9; far=cKDTree(np.array(EYES,float)).query(np.c_[M['xx'].ravel(),M['zz'].ravel()],distance_upper_bound=7)[0].reshape(K.shape); K[far<2.4]=0; K[(far<5)&np.isin(K,(4,5,6,7,8))]=0; K[(far<7)&np.isin(K,(2,3,5,6,8))]=1; K[(far<4)&(K==9)]=1
    K[((K==1)|(K==9))&(M['slope']>.42)&(mid>4.2)]=11      # steep banks: sword fern beside sword fern, little bare soil
    flat=(K==8)&(M['xx']>1250)&(M['slope']<.2)&(y<7); q=no(4,21); K[flat]=np.where(no(5,23)[flat]>.84,8,np.where(q[flat]>.60,10,0))      # Spanish Banks: patches of grass under the rows of trees, a bush here and there
    # beside every way through the wood: sword ferns and brambles up to the edge, thin places in between. The page keeps the way itself free (ways.bin)
    C=courses(); p=C[np.r_[True,np.hypot(*np.diff(C[:,:2],axis=0).T)>.3]]; ux=np.round((p[:,0]-X0)/.06).astype('<u2'); uz=np.round((p[:,1]-Z0)/.06).astype('<u2'); pack(DST/'ways.bin',struct.pack('<2I3f',0x31574653,len(p),X0,Z0,.06)+plane(ux,True)+plane(uz,True)+np.round(p[:,2]/.02).clip(0,255).astype('u1').tobytes())
    d_,i_=cKDTree(C[:,:2]).query(np.c_[M['xx'].ravel(),M['zz'].ravel()],distance_upper_bound=14); d_=np.where(np.isfinite(d_),d_-C[np.minimum(i_,len(C)-1),2],99.).reshape(K.shape); green=base&(can|(outer<6))&(y>3.2)&~M['bare']&~lots&((K>0)|(d_<2.5))&~np.isin(K,(4,5,6,7,10)); beside=green&(d_<6.5); K[beside]=np.where(no(5,31)>.62,13,12)[beside]; print('  ways',len(p),'beside them m2',int(beside.sum()*4))
    K[(far<2.4)&~beside]=0; K[(far<5)&beside]=12
    b_=blocks(); near=np.full(K.shape,9.)
    for r in np.unique(b_[:,2].round(1)): q=b_[b_[:,2].round(1)==r]; near=np.minimum(near,cKDTree(q[:,:2]).query(np.c_[M['xx'].ravel(),M['zz'].ravel()],distance_upper_bound=12)[0].reshape(K.shape)-r)
    K[(near<2)&np.isin(K,(2,3))]=1; K[near<0]=0
    # tufts between the blocks of the breakwater, thick for 45 m from the land, then one every 5 to 8 m
    q=np.array(json.loads((ED/'beach/west/beach.json').read_text('utf-8'))['breakwater']['centreline'],float); s_=np.r_[0,np.cumsum(np.hypot(*np.diff(q,axis=0).T))]; t_=np.arange(0,330,1.); q=np.c_[np.interp(t_,s_,q[:,0]),np.interp(t_,s_,q[:,1])]; d_,i_=cKDTree(q).query(np.c_[M['xx'].ravel(),M['zz'].ravel()],distance_upper_bound=5); d_=d_.reshape(K.shape); i_=i_.reshape(K.shape); wall_=np.isfinite(d_)&(K==0)&(y>.9); K[wall_]=np.where(i_[wall_]<45,14,15)
    # nothing grows on asphalt and gravel, and no tufts stand in mown grass
    most=lambda n:np.asarray(np.load(SH/f'a/f/{n}.npy',mmap_mode='r')[:4864,:3584],'f4').reshape(2432,2,1792,2).max((1,3))
    if (SH/'a/f/sdA.npy').exists(): K[(most('sdA')>-.5)|(most('sdG')>-.5)]=0; K[(most('sd5')>.3)&np.isin(K,(7,8,10))]=0
    K[yard(M['xx'],M['zz'],.6)]=0
    js,is_=np.nonzero(K); j0,j1,i0,i1=js.min()//2*2,js.max()+1,is_.min()//2*2,is_.max()+1; j1+=(j1-j0)%2; i1+=(i1-i0)%2; K=K[j0:j1,i0:i1]; print('  flora m2',{FLORA[k]:int((K==k).sum()*4) for k in FLORA},K.shape); pack(DST/'flora.bin',struct.pack('<4I4f',0x31464853,K.shape[1],K.shape[0],2,X0+2.*i0,Z0+2.*j0,2.,4.)+K.tobytes()); np.savez(OUT/'flora.npz',K=K,x0=X0+2.*i0,z0=Z0+2.*j0)
def old(G,c):
    """Plants the page already has on the strip: firs that this package replaces and garden plants go, the rest stands on the new ground."""
    man=json.loads((P/'trees/cells/index.json').read_text('utf-8')); names=[m['name'] for m in man['models']]; kinds=[m['kind'] for m in man['models']]; ids=[];ys=[]; count={}; rim=nd.distance_transform_edt(~G.ins)<=14; rim&=np.pad(np.kron(c['can'],np.ones((2,2),bool)),((0,rim.shape[0]-4864),(0,rim.shape[1]-3584)),mode='edge'); rim|=G.ins; species=('periwinkle','broadleaf')
    for f in ['trunks']+[q['name'] for q in man['cells']]:
        p=P/f'trees/cells/{f}.bin'
        if f!='trunks':
            q=next(a for a in man['cells'] if a['name']==f)
            if q['x0']>2600 or q['z1']<-1536 or not rim[max(0,int(q['z0']-Z0)):max(0,int(q['z1']-Z0)+1),max(0,int(q['x0']-X0)):max(0,int(q['x1']-X0)+1)].any(): continue
        b=np.frombuffer(gzip.decompress(p.read_bytes()),'u1').reshape(35,-1); t=b[4]&127; r=b[5:17].T.copy().view('<f4'); w=np.cumsum((b[:4].astype('u4')*np.array([1,256,65536,1<<24],'u4')[:,None]).sum(0).astype('i4')); ii=np.rint(r[:,0]-X0).astype(int); jj=np.rint(r[:,2]-Z0).astype(int); inside=(ii>=0)&(jj>=0)&(ii<G.ins.shape[1])&(jj<G.ins.shape[0]); on=np.zeros(len(t),bool); on[inside]=G.ins[jj[inside],ii[inside]]; woody=np.zeros(len(t),bool); woody[inside]=rim[jj[inside],ii[inside]]; ny=G.at(r[:,0],r[:,2])
        if f=='trunks': hide=np.isin(w,c['replaced']); seat=on&~hide&(t!=127)&(np.abs(ny-r[:,1])>.04)
        else: garden=np.array([any(w_ in names[k] for w_ in species) for k in range(len(names))]+[False]*(128-len(names)))[t]; hide=woody&garden; seat=on&~garden&(np.abs(ny-r[:,1])>.04)
        for k in np.unique(t[hide]): count[('hide',names[k] if k<len(names) else 'oak')]=count.get(('hide',names[k] if k<len(names) else 'oak'),0)+int((t[hide]==k).sum())
        for k in np.unique(t[seat]): count[('seat',names[k] if k<len(names) else 'oak')]=count.get(('seat',names[k] if k<len(names) else 'oak'),0)+int((t[seat]==k).sum())
        ids+=[w[hide],w[seat]]; ys+=[np.full(hide.sum(),np.nan),ny[seat]]
    ids=np.concatenate(ids); ys=np.concatenate(ys); o=np.argsort(ids); ids,ys=ids[o],ys[o]; v=np.where(np.isfinite(ys),np.round(np.nan_to_num(ys)/.005),-32768).astype('<i2'); print('  old',count); pack(DST/'old.bin',struct.pack('<4I',0x314f4853,len(ids),0,0)+plane(ids.astype('<u4'),True)+plane(v))
def walk(M,X,Y,Z,Hh,F):
    D=np.load(OUT/'models.npz'); rt=np.array([RAD.get(int(f),0) for f in F])*Hh; q=cellof(X,Z); m=(rt>.1)&((M['trail'][q]<8)|(M['open'][q]<8)); codec.write_walk(str(DST/'walk.bin'),[dict(type=0,floor=0,a=(float(x),float(y),float(z)),b=(float(x),float(y+3),float(z)),r=float(min(r_,1.2)),h=3.) for x,y,z,r_ in zip(X[m],Y[m],Z[m],rt[m])]); print('  trunks to walk round',int(m.sum()),(DST/'walk.bin').stat().st_size)
def light():
    q=np.load(OUT/'rows.npz'); X,Y,Z,Hh,R,F=(q[k].astype('f8') for k in('x','y','z','h','r','form')); n=len(X); PT=[];NN=[]
    for f in(.3,.62,.92):
        for a in range(4): an=a*np.pi/2+.7; w=.80*(1. if f<.9 else .35); PT.append(np.c_[X+q['lx']*f*Hh+np.cos(an)*R*w,Y+f*Hh,Z+q['lz']*f*Hh+np.sin(an)*R*w]); NN.append(np.broadcast_to([math.cos(an)*.55,.83,math.sin(an)*.55],(n,3)))
    # what comes up from sand, ground and lower leaves
    for f in(.3,.62,.92):
        for a in range(2): an=a*np.pi+.2; w=.6 if f<.9 else .3; PT.append(np.c_[X+q['lx']*f*Hh+np.cos(an)*R*w,Y+f*Hh-.05*Hh,Z+q['lz']*f*Hh+np.sin(an)*R*w]); NN.append(np.broadcast_to([math.cos(an)*.4,-.92,math.sin(an)*.4],(n,3)))
    fl=np.load(OUT/'flora.npz'); K=fl['K']; B=(K.reshape(K.shape[0]//2,2,K.shape[1]//2,2)>0).any((1,3)); j,i=np.nonzero(B); G=Ground(); gx,gz=float(fl['x0'])+4*i+2,float(fl['z0'])+4*j+2; PT.append(np.c_[gx,G.at(gx,gz)+.55,gz]); NN.append(np.broadcast_to([0,1.,0],(len(gx),3))); m_=len(PT[-1]); p=np.concatenate(PT).astype('f4'); nn=np.concatenate(NN).astype('f4'); np.savez(OUT/'points.npz',p=p,n=nn); print('light points',len(p),flush=True); t=time.time()
    # `export.py rows keep`: things moved by a hand's breadth, the last trace still holds
    if not ('keep' in sys.argv and (OUT/'light.npz').exists() and len(np.load(OUT/'light.npz')['light'])==len(p)): subprocess.run([sys.executable,str(HERE.parent/'ground/trace.py'),str(OUT/'points.npz'),str(OUT/'light.npz'),'--sun'],check=True)
    q_=np.load(OUT/'light.npz'); L=q_['light']; U=q_['sun'][:12*n].reshape(3,4,n,3).astype(float).mean(1); print(f'traced {time.time()-t:.0f}s'); T=L[:12*n].reshape(3,4,n,10).astype(float); D_=L[12*n:18*n].reshape(3,2,n,10).astype(float); s_=T[...,0].mean(1); T=np.sqrt(.7*(T**2).mean(1)+.6*(D_**2).mean(1)).clip(0,255); T[...,0]=s_; T=np.round(T).astype('u1'); g=L[18*n:]; T=np.concatenate([T,np.round(U).astype('u1')],2)
    # a crown that stands inside a stand-in of the old wood would come out black: never far below its neighbours
    nb=cKDTree(np.c_[X,Z]).query(np.c_[X,Z],k=14,workers=4)[1]; lift=np.array([.80]*10+[.72]*3)
    for a in range(3):
        old_=T[a].copy()
        for k in range(13): T[a,:,k]=np.maximum(old_[:,k],np.round(lift[k]*np.percentile(old_[nb,k],60,axis=1))).astype('u1')
    pack(DST/'trees.bin',q['head'].tobytes()+b''.join(T[a,:,k].tobytes() for k in range(13) for a in range(3)))
    grid=np.zeros((10,)+B.shape,'u1'); near=nd.distance_transform_edt(~B,return_distances=False,return_indices=True); w=nd.binary_dilation(B,np.ones((3,3)))
    for k in range(10): a=np.zeros(B.shape,'u1'); a[B]=g[:,k]; a=a[tuple(near)]; grid[k]=np.where(w,a,0)
    pack(DST/'light.bin',struct.pack('<4I4f',0x314c4853,B.shape[1],B.shape[0],10,float(fl['x0']),float(fl['z0']),4.,0.)+grid.tobytes()); print('  sky of trees low/mid/top',[int(np.median(T[a,:,0])) for a in range(3)],'ground',int(np.median(g[:,0])),'sun share of trees',[[round(float(U[a,:,k].mean()/255),2) for a in range(3)] for k in range(3)])
def textures():
    from PIL import Image
    a=Image.open(OUT/'leaves.png'); c=Image.open(OUT/'cards.png'); n=Image.open(OUT/'cards-n.png'); DST.mkdir(parents=True,exist_ok=True)
    for im,name,sizes,kw in((a,'leaves',(2048,1024),dict(quality=84,alpha_quality=90,exact=True,method=6)),(c,'cards',(2048,1024),dict(quality=88,alpha_quality=95,exact=True,method=6)),(n,'cards-n',(1024,512),dict(quality=88,method=6))):
        for s,suffix in zip(sizes,('','-s')): k=im.resize((s,s*im.height//im.width),Image.LANCZOS) if s!=im.width else im; f=DST/f'{name}{suffix}.webp'; k.save(f,**kw); print(' ',f.name,k.size,f.stat().st_size)
    return dict(leaves=['woods/leaves.webp','woods/leaves-s.webp'],cards=['woods/cards.webp','woods/cards-s.webp'],normals=['woods/cards-n.webp','woods/cards-n-s.webp'])
def main(want):
    t=time.time(); every=not want; M=DST/'manifest.json'; DST.mkdir(exist_ok=True)
    for f in PUBLIC.glob('*'):
        if not (DST/f.name).exists(): shutil.copy2(f,DST/f.name)
    m=json.loads(M.read_text()) if M.exists() else {}
    if every or 'models' in want: m['models']=models()
    if every or 'textures' in want: m['textures']=textures()
    if every or 'rows' in want: rows()
    if every or 'rows' in want or 'light' in want: light()
    gi=json.loads((P/'finishes/gi.json').read_text())
    m.update(version=1,name='Cliff woods',forms=FORMS,trees=['woods/trees.bin'],canopies=['woods/canopy.bin'],flora=[dict(grid='woods/flora.bin',light='woods/light.bin',ways='woods/ways.bin')],old=['woods/old.bin'],walk='woods/walk.bin',nightRange=gi.get('nightRange',1),credits=['jolcham_oak_bark_01, fir_tree_01 (Poly Haven, CC0)'])
    m.setdefault('kinds',{}); m['kinds']={ # per 2 m cell: [plant, how many, smallest, largest scale, lies along the slope, colour: below 0 greener than its picture]
        '1':[['fern',1.45,.7,1.3],['fern_b',.85,.6,1.2],['salal',.40,.45,1.],['salmonberry',.09,.6,1.]],'2':[['salmonberry',.95,.7,1.3],['thimbleberry',.44,.7,1.15],['fern',.60,.7,1.15]],'3':[['blackberry',.88,.7,1.25],['salal',.66,.7,1.35],['salmonberry',.18,.7,1.1],['fern',.16,.6,1.]],
        '4':[['dune_grass',1.7,.6,1.15],['dune_grass',.9,.6,1.15,0,4],['dune_grass_b',1.6,.6,1.2]],'5':[['reed',2.9,.75,1.45],['reed',1.5,.70,1.35,0,3],['thatch',.9,.7,1.2,0,3],['sedge',2.4,.45,1.1],['dune_grass',.8,.5,1.1]],'6':[['sedge',1.8,.7,1.3],['dune_grass_b',1.,.8,1.3],['thimbleberry',.30,.7,1.2],['blackberry',.20,.6,1.]],'7':[['dune_grass_b',1.3,.25,.52],['dune_grass',1.7,.25,.50,0,4]],
        '8':[['sedge',2.8,.45,1.],['dune_grass_b',1.9,.5,1.],['fern',.70,.6,1.05],['blackberry',.80,.55,1.05],['thimbleberry',.34,.55,.95],['salal',.55,.6,1.]]}
    m['kinds']['10']=[['sedge',1.6,.14,.30],['dune_grass_b',4.0,.18,.38],['dune_grass',3.2,.18,.38,0,4]]
    m['kinds']['11']=[['fern',2.1,.65,1.25],['fern_b',1.3,.55,1.1],['salal',.62,.45,1.05],['salmonberry',.12,.6,1.]]
    # tone 2: brown leaves. A dead limb every seven metres or so
    floor_=[['litter',.55,.7,1.3,0,2],['branch',.055,.7,1.35,'along the slope']]
    m['kinds']['12']=[['fern',2.4,.75,1.5],['fern_b',1.3,.7,1.35],['blackberry',.50,.5,.95],['salal',.60,.5,1.],['salmonberry',.10,.6,1.],['litter',1.7,.8,1.5,0,2],['branch',.10,.7,1.35,'along the slope']]
    m['kinds']['13']=[['blackberry',1.45,.6,1.15],['salal',.80,.55,1.1],['salmonberry',.42,.65,1.1],['fern',1.0,.8,1.35],['litter',1.2,.8,1.5,0,2],['branch',.06,.7,1.35,'along the slope']]
    m['kinds']['14']=[['sedge',.9,.35,.75,0,-.5],['dune_grass',.30,.9,1.5,0,4],['salal',.12,.7,1.2],['dune_grass_b',.25,.8,1.4]]
    m['kinds']['15']=[['dune_grass',.05,1.,1.6,0,4],['dune_grass_b',.05,.9,1.5],['salal',.012,.8,1.3]]
    m['kinds']['16']=[['sedge',2.2,.5,1.1],['dune_grass_b',1.3,.6,1.2],['dune_grass',1.6,.6,1.2,0,4],['blackberry',.38,.35,.95],['salal',.45,.45,1.2],['thimbleberry',.22,.5,1.1],['fern',.18,.5,.9]]
    m['kinds']['17']=[['sedge',4.4,.35,.66],['dune_grass_b',1.7,.40,.75],['dune_grass',3.4,.40,.78,0,4],['salal',.20,.30,.5],['blackberry',.14,.3,.5]]
    m['kinds']['18']=[['sedge',3.0,.6,1.2],['dune_grass_b',1.5,.7,1.3],['dune_grass',2.4,.7,1.2,0,4],['thimbleberry',.16,.45,.9],['blackberry',.10,.45,.8]]
    for k in('1','2','3','11'): m['kinds'][k]=m['kinds'][k]+floor_
    m['kinds']['9']=m['kinds']['1']+[['stump',.0045,.45,.85],['nurse_log',.0085,.7,1.2,'along the slope']]
    M.write_text(json.dumps(m,separators=(',',':'))); PUBLIC.mkdir(parents=True,exist_ok=True)
    for f in sorted(DST.iterdir(),key=lambda f:f==M):
        if not (PUBLIC/f.name).exists() or f.read_bytes()!=(PUBLIC/f.name).read_bytes(): shutil.copyfile(f,PUBLIC/(f.name+'.new')); os.replace(PUBLIC/(f.name+'.new'),PUBLIC/f.name)
    print('woods',sum(f.stat().st_size for f in DST.iterdir()),'bytes',f'{time.time()-t:.0f}s')
if __name__=='__main__': main(sys.argv[1:])
