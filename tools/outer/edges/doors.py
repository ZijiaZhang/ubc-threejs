"""Can one walk from a street to every front door? Hedges, walls, fences, gates, cars and houses stand in the way; a body is 30 cm thick."""
import json,sys
import numpy as np
from scipy import ndimage
import folders
from folders import OUTER
P=lambda f: json.load(open(f)); G=.25; BODY=.30
mine=sys.argv[1] if len(sys.argv)>1 else folders.PARTS
W=P(mine+'/solid.json')['walls']; S=P(OUTER+'/parts/homes/solid.json'); H=P(OUTER+'/parts/homes/homes.json'); H=H if isinstance(H,list) else H['homes']
pts=np.array([(h['x'],h['z']) for h in H]); lo=pts.min(0)-60; n=np.ceil((pts.max(0)+60-lo)/G).astype(int)[::-1]; shut=np.zeros(n,bool)
def mark(a,b,r):
    a,b=np.array(a),np.array(b); x0,z0=np.maximum(((np.minimum(a,b)-r-lo)/G).astype(int),0); x1,z1=((np.maximum(a,b)+r-lo)/G).astype(int)+2; X,Z=np.meshgrid(lo[0]+(np.arange(x0,x1)+.5)*G,lo[1]+(np.arange(z0,z1)+.5)*G); d=b-a; u=np.clip(((X-a[0])*d[0]+(Z-a[1])*d[1])/max(d@d,1e-9),0,1); m=np.hypot(X-a[0]-u*d[0],Z-a[1]-u*d[1])<r; s=shut[z0:z1,x0:x1]; s|=m[:s.shape[0],:s.shape[1]]
for w in W: mark((w['a'][0],w['a'][2]),(w['b'][0],w['b'][2]),w['r']+BODY)
from PIL import Image,ImageDraw
im=Image.new('1',(n[1],n[0])); d=ImageDraw.Draw(im)
for o in S['outlines']: d.polygon([tuple((np.array(p[:2])-lo)/G) for p in o],fill=1)
houses=np.array(im); base=ndimage.label(~houses)[0]; free=np.bincount(base.ravel()); free[0]=0; free=base==free.argmax(); own=[]; L,_=ndimage.label(~(shut|houses)); size=np.bincount(L.ravel()); size[0]=0; main=size.argmax(); bad=[]; doors=0
for h in H:
    ok=[]; out=[]
    for q in h['doors']:
        p=q.get('foot') or [q['x']+q['out'][0]*1.2,q['z']+q['out'][1]*1.2]; j,i=((np.array(p[:2])-lo)/G).astype(int); r=int(1.2/G); w=L[i-r:i+r+1,j-r:j+r+1]; ok.append(bool((w==main).any())); out.append(bool(free[i-r:i+r+1,j-r:j+r+1].any())); doors+=1
    if ok and not any(ok): (bad if any(out) else own).append((h['id'],round(h['x']),round(h['z'])))
print(len(H),'houses,',doors,'doors; free ground in one piece',round(size[main]*G*G/1e4,1),'ha; shut in by hedges, walls or cars:',bad)
if own: print('steps inside the outline of the houses themselves, nothing of the gardens in the way:',own)
raise SystemExit(bool(bad))
