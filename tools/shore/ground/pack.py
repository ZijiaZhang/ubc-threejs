"""Write the ground for the page.  python pack.py [i,j ...]  -> A/stage, then public/shore/ground/{0,1}/*.bin, faces.json, manifest.json
SHG1, one piece (tile and level), little-endian: u32 magic 0x31474853, u32 corners, u32 indices, u32 far references, u32 exact corners, i16 i, i16 j;
planes: x cm, y 5 mm, z cm from the tile corner (deltas, zigzag, low plane then high plane), nx nz (i8/127), kind, finish.y, shore x 4, light (sky, then for day, evening and night: green, red - green,
blue - green), shade x 4, all as delta planes; exact corners: u32 numbers, f32 x y z (they touch the old ground to the bit); face codes: 3 planes, 0 = next new corner,
1..62 = the corner written that many places ago, 255 = far reference, u16 planes, back from the next new corner.
0/{i}_{j}.bin holds one piece (none for tiles that are all sea), 1/{I}_{J}.bin the pieces of a 512 m block: u32 count, then count x (u32 offset, u32 bytes), then the pieces, padded to 4."""
import zlib; from lib import *
T=A_/'tiles'; LT=Path(os.environ.get('LIGHT',A_/'light')); WEBG=Path(os.environ.get('GROUND',WEB/'public/shore/ground')); OUT=Path(os.environ.get('STAGE',A_/'stage'))/'ground'; MAGIC=0x31474853
def walk(F):
    E={}
    for i,t in enumerate(F.tolist()):
        for a,b in((0,1),(1,2),(2,0)): E[t[a],t[b]]=i
    done=bytearray(len(F)); out=[]; FL=F.tolist(); nxt=0; stack=[]
    while True:
        while stack and done[stack[-1]]: stack.pop()
        if stack: i=stack.pop()
        else:
            while nxt<len(FL) and done[nxt]: nxt+=1
            if nxt>=len(FL): return np.array(out)
            i=nxt
        done[i]=1; out.append(i); t=FL[i]
        for a,b in((2,0),(1,2),(0,1)):
            j=E.get((t[b],t[a]))
            if j is not None and not done[j]: stack.append(j)
zz=lambda d:((d<<1)^(d>>31)).astype('u4')
def two(v): v=np.asarray(v,'u4'); assert v.max(initial=0)<65536; return (v&255).astype('u1').tobytes()+(v>>8).astype('u1').tobytes()
delta=lambda a:np.diff(np.asarray(a,'i4'),prepend=0).astype('u1').tobytes()
def hue(a,g):
    """Difference to green in steps of 6, never past the ends of a byte."""
    a,g=a.astype('i4'),g.astype('i4'); d=(np.rint((a-g)/6)*6).astype('i4'); d=np.where(g+d>255,d-6,np.where(g+d<0,d+6,d)); return delta(d)
def piece(f):
    d=np.load(f); i,j,l=map(int,f.stem.split('_')); F=d['tri']; F=F[walk(F)]; u,first=np.unique(F.ravel(),return_index=True); o=u[np.argsort(first)]; new=np.full(len(d['xyz']),-1); new[o]=np.arange(len(o)); F=new[F]; X=d['xyz'][o]; N=d['ns'][o]; ex=np.flatnonzero(d['exact'][o]); c=(128*i,128*j)
    ia=np.rint((X[:,0].astype('f8')-c[0])*100).astype('i4'); iz=np.rint((X[:,2].astype('f8')-c[1])*100).astype('i4'); iy=np.rint(X[:,1].astype('f8')*200).astype('i4'); g=LT/f.name
    if g.exists(): q=np.load(g); L,S=q['light'][o],q['shade'][o]
    else: L=np.zeros((len(o),10),'u1'); L[:,0]=np.rint(230*np.clip(.5+.5*N[:,1]/127,0,1)); L[:,1:]=30; S=np.tile(np.uint8([255,255,255,128]),(len(o),1))
    code=[];far=[];recent=[];top=0
    for v in F.ravel().tolist():
        if v==top: code.append(0); top+=1
        else:
            k=next((k for k in range(1,min(63,len(recent)+1)) if recent[-k]==v),0)
            if k: code.append(k)
            else: code.append(255); far.append(top-v)
        recent.append(v)
        if len(recent)>64: del recent[0]
    pl=b''.join(two(zz(np.diff(q,prepend=0).astype('i4'))) for q in(ia,iy,iz))+delta(N[:,0])+delta(N[:,2])+delta(d['kind'][o])+delta(d['fy'][o])+b''.join(delta(d['shore'][o][:,c]) for c in range(4))+delta(L[:,0])+b''.join(delta(L[:,1+3*q+1])+hue(L[:,1+3*q],L[:,2+3*q])+hue(L[:,3+3*q],L[:,2+3*q]) for q in range(3))+b''.join(delta(S[:,c]) for c in range(4))
    pad=lambda b:b+bytes(-len(b)%4)
    body=struct.pack('<5I2h',MAGIC,len(X),F.size,len(far),len(ex),i,j)+pad(pl)+ex.astype('u4').tobytes()+X[ex].astype('<f4').tobytes()+np.array(code,'u1').reshape(-1,3).T.tobytes()+two(np.array(far,'u4')); info=dict(sea=bool((d['kind']==19).all()),tile=[i,j],n=len(X),t=len(F),box=[float(q) for q in (X[:,0].min(),X[:,1].min(),X[:,2].min(),X[:,0].max(),X[:,1].max(),X[:,2].max())]); return pad(body),info
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True); z=gzip.compress(b,9,mtime=0)
    if p.exists() and p.read_bytes()==z: return len(z)
    q=p.with_suffix('.part'); q.write_bytes(z); os.replace(q,p); return len(z)
