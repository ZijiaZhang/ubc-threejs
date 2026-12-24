"""Sprays of the conifers that hang in the air: a twig, or a few together, that touch neither wood nor a larger bough. On a tree
alone in a street they are seen against the sky, and on every tree of the kind at the same place.
find(folder) reads the models a page has and gives, for each file by its length, numbers of the leaves to leave out at the two
near levels; src/shore-woods.js gives them no size while the outer map is on. Single tufts of the broadleaf trees go as well. The files stay as they are."""
import gzip,json,sys
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
KINDS=('cedar_a','cedar_b','fir_a','fir_b','fir_c','spruce','column')
LEAFY=('maple_a','maple_b','alder','plum','cherry','maple_s','young','birch')
def octahedron(a,b):
    x,z=a.astype('i1')/127.,b.astype('i1')/127.; y=1-abs(x)-abs(z); n=y<0; u=x.copy(); x=np.where(n,(1-abs(z))*np.where(u<0,-1,1),x); z=np.where(n,(1-abs(u))*np.where(z<0,-1,1),z); v=np.stack([x,y,z],1); return v/np.linalg.norm(v,axis=1)[:,None]
def level(buf,p,l):
    b=np.frombuffer(buf,'u1'); at=[0]
    def take(n): r=b[at[0]:at[0]+n]; at[0]+=n; return r
    def words(n,sum_=True): lo=take(n).astype(int); v=lo|take(n).astype(int)<<8; v=np.cumsum(v) if sum_ else v; return v&65535
    signed=lambda v:np.where(v>32767,v-65536,v)
    n=l['quads'][1]; at[0]=l['quads'][0]; c=np.stack([signed(words(n)) for _ in range(3)],1)*p['unit']; o=[take(n) for _ in range(6)]; a=octahedron(o[0],o[1]); size=take(n)/160.      # half a leaf's length
    q,wn,wi=l['wood']; at[0]=q; w=np.stack([signed(words(wn)) for _ in range(3)],1)*p['unit']; take(4*wn); words(wn); words(wn); take(0); return c,a,size,w,q,wn,wi
def faces(buf,l):
    q,wn,wi=l['wood']; b=np.frombuffer(buf,'u1')[q+6*wn+2*wn+4*wn+2*wn:]; return (np.cumsum(b[:wi].astype(int)|b[wi:2*wi].astype(int)<<8)&65535).reshape(-1,3)
def loose(buf,p,l):
    c,a,size,w,*_=level(buf,p,l); f=faces(buf,l); assert f.max()<len(w); e=np.unique(np.sort(np.r_[f[:,:2],f[:,1:],f[:,[0,2]]],1),axis=0); P,Q=w[e[:,0]],w[e[:,1]]; wood=cKDTree(np.concatenate([P+(Q-P)*t for t in np.linspace(0,1,7)])); med=float(np.median(size))*2
    line=np.concatenate([c+a*size[:,None]*t for t in(-1,-.5,0,.5,1)]); d=wood.query(line)[0].reshape(5,-1).min(0); g=connected_components(cKDTree(c).sparse_distance_matrix(cKDTree(c),med*.75))[1]; m=np.array([d[g==q].min() for q in range(g.max()+1)]); many=np.bincount(g)
    return np.flatnonzero(((m>.28*med)&(many<=8))[g])
def tufts(buf,p,l):
    "of a broadleaf tree only the tufts far from wood and from all other leaves: most of its leaves hang on twigs too thin to be modelled"
    c,a,size,w,*_=level(buf,p,l); f=faces(buf,l); e=np.unique(np.sort(np.r_[f[:,:2],f[:,1:],f[:,[0,2]]],1),axis=0); P,Q=w[e[:,0]],w[e[:,1]]; wood=cKDTree(np.concatenate([P+(Q-P)*t for t in np.linspace(0,1,7)])); med=float(np.median(size))*2
    d=wood.query(np.concatenate([c+a*size[:,None]*t for t in(-1,-.5,0,.5,1)]))[0].reshape(5,-1).min(0); k=cKDTree(c); g=connected_components(k.sparse_distance_matrix(k,med*.95))[1]; many=np.bincount(g); m=np.array([d[g==q].min() for q in range(g.max()+1)]); return np.flatnonzero(((many<=5)&(m>.6*med))[g])
def find(web):
    out={}
    for place in('shore','outer'):
        M=json.load(open(f'{web}/public/{place}/woods/manifest.json'))['models']; buf=gzip.decompress(open(f'{web}/public/{place}/{M["file"]}','rb').read()); T={}
        for p in M['plants']:
            if p['name'] in KINDS or p['name'] in LEAFY: T[p['name']]=[(loose if p['name'] in KINDS else tufts)(buf,p,l) for l in p['levels'][:2]]; print('  loose sprays',p['name'],[len(v) for v in T[p['name']]],'of',[l['quads'][1] for l in p['levels'][:2]])
        out[len(buf)]={k:[np.diff(v,prepend=0).tolist() for v in q] for k,q in T.items()}
    return out
if __name__=='__main__': print(len(json.dumps(find(sys.argv[1]),separators=(',',':'))),'bytes')
