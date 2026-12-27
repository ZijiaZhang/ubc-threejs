# THRY: the hedges as soft ridges that climb with the planters, the rest from the automatic version
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('THRY')
hedges(near,far)
# nobody sees the undersides of the walls at the foot of the house, but pale dots of them in the joint
print('undersides',far.drop((abs(far.P[:,:,1]+1.9375)<.01).all(1)))
save(far,out)
