# show.py reliefs.raw out.png : the four layers under a low sun
import sys,numpy as np
from PIL import Image
n=1024;a=np.fromfile(sys.argv[1],'u1').reshape(4,n,n,4).astype('f4')/255; G=[.62,.34,.55,.62]
L=np.array([-.62,-.42,.66]);L/=np.linalg.norm(L)
def ramp(t,ks,cs): return np.stack([np.interp(t,ks,[c[i] for c in cs]) for i in range(3)],-1)
def shade(l,g,col):
    s=(l[...,:2]*2-1)/g;N=np.concatenate([-s,np.ones((n,n,1))],-1);N/=np.linalg.norm(N,axis=-1,keepdims=True);return (col*((N@L).clip(0)*1.1+.2)[...,None]).clip(0,1)
o=[]
s=a[0];o.append(np.where(s[...,3:]>.55,.3,1)*shade(s,G[0],np.array([.60,.55,.48])*(.6+.8*s[...,2:3])))
s=a[1];o.append(shade(s,G[1],ramp(s[...,2],[0,.2,.3,.54,.6,.76,.85,1],[(.13,.14,.16),(.2,.21,.23),(.36,.36,.35),(.55,.54,.51),(.50,.37,.28),(.66,.48,.38),(.8,.78,.72),(.9,.88,.84)])*(.35+.65*np.clip(s[...,3:]*2.2,0,1))))
s=a[2];o.append(shade(s,G[2],ramp(s[...,2],[0,.2,.4,.6,.8,.9,1],[(.07,.05,.035),(.17,.11,.07),(.29,.19,.11),(.42,.29,.17),(.60,.45,.25),(.35,.40,.14),(.45,.5,.2)])*(.4+.9*s[...,3:])))
s=a[3];o.append(shade(s,G[3],np.array([.74,.66,.54])*(.45+1.1*s[...,2:3])))
o=[(x.clip(0,1)*255).astype('u1') for x in o]
Image.fromarray(np.concatenate([np.concatenate(o[:2],1),np.concatenate(o[2:],1)],0)).save(sys.argv[2])
