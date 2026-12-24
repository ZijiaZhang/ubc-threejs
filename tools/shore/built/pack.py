"""Light, files and manifest. See build.py."""
from world import *
THINGS=WEB+'/public/shore/things'
def asoup(r): o=Soup(); o.P,o.N,o.C,o.K,o.U,o.T,o.n=[r['position']],[r['normal']],[r['ink'][:,:3].astype(float)],[r['ink'][:,3].astype(int)],[np.zeros((len(r['position']),2))],[r['index'].reshape(-1,3)],len(r['position']); return o
def scene(w,made,A,path):
    """All corners and rows in one file for ShoreBuilt.py."""
    d={};names=[]
    def put(key,file,name,level,kind,o): p,n,c,k,u,t=o.arrays(); d.update({key+'_p':p.astype('f4'),key+'_n':n.astype('f4'),key+'_ink':o.ink(),key+'_uv':u.astype('f4'),key+'_t':t.astype('i4')}); names.append('|'.join((key,file,name,level,kind)))
    for i,q in enumerate(w.pieces):
        for k in ('near','far'):
            if q[k] is not None and q[k].tris: put(f'm{i}{k[0]}',q['file'],q['name'],k,q['kind'] or '',q[k])
    for i,L in made.items():
        for k,o in enumerate(L): put(f'part{i}_{k}','part',f'{i}_{0}'.split('_')[0],f'L{k}','',o)
    R=rotmats(A['q'])*A['s'][:,None,:]; np.savez(path+'.tmp.npz',names=np.array('\n'.join(names)),row_part=A['part'],row_p=A['p'].astype('f4'),row_m=R.astype('f4'),row_tint=A['tint'].astype('f4'),**d); os.replace(path+'.tmp.npz',path)
def unhide(L,slot,A):
    """A corner that sits inside something else (grit under a timber, the foot of a post) has no light at all, and the page would draw that black far into
    the open face. It takes three quarters of what its neighbours in the mesh have; a stone whose top is covered takes part of the light of the stones around."""
    from scipy.spatial import cKDTree
    L=L.astype(float); at=0
    for q,k,m in slot:
        l=L[at:at+m]; p,*_,t=q[k].arrays(); _,g=np.unique(np.round(np.asarray(p)*50).astype(int),axis=0,return_inverse=True); g=g.ravel(); t=np.asarray(t).reshape(-1,3); e=g[np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]])]; e=np.concatenate([e,e[:,::-1]]); n=g.max()+1
        lit=l[:,0]>8; c=np.bincount(g,lit,n); v=np.stack([np.bincount(g,l[:,j]*lit,n) for j in range(10)],1)/np.maximum(c,1)[:,None]; known=c>0
        for _ in range(4):
            w=known[e[:,1]]&~known[e[:,0]]; c=np.bincount(e[w,0],minlength=n); u=np.stack([np.bincount(e[w,0],v[e[w,1],j],n) for j in range(10)],1)/np.maximum(c,1)[:,None]; new=c>0; v[new]=u[new]*.75; known|=new
        d=~lit&known[g]; l[d]=v[g[d]]; at+=m
    r=L[at:]; i=np.flatnonzero((A['part']>=24)&(A['part']<32)|np.isin(A['part'],(95,96))) if len(A['part']) else []
    if len(i)>8:
        _,o=cKDTree(A['p'][i]).query(A['p'][i],k=7); r[i]=np.maximum(r[i],.5*r[i][o[:,1:]].mean(1))
    if len(r)>8:       # a rail whose one point falls into a post: the light of the lit rows beside it
        dark=np.flatnonzero(r[:,0]<=8); lit=np.flatnonzero(r[:,0]>8); d,o=cKDTree(A['p'][lit]).query(A['p'][dark],k=4); w=1/(d+.3); r[dark]=np.maximum((r[lit[o]]*w[...,None]).sum(1)/w.sum(1)[:,None]*np.where(d[:,:1]<4,1,.7),9); print('dark rows',len(dark),'left',int((r[:,0]<=8).sum()))
    return L.round().clip(0,255).astype(np.uint8)
