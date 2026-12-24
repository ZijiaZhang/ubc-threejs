"""Parts 36-39: what the tide leaves. Bull kelp with its bulb, eelgrass in combed tangles, tufts of rockweed. 1 to 3 m, flat on the sand.
Everything is ribbons 1 to 4 cm wide and 20 to 80 cm long; no closed sheet, the sand shows through."""
import numpy as np, forms as F, kit
from cobbles import join
from heaps import rod
KELP,GRASS,WEED,DRY,WOOD=[F.srgb(c) for c in('#4A3F22','#3A3620','#2E2C18','#5A4E36','#8A7F70')]
def ribbon(pts,w,edge=None):
    """flat strip, two triangles a step, always face up; edge = tilt of the strip at every point"""
    pts=np.asarray(pts,float); t=F.unit(np.gradient(pts,axis=0)); s=F.unit(np.cross(t,[0,0,1.])); n=len(pts); w=np.broadcast_to(w,(n,)); a=np.zeros(n) if edge is None else edge
    e=s*np.cos(a)[:,None]+np.array([0,0,1.])*np.sin(a)[:,None]; p=np.concatenate([pts-e*w[:,None]/2,pts+e*w[:,None]/2]); f=[]
    for i in range(n-1): f+=[(i,n+i,i+1),(n+i,n+i+1,i+1)]
    f=np.array(f); q=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]); f[q[:,2]<0]=f[q[:,2]<0][:,::-1]; return p,f
def path(r,start,head,length,n,curl,rise=.02):
    q=[np.array([*start,rise])]; a=head
    for i in range(n-1): a+=r.normal(0,curl); q.append(q[-1]+np.array([np.cos(a),np.sin(a),0])*length/(n-1)); q[-1][2]=rise*r.uniform(.3,1.6)
    return np.array(q)
def build(where):
    out=[]
    for k in range(4):
        for l in (0,1):
            r=np.random.default_rng(360+k); rows=[]; full=l==0
            if k in(0,3):      # bull kelp: a round whip, the bulb, blades
                for m in range(2 if k==0 else 1):
                    s=path(r,(-1.1+.3*m,-.12+.26*m),r.uniform(-.3,.3),r.uniform(1.7,2.3),11 if full else 6,.40,.016); P,T=rod(s,np.linspace(.007,.019,len(s)),5 if full else 3); rows.append((P,T,KELP*r.uniform(.85,1.25),15))
                    e=s[-1]; u,f=F.icosphere(1 if full else 0); rows.append((u*np.array([.055,.042,.038])+e+np.array([.04,0,.016]),f,KELP*1.2,15))
                    for b in range(8 if full else 3): s2=path(r,e[:2]+r.normal(0,.02,2),r.uniform(-1.3,1.3)+(np.pi if b%3==0 else 0),r.uniform(.4,.8),7 if full else 4,.30,.012); rows.append((*ribbon(s2,.034*np.sin(np.linspace(.4,2.9,len(s2)))+.006,r.normal(0,.4,len(s2))),KELP*r.uniform(.60,1.15),15))
            if k in(1,2,3):    # eelgrass combed along the tide line, in lumps that lie closer and thinner
                L=[0,2.5,1.7,1.3][k]; W=[0,.30,.42,.30][k]; hue=[0,GRASS,WEED,GRASS][k] if k else GRASS; g=np.random.default_rng(380+k); knots=np.sort(g.uniform(-.5,.5,5+k))*L; off=g.normal(0,W*.5,len(knots))
                for b in range([0,150,120,70][k] if full else [0,34,28,16][k]):
                    c=int(r.integers(len(knots))); near=r.random()<.72; x=knots[c]+r.normal(0,.10 if near else .30); y=off[c]+r.normal(0,W*(.16 if near else .42)); w=r.uniform(.006,.015) if k!=2 or r.random()<.5 else r.uniform(.014,.036); ln=r.uniform(.2,.6)*(1. if near else 1.3); h=r.choice([0,np.pi])+r.normal(0,.55 if near else .8); n=4 if full else 3
                    s2=path(r,(x-np.cos(h)*ln/2,y-np.sin(h)*ln/2),h,ln,n,.42,(.034 if near else .012)*r.uniform(.3,1.3)); s2[0,2]=s2[-1,2]=.004; w=w*(1 if full else 2.6); hu=(hue if r.random()<.80 else DRY)*r.uniform(.62,1.40)*(1+r.normal(0,.04,3)); rows.append((*ribbon(s2,w*np.r_[.5,np.ones(n-2),.35],r.normal(0,.55,n)),hu,15))
                for b in range(7 if full else 2):      # twigs and bark caught in it
                    c=int(r.integers(len(knots))); p0=np.array([knots[c]+r.normal(0,.2),off[c]+r.normal(0,W*.3),.030]); h=r.normal(0,.6); d=np.array([np.cos(h),np.sin(h),r.normal(0,.08)])*r.uniform(.05,.24); P,T=rod(np.array([p0-d,p0+np.array([0,0,.006]),p0+d]),np.array([1,.9,.6])*r.uniform(.004,.011),4 if full else 3); rows.append((P,T,WOOD*r.uniform(.55,1.15),0))
            p,f,c,m=join(rows); out.append(kit.mesh(f'SHORE_THING_{36+k}_wrack{k+1}_L{l}',p,f,c,m,0,angle=75,where=where)); print(out[-1].name,len(f),len(p),flush=True)
    return out
