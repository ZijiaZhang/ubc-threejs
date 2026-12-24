"""Triangles, draws and graphics memory of the ground at the 18 deciding views: python budget.py"""
from lib import *
V={k:tuple(map(float,v.split())) for k,v in dict(trail6='-566 509 1.658',stairs='-431 445 -.96',inside='-655 778 -2.094',north='-672 788 -.087',poles='-572 623 .873',oasis='-135 1228 2.182',cliff='-766 150 -1.257',boulders='-672 -250 1.187',tower1='-588 -450 -1.047',tower2='-222 -766 -1.012',museum='70 -975 -.873',cecil='330 -1262 2.234',ships='480 -1378 .349',acadia='858 -1427 -1.222',rows='845 -1437 1.658',spanish='1520 -1366 -1.396',seats='2212 -1203 -1.536',creek='1735 -1340 2.531').items()}
T={}
for f in (A_/'tiles').glob('*_?.npz'):
    i,j,l=map(int,f.stem.split('_')); d=np.load(f); x=d['xyz']; n=len(np.unique(np.c_[x,d['ns'],d['kind']],axis=0)); T.setdefault((i,j),{})[l]=(len(d['tri']),n,x.min(0),x.max(0),bool((d['kind']==19).all()))
for name,(near,far,hfov) in dict(desktop=(150,790,math.radians(88)),phone=(40,585,math.radians(40))).items():
    out=[]
    for v,(x,z,yaw) in V.items():
        tri=draws=mem=0; fd=np.array([-math.sin(yaw),-math.cos(yaw)])
        for t in T.values():
            lo,hi=t[1][2],t[1][3]; d=math.hypot(max(0,lo[0]-x,x-hi[0]),max(0,lo[2]-z,z-hi[2]))
            if d>far: continue
            l=0 if d<=near and not t[0][4] else 1; n=t[l]
            size=lambda n:n[1]*32+n[0]*3*(2 if n[1]<65536 else 4)
            mem+=size(n)+(size(t[1]) if l==0 else 0); c=np.array([[a,b] for a in(lo[0],hi[0]) for b in(lo[2],hi[2])])-[x,z]
            e=c@np.array([[fd[0],-fd[1]],[fd[1],fd[0]]]); inside=d==0 or ((e[:,0]>0)&(np.abs(np.arctan2(e[:,1],e[:,0]))<hfov/2)).any() or (e[:,0].max()>0 and np.ptp(np.unwrap(np.arctan2(e[:,1],e[:,0])))>hfov)
            if inside: tri+=n[0]; draws+=1
        out.append((v,tri,draws,round(mem/1e6,1)))
    m=[max(o[k] for o in out) for k in(1,2,3)]; print(name,'most in view: triangles',m[0],'draws',m[1],'graphics memory MB',m[2],'|',sorted(out,key=lambda o:-o[1])[:4])
