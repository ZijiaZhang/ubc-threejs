# ACEN: the boulders in front as round stones, the rails across the windows and the gold trim of the lantern
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','kit3'))
from more import *
near,far,out=start('ACEN')
far.drop(far.classes('484b4f')&(far.P.mean(1)[:,1]<1.4))
g=near.g; k=0
for b in parts(g,near.classes('484b4f')):
    q=g['P'][b].reshape(-1,3); lo,hi=q.min(0),q.max(0)
    if len(b)>20: ball(far,(lo+hi)/2,(hi-lo)/2*.97,'plaster 484b4f',6 if hi[1]-lo[1]>1 else 5); k+=1
far.mat[far.classes('4d5159')]=far.material('roof 464a52')
print('boulders',k,far.count())
lines(near,far,['354046'],least=.012,upright_=True,slim=.15,widen=.02)
lines(near,far,['a17e52'],least=.03,upright_=True,slim=.2)
print(far.count()); save(far,out)
