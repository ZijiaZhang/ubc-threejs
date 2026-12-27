# FNLH: the railing round the terrace on the round house and along the ramps
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('FNLH')
rail='354046'
low=lambda lo,hi:abs(lo[1]-5.49)<.02 or abs(lo[1]-5.09)<.02
bars(near,far,rail,sides=2,thick=.05,pick=lambda lo,hi,s:not low(lo,hi) or np.linalg.norm(hi-lo)<1.2)
print(far.count()); save(far,out)
