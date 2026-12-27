# IONA: the walls in the tone of their stones with those that stand out as single quads, and the
# round pergola as clean posts and beams
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('IONA')
wall(near,far,['7c7e81','747477','868482','6b6c6e'],'granite 797a7d')
stones(near,far,['7c7e81','747477','868482','6b6c6e'],700,size=(1.2,.24),boost=1.3,strong_=.7)
place=[-38,-1,30,-31,3,34.5]
bars(near,far,'242524',place,sides=4,thick=.06,pick=lambda lo,hi,s:hi[1]-lo[1]>1)
bars(near,far,'242524',place,sides=2,thick=.08,pick=lambda lo,hi,s:hi[1]-lo[1]<1,clear=False)
print(far.count()); save(far,out)
