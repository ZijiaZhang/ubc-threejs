"""Parts 44-47: crab shell, mussels, bark chips, clam shells; seen to 14 m"""
import numpy as np, forms as F, kit
from cobbles import join
def dome(r,a,b,h,n=8,rings=2):
    t=np.arange(n)/n*2*np.pi; p=[[0,0,h]]; 
    for i in range(1,rings+1): g=i/rings; p+=[[np.cos(q)*a*g*(1+.08*np.sin(3*q)),np.sin(q)*b*g,h*(1-g**2)+.001] for q in t]
    f=[(0,1+j,1+(j+1)%n) for j in range(n)]
    for i in range(1,rings):
        for j in range(n): q=1+(i-1)*n+j;e=1+(i-1)*n+(j+1)%n; f+=[(q,q+n,e),(e,q+n,e+n)]
    return np.array(p),np.array(f)
def turn(p,h,tilt,at): c,s=np.cos(h),np.sin(h); q=p@np.array([[1,0,0],[0,np.cos(tilt),np.sin(tilt)],[0,-np.sin(tilt),np.cos(tilt)]]); return q@np.array([[c,s,0],[-s,c,0],[0,0,1]])+np.array(at)
def build(where):
    out=[]
    for k in range(4):
        r=np.random.default_rng(440+k); rows=[]
        if k==0:
            P,T=dome(r,.075,.050,.022,9); rows.append((turn(P,.4,.12,(0,0,.004)),T,F.srgb('#9A6650')*(1+.1*r.normal(size=(len(P),1))),10))
            for m in range(5): h=r.uniform(0,6.28); c=np.array([np.cos(h)*.085,np.sin(h)*.065,.008]); d=np.array([np.cos(h+.6),np.sin(h+.6),0])*.03; s=np.array([-d[1],d[0],0])*.25; rows.append((np.array([c-d-s,c-d+s,c+d,c+np.array([0,0,.008])]),np.array([(0,2,3),(2,1,3),(1,0,3)]),F.srgb('#A98068'),10))
        if k==1:
            for m in range(9): P,T=dome(r,r.uniform(.018,.032),r.uniform(.009,.015),.010,6,1); rows.append((turn(P,r.uniform(0,6.28),r.normal(0,.5),(r.normal(0,.055),r.normal(0,.04),.008+.01*r.random())),T,F.srgb('#2F3440')*r.uniform(.8,1.5),10))
        if k==2:
            for m in range(14): 
                h=r.uniform(0,6.28); c=np.array([r.normal(0,.22),r.normal(0,.16),.006]); d=np.array([np.cos(h),np.sin(h),r.normal(0,.12)])*r.uniform(.02,.07); s=np.array([-np.sin(h),np.cos(h),r.normal(0,.15)])*r.uniform(.010,.028); P=np.array([c-d-s,c+d-s*.6,c+d*.8+s,c-d+s,c+np.array([0,0,.012])]); rows.append((P,np.array([(0,1,4),(1,2,4),(2,3,4),(3,0,4)]),F.srgb('#665A4E')*r.uniform(.6,1.35),1 if m%3 else 0))
        if k==3:
            for m in range(6): P,T=dome(r,r.uniform(.022,.040),r.uniform(.018,.030),.010,7,1); rows.append((turn(P,r.uniform(0,6.28),r.normal(0,.35),(r.normal(0,.12),r.normal(0,.09),.004)),T,F.srgb('#CFC8B8')*r.uniform(.8,1.08),10))
        p,f,c,m=join(rows); out.append(kit.mesh(f'SHORE_THING_{44+k}_{["crab","mussels","chips","shells"][k]}_L0',p,f,c,m,0,angle=70,where=where)); print(out[-1].name,len(f),len(p),flush=True)
    return out
