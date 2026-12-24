"""python pack.py <export folder> <web>/public/shore/things: parts.bin and the parts of manifest.json"""
import sys,os,glob,json,re,numpy as np
H=os.path.dirname(os.path.abspath(__file__))
for q in (H+'/../load',H+'/../../web/tools/shore/load'):
    if os.path.exists(q+'/codec.py'): sys.path.insert(0,q)
import codec
src,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True)
#        desktop, phone distances of the levels; 0 = never
REACH=[([*range(0,10),48,49,50,51],((24,6),(70,18),(420,150))),(range(10,16),((14,5),(45,14),(210,70))),(range(16,24),((22,7),(80,24),(420,150))),(range(24,32),((22,7),(80,24),(420,150))),
 (range(32,36),((8,3.5),(45,12))),(range(36,40),((11,4),(50,14))),(range(40,44),((11,4),(55,14))),(range(44,48),((14,4),))]
# far away, and for thin things sooner, a few shapes stand for all: fewer draws. (level, part) -> part
AS={**{(2,k):1 for k in range(0,8)},(2,9):8,(2,50):6,(2,51):6,**{(2,k):11 for k in range(10,16)},**{(1,k):(11 if k%2 else 12) for k in range(10,16)},**{(2,k):16 for k in range(16,24)},**{(2,k):24 for k in range(24,32)},(1,38):37,(1,41):40,(1,43):42,(1,17):16,(1,19):18,(1,21):20}
# phones draw fewer shapes still: part -> part at every level that has no far shape already
TRUNK={*range(16),48,49,50,51}      # long things with an axis
FEW={49:5,51:50,2:1,4:3,7:5,9:8,11:10,13:12,14:12,15:10,17:16,19:18,21:20,23:22,28:24,29:25,30:26,31:27,33:32,34:35,38:37,41:40,43:42,44:46,45:47}; NEAR={0:1,3:1,6:5}
files={}
for f in glob.glob(src+'/*.npz'):
    k,name,l=re.match(r'(\d+)_(.+)_L(\d)\.npz$',os.path.basename(f)).groups(); files.setdefault(int(k),(name,{}))[1][int(l)]=f
rec=[];at=[];parts=[];dims={}
for k in sorted(files):
    name,ls=files[k]; reach=next(r for q,r in REACH if k in q); radius=0; low=9;high=-9; levels=[]
    for l in sorted(ls):
        a=np.load(ls[l]); ink=np.zeros((len(a['position']),4),np.uint8); ink[:,:3]=(np.round(a['rgb']/3)*3).clip(0,255); ink[:,3]=a['code']      # steps nobody sees, a fifth fewer bytes
        uv=np.round((a['uv']-np.minimum(a['uv'].min(0),0))*128)/128 if 'uv' in a else None
        t=codec.tidy(a['position'],a['normal'],ink,np.arange(len(ink)),uv=uv)
        radius=max(radius,float(np.linalg.norm(a['position'],axis=1).max())); low=min(low,float(a['position'][:,1].min())); high=max(high,float(a['position'][:,1].max()))
        rec.append(codec.mesh(**t)); at.append((len(parts),len(levels))); levels.append(dict(record=None,desktop=reach[l][0],phone=reach[l][1],triangles=len(t['index'])//3)); print(k,name,l,len(t['index'])//3,'tri',len(t['position']),'v',len(rec[-1]))
    a=np.load(ls[0]); q=np.unique(np.round(a['position'],4),axis=0); d=dict(name=name,low=low,high=high,size=np.ptp(q,0).round(4).tolist())
    extra={}
    if k in TRUNK:      # axis and radius of the trunk at 11 stations, for laying it on the ground (stubs and roots left out)
        if k==49: q=q[q[:,0]<3.0]      # the arms of the fork are left out
        if k==48: q=q[q[:,0]>-1.15]
        x0,x1=np.percentile(q[:,0],[1,99]); st=[]
        for x in np.linspace(x0,x1,11):
            m=q[np.abs(q[:,0]-x)<(x1-x0)/16]; c=np.median(m[:,1:],0)
            for _ in range(4): r=np.linalg.norm(m[:,1:]-c,axis=1); ok=r<np.median(r)*1.35; b=m[ok][:,1:]; c=(np.percentile(b,4,0)+np.percentile(b,96,0))/2
            st.append([x,*c,float(np.percentile(np.linalg.norm(m[ok][:,1:]-c,axis=1),70))])
        st=np.array(st); mid=np.array([np.median(st[max(0,i-2):i+3],0) for i in range(11)])      # a stub or a knot beside the trunk must not pull the axis
        for i in range(1,10):
            if st[i,3]<mid[i,3]*.75 or np.hypot(*(st[i,1:3]-mid[i,1:3]))>.25: st[i,1:]=mid[i,1:]
        if k in(8,9,48): st[0][3]=max(st[0][3],.72); d['length']=round(float(x1-x0),3)      # a root plate holds its end up
        d['stations']=np.round(st,4).tolist(); extra=dict(half=round(float(np.abs(q[:,0]).max()),3))
        if k<10 or k>47: extra['trunk']=np.round(st,2).tolist()
    dims[k]=d
    parts.append(dict(id=k,name=name,radius=round(radius,3),low=round(low,3),high=round(high,3),levels=levels,**extra))
def fit(k,to):
    a,b=dims[k],dims[to]; girth=lambda d:float(np.median(np.array(d['stations'])[:,3])); v=[a['size'][0]/b['size'][0],girth(a)/girth(b),girth(a)/girth(b)] if k in TRUNK else (np.array(a['size'])/b['size']).tolist()
    return [to,[round(float(q),3) for q in v]]
for p in parts:
    for l,v in enumerate(p['levels']):
        k=p['id']; to=AS.get((l,k),k); few=to if to!=k else FEW.get(k,k) if l==0 else NEAR.get(FEW.get(k,k),FEW.get(k,k)); few=AS.get((l,few),few); few=AS.get((l,few),few)
        if to!=k: v['as']=fit(k,to)
        if few!=to: v['few']=fit(k,few)
for (p,l),r in zip(at,codec.write(out+'/parts.bin',rec)): parts[p]['levels'][l]['record']=r
m=out+'/manifest.json'; j=json.load(open(m)) if os.path.exists(m) else {}
j.update(file='things/parts.bin',parts=parts); s=json.dumps(j,separators=(',',':')); open(m+'.part','w',newline='\n').write(s); os.replace(m+'.part',m)
json.dump(dims,open(os.path.join(out if 'out' in os.path.normpath(out).split(os.sep) else src+'/..','dims.json'),'w')); print('parts.bin',os.path.getsize(out+'/parts.bin'),'manifest',len(s))
