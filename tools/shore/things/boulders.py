"""Parts 16-23: stones the glacier and the surf made round, long side 1 m, scale .3 to 3.5; 23 carries weed"""
import numpy as np, forms as F, kit
SHAPES=[(31,(1.,.82,.66),.35,.06),(32,(1.,.70,.60),.3,.07),(33,(1.,.88,.52),.4,.05),(34,(1.,.62,.55),.3,.08),(35,(1.,.76,.72),.45,.055),(36,(1.,.92,.60),.3,.09),(37,(1.,.66,.46),.4,.05),(38,(1.,.80,.62),.3,.08)]
BASE=[F.srgb(c) for c in('#97948C','#8B8F92','#A2988A','#9A958E','#86888A','#8F857A','#A39F97','#7E7A70')]
def build(where,levels=((480,60),(120,66),(28,75))):
    out=[]
    for k,(seed,size,flat,lump) in enumerate(SHAPES):
        p,f,_,_=F.boulder(seed,size,flat,lump,sharp=2.6); r=np.random.default_rng(seed)
        # a scar or two where a piece came off
        u=F.unit(p)
        for _ in range(2):
            v=F.unit(r.normal(size=3)+np.array([0,0,.6])); d=(p@v).max()*r.uniform(.80,.90); o=p@v-d; p=p-np.maximum(o,0)[:,None]*v*.92
        n=F.normals(p,f); wide=F.occlusion(p,f,n,260)/.03; fine=F.occlusion(p,f,n,20)/.004
        c=BASE[k]*(1+.10*F.fbm(p*2.4,seed+1,4)+.10*F.fbm(p*11,seed+2,2)+.05*np.clip(wide,-1,1))[:,None]
        band=F.fbm(p*np.array([1.2,1.2,5.])+3,seed+3,3); c=c*(1-.10*F.smooth(.1,.3,band)[:,None]) if k%2 else c
        under=F.smooth(.15,-.75,n[:,2])[:,None]; c=c*(1-.28*under)
        lichen=F.smooth(.16,.34,F.fbm(p*4.2,seed+5,4))*F.smooth(.2,.8,n[:,2]); c=c*(1-.35*lichen[:,None])+.35*lichen[:,None]*F.srgb('#B9B8AA')
        if k==7:       # rockweed: thick on the shoulders, thinner towards the top and the foot
            w=F.smooth(-.10,.22,F.fbm(p*np.array([3.2,3.2,2.0])+5,seed+7,4)+.30*F.smooth(-.3,.35,p[:,2])-.34*F.smooth(.55,.95,n[:,2]))[:,None]; c=c*(1-.88*w)+.88*w*F.srgb('#4F4A28')*(1+.45*F.fbm(p*np.array([16,16,5.]),seed+8,3))[:,None]
        for l,(count,angle) in enumerate(levels):
            q,t=kit.decimate(p,f,count); i=kit.nearest(p,q); ink=np.clip(c[i],0,1); mat=np.full(len(t),5); parts=[(q,t,ink,mat)]
            out.append(kit.mesh(f'SHORE_THING_{16+k}_boulder{k+1}_L{l}',q,t,ink,mat,2,angle=angle,where=where)); print(out[-1].name,len(t),len(q),flush=True)
    return out
