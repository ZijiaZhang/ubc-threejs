"""Parts 24-31: rubble, long side 1 m, scale it by .4 to 2.4. 24-27 quarried blocks with broken corners, 28-31 worn ones on the way to a boulder"""
import numpy as np, forms as F, kit
#       seed  size            cuts worn steps
SHAPES=[(11,(1.,.76,.64),5,.0,3),(12,(1.,.66,.60),4,.12,3),(13,(1.,.84,.52),6,.05,3),(14,(1.,.70,.72),6,.15,3),(15,(1.,.70,.56),7,.65,2),(16,(1.,.88,.66),6,.80,2),(17,(1.,.74,.62),7,.95,2),(18,(1.,.82,.72),6,.72,2)]
BASE=[F.srgb(c) for c in('#A7ABAA','#A3A19A','#9DA4A8','#ACABA4','#A5A6A2','#98A0A4','#AAA9A3','#A2A5A5')]
def build(where,levels=((600,46),(140,58),(28,80))):
    out=[]
    for k,(seed,size,cuts,worn,steps) in enumerate(SHAPES):
        p,f,face,edge=F.block(seed,size,cuts,worn,steps); n=F.normals(p,f); r=np.random.default_rng(seed)
        fine=F.occlusion(p,f,n,24)/.010; wide=F.occlusion(p,f,n,300)/.035
        tone=1+r.uniform(-.06,.06,64)[face]*(1-worn)+.07*F.fbm(p*5,seed+31,4)+.09*np.clip(fine,-1,1)*(fine<0)*2+.07*np.clip(wide,-1,1)+.06*edge
        c=BASE[k]*tone[:,None]
        rust=F.smooth(.22,.48,F.fbm(p*2.3+3,seed+40,4)+.15*(r.uniform(-1,1,64)[face])); c=c*(1-.24*rust[:,None])+.24*rust[:,None]*F.srgb('#93826A')*tone[:,None]
        vein=np.exp(-(F.fbm(p*1.7+9,seed+44,3)/.016)**2)*(k%3==0); c=c+vein[:,None]*.07
        # years in the open: grey-green lichen on what looks up, dust left in the hollows. No dark foot: a stone may lie on any side.
        spots=F.fbm(p*2.6+1,seed+52,4); lichen=F.smooth(.06,.30,spots+.16*n[:,1]-.10)*.42; c=c*(1-lichen[:,None])+lichen[:,None]*F.srgb('#74766A')*tone[:,None]
        c=.92*c*(1-.14*F.smooth(-.1,.5,F.fbm(p*1.1+7,seed+53,3)))[:,None]; s=F.relax(p,f,3)
        for l,(count,angle) in enumerate(levels):
            q,t=kit.decimate(s if l==0 else F.relax(p,f,10),f,count); i=kit.nearest(p,q)
            out.append(kit.mesh(f'SHORE_THING_{24+k}_rubble{k+1}_L{l}',q,t,np.clip(c[i],0,1),4,2,uv=None,angle=angle,where=where)); print(out[-1].name,len(t),len(q),flush=True)
    return out
