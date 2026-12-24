import sys,numpy as np
from PIL import Image,ImageDraw
from places import *
x0,z0,x1,z1=map(float,sys.argv[1:5]); k=float(sys.argv[5]) if len(sys.argv)>5 else 6; name=sys.argv[6] if len(sys.argv)>6 else 'map'
g=np.load(OUT+'ground.npz'); K=g['kind']; j,i=np.mgrid[0:int((z1-z0)*k),0:int((x1-x0)*k)]; q=K[((j/k+z0)-Z0).astype(int).clip(0,NZ-1),((i/k+x0)-X0).astype(int).clip(0,NX-1)]
C=np.array([(150,170,90),(90,120,60),(110,170,80),(80,110,70),(120,100,70),(130,190,110),(170,150,110),(100,180,100),(60,140,90),(140,160,100),(200,180,130)]+[(110,110,115)]*9+[(255,0,255)]*300,'u1'); 
for a in(12,16,17): C[a]=(190,185,180)
C[19]=(235,120,120); C[18]=(150,90,150)
im=Image.fromarray(C[q]); d=ImageDraw.Draw(im); P=lambda p:[((a[0]-x0)*k,(a[1]-z0)*k) for a in p]
pl=json.load(open(PAGE+'places.json',encoding='utf8'))
for l in pl['roads']: d.line(P(l),fill=(0,0,0))
for l in pl['paths']: d.line(P(l),fill=(60,60,200))
for f in('homes','village'):
    for o in json.load(open(S+'outer/parts/%s/solid.json'%f))['outlines']: d.polygon(P(o),fill=(90,60,60),outline=(0,0,0))
for w in json.load(open(S+'outer/parts/edges/solid.json'))['walls']: d.line(P([(w['a'][0],w['a'][2]),(w['b'][0],w['b'][2])]),fill=(20,80,20),width=max(1,int(2*w['r']*k)))
for o in json.load(open(S+'outer/parts/edges/openings.json'))['openings']: x,z=(o['x'],o['z']); dx,dz=o['dir']; d.line(P([(x-3*dx,z-3*dz),(x+4*dx,z+4*dz)]),fill=(255,255,255) if o['kind']=='drive' else (200,200,255),width=int(o['width']*k*.8))
if len(sys.argv)>7:
    r=np.load(sys.argv[7]); 
    for x,z,R,f in zip(r['x'],r['z'],r['r'],r['form']):
        if x0<x<x1 and z0<z<z1: c=([(60,220,60),(140,220,40),(160,220,120),(120,160,30),(0,90,60),(0,130,90),(10,60,140),(30,90,200),(60,60,120),(90,90,90),(200,20,60),(250,150,190),(255,190,230),(200,240,0),(170,40,20),(255,220,60),(230,90,40),(255,255,255),(0,60,50),(60,140,255),(0,110,40),(130,110,40)]+[(0,0,0)]*9)[int(f)]; X,Z=P([(x,z)])[0]; d.ellipse((X-R*k,Z-R*k,X+R*k,Z+R*k),outline=c); d.ellipse((X-2,Z-2,X+2,Z+2),fill=c)
else:
    t=np.load(S+'edge/survey/trees.npz')
    for x,z,R,h,hd,con in zip(t['x'],t['z'],t['r'],t['h'],t['hedge'],t['conifer']):
        if x0<x<x1 and z0<z<z1 and h>2.5: X,Z=P([(x,z)])[0]; c=(255,140,0) if hd else (0,60,200) if con else (230,230,0); d.ellipse((X-R*k,Z-R*k,X+R*k,Z+R*k),outline=c); d.text((X-6,Z-5),'%d'%h,fill=c)
im.save(OUT+name+'.png'); print(im.size)
