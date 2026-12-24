"""Mean colour of every stone part, sRGB 0..1, read from the exported meshes"""
import numpy as np,glob,re,os
MEAN={}
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
for f in glob.glob(home()+'/c/out/export/*_L1.npz'):
    k=int(re.search(r'(\d+)_[a-z]+\d*_L1',f).group(1)); 
    if 16<=k<36: MEAN[k]=np.load(f)['rgb'].mean(0)/255
