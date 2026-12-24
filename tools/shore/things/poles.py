"""Parts 10-15: poles, 2 to 10 m, .08 to .3 m thick"""
import numpy as np
from wood import *
import logs
SHAPES=[
 ('pole1',Trunk(201,6.0,.10,taper=.62,ends=('saw','broken'),sweep=.14,spiral=.15,cracks=2,stubs=2,knots=0,valleys=2,scars=1,brown=.2)),
 ('pole2',Trunk(202,4.5,.085,taper=.55,ends=('broken','worn'),sweep=.18,spiral=-.2,cracks=1,stubs=3,knots=0,valleys=2,scars=0,brown=.35)),
 ('pole3',Trunk(203,7.5,.12,taper=.60,ends=('saw','worn'),sweep=.12,spiral=.12,cracks=2,stubs=0,knots=0,valleys=2,scars=1,brown=.15)),
 ('pole4',Trunk(204,3.2,.075,taper=.70,ends=('worn','worn'),sweep=.12,spiral=.15,cracks=1,stubs=1,knots=0,valleys=2,scars=1,brown=.25)),
 ('pole5',Trunk(205,5.2,.13,taper=.72,ends=('broken','worn'),sweep=.08,spiral=-.12,cracks=3,stubs=0,knots=0,valleys=3,scars=1,flat=(.3,.62),brown=.30)),
 ('pole6',Trunk(206,2.6,.12,taper=.86,ends=('saw','broken'),sweep=.05,spiral=.1,cracks=3,stubs=0,knots=0,valleys=2,scars=1,brown=.2)),
]
LEVELS=[dict(M=9,N=11,lines=3,caps=1,stubs=1),dict(M=5,N=5,lines=0,caps=0,stubs=0),dict(M=3,N=2,lines=0,caps=0,stubs=0)]
def build(where): return [logs.make(f'{10+k:02d}_{n}',t,l,where,v,55) for k,(n,t) in enumerate(SHAPES) for l,v in enumerate(LEVELS)]
