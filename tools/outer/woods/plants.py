"""Street and garden trees the beaches do not have, made with the tools of the beach woods (tools/shore/woods/trees.py).
python plants.py [names]   writes b/models.npz (all) and with names a picture b/look-<name>.png to judge them."""
import os,sys,time,math,json
os.environ.setdefault('OMP_NUM_THREADS','4')
import numpy as np
from places import *
sys.path.insert(0,WEB+'tools/shore/woods')
import trees as tr
from trees import broadleaf,conifer,CELLS as c,wood,leaves,shade,unit
def dome(low,wide=.42,p=.5): return lambda f:max(.12,1-((f-(low+(1-low)*wide))/((1-low)*(1-wide)*1.06 if f>low+(1-low)*wide else (1-low)*wide*1.5))**2)**p
SMALL=([c['alder_branch']],[c['alder_branch']],[c['alder_branch']]*4+[c['alder_sprig']]); MAPLE=([c['maple_branch']],[c['maple_branch']],[c['maple_sprig']])
def crook(P,seed,amount):
    "bends trunk and first boughs like an old plum"
    r=np.random.default_rng(seed); k=r.uniform(1.2,2.1,2); f=r.uniform(0,6.28,2)
    def move(v):
        y=np.clip(v[:,1],0,None); s=np.minimum(y,2.6); v=v.copy(); v[:,0]+=amount*(np.sin(k[0]*s+f[0])-math.sin(f[0]))*np.minimum(1,s/1.); v[:,2]+=amount*(np.sin(k[1]*s+f[1])-math.sin(f[1]))*np.minimum(1,s/1.); return v
    P.tubes=[(move(t[0]),)+tuple(t[1:]) for t in P.tubes]
    for lev in P.q:
        for q in lev: q['c']=move(q['c'])
    return P
def rounded(P,amount):
    "tops of broad crowns fall to the sides instead of ending level"
    def move(v): y=np.clip(v[:,1]/P.H,0,1); r=np.hypot(v[:,0],v[:,2])/P.R; s=np.clip((y-.45)/.55,0,1); v=v.copy(); v[:,1]-=amount*P.H*np.minimum(r,1.2)**2*s*s*(3-2*s); return v
    P.tubes=[(move(t[0]),)+tuple(t[1:]) for t in P.tubes]
    for lev in P.q:
        for q in lev: q['c']=move(q['c'])
    return P
def mound(name,H,R,seed,cell,many,sizes,rise,bark):
    "a garden shrub: a lumpy dome closed down to the ground, its twigs reaching out and up all over the outside"
    P=tr.Plant(name,H,R,bark,seed); g=np.random.default_rng(seed); m=9; an=2.399963*np.arange(m)+g.normal(0,.3,m); f=(np.arange(m)+.5)/m
    lump=np.c_[np.cos(an)*np.sqrt(1-f**2),f,np.sin(an)*np.sqrt(1-f**2)]; push=g.uniform(-.05,.20,m)
    def shell(d): return .90+(np.exp(-((1-d@lump.T)/.10))*push).sum(-1)
    for i in range(7): a=6.283*i/7+g.normal(0,.3); e=np.array([math.cos(a)*R*.5,H*g.uniform(.4,.66),math.sin(a)*R*.5]); P.tube(np.stack([e*[.10,0,.10]-[0,.15,0],e*[.45,.45,.45],e]),[.022,.016,.006],(4,3,3),(0,1))
    for lev,(n,sz) in enumerate(zip(many,sizes)):
        i=np.arange(n); y=1-(i+.5)/n*1.06; w=np.sqrt(np.clip(1-y*y,0,1)); q=2.399963*i+g.normal(0,.25,n); d=np.c_[np.cos(q)*w,y,np.sin(q)*w]; d=unit(d+g.normal(0,.05,(n,3)))
        deep=np.where(g.random(n)<.22,g.uniform(.62,.85,n),g.uniform(.90,1.06,n)); p=d*(shell(d)*deep)[:,None]*[R,H*.93,R]; p[:,1]=np.maximum(p[:,1],sz*.30)
        out=unit(d*[1/R,1/H,1/R]); a=unit(out*g.uniform(.25,.9,(n,1))+np.array([0,rise,0])+g.normal(0,.38,(n,3))); nn=out*.9+np.array([0,.35,0])+g.normal(0,.34,(n,3)); tint=np.clip(.34+.52*(deep-.6)/.45+.12*d[:,1]+g.normal(0,.10,n),0,1)
        P.quads(lev,p-a*sz*.18,a,nn,sz*g.uniform(.8,1.2,n),1.,cell,out,tint)
    return P
