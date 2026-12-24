"""Leaf colours that stay put when the leaf sheet of the beach changes. A tone in kinds.json is told for the sheet of 23 December 2026 (REF, linear
means of the cells); factor() turns it into the tone for the sheet that lies in public/shore/woods now. After a new sheet: pictures.py, files.py models pictures rows."""
import json,os
from functools import lru_cache
import numpy as np
from PIL import Image
from places import WEB
SHEET=WEB+'public/shore/woods/leaves.webp'
CELL=dict(maple=1,alder=3,cedar=5,fir=7,salal=11,low=9)
REF=dict(maple=(0.0762,0.123,0.0597),alder=(0.0553,0.1,0.0544),cedar=(0.0527,0.0904,0.0507),fir=(0.0319,0.0651,0.0451),salal=(0.0443,0.0919,0.0524),low=(0.0981,0.1616,0.0676))
OF=dict(plum='maple',cherry='alder',maple_s='maple',young='maple',birch='alder',spruce='fir',column='cedar',laurel='salal',azalea='alder',maple_a='maple',maple_b='maple',alder='alder',bush='alder',cedar_a='cedar',cedar_b='cedar',fir_a='fir',fir_b='fir',fir_c='fir',low='low')
@lru_cache(None)
def pixels(): return np.asarray(Image.open(SHEET).convert('RGBA').resize((2048,2048)),float)/255
@lru_cache(None)
def factor(form):
    f=OF[form]; i=CELL[f]; q=pixels()[i//4*512:i//4*512+512,i%4*512:i%4*512+512].reshape(-1,4); c=q[q[:,3]>.5,:3]; m=np.where(c<.04045,c/12.92,((c+.055)/1.055)**2.4).mean(0); r=np.array(REF[f])/m; return np.where(np.abs(r-1)<.03,1.,r)
def tone(form,leaf): return [round(float(v),3) for v in np.array(leaf)*factor(form)]
if __name__=='__main__':
    for k in OF: print(k,factor(k).round(2))
