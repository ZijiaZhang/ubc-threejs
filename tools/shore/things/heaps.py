"""Parts 40-43: sticks and twigs that the last storm swept together: round, bent, forked, a little bark between"""
import numpy as np, forms as F, kit
from cobbles import join
from wood import PALE,GREY,BROWN,DARK
def rod(pts,w,K,turn=0.):
    """a round stick through points, closed at both ends, faces outward"""
    pts=np.asarray(pts,float); n=len(pts); t=F.unit(np.gradient(pts,axis=0)); s=F.unit(np.cross(t,[0,0,1.])+1e-6); u=np.cross(s,t); a=np.arange(K)/K*2*np.pi+turn
    ring=pts[:,None]+(s[:,None]*np.cos(a)[None,:,None]+u[:,None]*np.sin(a)[None,:,None])*np.asarray(w)[:,None,None]; p=np.concatenate([ring.reshape(-1,3),pts[:1]-t[:1]*w[0]*.3,pts[-1:]+t[-1:]*w[-1]*.5]); f=[]
    for i in range(n-1):
        for j in range(K): q=i*K+j;e=i*K+(j+1)%K; f+=[(q,q+K,e),(e,q+K,e+K)]
    for j in range(K): f+=[((j+1)%K,n*K,j),((n-1)*K+j,n*K+1,(n-1)*K+(j+1)%K)]
    f=np.array(f); m=p[f].mean(1); ax=pts[np.abs(((m[:,None]-pts[None])**2).sum(-1)).argmin(1)]; q=(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])*(m-ax)).sum(1)<0; f[q]=f[q][:,::-1]; return p,f
def stick(r,c,h,l,rad,K,n,lift):
    g=np.linspace(-.5,.5,n); d=np.array([np.cos(h),np.sin(h),lift]); s=np.array([-np.sin(h),np.cos(h),0]); q=r.uniform(0,6,2); z=np.array([0,0,1.])
    pts=c+g[:,None]*l*d+s*((np.sin(g*4+q[0])-np.sin(q[0]))*l*r.uniform(.04,.13))[:,None]+s*(np.interp(g,[-.5,r.uniform(-.2,.25),.5],[0,1,0])*l*r.normal(0,.07))[:,None]+z*((np.cos(g*5+q[1])-np.cos(q[1]))*l*.018)[:,None]; w=rad*(1-.45*(g+.5))*r.uniform(.88,1.12,n); return pts,w
def build(where):
    out=[]
    for k,(num,span,wide,big) in enumerate([(26,1.0,.36,.020),(20,.8,.50,.030),(27,1.0,.34,.021),(16,.75,.45,.038)]):
        for l in (0,1):
            r=np.random.default_rng(400+k); rows=[]; full=l==0
            for i in range(num):
                thick=i<3; x=r.normal(0,.42)*span; y=r.normal(0,.45)*wide; le=(.20+.85*r.beta(1.2,2.2))*span*(1.25 if thick else .85); rad=big*(r.uniform(.8,1.3) if thick else r.uniform(.36,.80)); h=r.normal(0,.5) if i%4 else r.uniform(0,3.1); z=rad*.7+.10*np.exp(-(x/span)**2*2-(y/wide)**2)*r.random()**1.4; t=r.random(); col=(PALE*t+GREY*(1-t))*r.uniform(.56,.94) if i%3 else (BROWN*.7+DARK*.3)*r.uniform(.75,1.15); li=r.normal(0,.07); turn=r.uniform(0,1); fork=r.random()<.55; fa=r.choice([-1,1])*r.uniform(.45,.95); fl=r.uniform(.25,.5); ink=r.uniform(-.10,.10,400)
                pts,w=stick(r,np.array([x,y,z]),h,le,rad,5,(5 if thick else 4) if full else 2,li)
                if not full and i>=9: continue
                P,T=rod(pts,w,(6 if thick else 5) if full else 3,turn); rows.append((P,T,col*(1+ink[:len(P)])[:,None],0))
                if fork and full:      # a side twig
                    a=h+fa; b=pts[1]*.4+pts[2]*.6; e=np.array([np.cos(a),np.sin(a),.12]); q=np.array([b,b+e*le*fl*.5+np.array([0,0,.006]),b+e*le*fl+np.array([-e[1],e[0],0])*le*.04]); P,T=rod(q,np.array([.62,.5,.32])*w[2],4,turn); rows.append((P,T,col*(1+ink[100:100+len(P)])[:,None],0))
            for i in range(9 if full else 0):      # curled scraps of bark, thumb to palm size
                c=np.array([r.normal(0,.5)*span,r.normal(0,.6)*wide,.018]); h=r.uniform(0,6.28); d=np.array([np.cos(h),np.sin(h),r.normal(0,.15)])*r.uniform(.02,.06); s=np.array([-np.sin(h),np.cos(h),r.normal(0,.2)])*r.uniform(.008,.022); P=np.array([c-d-s*.6,c+d-s*.7,c+d*.8+s,c-d*.9+s*.8,c-d*.4+np.array([0,0,.014]),c+d*.4+np.array([0,0,.012])]); T=np.array([(0,1,5),(0,5,4),(1,2,5),(2,3,4),(2,4,5),(3,0,4)]); rows.append((P,T,F.srgb('#5F5349')*r.uniform(.6,1.2),1))
            p,f,c,m=join(rows); out.append(kit.mesh(f'SHORE_THING_{40+k}_sticks{k+1}_L{l}',p,f,c,m,0,angle=100,where=where)); print(out[-1].name,len(f),len(p),flush=True)
    return out
