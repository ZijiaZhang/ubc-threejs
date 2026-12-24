"""Viewpoints: python place.py id 'name a b A B [Y]' ... -> 'name|x z yaw pitch' standing on local (a, b), looking at local (A, B) height Y over the datum."""
import math, sys
from build import V
def spot(id,a,b,A,B,Y=5.,eye=1.7,up=None):
    v=V[id];r=math.radians(v['turn']);c,s=math.cos(r),math.sin(r);w=lambda a,b:(v['x']+a*c-b*s,v['z']+a*s+b*c)
    x,z=w(a,b);X,Z=w(A,B);yaw=math.atan2(-(X-x),-(Z-z));return x,z,yaw,math.atan2(Y-(eye if up is None else up),math.hypot(X-x,Z-z))
if __name__=='__main__':
    o=[]
    for q in sys.argv[2:]:
        n,*k=q.split();k=[float(i) for i in k];x,z,y,p=spot(sys.argv[1],*k[:5]);o.append(f'{n}|{x:.1f} {z:.1f} {y:.3f} {p:.3f}')
    print('\n'.join(o))
