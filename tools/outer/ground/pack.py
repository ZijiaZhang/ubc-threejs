"""Street meshes, their light and the lawn states into public/outer/ground.

    python pack.py [--out <folder>]      after mesh.py, states.py and light.py; then tools/outer/load/pack.py --index

near/<i>_<j>.bin  tiles of 128 m, far.bin  all blocks of 256 m one after the other, both in ranges of 64 m.
OGR1: magic, corners, faces, ranges, curb sections, curb runs, near, old corners u4, origin x y z f4, signs u4 | ranges: i j i2,
first and count of faces, how many of them are road and walk u4 | runs: sections u4, metres at the start f4 | signs of walk() and
steps back, which give the faces | x z in cm, y in 5 mm, kind, edge, way in 1/64 m of all but grass, tone, litter, moss, each as the
difference to what the triangle before says | curb sections: x z in cm, foot and top in 5 mm, from one to the next.
"""
import argparse, gzip, json, os, struct, sys
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../load']
def _zig(v):
    d=np.diff(np.asarray(v,np.int64),prepend=0); d=((d+32768)&65535)-32768; return np.where(d>=0,2*d,-2*d-1)
def _words(v):
    "steps from one to the next, low bytes, then high bytes"
    u=_zig(v); return (u&255).astype('u1').tobytes()+(u>>8).astype('u1').tobytes()
def _bytes(v): return (np.diff(np.asarray(v).astype(np.int64),prepend=0)&255).astype('u1').tobytes()
def gz(raw): return gzip.compress(raw,9,mtime=0)
WORK=os.environ.get('GROUND_WORK',HERE+'/../../../../c/work'); WEB=os.path.abspath(HERE+'/../../..')
MAGIC=0x3152474F; TILE=64; NONE=np.zeros(0,int)
def walk(t,num,order,par,sym,back):
    """Goes from triangle to triangle over their common edges. Each edge gives one sign: 0 nothing behind it, 1 a new corner,
    2 4 5 6 a corner of the last two open edges, 3 an old corner, so many steps back. par: the edge and the corner opposite."""
    n=len(t); E={}; seen=[False]*n
    for i,(a,b,c) in enumerate(t.tolist()): E[(a,b)]=(i,c); E[(b,c)]=(i,a); E[(c,a)]=(i,b)
    def new(v,p): sym.append(1); num[v]=len(order); order.append(v); par.append(p)
    def old(v): sym.append(3); back.append(len(order)-num[v])
    for s in range(n):
        if seen[s]: continue
        seen[s]=True; a,b,c=t[s].tolist()
        for v in(a,b,c): old(v) if v in num else new(v,[max(0,len(order)-1)]*3)
        open_=[(a,b,c),(c,a,b),(b,c,a)]
        while open_:
            a,b,o=open_.pop(); h=E.get((b,a))
            if h is None or seen[h[0]]: sym.append(0); continue
            i,c=h; seen[i]=True; near=[v for e in open_[:-3:-1] for v in e[:2]]
            if c not in num: new(c,[num[a],num[b],num[o]])
            elif c in near: sym.append((2,4,5,6)[near.index(c)])
            else: old(c)
            open_.append((c,b,a)); open_.append((a,c,b))
def plane(v,x,z,A):
    "what the triangle before says about a new corner"
    a,b,o=A.T; bx,bz,ox,oz,cx,cz=x[b]-x[a],z[b]-z[a],x[o]-x[a],z[o]-z[a],x-x[a],z-z[a]; det=(bx*oz-ox*bz).astype(float); d=np.where(np.abs(det)<9,1,det)
    p=(cx*oz-ox*cz)/d; q=(bx*cz-cx*bz)/d; ok=(np.abs(det)>=9)&(np.abs(p)<4)&(np.abs(q)<4)
    return np.floor(np.where(ok,v[a]+p*(v[b]-v[a])+q*(v[o]-v[a]),(v[a]+v[b])/2)+.5).astype(np.int64)