def pack(w,PARTS,light=True,occ=True,reuse=False):
    os.makedirs(OUT,exist_ok=True); t0=time.perf_counter()
    A=rowarrays(w.rows); used=[int(i) for i in np.unique(A['part'])] if len(A['part']) else []
    made={i:PARTS[i]['make']() for i in used if i in PARTS}; rubble={}
    if any(i<64 for i in used):
        man=json.load(open(THINGS+'/manifest.json')); raw=codec.load(WEB+'/public/shore/'+man['file']); rubble={p['id']:[codec.read_mesh(raw,l['record'][0]) for l in p['levels']] for p in man['parts'] if p['id'] in used}
    if occ: blockers(w,made,rubble,S+'/occ/d.npz')
    scene(w,{**made,**{i:[asoup(q) for q in r] for i,r in rubble.items()}},A,SCR+'/scene.npz')
    # Points for the light: every corner of the unique meshes, one point over each row.
    P=[];N=[];slot=[]
    for q in w.pieces:
        for k in ('near','far'):
            if q[k] is None or not q[k].tris: q[k]=None; continue
            p,n,*_=q[k].arrays(); slot.append((q,k,len(p))); P.append(p+unit(n)*.01+([0,q['lift'],0] if k=='far' else [0,0,0])); N.append(n)
    if len(A['part']):
        top={i:max(.02,float(m[0].arrays()[0][:,1].max())) for i,m in made.items()}; top.update({i:float(r[0]['position'][:,1].max()) for i,r in rubble.items()}); up=np.array([top[i] for i in A['part']]); R=rotmats(A['q']); cap=np.where(np.isin(A['part'],(71,72,87,88,89,68)),.6,1.); P.append(A['p']+np.where(cap[:,None]<1,R[:,:,1]*(up*A['s'][:,1]*cap)[:,None]+[.3,0,.0],np.array([0,1.,0])*(up*A['s'][:,1]+.04)[:,None])); N.append(np.repeat([[0,1.,0]],len(up),0))
    n=sum(map(len,P)); print('light for',n,'points')
    L=trace(np.concatenate(P),np.concatenate(N),('--push','.03'),reuse) if light else np.tile(np.array([200]+[60]*9,np.uint8),(n,1)); at=0
    if light: L=unhide(L,slot,A)
    # The last bits are noise of the samples: rounding them off cannot be seen and saves a third of the bytes. The steps grow with the value, so the dark keeps its tones.
    def steps(ratio,least):
        v=[0]
        while v[-1]<255: v.append(min(255,max(v[-1]+least,round(v[-1]*ratio))))
        v=np.array(v); t=np.arange(256); return v[np.abs(t[:,None]-v[None]).argmin(1)].astype(np.uint8)
    L=np.asarray(L).astype(np.uint8); m0=len(L)-(len(A['part']) if len(A['part']) else 0); L=np.concatenate([np.concatenate([steps(1.06,5)[L[a:b,:1]],steps(r_,k_)[L[a:b,1:]]],1) for a,b,r_,k_ in ((0,m0,1.12,5),(m0,len(L),1.15,6))])
    for q,k,m in slot: q[k+'_light']=L[at:at+m]; at+=m
    row_light=L[at:]
    files={}; manifest=dict(version=1,parts=[],pieces=[],stones={});
    # Some way off one stone stands for two, further away one for four: fewer meshes to draw. The scale brings it to the size of the one it replaces.
    size=lambda i:np.ptp(rubble[i][0]['position'],axis=0)
    for i in rubble:
        if 24<=i<32: manifest['stones'][i]=[None]+[[int(j),[round(float(v),3) for v in size(i)/size(j)]] if j!=i and j in rubble else None for j in (i&~1,i&~3)]
    tri=dict(near=0,far=0)
    for q in w.pieces:
        e=dict(file='built/'+q['file']+'.bin',name=q['name']); box_=[]
        for k in ('near','far'):
            if q[k] is None: continue
            r=q[k].record(q[k+'_light'],picture=q['kind']=='mural'); files.setdefault(q['file'],[]).append(r); e[k]=dict(record=(q['file'],len(files[q['file']])-1),desktop=q[k+'_to'][0],phone=q[k+'_to'][1],triangles=q[k].tris); tri[k]+=q[k].tris; box_.append(q[k].arrays()[0])
        p=np.concatenate(box_); lo,hi=p.min(0),p.max(0); e['at']=[round(float(v),1) for v in (lo+hi)/2]; e['half']=[round(float(v),1) for v in (hi-lo)/2+.05]
        if not q['cast']: e['cast']=False
        if q['start']: e['start']=dict(desktop=q['start'][0],phone=q['start'][1])
        if q['kind']: e['kind']=q['kind']
        if q['sky']: e['sky']=q['sky']
        manifest['pieces'].append(e)
    # Everything into a folder of our own first; the shared one is changed in one go, the manifest last.
    DRAFT=SCR+'/draft'; os.makedirs(DRAFT,exist_ok=True); [os.remove(DRAFT+'/'+f) for f in os.listdir(DRAFT)]
    size={}; table={f:codec.write(DRAFT+'/'+f+'.bin',r) for f,r in files.items()}
    for e in manifest['pieces']:
        for k in ('near','far'):
            if k in e: f,i=e[k]['record']; e[k]['record']=table[f][i]
    recs=[];rows_=[]
    for i,L_ in made.items():
        d=PARTS[i]; lv=[]
        for k,m in enumerate(L_): lv.append((len(recs),k,m.tris)); recs.append(m.record())
        P0=L_[0].arrays()[0]; hx=float(np.abs(P0[:,0]).max()); rr=float(np.linalg.norm(P0,axis=1).max()); lo,hi=P0.min(0),P0.max(0); long=hx>3*max(np.abs(P0[:,1:]).max(),.01) or i in(64,65,66,67,69,73,74,86); cast=sum(1 for q in d['desktop'] if q<=max(d['shadow'][0],0)*1.2) if d['shadow'][0] else 0
        rows_.append((dict(id=i,name=d['name'],radius=round(rr,3),low=round(float(lo[1]),3),high=round(float(hi[1]),3),cast=max(1 if d['shadow'][0] else 0,cast),**(dict(half=round(hx,3)) if long else {})),lv,d))
    if recs:
        t=codec.write(DRAFT+'/parts.bin',recs)
        for e,lv,d in rows_: e['levels']=[dict(record=t[j],desktop=d['desktop'][k],phone=d['phone'][k],triangles=n_) for j,k,n_ in lv]; manifest['parts'].append(e)
        codec.write_rows(DRAFT+'/rows.bin',x=A['p'][:,0],y=A['p'][:,1],z=A['p'][:,2],quaternion=A['q'],scale=A['s'],part=A['part'],tint=A['tint'],flags=A['flags'],light=row_light)
    if w.walk: codec.write_walk(DRAFT+'/walk.bin',w.walk)
    json.dump(manifest,open(DRAFT+'/manifest.json.part','w'),separators=(',',':')); os.replace(DRAFT+'/manifest.json.part',DRAFT+'/manifest.json')
    for f in sorted(os.listdir(DRAFT),key=lambda f:f=='manifest.json'):
        for wait in range(40):        # somebody may be reading the old one
            try: os.replace(DRAFT+'/'+f,OUT+'/'+f); break
            except PermissionError:
                if wait==39: raise
                time.sleep(.25)
    subprocess.run([sys.executable,WEB+'/tools/shore/load/merge.py'],check=True)
    print('triangles',tri,'rows',len(A['part']),'walk',len(w.walk)); print({f:os.path.getsize(OUT+'/'+f) for f in os.listdir(OUT)},sum(os.path.getsize(OUT+'/'+f) for f in os.listdir(OUT)))
