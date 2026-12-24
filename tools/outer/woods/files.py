"""Writes public/outer/woods: models, pictures, rows, sheet, undergrowth, light, page plants that go.
python files.py [models] [pictures] [rows] [flora] [old] [light]   nothing = all. Needs b/models.npz (plants.py), b/cards.png (pictures.py), b/rows.npz (rows.py), b/light.npz (light.py)"""
import os; os.environ.setdefault('OMP_NUM_THREADS','4')
import sys,json,gzip,struct,math,subprocess
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from places import *
import leaf
sys.path.insert(0,WEB+'tools/shore/woods')
import export as ex
from export import plane
DST=Path(OUT+'stage'); DST.mkdir(exist_ok=True); PUB=Path(WEB+'public/outer/woods'); TILE=128
KIND=json.load(open(Path(__file__).with_name('kinds.json')))
def pack(name,data): (DST/name).write_bytes(gzip.compress(data,9,mtime=0)); print(' ',name,len(data),'->',(DST/name).stat().st_size)
def models():
    """Like export.py of the beach, in coarser numbers: places on 2 cm, directions and shades on 32 steps. The page reads both alike."""
    from export import octa
    D=dict(np.load(OUT+'models.npz')); buf=bytearray(); table=[]; UNIT=.004; five=lambda v:np.round(np.clip(v,0,1)*31).astype('u1')*8+4*(np.asarray(v)>.02).astype('u1'); eight=lambda v:np.round(v/8.).clip(-15,15).astype('i1')*8
    def u8(v,s=255.): return np.round(np.clip(v*s,0,255)).astype('u1')
    for i,name in enumerate(D['t_names']):
        H,R=(float(v) for v in D['t_size'][i]); L=[]
        for lev in range(3):
            k=f't{i}_{lev}_'; e={}
            if k+'c' in D:
                q={a:D[k+a] for a in('c','a','n','out','size','width','cell','sub','tint','flex','sky')}; n=len(q['c']); o=np.lexsort((q['c'][:,0],np.floor(q['c'][:,1]/H*14),q['cell'])); q={a:v[o] for a,v in q.items()}; c=(np.round(q['c']/UNIT/5)*5).clip(-32767,32767).astype('<i2'); e['quads']=[len(buf),n]
                for a in range(3): buf+=plane(c[:,a],True)
                for v in(eight(octa(q['a'])),eight(octa(q['n'])),eight(octa(q['out']))): buf+=plane(v[:,0])+plane(v[:,1])
                w=u8(np.round(q['width']*20)/20,80.)
                for v in((u8(q['size'],160./2)//4*4).astype('u1'),w,(q['cell'].astype(int)|q['sub'].astype(int)<<4).astype('u1'),five(q['tint']),five(q['flex']),five(q['sky'][:,0]),five(q['sky'][:,1])): buf+=v.tobytes()
            if k+'wv' in D:
                v=np.round(D[k+'wv']/UNIT).clip(-32767,32767).astype('<i2'); f=D[k+'wf']; uv=(np.round(D[k+'wuv']*2048)*32).clip(0,65535).astype('<u2'); e['wood']=[len(buf),len(v),int(f.size)]
                for a in range(3): buf+=plane(v[:,a],True)
                nn=eight(octa(D[k+'wn'])); buf+=plane(nn[:,0])+plane(nn[:,1])+plane(uv[:,0],True)+plane(uv[:,1],True)+five(D[k+'wsky']).tobytes()+(np.ceil(D[k+'wtop']/H*31).clip(0,31)*8+7).astype('u1').tobytes(); buf+=plane(f.reshape(-1).astype('<u2'),True)
            e['triangles']=2*e.get('quads',[0,0])[1]+e.get('wood',[0,0,0])[2]//3; L.append(e)
        table.append(dict(name=str(name),set='tree',height=H,radius=R,unit=UNIT,levels=L)); print('   ',name,[e['triangles'] for e in L])
    pack('models.bin',bytes(buf)); return dict(file='woods/models.bin',plants=table)
def pictures():
    from PIL import Image
    c=Image.open(OUT+'cards.png'); n=Image.open(OUT+'cards-n.png'); c.save(DST/'cards.webp',quality=70,alpha_quality=70,exact=True,method=6); n.resize((1024,512),Image.LANCZOS).save(DST/'cards-n.webp',quality=70,method=6); print('  pictures',(DST/'cards.webp').stat().st_size,(DST/'cards-n.webp').stat().st_size)
# ------------------------------------------------------------------ rows
def quick(R):
    "a guess at the light until the trace has run: 13 columns at three heights"
    n=len(R['x']); T=cKDTree(np.c_[R['x'],R['z']]); near=T.query_ball_point(np.c_[R['x'],R['z']],9.); full=np.array([sum(1 for b in a if R['h'][b]>.7*R['h'][i]) for i,a in enumerate(near)])
    o=np.zeros((3,n,13))
    for a,(sky,drop) in enumerate(((.55,.075),(.72,.055),(.92,.015))): s=np.clip(sky-drop*(full-1),.10 if a==0 else .22 if a==1 else .6,1); o[a,:,0]=s; o[a,:,1:4]=np.sqrt(s*.5)[:,None]*[.62,.60,.44]; o[a,:,4:7]=np.sqrt(s*.5)[:,None]*[.55,.50,.40]; o[a,:,7:10]=.16; o[a,:,10]=np.clip(s*1.2-.1,0,1); o[a,:,11]=np.clip(s*1.0-.2,0,1); o[a,:,12]=np.clip(s*1.1-.1,0,1)
    return np.round(o*255).astype('u1')
STEP=17      # 16 steps of light for each number: the crowns dither what is left
def rows():
    R=dict(np.load(OUT+'rows.npz')); names=[str(k) for k in R['kinds']]; f=OUT+'light-rows.npy'; L=np.load(f) if os.path.exists(f) and np.load(f,mmap_mode='r').shape[1]==len(R['x']) else quick(R); print('  light','traced' if os.path.exists(f) else 'guessed',L.shape)
    L=L.copy().astype(float); small=R['h']<2.6; L[:,small]=L[:,small].mean(0)      # a shrub is lit alike from foot to top
    for k in range(4,10): L[:,:,k]=L[:,:,k].mean(0)      # what evening and night throw back is told once for the whole crown
    L[:,:,1:10]=np.round(L[:,:,1:10]/(STEP*1.5))*STEP*1.5; L=np.minimum(L,255)
    for name,m in(('trees.bin',R['rank']<=1),('trees-far.bin',R['rank']>=2)): block(name,{k:v[m] for k,v in R.items() if len(v)==len(m)},L[:,m])
def block(name,R,L):
    X,Y,Z=R['x'],R['y'],R['z']; i,j=np.floor(X/TILE).astype(int),np.floor(Z/TILE).astype(int); code=lambda a:sum(((a>>b)&1)<<(2*b) for b in range(5)); mu,mv=((X-i*TILE)//4).astype(int),((Z-j*TILE)//4).astype(int); o=np.lexsort((code(mu)|code(mv)<<1,i,j)); R={k:v[o] for k,v in R.items()}; L=L[:,o]; i,j=i[o],j[o]; X,Y,Z=R['x'],R['y'],R['z']; n=len(X); key=np.c_[i,j]; first=np.flatnonzero(np.r_[True,(np.diff(key,axis=0)!=0).any(1)]); cnt=np.diff(np.r_[first,n])
    lean=np.hypot(R['lx'],R['lz']); la=np.round(np.arctan2(R['lz'],R['lx'])/(2*np.pi)*16).astype(int)%16; lm=np.round(np.clip(lean/.45,0,1)*15).astype(int); u8=lambda v:np.round(np.clip(v,0,255)).astype('u1'); q=np.random.default_rng(9)
    head=struct.pack('<4I',0x32544853,n,len(first),13)+b''.join(struct.pack('<hhII',key[f,0],key[f,1],f,c) for f,c in zip(first,cnt)); w=lambda v,k:np.round(v/k)
    # places on 5 cm are enough: the last bits of a word do not pack
    ux=(w(X-i*TILE,.05)*25).clip(0,65535).astype('<u2'); uz=(w(Z-j*TILE,.05)*25).clip(0,65535).astype('<u2'); uy=(w(Y,.02)*4).astype('<i2'); L[:,:,0]=np.round(L[:,:,0]/STEP)*STEP; L[:,:,10:]=np.minimum(np.round(L[:,:,10:]/(STEP*2))*STEP*2,255); L=L.astype('u1')
    pack(name,head+plane(ux)+plane(uz)+plane(uy,True)+u8(w(R['h'],.5)*2).tobytes()+u8(w(R['r'],.2)*2).tobytes()+R['kind'].astype('u1').tobytes()+(q.integers(0,32,n)*8).astype('u1').tobytes()+(u8(q.normal(128,46,n))&0xF0).tobytes()+(la|lm<<4).astype('u1').tobytes()+u8(R['clear']*10).tobytes()+b''.join(L[a,:,k].tobytes() for k in range(13) for a in range(3)))
def grid():
    "light of the undergrowth, 8 m, in 16 steps"
    q=np.load(OUT+'light-grid.npz'); g=q['grid']; st=np.array([STEP]+[STEP*2]*9)[:,None,None]; g=np.where(g[:1]>0,np.maximum(np.round(g/st)*st,STEP),0).clip(0,255).astype('u1'); pack('light.bin',struct.pack('<4I4f',0x314c4853,g.shape[2],g.shape[1],10,float(q['x0']),float(q['z0']),8.,0.)+g.tobytes())
def install():
    PUB.mkdir(parents=True,exist_ok=True); s=0
    for f in sorted(DST.iterdir(),key=lambda f:f.name=='manifest.json'):
        s+=f.stat().st_size
        if not (PUB/f.name).exists() or (PUB/f.name).read_bytes()!=f.read_bytes(): (PUB/(f.name+'.new')).write_bytes(f.read_bytes()); os.replace(PUB/(f.name+'.new'),PUB/f.name)
    print('woods',s,'bytes'); subprocess.run([sys.executable,WEB+'tools/outer/load/pack.py','--index'],check=True)
def main(want):
    M=DST/'manifest.json'; m=json.loads(M.read_text()) if M.exists() else {}; every=not want
    if every or 'models' in want: q=models(); q['cards']=json.load(open(OUT+'cards.json')); m['models']=q
    if every or 'pictures' in want: pictures(); m['textures']=dict(cards='woods/cards.webp',normals='woods/cards-n.webp',size=[2048,1024])
    if every or 'rows' in want: rows()
    if (every or 'rows' in want) and os.path.exists(OUT+'light-grid.npz'): grid()
    names=[str(k) for k in np.load(OUT+'rows.npz')['kinds']]
    # every kind: shape, far picture, tones of leaves and bark (linear), and what a phone shows from afar, where the new pictures are not loaded
    PHONE=dict(plum='maple_b',cherry='maple_b',magnolia='maple_b',maple_s='maple_b',maple_red='maple_b',young='alder',young_red='alder',birch='alder',spruce='cedar_b',spruce_blue='cedar_b',column='cedar_b',rhodo='bush',laurel='bush',azalea='bush',azalea_red='bush')
    goal=lambda form,l: np.array(l)*leaf.REF[leaf.OF[form]]; ratio=lambda a,b:[round(float(q),3) for q in a/b]; S=[]
    for k in names:
        if k not in KIND: S.append(dict(name=k,form=k)); continue
        v=KIND[k]; e=dict(name=k,form=v['form'],leaf=leaf.tone(v['form'],v['leaf']),bark=v['bark'],picture=v.get('picture',k)); mine=goal(v['form'],v['leaf'])
        if 'picture' in v or 'painted' in v: p=KIND[v.get('picture',k)]; e['tone']=ratio(mine,goal(p['form'],p.get('painted',p['leaf'])))      # painted: the tone the far pictures were made in
        p=PHONE[k]; e['phone']=p; e['phoneTone']=ratio(mine*leaf.factor(p),leaf.REF[leaf.OF[p]]); S.append(e)
    m.update(version=1,name='Outer woods',kindsOfTree=S,trees=['woods/trees.bin'],far=['woods/trees-far.bin']); 
    # The woods of the park in measured leaf colours: a leaf throws back a third to a half as much blue and red as green.
    park=dict(maple_a=[1.28,1.16,1.32],maple_b=[1.28,1.16,1.32],alder=[1.32,1.16,1.32],bush=[1.32,1.16,1.32],cedar_a=[1.2,1.02,.88],cedar_b=[1.2,1.02,.88],fir_a=[1.28,1.06,.75],fir_b=[1.28,1.06,.75],fir_c=[1.28,1.06,.75]); m['tones']={k:leaf.tone(k,v) for k,v in park.items()}; m['lowTone']=leaf.tone('low',[1.38,1.16,1.3])
    m['trunks']={k:round(v,5) for k,v in RAD.items() if k not in('bush','heap')}
    # the grid's own plants. edge: per 2 m cell sort, how many, least and most height, least and most radius by height
    m['edge']={'12':[['bush',.15,1.5,3.3,.48,.70],['heap',.24,.8,1.7,1.3,2.]],'13':[['bush',.24,1.7,3.8,.48,.70],['heap',.16,.8,1.5,1.3,1.9]],'3':[['heap',.05,.7,1.3,1.3,1.8]]}
    m['deep']=[[12,['maple_b','alder','cedar_b']],[22,['alder','maple_a','cedar_b','fir_b','maple_b']],[999,['fir_a','fir_b','cedar_a','maple_a','fir_a','cedar_a','fir_c','cedar_b']]]; m['mix']=[[.42,9],[.70,1],[9,2]]
    q=json.load(open(WEB+'public/shore/woods/manifest.json'))['kinds']; m['kinds']={k:q[k] for k in('1','2','3','6','9','11')}; m['kinds'].update({'12':[['blackberry',.72,.7,1.3],['sedge',.8,.8,1.35],['thimbleberry',.30,.7,1.15],['fern',.22,.6,1.1]],'13':[['salmonberry',.70,.7,1.35],['fern',.62,.7,1.25],['thimbleberry',.34,.7,1.2],['sedge',.4,.7,1.2]]})
    for k,f in(('canopies',['woods/canopy.bin','woods/canopy-s.bin']),('flora',['woods/flora.bin','woods/light.bin','woods/edge.bin']),('old',['woods/old.bin'])):
        if all((DST/a.split('/')[1]).exists() for a in f): m[k]=f
    (PUB/'models.bin').write_bytes((DST/'models.bin').read_bytes()); (PUB/'manifest.json').write_text(json.dumps(m)); import loose; m['loose']=loose.find(WEB)
    M.write_text(json.dumps(m,separators=(',',':'))); install()
RAD={'maple_a':.34/22,'maple_b':.24/13,'alder':.19/16,'cedar_a':.40/28,'cedar_b':.28/17,'fir_a':.40/36,'fir_b':.29/24,'fir_c':.52/42,'snag':.36/21,'plum':.175/6.3,'cherry':.17/6.8,'magnolia':.17/6.8,'maple_s':.29/15,'maple_red':.29/15,'young':.058/7,'young_red':.058/7,'birch':.135/14,'spruce':.24/16,'spruce_blue':.24/16,'column':.16/11}
if __name__=='__main__': main(sys.argv[1:])