if __name__=='__main__':
    from multiprocessing import Pool
    only=[tuple(map(int,a.split(','))) for a in sys.argv[1:] if ',' in a]; f0=sorted(T.glob('*_0.npz')); f1=sorted(T.glob('*_1.npz'))
    with Pool(4) as p: r0=p.map(piece,f0,4); r1=p.map(piece,f1,8)
    sea=[i['sea'] for _,i in r0]; r0=[(b,i) for b,i in r0]
    b0=sum(write(OUT/f"0/{i['tile'][0]}_{i['tile'][1]}.bin",b) for b,i in r0 if not i['sea']); blocks={}
    for b,i in r1: blocks.setdefault((i['tile'][0]//4,i['tile'][1]//4),[]).append(b)
    b1=0
    for (I,J),q in blocks.items():
        h=4+8*len(q); off=[]; at=h
        for b in q: off+=[at,len(b)]; at+=len(b)
        b1+=write(OUT/f'1/{I}_{J}.bin',struct.pack(f'<{1+len(off)}I',len(q),*off)+b''.join(q))
    keep={f"{i['tile'][0]}_{i['tile'][1]}.bin" for _,i in r0 if not i['sea']}; [q.unlink() for q in (OUT/'0').glob('*.bin') if q.name not in keep]; keep={f'{I}_{J}.bin' for I,J in blocks}; [q.unlink() for q in (OUT/'1').glob('*.bin') if q.name not in keep]
    # old faces to switch off, by the numbers of the source, and which tiles stand for them
    o=np.load(STUDY/'old.npz'); g=np.load(A_/'gone.npz')['face']; names=o['names']; c,fn,t=o['c'][g],o['f'][g],o['t'][g]; ti=np.floor(t[:,[0,3,6]].mean(1)/128).astype(int); tj=np.floor(t[:,[2,5,8]].mean(1)/128).astype(int); have={tuple(i['tile']) for _,i in r0}; faces={}; cells={}
    for q in np.unique(c):
        m=c==q; v=np.sort(fn[m]); cut=np.flatnonzero(np.diff(v)!=1); s=np.r_[v[0],v[cut+1]]; e=np.r_[v[cut],v[-1]]+1; name=str(names[q]); faces[name]=dict(crc=zlib.crc32(gzip.decompress((P/'public/ground/cells'/(name+'.bin')).read_bytes())),ranges=np.c_[s,e].ravel().tolist()); w=sorted(set(zip(ti[m].tolist(),tj[m].tolist()))); miss=[x for x in w if x not in have]; assert not miss,(name,miss); cells[name]=[list(x) for x in w]
    (OUT/'faces.json').write_text(json.dumps(faces,separators=(',',':'))); lv={tuple(i['tile']):i for _,i in r1}
    man=dict(magic='SHG1',tiles=[[*i['tile'],*[round(v,2) for v in i['box']],0 if i['sea'] else i['t'],lv[tuple(i['tile'])]['t']] for _,i in r0],cells=cells); (OUT/'manifest.json').write_text(json.dumps(man,separators=(',',':')))
    log('level 0',b0,'bytes in',len(r0)-sum(sea),'level 1',b1,'in',len(blocks),'| faces.json',(OUT/'faces.json').stat().st_size,'manifest',(OUT/'manifest.json').stat().st_size,'| triangles',sum(i['t'] for _,i in r0),sum(i['t'] for _,i in r1),'corners',sum(i['n'] for _,i in r0),sum(i['n'] for _,i in r1))
    # all at once into the page, so that nobody loads half of an export
    for q in sorted(OUT.rglob('*')):
        if q.is_file():
            w=WEBG/q.relative_to(OUT); w.parent.mkdir(parents=True,exist_ok=True); b=q.read_bytes()
            if not w.exists() or w.read_bytes()!=b: v=w.with_name(w.name+'.part'); v.write_bytes(b); os.replace(v,w)
    for q in WEBG.rglob('*.bin'):
        if q.name!='base.bin' and not (OUT/q.relative_to(WEBG)).exists(): q.unlink()
