"""A bus shelter of dark steel: four posts, a flat roof with a fascia, frames for the panes (glass that clear is left out), a
bench, a closed panel at one end; and the pole of the stop beside it with a plain blue plate. No name, no number, no route.

    near, far = shelter(x, z, yaw, ground, seed)       yaw: along the curb; the open side looks to the right hand of it
"""
import numpy as np
from masonry import oc, bar, shade, K
STEEL=(46,50,54)
def shelter(x,z,yaw,ground,seed=1,length=3.7,depth=1.35,h=2.42):
    near,far=oc.Mesh(),oc.Mesh(); u=np.array([np.cos(yaw),0,np.sin(yaw)]); v=np.array([-u[2],0,u[0]]); A,B=length/2,depth/2
    q=np.array([[x,z]]+[[x+u[0]*a*A+v[0]*e*B,z+u[2]*a*A+v[2]*e*B] for a in(-1,1) for e in(-1,1)]); g=np.asarray(ground(q[:,0],q[:,1]),float); y0=float(np.nanmax(g)); low=float(np.nanmin(g))-.12
    P=lambda a,y,e: np.array([x+u[0]*a+v[0]*e,y,z+u[2]*a+v[2]*e])
    for m in(near,far):
        fine=m is near
        # a slab under it, a hand wider, and the roof
        m.box(P(0,(y0+low)/2+.01,0),(A+.12,(y0-low)/2+.015,B+.12),yaw,(150,144,132),K['plaster'],skip='b')
        m.box(P(0,y0+h,.06),(A+.16,.055,B+.20),yaw,STEEL,K['metal'],skip='' if fine else 'b')
        for a in(-1,1):
            for e in((-1,1) if fine else (-1,)): m.box(P(a*(A-.04),y0+h/2,e*(B-.04)),(.034,h/2,.034),yaw,STEEL,K['metal'],skip='bt')
        # closed panel at one end: a pale sheet in a frame
        m.box(P(-A+.05,y0+1.18,0),(.055,.92,B-.12),yaw,STEEL,K['metal'],skip='' if fine else 'b')
        if fine:
            for s in(-1,1): m.box(P(-A+.05+s*.058,y0+1.18,0),(.003,.84,B-.20),yaw,(176,182,180),K['plaster'],skip='bt'+('e' if s<0 else 'w'))
            for a in(-A/3+.02,A/3+.0): m.box(P(a,y0+h/2,-B+.04),(.022,h/2,.022),yaw,STEEL,K['metal'],skip='bt')
            for y in(.32,1.96): m.box(P(0,y0+y,-B+.04),(A-.05,.018,.016),yaw,STEEL,K['metal'],skip='we')
            for y in(.32,1.96): m.box(P(A-.04,y0+y,0),(.016,.018,B-.05),yaw,STEEL,K['metal'],skip='ns')
            for k in range(3): m.box(P(.35,y0+.46,-B+.24+.13*k),(1.05,.018,.055),yaw,shade((132,98,62),.94+.05*k),K['timber'])
            for a in(-.45,1.15): m.box(P(a,y0+.22,-B+.37),(.025,.22,.17),yaw,shade(STEEL,.8),K['metal'],skip='bt')
            m.box(P(0,y0+h-.075,B+.10),(A+.10,.02,.02),yaw,shade(STEEL,1.25),K['metal'],skip='t')
        # the pole of the stop, a step towards the curb
        a,e=A+1.0,B+.35; f=float(ground(np.array([P(a,0,e)[0]]),np.array([P(a,0,e)[2]]))[0]); f=f if np.isfinite(f) else y0
        bar(m,P(a,f-.15,e),P(a,f+2.75,e),.028,(122,126,128),K['metal'],sides=5 if fine else 3)

        m.box(P(a,f+2.46,e+.20),(.012,.26,.19),yaw,(24,62,128),K['metal'])
        if fine:
            for s in(-1,1): m.box(P(a+s*.0125,f+2.50,e+.20),(.002,.10,.12),yaw,(226,228,226),K['metal'],skip='bt'+('e' if s<0 else 'w')); m.box(P(a+s*.0142,f+2.515,e+.20),(.002,.045,.10),yaw,(24,62,128),K['metal'],skip='bt'+('e' if s<0 else 'w'))
    return near,far
if __name__=='__main__':
    from terrain import ground
    a,b=shelter(845,14,.2,ground); print(a.triangles,b.triangles,oc.check(a.arrays()),oc.check(b.arrays()))
