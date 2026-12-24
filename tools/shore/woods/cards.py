"""Pictures of the plants by tracing rays through the same quads and tubes the page draws.
python cards.py look [names]   -> e/look-<name>.png, lit by a sun, to judge the shapes
python cards.py                -> e/cards.npz: colour, cover, normal and open sky of 10 trees and a heap of brush from 1 to 4 sides"""
import os,sys,time,math
os.environ.setdefault('OMP_NUM_THREADS','4')
import numpy as np
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from trees import *
SHEET=np.asarray(Image.open(OUT/'leaves.png'),float)/255
def tinted(t):
    """Inner and lower leaves are darker and bluer, outer ones lighter and yellower. The page does the same with the same numbers."""
    t=np.asarray(t)[:,None]; return (1-t)*np.array([.62,.70,.74])+t*np.array([1.08,1.06,1.02])
def sample(uv):
    u=np.clip(uv[:,0]*2048-.5,0,2046.99); v=np.clip(uv[:,1]*2048-.5,0,2046.99); i,j=u.astype(int),v.astype(int); a,b=(u-i)[:,None],(v-j)[:,None]; S=SHEET; return S[j,i]*(1-a)*(1-b)+S[j,i+1]*a*(1-b)+S[j+1,i]*(1-a)*b+S[j+1,i+1]*a*b
def trace(D,key,lev,az,x0,x1,y0,y1,w,h,ss,el=0.,only=None):
    """Orthographic picture. Returns per pixel colour (premultiplied), cover, normal in view axes (premultiplied), sky (premultiplied), position."""
    g=lambda k:D.get(f'{key}_{lev}_{k}'); q={k:g(k) for k in('c','a','n','out','size','width','cell','sub','tint')} if g('c') is not None else None; W=dict(v=g('wv'),n=g('wn'),uv=g('wuv'),f=g('wf')) if g('wv') is not None else None
    if q is not None: q={k:(v.astype(int) if k in('cell','sub') else v.astype(float)) for k,v in q.items()}
    R=Rays(W,q,sheet=SHEET[...,3]); c,s=math.cos(az),math.sin(az); right=np.array([c,0,-s]); back=np.array([s*math.cos(el),math.sin(el),c*math.cos(el)]); up=np.cross(back,right); W_,H_=w*ss,h*ss
    X=x0+(np.arange(W_)+.5)/W_*(x1-x0); Y=y1-(np.arange(H_)+.5)/H_*(y1-y0); XX,YY=np.meshgrid(X,Y); far=60.; o=(right*XX[...,None]+up*YY[...,None]+back*far).reshape(-1,3); d=np.broadcast_to(-back,o.shape); prim,uv,dist=R.shoot(o,d,40); hit=prim>=0; col=np.zeros((len(o),3)); nor=np.zeros((len(o),3)); sky=np.zeros(len(o)); pos=o+d*np.where(hit,dist,0)[:,None]
    leaf=hit&(prim>=R.nw)
    if leaf.any(): k=(prim[leaf]-R.nw)//2; col[leaf]=sample(uv[leaf])[:,:3]*tinted(q['tint'][k]); t=(( pos[leaf]-q['c'][k])*q['a'][k]).sum(1)/q['size'][k]+.5; sk=g('sky')[k]; sky[leaf]=sk[:,0]*(1-t)+sk[:,1]*t; nor[leaf]=q['out'][k]
    wd=hit&(prim<R.nw)
    if wd.any():
        f=W['f'][prim[wd]]; p=pos[wd]; A,B,C=(W['v'][f[:,i]] for i in range(3)); v0,v1,v2=B-A,C-A,p-A; d00,d01,d11,d20,d21=(v0*v0).sum(1),(v0*v1).sum(1),(v1*v1).sum(1),(v2*v0).sum(1),(v2*v1).sum(1); den=np.maximum(d00*d11-d01*d01,1e-12); b=(d11*d20-d01*d21)/den; c_=(d00*d21-d01*d20)/den; w3=np.clip(np.stack([1-b-c_,b,c_],1),0,1); mixv=lambda a:(a[f]*w3.reshape(w3.shape+(1,)*(a.ndim-1))).sum(1); col[wd]=sample(mixv(W['uv']))[:,:3]; nor[wd]=unit(mixv(W['n'])); sky[wd]=mixv(g('wsky'))
    nv=np.stack([(nor*right).sum(1),(nor*up).sum(1),(nor*back).sum(1)],1); m=lambda a:a.reshape(h,ss,w,ss,-1).mean((1,3)); return m(col),m(hit.astype(float))[...,0],m(nv),m(sky)[...,0],nor.reshape(H_,W_,3),pos.reshape(H_,W_,3),prim.reshape(H_,W_)
LIN=lambda c:np.clip(c,0,None)**2.2
def light(col,cov,nv,sky,sun=(-.45,.62,.64)):
    s=unit(np.array(sun)); a=np.maximum(cov,1e-3)[...,None]; n=nv/a; n=unit(n+1e-6); c=LIN(col/a); k=(sky/a[...,0]); nl=n@s; wrap=np.clip((nl+.35)/1.35,0,1)*np.clip(.15+1.1*k,0,1); L=wrap[...,None]*np.array([2.6,2.45,2.1])+(k*(.62+.38*n[...,1]))[...,None]*np.array([.62,.78,1.0])+.05; r=c*L; r=r/(1+r*.35); return r**(1/2.2)
