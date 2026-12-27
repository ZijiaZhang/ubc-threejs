# ARGW: the stones that stand out from the rubble walls and the chimney, the letters of the
# sign and the two plants beside the door
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('ARGW'); rubble=['8a8988','a2a1a0','939392','9b9b99','9e9e9c','999998']
wall(near,far,rubble,'granite 989897')
stones(near,far,rubble,520,size=(.6,.32),boost=1.7)
signs(near,far,'474a48','848687',[11.9,.5,-13.7,14,1.2,-10.2])
bushes(near,far,'4e6038')
print(far.count()); save(far,out)
