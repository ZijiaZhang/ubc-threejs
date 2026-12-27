# SAL1: the paths in the tone of their pale slabs, the near version has them on a dark bed
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('SAL1')
c=far.P.mean(1); path=(far.N.mean(1)[:,1]>.9)&(c[:,1]<.8)&far.classes('plaster')&~far.classes('888988'); slab=path&far.classes('7c7a76')
print('slabs',far.drop(slab)); bed=path&~slab; far.P[bed]+=UP*.05; far.mat[bed]=far.material('plaster 787671')
print(far.count()); save(far,out)
