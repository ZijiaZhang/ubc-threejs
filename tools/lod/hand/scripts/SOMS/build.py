# SOMS: the bare trees with their crowns
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('SOMS')
trees(near,far)
print(far.count()); save(far,out)
