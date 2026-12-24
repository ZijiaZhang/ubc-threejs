"""Parts 0-9: 5 trunks sawn at both ends, 3 broken or worn, 2 with root plates; 48 a stump with its roots, 49 a forked trunk, 50 and 51 short pieces"""
import numpy as np, kit
from wood import *
RED=srgb('#9A7059')
SHAPES={
 0:('sawn1',Trunk(101,10.0,.40,taper=.80,sweep=.07,spiral=.08,cracks=9,stubs=0,knots=3,valleys=4,scars=1,brown=.18)),
 1:('sawn2',Trunk(102,12.0,.36,taper=.70,sweep=.13,spiral=-.12,cracks=8,stubs=1,knots=3,valleys=5,scars=0,flute=.045,brown=.30,tone=(PALE*.97,GREY*.95))),
 2:('sawn3',Trunk(103,14.0,.33,taper=.66,ends=('saw','worn'),sweep=.15,spiral=.10,cracks=8,stubs=0,knots=4,valleys=4,scars=1,brown=.22)),
 3:('sawn4',Trunk(104,8.5,.44,taper=.86,ends=('hollow','saw'),sweep=.06,spiral=.12,cracks=9,stubs=0,knots=2,valleys=4,scars=1,brown=.20,oval=.09)),
 4:('sawn5',Trunk(105,7.0,.47,taper=.90,ends=('worn','saw'),sweep=.05,spiral=-.08,cracks=9,stubs=0,knots=2,valleys=4,scars=1,bark=1.3,brown=.36,tone=(PALE*.95+RED*.03,GREY))),
 5:('broken1',Trunk(106,10.0,.34,taper=.58,ends=('saw','broken'),sweep=.16,spiral=.18,cracks=8,stubs=2,knots=3,valleys=5,scars=1,brown=.24)),
 6:('broken2',Trunk(107,9.0,.31,taper=.62,ends=('broken','worn'),sweep=.20,spiral=-.22,cracks=7,stubs=0,knots=3,valleys=5,scars=1,brown=.16,oval=.10)),
 7:('broken3',Trunk(108,7.5,.40,taper=.78,ends=('worn','broken'),sweep=.10,spiral=.12,cracks=7,stubs=0,knots=2,valleys=4,scars=1,brown=.26,pockets=[(.15,.22,.70,.21,.15)])),
 8:('root1',Trunk(109,11.0,.40,taper=.52,ends=('root','broken'),sweep=.24,spiral=.18,cracks=8,stubs=3,knots=3,valleys=5,scars=1,roots=(10,1.10),brown=.24)),
 9:('root2',Trunk(110,9.0,.45,taper=.60,ends=('root','saw'),sweep=.15,spiral=-.12,cracks=8,stubs=1,knots=3,valleys=5,scars=1,roots=(12,1.20),flute=.05,brown=.30,tone=(PALE*.94,GREY*.92))),
 48:('stump',Trunk(111,2.3,.42,taper=.74,ends=('root','broken'),sweep=.05,spiral=.15,cracks=6,stubs=1,knots=1,valleys=5,scars=0,roots=(13,1.05),brown=.34,tone=(PALE*.95,GREY*.95))),
 49:('fork',Trunk(112,6.0,.36,taper=.90,ends=('broken','fork'),sweep=.14,spiral=.15,cracks=6,stubs=1,knots=3,valleys=4,scars=1,limbs=((1.45,3.3,.80,.20),(-1.60,2.1,.66,.30)),brown=.20)),
 50:('short1',Trunk(113,3.2,.26,taper=.84,ends=('saw','broken'),sweep=.05,spiral=.10,cracks=6,stubs=1,knots=1,valleys=3,scars=1,brown=.24)),
 51:('short2',Trunk(114,4.0,.22,taper=.74,ends=('worn','broken'),sweep=.09,spiral=-.12,cracks=5,stubs=1,knots=1,valleys=3,scars=1,brown=.18,tone=(PALE,GREY*1.02))),
}
#          columns stations splits caps stubs angle
LEVELS=[dict(M=30,N=20,lines=9,caps=2,stubs=2),dict(M=15,N=9,lines=3,caps=1,stubs=1),dict(M=6,N=4,lines=0,caps=0,stubs=0)]
def make(name,t,l,where,level,angle=62):
    p,f,ink,uv,mat,axis=t.build(**level); P,g,ok=weld(p,f)
    o=kit.mesh(f'SHORE_THING_{name}_L{l}',P,g,ink[f[ok]],mat[ok],axis[ok],uv=uv[f[ok]],angle=angle,where=where); print(o.name,len(g),len(P),flush=True); return o
def build(where):
    return [make(f'{k:02d}_{name}',t,l,where,dict(v,N=max(3,round(v['N']*.5))) if k in(48,50,51) else v) for k,(name,t) in SHAPES.items() for l,v in enumerate(LEVELS)]
