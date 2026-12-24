"""New zone weights on the corners of the finished tiles: no corner and no height moves. For small changes in zones.py after the heights are frozen."""
from mesh import *
def main():
    s=Ground(); n=0
    for f in sorted(OUT.glob('*_*_*.npz')):
        with np.load(f) as q: d={k:q[k] for k in q.files}
        x,z=d['xyz'][:,0].astype('f8'),d['xyz'][:,2].astype('f8'); vk=d['kind']; sea=vk==19; g=lambda n:np.clip(s.f(n,x,z),0,255); lawn=np.isin(vk,(0,1,2,5)); made=lawn|np.isin(vk,(10,15))
        sh=np.stack([np.where(sea,d['shore'][:,0],g('forest')),g('cobble'),g('clay'),g('litter')],1); sh[made]=0; sh[lawn,0]=g('wood')[lawn]; tr=255*s.trail(x,z); fy=np.where(vk==9,np.maximum(tr,damp(x,z,d['xyz'][:,1])),np.where(lawn,np.maximum(g('earth'),tr),np.where(sea,d['fy'],0)))
        fy=worn(fy,vk,d['xyz'])
        sh=np.rint(sh).astype('u1'); fy=np.rint(fy).astype('u1'); n+=int(((np.abs(sh.astype(int)-d['shore']).max(1)>8)|(np.abs(fy.astype(int)-d['fy'])>8)).sum()); d['shore'],d['fy']=sh,fy; np.savez(f,**d)
    log('corners with new weights',n)
if __name__=='__main__': main()