def record(o,cell,ids,runs,near):
    "one mesh of some faces, sorted by 64 m cells, and the curbs of its tile"
    first=o['tri'][ids,0]; extra=(~np.isin(o['finish'][first,0],(30,43))&~o['walk'][first]).astype(int)
    order=np.lexsort((ids,extra,cell[ids,0],cell[ids,1])); extra=extra[order]; order=ids[order]; c=cell[order]
    first=np.flatnonzero(np.r_[True,(np.diff(c,axis=0)!=0).any(1)]) if len(c) else NONE; ends=np.r_[first[1:],len(c)].astype(int) if len(c) else NONE
    num={}; used=[]; par=[]; sym=[]; back=[]; mids=[]
    for a,b in zip(first,ends):
        m=a+int((extra[a:b]==0).sum()); mids.append(m-a)
        for u,v in((a,m),(m,b)):
            if v>u: walk(o['tri'][order[u:v]],num,used,par,sym,back)
    used=np.array(used,int); A=np.array(par,int).reshape(-1,3); n=len(used); assert not back or max(back)<65536
    p=o['xyz'][used]; low=np.floor(np.concatenate([p]+[r[:,[0,2,1]] for r in runs]).min(0)); q=lambda v,k: np.round((v-low[k])*(200 if k==1 else 100)).astype(np.int64)
    x,y,z=(q(p[:,k],k) for k in range(3)); f=o['finish'][used].astype(np.int64); hard=f[:,0]!=5; w=np.round(o['way'][used]*64).astype(np.int64)*hard[:,None]; assert not n or np.abs(w[:,1]).max()<32768 and w[:,0].max()<61440 and w[:,0].min()>-4096
    S=np.concatenate(runs) if runs else np.zeros((0,5)); a,b,e=A.T; st=o['state'][used].astype(np.int64)
    def words(d): d=((d+32768)&65535)-32768; u=np.where(d>=0,2*d,-2*d-1); return (u&255).astype('u1').tobytes()+(u>>8).astype('u1').tobytes()
    first_=np.arange(n)==0; pre=lambda v,g: np.where(first_,0,g)
    out=[struct.pack('<8I3f',MAGIC,n,len(order),len(first),len(S),len(runs),near,len(back),*low),struct.pack('<I',len(sym))]
    out+=[struct.pack('<hhIII',int(c[i][0]),int(c[i][1]),int(i),int(j-i),m) for i,j,m in zip(first,ends,mids)]+[struct.pack('<If',len(r),float(r[0,4])) for r in runs]
    k_=np.array(back,int); out+=[bytes(sym),(k_&255).astype('u1').tobytes(),(k_>>8).astype('u1').tobytes()]
    out+=[words(v-pre(v,v[a]+v[b]-v[e])) for v in(x,z)]+[words(y-pre(y,plane(y,x,z,A)))]
    out+=[((v-pre(v,v[a]))&255).astype('u1').tobytes() for v in(f[:,0],f[:,1])]+[words((w[:,k]-pre(w,plane(w[:,k],x,z,A)))[hard]) for k in(0,1)]
    out+=[((st[:,k]-pre(st,st[a,k]))&255).astype('u1').tobytes() for k in range(3)]+[_words(q(S[:,k],j)) for k,j in((0,0),(1,2),(2,1),(3,1))]
    raw=b''.join(out); return raw+b'\0'*(-len(raw)%4)
def cut(runs,size):
    "curb runs cut where their pieces go over to the next tile"
    tiles={}
    for i in np.unique(runs[:,5]) if len(runs) else []:
        r=runs[runs[:,5]==i][:,:5]; m=(r[1:,:2]+r[:-1,:2])/2//size; a=0
        for k in range(1,len(m)+1):
            if k==len(m) or (m[k]!=m[a]).any(): tiles.setdefault((int(m[a][0]),int(m[a][1])),[]).append(r[a:k+1]); a=k
    return tiles
def both(name):
    "the streets, and after them what highways.py has for the big roads"
    o=dict(np.load(WORK+f'/{name}.npz')); f=WORK+f'/{name}_big.npz'
    if not os.path.exists(f): return o
    b=dict(np.load(f)); b['tri']=b['tri']+len(o['xyz']); b['runs'][:,5]+=o['runs'][:,5].max()+1; return {k:np.concatenate([o[k],b[k]]) for k in o}
def main():
    a=argparse.ArgumentParser(); a.add_argument('--out',default=WEB+'/public/outer/ground'); a=a.parse_args(); os.makedirs(a.out+'/near',exist_ok=True)
    files={}                                               # all of it is made before the first old file goes
    def save(f,raw): files[f]=gz(raw); return len(files[f])
    total=0; tiles=[]; ends=[]
    for name,size in(('near',128),('far',256)):
        o=both(name); mid=o['xyz'][o['tri']].mean(1); cell=np.stack([mid[:,0]//TILE,mid[:,2]//TILE],1).astype(int); group=cell//(size//TILE); runs=cut(o['runs'],size); parts=[]
        for key in sorted(set(map(tuple,group.tolist()))|set(runs)):
            ids=np.flatnonzero((group==key).all(1)); R=runs.get(key,[]); raw=record(o,cell,ids,R,int(name=='near')); v=np.concatenate([o['xyz'][o['tri'][ids]].reshape(-1,3)]+[r[:,[0,2,1]] for r in R]); b=[int(np.floor(q)) for q in v.min(0)]+[int(np.ceil(q+.2)) for q in v.max(0)]
            if name=='near': total+=save(a.out+f'/near/{key[0]}_{key[1]}.bin',raw); tiles.append([*key,*b])
            else: parts.append(raw); ends.append([len(raw),*b])
        if parts: size_=save(a.out+'/far.bin',b''.join(parts)); print('near',total,'far',size_); total+=size_
        print(name,len(o['xyz']),'corners',len(o['tri']),'faces',len(o['runs']),'curb sections')
    for f in('lawns','light'):
        if os.path.exists(WORK+f'/{f}.raw'): n=save(a.out+f'/{f}.bin',open(WORK+f'/{f}.raw','rb').read()); print(f,n); total+=n
    for f in os.listdir(a.out+'/near'): os.remove(a.out+'/near/'+f)
    for f,b in files.items(): open(f,'wb').write(b)
    from roads import verges
    json.dump(dict(near=tiles,far=ends,verges=verges(),shore=verges(('shore',))),open(a.out+'/manifest.json','w'),separators=(',',':')); print(len(tiles),'near tiles',len(ends),'far blocks',total,'bytes')
if __name__=='__main__': main()
