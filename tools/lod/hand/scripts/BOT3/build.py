# BOT3: the paths in the tone of their pale slabs, the near version has them on a dark bed
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('BOT3')
c=far.P.mean(1); up=far.N.mean(1)[:,1]>.9; path=up&((c[:,0]>14)|(c[:,0]<-12))
print('slabs',far.drop(path&far.classes('7c7a76'))); bed=path&far.classes('5d5047'); far.P[bed]+=UP*.05; far.mat[bed]=far.material('plaster 787671')
print(far.count()); save(far,out)