def street_plants():
    T=[]
    T.append(crook(broadleaf('plum',6.3,3.3,.36,dome(.34,.60,.50),23,.235,SMALL,'maple',103,.175,forks=6,fork=.235,n2=215,size=(.98,.56,.40),kids=(3.3,2.0),lean=.05,axisdroop=-.05),7,.13))
    vase=lambda f:max(.14,math.sin(min(1.,max(0.,(f-.20)/.80)**.72*1.10)*math.pi*.86))**.75
    T.append(broadleaf('cherry',6.8,3.9,.30,vase,26,.235,SMALL,'alder',107,.17,forks=7,fork=.22,n2=245,size=(1.02,.58,.42),kids=(3.4,2.0),lean=.03,axisdroop=.10))
    T.append(broadleaf('maple_s',15,5.4,.17,dome(.17,.42,.72),40,.255,MAPLE,'maple',109,.29,forks=7,fork=.15,n2=400,size=(1.55,.82,.56),kids=(3.5,1.95),lean=.015))
    T.append(broadleaf('young',7,1.9,.30,dome(.30,.38,.55),17,.31,SMALL,'maple',113,.058,forks=1,fork=.55,n2=135,size=(.86,.50,.36),kids=(3.6,2.3),lean=.01,axisdroop=-.25))
    T.append(broadleaf('birch',14,3.3,.14,dome(.14,.40,.60),34,.25,SMALL,'alder',127,.135,forks=1,fork=.52,n2=315,size=(1.25,.64,.42),kids=(3.2,2.0),lean=.02,axisdroop=.85))
    cone=lambda f:(1-f)**.86*min(1,.80+f*2.6)+.03
    T.append(conifer('spruce',16,3.7,.035,cone,96,'fir',131,.24,lambda f:-.06+.62*f,lambda f:.46-.30*f,.22,n2=6,kids=(4.,2.1),hang=.30,stub=0,gap=.12,flare=1.5,widths=(.95,.95,1.),scale=(.80,.56,.60),minsize=(.7,.50,.42)))
    col=lambda f:(1-f**2.1)**.85*min(1,.72+f*2.)*.96+.05
    T.append(conifer('column',11,1.35,.012,col,84,'cedar',137,.16,lambda f:.95+.2*f,lambda f:.25,.35,n2=5,kids=(4.,1.9),hang=-.55,flare=1.4,lead=.8,widths=(.95,1.,1.),scale=(1.05,1.,1.1),minsize=(.75,.58,.48)))
    # shrubs at the foot of a house: large glossy leaves of laurel and rhododendron, small ones of azalea and spiraea
    T.append(mound('laurel',1.7,1.15,139,c['salal'],(760,250,66),(.28,.44,.78),.55,'maple'))
    T.append(mound('azalea',1.25,1.05,149,c['alder_sprig'],(980,300,74),(.185,.31,.58),.85,'alder'))
    for P,a in zip(T,(.17,.10,.24,.18,.12,0,0,0,0)):
        if a: rounded(P,a)
    return T
