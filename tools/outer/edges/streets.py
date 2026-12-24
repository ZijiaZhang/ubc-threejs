"""The streets of the homes: centre lines from places.json joined into one line each, and what stands beside them."""
import sys, json, math
import numpy as np
from folders import EDGE, CAMPUS
SURVEY=EDGE+'/survey/'
PLACES=CAMPUS+'/public/places.json'
places=json.load(open(PLACES,encoding='utf8'))
# name: road ids, half asphalt, lot line from the centre (left, right in walking order), style
STREETS={
 'acadia_north':([364,511,524],3.9), 'newton':([283,256],3.8), 'kingston':([284,425],3.8), 'western_crescent':([375],3.8),
 'wesbrook_cres_north':([255],4.4), 'wesbrook_cres_south':([334,367],3.8), 'western_pkwy':([379,419,450],4.2),
 'allison':([442,462,474,489,507],3.8), 'knox':([501,531],3.8), 'acadia_south':([540,543,577,589],3.8), 'campus':([368,420],3.8),
 'wycliffe':([461,500],3.8), 'college_highroad':([451,490,532],4.5), 'mcmaster':([508,548],3.4),
 'chancellor_w':([376,441],3.9), 'chancellor_e':([380,443],3.9)}
def join(ids):
    "road pieces end to end into one line"
    left=[np.array(places['roads'][i],float) for i in ids]; line=left.pop(0)
    while left:
        best=min(((np.hypot(*(a-b)),k,e,f) for k,p in enumerate(left) for e,a in((0,line[0]),(1,line[-1])) for f,b in((0,p[0]),(1,p[-1]))),key=lambda t:t[0])
        d,k,e,f=best; p=left.pop(k)
        if e==1: line=np.vstack([line,p if f==0 else p[::-1]])
        else: line=np.vstack([p if f==1 else p[::-1],line])
        if d>12: print('gap',ids,round(d,1))
    keep=[0]
    for i in range(1,len(line)):
        if np.hypot(*(line[i]-line[keep[-1]]))>.3: keep.append(i)
    return line[keep]
class Line:
    def __init__(s,p):
        s.p=np.asarray(p,float); d=np.diff(s.p,axis=0); s.l=np.hypot(*d.T); s.t=d/s.l[:,None]; s.s=np.concatenate([[0],np.cumsum(s.l)]); s.length=s.s[-1]
    def at(s,q):
        "points and unit tangents at arc lengths; tangents are eased over the corners"
        q=np.clip(np.atleast_1d(q).astype(float),0,s.length); P=np.stack([np.interp(q,s.s,s.p[:,k]) for k in(0,1)],1)
        a=np.stack([np.interp(np.clip(q+3,0,s.length),s.s,s.p[:,k])-np.interp(np.clip(q-3,0,s.length),s.s,s.p[:,k]) for k in(0,1)],1)
        return P,a/np.maximum(np.hypot(*a.T)[:,None],1e-9)
    def near(s,x,z):
        "arc length, signed distance (+ to the right of the walk, seen from above with z south) of points"
        x=np.atleast_1d(x).astype(float);z=np.atleast_1d(z).astype(float); t=s.t; dx=x[:,None]-s.p[:-1,0]; dz=z[:,None]-s.p[:-1,1]
        u=np.minimum(np.maximum(dx*t[:,0]+dz*t[:,1],0),s.l); ex=dx-u*t[:,0]; ez=dz-u*t[:,1]; d=ex*ex+ez*ez; k=d.argmin(1); r=np.arange(len(x))
        return s.s[k]+u[r,k],np.sign(t[k,0]*dz[r,k]-t[k,1]*dx[r,k])*np.sqrt(d[r,k])
def lines(): return {n:Line(join(i)) for n,(i,h) in STREETS.items()}
_H=None
def height(x,z,smooth=0):
    "metres of whatever stands there above the ground, 2016 survey, 1 m"
    global _H
    from geo import web2px
    from scipy import ndimage as nd
    if _H is None: _H=np.load(SURVEY+'H.npy',mmap_mode='r')
    c,r=web2px(np.asarray(x,float),np.asarray(z,float)); c=c-1464-.5; r=r-1075-.5
    c0,r0=int(c.min())-2,int(r.min())-2; W=np.array(_H[r0:int(r.max())+3,c0:int(c.max())+3])
    return nd.map_coordinates(W,[r-r0,c-c0],order=1)
if __name__=='__main__':
    from PIL import Image,ImageDraw
    L=lines()
    for n,l in L.items(): print(n,round(l.length),l.p[0],l.p[-1])
    for n in sys.argv[1:]:
        l=L[n];k=4;rows=[]
        for side in(1,-1):
            s=np.arange(0,l.length,1/k);o=np.arange(0,45,1/k);P,t=l.at(s);N=np.stack([-t[:,1],t[:,0]],1)*side
            X=P[:,0]+o[:,None]*N[:,0];Z=P[:,1]+o[:,None]*N[:,1];h=height(X,Z)
            c=np.zeros(h.shape+(3,));lo=h<.5;m=(h>=.5)&(h<1);g=(h>=1)&(h<4.2);t_=h>=4.2
            c[lo]=(60,60,60);c[m]=(120,120,40);q=np.clip((h-1)/3.2,0,1)[...,None];c[g]=((1-q)*np.array([250,210,60])+q*np.array([230,40,40]))[g];q=np.clip((h-4.2)/16,0,1)[...,None];c[t_]=((1-q)*np.array([60,140,220])+q*np.array([190,230,255]))[t_]
            c[[int(7.9*k)]]=c[[int(7.9*k)]]*.6+60;rows.append(np.uint8(c[::-1] if side==1 else c))
        im=Image.fromarray(np.vstack([rows[0],rows[1]]));d=ImageDraw.Draw(im)
        for q in range(0,int(l.length),10): d.line([(q*k,0),(q*k,6 if q%50 else 14)],fill=(255,255,255)); 
        for q in range(0,int(l.length),50): d.text((q*k+2,2),str(q),fill=(255,255,255))
        im.save('../unroll_%s.png'%n);print(n,im.size)
