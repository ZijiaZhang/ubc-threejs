# PACC: the screens in yellow and black slats
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('PACC')
stripes(near,far,'46423c')
print(far.count()); save(far,out)
