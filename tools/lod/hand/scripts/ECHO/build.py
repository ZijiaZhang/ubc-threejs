# ECHO: the hedges as soft ridges that climb with the planters, the rest from the automatic version
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('ECHO')
hedges(near,far)
save(far,out)