def main():
    D=dict(np.load(OUT/'models.npz')); names=[('t',i,str(n)) for i,n in enumerate(D['t_names'])]+[('u',i,str(n)+('2' if i==1 else '')) for i,n in enumerate(D['u_names'])]
    if sys.argv[1:2]==['look']:
        want=sys.argv[2:]; rows=[]
        for g,i,n in names:
            if want and n not in want: continue
            H,R=D[g+'_size'][i]; m=1.12*max(R,H*.30) if g=='t' else max(R,H*.6)*1.2; t=time.time(); im=[]; px=560
            for lev in range(3): c,a,nv,sk,*_=trace(D,f'{g}{i}',lev,.6+0*lev,-m,m,-.03*H,H*1.06,int(px*2*m/(1.09*H)),px,2 if lev==0 else 2,el=0 if g=='t' else .35); L=light(c,a,nv,sk); im.append(L*a[...,None]+np.array([.62,.70,.82])*(1-a[...,None]))
            Image.fromarray(np.uint8(np.clip(np.concatenate(im,1),0,1)*255)).save(OUT/f'look-{n}.png'); print(n,f'{time.time()-t:.1f}s',flush=True)
        return
    # ---- the atlas of far pictures, 2048 x 1024: conifers and the dead tree above (16 of 128 x 512), broad crowns below (12 of 256 x 256), 2 bushes, 2 heaps of brush
    J=[]; F={}; H={str(n):D['t_size'][i] for i,n in enumerate(D['t_names'])}
    def reach(key,az,level=1):
        q=D[f'{key}_{level}_c']; s=D[f'{key}_{level}_size']*.5; return float(np.max(np.abs(q[:,0]*math.cos(az)-q[:,2]*math.sin(az))+s*.7)),float((q[:,1]+s*.8).max())
    slot=0
    for i,n in enumerate(D['t_names']):
        n=str(n); tall=n.startswith(('cedar','fir','snag')); sides=dict(bush=2,cedar_b=3,fir_a=3,fir_b=3,fir_c=2,snag=1).get(n,4); azs=[k*math.pi/sides for k in range(sides)]; half=max(reach(f't{i}',a)[0] for a in azs); top=max(reach(f't{i}',a)[1] for a in azs); cells=[]
        if n=='snag': half,top=H[n][1]*1.1,H[n][0]
        for k,a in enumerate(azs):
            if tall: r=(slot*128,0,128,512); slot+=1
            else: j=i*4+k; r=(j%8*256,512+j//8*256,256,256)
            cells.append(r); J.append((f't{i}',a,half,-.02*H[n][0],top,r))
        F[n]=dict(half=half,low=float(-.02*H[n][0]),top=top,cells=cells)
    # a heap of brush: salmonberry, bramble and salal side by side
    rng=np.random.default_rng(5); parts=[]; cells=[(1536,768,256,256),(1792,768,256,256)]
    un=[str(n) for n in D['u_names']]
    for k,(n,x,z,s) in enumerate([('salmonberry',-1.5,.1,1.15),('thimbleberry',1.45,.2,1.25),('blackberry',.1,.55,1.2),('salmonberry',.2,-.6,1.45),('blackberry',-1.9,-.5,.9),('salal',2.1,.5,1.),('salal',-.6,1.1,1.)]):
        i=un.index(n); q={a:D[f'u{i}_1_{a}'].copy() for a in('c','a','n','out','size','width','cell','sub','tint','sky')}; t=rng.uniform(0,6.28); c_,s_=math.cos(t),math.sin(t); R=np.array([[c_,0,s_],[0,1,0],[-s_,0,c_]])
        for a in('c','a','n','out'): q[a]=q[a]@R.T
        q['c']=q['c']*s+[x,0,z]; q['size']*=s; parts.append(q)
    for a in parts[0]: D[f'heap_1_{a}']=np.concatenate([p[a] for p in parts])
    half=max(reach('heap',a)[0] for a in(0,math.pi/2)); top=reach('heap',0)[1]; F['heap']=dict(half=half,low=-.04,top=top,cells=cells); J+=[('heap',a,half,-.04,top,r) for a,r in zip((0,math.pi/2),cells)]
    col=np.zeros((1024,2048,4)); nor=np.zeros((1024,2048,3)); nor[...,:2]=.5; nor[...,2]=.5; ss=3; t=time.time()
    from scipy import ndimage as nd
    for key,az,half,lo,hi,(x,y,w,h) in J:
        c,a,nv,sk,*_=trace(D,key,1,az,-half,half,lo,hi,w,h,ss); m=np.maximum(a,1e-3); rgb=c/m[...,None]; n=unit(nv/m[...,None]+1e-6); sky=sk/m; idx=nd.distance_transform_edt(a<.3,return_distances=False,return_indices=True); d=nd.distance_transform_edt(a<.3); mean=c.sum((0,1))/a.sum(); fw=np.exp(-d/5)[...,None]; hole=(a<.3)[...,None]
        rgb=np.where(hole,rgb[tuple(idx)]*fw+mean*(1-fw),rgb); n=np.where(hole,n[tuple(idx)],n); sky=np.where(hole[...,0],sky[tuple(idx)],sky); col[y:y+h,x:x+w]=np.dstack([rgb,a]); nor[y:y+h,x:x+w]=np.dstack([n[...,:2]*.5+.5,sky]); print(key,round(az,2),'cover',round(float((a>.5).mean()),3),f'{time.time()-t:.0f}s',flush=True)
    Image.fromarray(np.uint8(np.clip(col,0,1)*255+.5)).save(OUT/'cards.png'); Image.fromarray(np.uint8(np.clip(nor,0,1)*255+.5)).save(OUT/'cards-n.png')
    import json; (OUT/'cards.json').write_text(json.dumps(F))
if __name__=='__main__': main()
