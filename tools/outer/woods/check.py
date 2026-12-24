"""Test 11 of the plan for the rows: no trunk on asphalt, gravel or paving, in a house, wall, lamp or Block F, roots in the ground. python check.py"""
from rows import *
R=np.load(OUT+'rows.npz'); x,z=R['x'],R['z']; q=cell(x,z); big=(R['h']>3)&~np.isin(R['kind'],[K['bush'],K['heap']]); j,i=pix(x,z); k=GK[j,i]
bad={'asphalt':np.isin(k,(11,13,14,15,21,22,23)),'gravel':k==10,'paving':np.isin(k,(12,16,17)),'water':np.isin(k,(18,19)),'house':inside_solid2(x,z),'block F':Dm['blockf'][q],'wall, hedge or lamp':blocked(x,z,R['rad']*.8)[0]>.12,'root in the air':R['y']>height(x,z)+.02,'path nearer than 1.2':(R['dl']<1.2)}
for n,m in bad.items(): m=m&big; print(f'{n:22s}',int(m.sum()),[(round(float(a)),round(float(b)),KINDS[c],int(s)) for a,b,c,s in zip(x[m][:4],z[m][:4],R['kind'][m][:4],R['src'][m][:4])])
m=big&(paved(x,z)[0]<R['rad']*.8); print('on a walk, drive or path of C',int(m.sum()),[(round(float(a)),round(float(b)),KINDS[c],int(s)) for a,b,c,s in zip(x[m][:4],z[m][:4],R['kind'][m][:4],R['src'][m][:4])]); m=big&(curb(x,z)<R['rad']*.8); print('in a curb',int(m.sum()))
near=cKDTree(np.c_[x,z][big]).query(np.c_[x,z][big],k=2)[0][:,1]; print('trunks closer than .8 m to the next',int((near<.8).sum()),'of',int(big.sum()))