def prune(D,T):
    "a small heap of leaves far out on its own twig hangs in the sky, and at the same place on every tree of the kind: it goes, with the twig"
    from scipy.spatial import cKDTree; from scipy.sparse.csgraph import connected_components
    for i,P in enumerate(T):
        if P.name not in('plum','cherry','maple_s','birch'): continue
        for lev in range(3):
            k=f't{i}_{lev}_'; c=D[k+'c']; s=D[k+'size']**2; r=(.55,.8,1.1)[lev]*(P.H/6.5)**.5; l=connected_components(cKDTree(c).sparse_distance_matrix(cKDTree(c),r))[1]; w=np.bincount(l,weights=s)/s.sum(); main=l==w.argmax(); far=cKDTree(c[main]).query(c)[0]; least=np.array([far[l==q].min() for q in range(len(w))])
            out=((w<.012)&(least>r))[l]
            if not out.any(): continue
            if k+'wf' in D:
                v,f=D[k+'wv'],D[k+'wf']; m=v[f].mean(1); near,j=cKDTree(c).query(m); D[k+'wf']=f[~(out[j]&(near<1.1*r)&(D[k+'wr'].reshape(-1)[f].max(1)<.03*P.H/6.5))]
            for a in('c','a','n','out','size','width','cell','sub','tint','flex','sky'):
                if k+a in D: D[k+a]=D[k+a][~out]
            print(' pruned',P.name,lev,int(out.sum()),'leaves')
def build(T):
    from PIL import Image
    sheet=np.asarray(Image.open(tr.OUT/'leaves.png'))[...,3]/255.; cover=np.array([(sheet[i//4*512:i//4*512+512,i%4*512:i%4*512+512]>.5).mean() for i in range(16)]); D={}; t=time.time()
    for i,P in enumerate(T):
        Q=shade(P,cover)
        for lev in range(3):
            W,q=wood(P,lev),leaves(P,lev); k=f't{i}_{lev}_'
            for a,b in q.items(): D[k+a]=b.astype('f4') if b.dtype.kind=='f' else b.astype('u1')
            D[k+'sky']=Q[lev][0].astype('f4')
            if W is not None:
                for a,b in W.items(): D[k+'w'+a]=b.astype('f4') if a!='f' else b.astype('i4')
                D[k+'wsky']=Q[lev][1].astype('f4')
        print(P.name,[(2*len(leaves(P,l)['c']),len(wood(P,l)['f']) if wood(P,l) else 0) for l in range(3)],'leaf area',round(float((lambda q:(q['size']**2*q['width']*cover[q['cell']]).sum())(leaves(P,0))/(math.pi*P.R**2)),1),f'{time.time()-t:.0f}s',flush=True)
    prune(D,T)
    D['t_names']=np.array([P.name for P in T]); D['t_size']=np.array([[P.H,P.R] for P in T]); D['u_names']=np.array([]); D['u_size']=np.zeros((0,2)); D['cover']=cover; return D
# leaf tone (linear multipliers), bark tone, for the pictures and the page: form -> kinds
KINDS=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/kinds.json')) if os.path.exists(os.path.dirname(os.path.abspath(__file__))+'/kinds.json') else {}
def toned(kind):
    "cards.py paints leaves and bark with the tones of the kind from now on"
    import cards,leaf as lf; v=KINDS[kind]; leaf,bark=np.array(lf.tone(v['form'],v['leaf']))**(1/2.2),np.array(v['bark'])**(1/2.2); cards.SHEET=lf.pixels()      # the sheet the page has
    if not hasattr(cards,'plain'): cards.plain=(cards.tinted,cards.sample)
    t,s=cards.plain; cards.tinted=lambda q:t(q)*leaf
    def sample(uv): r=s(uv); b=(uv[:,1]>.75)&(uv[:,0]>.5); r[b,:3]*=bark; return r
    cards.sample=sample; return cards
def look(D):
    from PIL import Image
    for i,n in enumerate(D['t_names']):
        cards=toned(str(n)); H,R=D['t_size'][i]; m=1.12*max(R,H*.30); px=560; im=[]
        for lev in range(3): col,a,nv,sk,*_=cards.trace(D,f't{i}',lev,.6,-m,m,-.03*H,H*1.06,int(px*2*m/(1.09*H)),px,2); L=cards.light(col,a,nv,sk); im.append(L*a[...,None]+np.array([.62,.70,.82])*(1-a[...,None]))
        Image.fromarray(np.uint8(np.clip(np.concatenate(im,1),0,1)*255)).save(OUT+f'look-{n}.png')
if __name__=='__main__':
    want=[a for a in sys.argv[1:] if a!='all']; T=street_plants()
    if want: T=[P for P in T if P.name in want]
    D=build(T)
    if not want or 'all' in sys.argv: np.savez(OUT+'models.npz',**D)
    look(D)
