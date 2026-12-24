"""Smooth noise in the plane and in space, the same for the same place whoever asks."""
import numpy as np
def _hash(*i):
    h=np.zeros(np.broadcast(*i).shape,np.uint64)
    for k,v in enumerate(i): h=(h^(np.asarray(v).astype(np.int64).astype(np.uint64)*np.uint64([0x9E3779B97F4A7C15,0xC2B2AE3D27D4EB4F,0x165667B19E3779F9,0x27D4EB2F165667C5][k])))*np.uint64(0xFF51AFD7ED558CCD); h^=h>>np.uint64(33)
    h=h*np.uint64(0xC4CEB9FE1A85EC53); h^=h>>np.uint64(29)
    return (h>>np.uint64(11)).astype(float)/float(1<<53)
def cell(*i,seed=0): 
    with np.errstate(over='ignore'): return _hash(*i,seed)
def noise(p,size,seed=0):
    "p (n,k) with k 1..3; -1..1"
    p=np.asarray(p,float); p=p[:,None] if p.ndim==1 else p; q=p/size; i=np.floor(q).astype(np.int64); f=q-i; u=f*f*(3-2*f); k=p.shape[1]; out=np.zeros(len(p))
    for c in range(1<<k):
        o=[(c>>a)&1 for a in range(k)]; w=np.ones(len(p))
        for a in range(k): w*=u[:,a] if o[a] else 1-u[:,a]
        out+=w*cell(*[i[:,a]+o[a] for a in range(k)],seed=seed)
    return 2*out-1
