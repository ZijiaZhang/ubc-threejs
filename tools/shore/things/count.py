"""python count.py: triangles of my things near the poses, by kind and level (no page needed)"""
import numpy as np,json
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
H=home()
r=np.load(H+'/c/out/rows.npz'); m=json.load(open(H+'/web/public/shore/things/manifest.json')); part=r['part'].astype(int); pos=r['p'][:,[0,2]]; big=np.abs(r['s']).max(1); n=max(p['id'] for p in m['parts'])+1
R=np.zeros(n); T=np.zeros((n,3)); D=np.zeros((2,n,3)); 
for p in m['parts']:
    R[p['id']]=p['radius']
    for l,L in enumerate(p['levels']): T[p['id'],l]=L['triangles']; D[0,p['id'],l]=L['desktop']; D[1,p['id'],l]=L['phone']
kind=np.array(['log']*10+['pole']*6+['boulder']*8+['rubble']*8+['other']*(n-32)); names={p['id']:p['name'] for p in m['parts']}
for name,x,z,yaw in(('trail6',-578,530,.55),('wrack',-611,500,.1),('tower2',-222,-766,-1.012),('acadia',834,-1443,-1.35),('tower',-603,-436,-1.12)):
    f=np.array([-np.sin(yaw),-np.cos(yaw)]); v=pos-[x,z]; rad=R[part]*big; d=np.maximum(np.hypot(*v.T)-rad,0); a=v@f; b=np.abs(v[:,0]*f[1]-v[:,1]*f[0])
    for mob,fov in((1,.40),(0,.92)):
        seen=(b<np.maximum(a,0)*fov+rad+3)&(a>-rad-3); L=(d[:,None]>=D[mob][part]).sum(1); out={}
        for l in range(3):
            for k in np.unique(part[seen&(L==l)]): c=int((seen&(L==l)&(part==k)).sum()); q=out.setdefault((str(kind[k]) if k<32 else names[k],l),[0,0,0]); q[0]+=c; q[1]+=int(c*T[k,l]); q[2]+=1
        print(name,'phone' if mob else 'desk',sum(q[1] for q in out.values()),'kinds',sum(q[2] for q in out.values()),sorted(out.items(),key=lambda t:-t[1][1])[:7])
