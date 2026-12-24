"""Light on the streets: sky and bounce for the three times of day on a grid of 2 m, in blocks of 32 m -> work/light.raw

    python light.py [--nolock]      traces with tools/outer/load/trace.py, so parts/* have to be there

OLG1: magic, blocks u4, then i, j i2 of every block and ten planes (sky, then red green blue of day, dusk, night) in STEPS, as
differences along the rows of a block. Cells inside houses and hedges take the light of their neighbours.
"""
import json, os, pickle, struct, sys, gzip
import numpy as np, shapely
from scipy import ndimage as nd
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../edges',HERE+'/../load']
from plan import WORK, OUTER
from fields import Fields
STEP=2; N=16; STEPS=(5,6,12); SPARE=3.
def fold(l):
    l=l.astype(int); o=np.zeros_like(l); a,b,c=STEPS; o[...,0]=np.round(l[...,0]/a).clip(0,255//a)
    for k in(1,4,7):
        o[...,k+1]=np.round(l[...,k+1]/b).clip(0,255//b); g=o[...,k+1]*b
        for q in(k,k+2): o[...,q]=np.round((l[...,q]-g)/c).astype(int)&255
    return o.astype('u1')
def main():
    v=np.concatenate([np.load(WORK+'/near.npz')['xyz'][:,[0,2]],np.load(WORK+'/near.npz')['runs'][:,:2]]); x0,z0=np.floor(v.min(0)/32)*32-32; x1,z1=np.ceil(v.max(0)/32)*32+32; W,H=int((x1-x0)/STEP),int((z1-z0)/STEP)
    plan=pickle.load(open(WORK+'/plan.pkl','rb')); near=np.load(WORK+'/near.npz'); used=np.zeros((H,W),bool); t=near['tri']; q=near['xyz'][t][:,:,[0,2]]
    for w in np.array([[1/3,1/3,1/3],[1,0,0],[0,1,0],[0,0,1],[.5,.5,0],[0,.5,.5],[.5,0,.5]]): c=np.einsum('j,tjk->tk',w,q); used[((c[:,1]-z0)/STEP).astype(int),((c[:,0]-x0)/STEP).astype(int)]=True
    used=nd.binary_dilation(used,np.ones((3,3))); j,i=np.nonzero(used); x=x0+STEP*(i+.5); z=z0+STEP*(j+.5)
    # height of what lies there: the streets where they are, else the page's ground
    from embreex.rtcore_scene import EmbreeScene
    from embreex.mesh_construction import TriangleMesh
    F=Fields(plan); y=F.T(x,z); sc=EmbreeScene(); TriangleMesh(sc,near['xyz'].astype('f4'),t.astype('i4')); o=np.stack([x,np.full(len(x),300.),z],1).astype('f4'); dd=sc.run(o,np.tile(np.float32([[0,-1,0]]),(len(x),1)),query='DISTANCE'); y=np.maximum(y,np.where(dd<1000,300-dd,-99))
    pts=shapely.points(x,z); bad=np.zeros(len(x),bool)
    for p in('homes','village','edges'):
        f=json.load(open(OUTER+f'/parts/{p}/solid.json')); g=[shapely.Polygon(o) for o in f['outlines'] if len(o)>2]+[shapely.LineString([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])]).buffer(w['r']+.05) if (w['a'][0],w['a'][2])!=(w['b'][0],w['b'][2]) else shapely.Point(w['a'][0],w['a'][2]).buffer(w['r']) for w in f['walls'] if w['h']>.5]
        if g: tr=shapely.STRtree(g); h=tr.query(pts,predicate='intersects'); bad[h[0]]=True
    # five places in every cell
    k=np.flatnonzero(~bad); off=np.array([[0,0],[-.5,-.5],[.5,-.5],[-.5,.5],[.5,.5]]); P=np.concatenate([np.stack([x[k]+a,y[k]+.03+.02*(a*a+b*b>0),z[k]+b],1) for a,b in off]); print(len(k),'cells',int(bad.sum()),'covered')
    import trace as tr
    with tr.Heavy('--nolock' not in sys.argv):
        s=tr.scene(); L=tr.sample(s,P,np.tile(np.float32([[0,1,0]]),(len(P),1)),48).reshape(5,len(k),10)
    L=np.median(L,0)*.5+np.mean(L,0)*.5; img=np.zeros((H,W,10),'f4'); ok=np.zeros((H,W),bool); img[j[k],i[k]]=L; ok[j[k],i[k]]=True
    soft=np.array([[1,2,1],[2,5,2],[1,2,1]],float); den=nd.convolve(ok.astype(float),soft,mode='constant'); img=np.stack([nd.convolve(img[:,:,c],soft,mode='constant')/np.maximum(den,1e-6) for c in range(10)],-1); have=den>0
    ii=nd.distance_transform_edt(~have,return_distances=False,return_indices=True); img=img[ii[0],ii[1]]; enc=fold(tr.encode(img.reshape(-1,10))).reshape(H,W,10)
    b=used.reshape(H//N,N,W//N,N).any((1,3)); J,I=np.nonzero(b); blocks=np.stack([enc[a*N:a*N+N,c*N:c*N+N] for a,c in zip(J,I)]); d=np.empty_like(blocks); d[:,:,1:]=blocks[:,:,1:]-blocks[:,:,:-1]; d[:,1:,0]=blocks[:,1:,0]-blocks[:,:-1,0]; d[1:,0,0]=blocks[1:,0,0]-blocks[:-1,0,0]; d[0,0,0]=blocks[0,0,0]
    raw=struct.pack('<4sI',b'OLG1',len(J))+np.stack([I+x0/32,J+z0/32],1).astype('<i2').tobytes()+d.transpose(3,0,1,2).tobytes(); open(WORK+'/light.raw','wb').write(raw); print('light',len(J),'blocks',len(gzip.compress(raw,9)),'bytes, sky mean',img[used][:,0].mean())
    from PIL import Image
    Image.fromarray((np.clip(img[:,:,0],0,1)*255*used).astype('u1')).save(WORK+'/light.png')
if __name__=='__main__': main()
