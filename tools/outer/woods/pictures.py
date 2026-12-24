"""Far pictures of the street trees: 2048 x 1024 beside the atlas of the beach -> b/cards.png, b/cards-n.png, b/cards.json."""
import json,math,time
from plants import *
from PIL import Image
from scipy import ndimage as nd
SIZE=(2048,1024)
PLACE={'spruce':[(k*256,0,256,512) for k in range(3)],'birch':[(768+k*256,0,256,512) for k in range(2)],'column':[(1280+k*128,0,128,512) for k in range(2)],'maple_s':[(1536+k%2*256,k//2*256,256,256) for k in range(4)],
 'plum':[(k*256,512,256,256) for k in range(4)],'cherry':[(1024+k*256,512,256,256) for k in range(4)],'young':[(k*256,768,256,256) for k in range(2)],'laurel':[(512+k*256,768,256,256) for k in range(2)],'maple_red':[(1024+k*256,768,256,256) for k in range(4)]}
def main():
    D=dict(np.load(OUT+'models.npz')); names=[str(n) for n in D['t_names']]; col=np.zeros((SIZE[1],SIZE[0],4)); nor=np.full((SIZE[1],SIZE[0],3),.5); F={}; t=time.time()
    for kind,cells in PLACE.items():
        i=names.index(KINDS[kind]['form']); key=f't{i}'; cards=toned(kind); H=float(D['t_size'][i][0]); azs=[k*math.pi/len(cells) for k in range(len(cells))]
        def reach(az): q=D[f'{key}_1_c']; s=D[f'{key}_1_size']*.5; return float(np.max(np.abs(q[:,0]*math.cos(az)-q[:,2]*math.sin(az))+s*.7)),float((q[:,1]+s*.8).max())
        half=max(reach(a)[0] for a in azs); top=max(reach(a)[1] for a in azs); lo=-.02*H; F[kind]=dict(half=half,low=lo,top=top,cells=cells)
        for az,(x,y,w,h) in zip(azs,cells):
            c,a,nv,sk,*_=cards.trace(D,key,1,az,-half,half,lo,top,w,h,3); m=np.maximum(a,1e-3); rgb=c/m[...,None]; n=tr.unit(nv/m[...,None]+1e-6); sky=sk/m; idx=nd.distance_transform_edt(a<.3,return_distances=False,return_indices=True); d=nd.distance_transform_edt(a<.3); mean=c.sum((0,1))/a.sum(); fw=np.exp(-d/5)[...,None]; hole=(a<.3)[...,None]
            rgb=np.where(hole,rgb[tuple(idx)]*fw+mean*(1-fw),rgb); n=np.where(hole,n[tuple(idx)],n); sky=np.where(hole[...,0],sky[tuple(idx)],sky); col[y:y+h,x:x+w]=np.dstack([rgb,a]); nor[y:y+h,x:x+w]=np.dstack([n[...,:2]*.5+.5,sky])
        print(kind,round(half,2),round(top,2),f'{time.time()-t:.0f}s',flush=True)
    Image.fromarray(np.uint8(np.clip(col,0,1)*255+.5)).save(OUT+'cards.png'); Image.fromarray(np.uint8(np.clip(nor,0,1)*255+.5)).save(OUT+'cards-n.png'); json.dump(F,open(OUT+'cards.json','w'))
if __name__=='__main__': main()
