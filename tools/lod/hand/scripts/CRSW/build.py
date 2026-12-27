# CRSW: the dark battens in the gables, every second one and twice as wide, on boards in their own tone
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('CRSW')
c=far.P.mean(1); far.mat[far.classes('89857e')&(c[:,1]>8.5)]=far.material('plaster 8e8a83')
lines(near,far,['373639'],least=.0003,slim=.06,widen=.035,every=2,upright_=True,out=.01)
print(far.count()); save(far,out)
