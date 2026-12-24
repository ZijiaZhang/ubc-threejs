"""python plan.py out.png x0 z0 x1 z1 scale [rows.npz]: heights, tide lines, trails, zones and things from above"""
import sys,os,json,numpy as np
from PIL import Image,ImageDraw
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
S=os.path.dirname(home())
out=sys.argv[1]; x0,z0,x1,z1,k=map(float,sys.argv[2:7]); W,H=int((x1-x0)*k),int((z1-z0)*k)
h=np.load(S+'/shore/a/height.npy',mmap_mode='r'); t=np.load(S+'/shore/e/trail.npy',mmap_mode='r'); can=np.load(S+'/shore/e/crowns.npz')
from scipy.ndimage import map_coordinates
X,Z=np.meshgrid(x0+(np.arange(W)+.5)/k,z0+(np.arange(H)+.5)/k); q=[Z+1536,X+1280]; y=map_coordinates(h,q,order=1); d=map_coordinates(t,q,order=1)
c=np.zeros((H,W,3)); c[:]=(200,185,160); c[y<0]=(90,120,140); c[(y>=0)&(y<.9)]=(160,145,125); c[y>4.5]=(120,150,100); g=np.hypot(*np.gradient(y))*k; c*=(1.08-.5*np.clip(g,0,1))[...,None]
for v,col in((.0,(0,0,120)),(1.42,(60,90,20)),(2.05,(130,90,20)),(3.5,(120,60,120))): c[np.abs(y-v)<g/k*.8+.002]=col
c[d<1.2]=(240,120,60)
im=Image.fromarray(c.clip(0,255).astype(np.uint8)); D=ImageDraw.Draw(im); P=lambda p:((p[0]-x0)*k,(p[1]-z0)*k)
for i in range(int(np.ceil(x0/20)*20),int(x1)+1,20): D.line([P((i,z0)),P((i,z1))],fill=(255,255,255) if i%100==0 else (190,190,190)); D.text(P((i,z0)),str(i),fill=(0,0,0))
for i in range(int(np.ceil(z0/20)*20),int(z1)+1,20): D.line([P((x0,i)),P((x1,i))],fill=(255,255,255) if i%100==0 else (190,190,190)); D.text(P((x0,i)),str(i),fill=(0,0,0))
w=json.load(open(S+'/edge/beach/west/beach.json',encoding='utf8')); n=json.load(open(S+'/edge/beach/north/beach.json',encoding='utf8'))
for a in [f['area'] for f in w['driftwood']['fields'] if 'area' in f and f['id']!='winter_storm']+[f['poly'] for f in n['driftwood_fields']]: D.polygon([P(p) for p in a],outline=(255,0,0))
if len(sys.argv)>7:
    r=np.load(sys.argv[7])
    for a,b,rad,part,lift in zip(r['a'],r['b'],r['r'],r['part'],r['lift']):
        col=(250,245,235) if part<10 else (225,210,185) if part<16 else (90,90,95) if part<32 else (120,60,150) if part<40 else (150,100,50)
        if part<16: D.line([P(a),P(b)],fill=(60,50,40),width=max(2,int(2*rad*k)+2)); D.line([P(a),P(b)],fill=(255,190,150) if lift>.12 else col,width=max(1,int(2*rad*k)))
        else: s=max(1.5,rad*k); u,v=P(a); D.ellipse([u-s,v-s,u+s,v+s],fill=col)
im.save(out); print(im.size)
