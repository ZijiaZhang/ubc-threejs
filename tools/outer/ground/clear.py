"""Where the undergrowth of the beach woods would stand on roads, walks, drives, houses and mown lawns of the outer map.

    python clear.py          -> public/outer/ground/clear.bin; then tools/outer/load/pack.py --index

OCL1: magic, width, height u4, x0 z0 i4, then two planes of bits, rows of whole bytes, one metre a bit: together 1 lawn (no
undergrowth), 2 road, walk or drive (no bushes either), 3 house (nothing). Read by src/outer-clear.js, only with the outer map on.
"""
import gzip, json, os, struct, sys
import numpy as np, shapely
from scipy import ndimage as nd
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE,HERE+'/../edges']
from plan import WORK, OUTER
from roads import places, big
from shapely.geometry import LineString, Polygon
X0,Z0,X1,Z1=-104,-1432,2312,3040; WEB=HERE+'/../../..'
def raster(shapes):
    "metres whose middle lies in one of the shapes"
    out=np.zeros((Z1-Z0,X1-X0),bool)
    for g in shapely.get_parts(np.array([s for s in shapes if not s.is_empty],object)):
        a,b,c,d=g.bounds; i0,j0,i1,j1=max(0,int(a-X0)),max(0,int(b-Z0)),min(X1-X0,int(c-X0)+2),min(Z1-Z0,int(d-Z0)+2)
        if i1<=i0 or j1<=j0: continue
        x,z=np.meshgrid(np.arange(i0,i1)+X0+.5,np.arange(j0,j1)+Z0+.5); shapely.prepare(g); out[j0:j1,i0:i1]|=shapely.contains_xy(g,x,z)
    return out
def main():
    raw=gzip.decompress(open(WEB+'/public/shore/woods/flora.bin','rb').read()); _,w,h,_,fx,fz,st,_=struct.unpack_from('<4I3fI',raw); k=np.frombuffer(raw,'u1',w*h,32).reshape(h,w)&127
    J,I=np.mgrid[Z0:Z1,X0:X1]; j,i=((J+.5-fz)/st).astype(int),((I+.5-fx)/st).astype(int); ok=(j>=0)&(i>=0)&(j<h)&(i<w); green=np.zeros(ok.shape,bool); green[ok]=k[j[ok],i[ok]]>0; green=nd.binary_dilation(green,np.ones((5,5)))
    roads=[LineString(np.array(r,float)[:,:2]) for r in places['roads'] if len(r)>1]; tree=shapely.STRtree(roads)
    G=np.load(OUTER+'/b/ground.npz'); from_=dict(np.load(OUTER+'/b/domain.npz')); kind=G['kind']; gx,gz=200,-1536                              # the page's ground on metres, see tools/outer/woods/places.py
    j,i=J-gz,I-gx; ok=(j>=0)&(i>=0)&(j<kind.shape[0])&(i<kind.shape[1]); road=np.zeros(ok.shape,bool); road[ok]=np.isin(kind[j[ok],i[ok]],(11,13,14,15,21,22,23)); road=nd.binary_dilation(road,np.ones((3,3)))
    paths=[]
    for r in places['paths']:
        if len(r)>1: l=LineString(np.array(r,float)[:,:2]); s=l.intersection(shapely.union_all([roads[a].buffer(13) for a in tree.query(l.buffer(13))]) if len(tree.query(l.buffer(13))) else Polygon()); paths.append(s.buffer(1.35))
    lines=json.load(open(OUTER+'/gate/ground-lines.json')); rings=[Polygon(q).buffer(.5) for n in('walks','drives','paths') for e in lines[n] for q in(e['rings'] if isinstance(e,dict) else [e]) if len(q)>3]
    houses=[Polygon(o).buffer(0) for p in('homes','village') for o in json.load(open(OUTER+f'/parts/{p}/solid.json'))['outlines'] if len(o)>2]
    hard=road|raster([r.buffer(3.7) for r in roads])|raster(paths)|raster(rings)|raster([p.buffer(1.1) for p in houses]); inside=raster([p.buffer(.4) for p in houses])
    raw=open(WORK+'/lawns.raw','rb').read(); _,w,h,lx,lz,st=struct.unpack_from('<4sHHhhB3x',raw); d=np.cumsum(np.frombuffer(raw,'u1',4*w*h,16).reshape(4,h,w),2).astype('u1')
    mown=(d[0]<255)|(d[1:].sum(0)>0); mown&=(d[2]<200); j,i=((J+.5-lz)/st).astype(int),((I+.5-lx)/st).astype(int); ok=(j>=0)&(i>=0)&(j<h)&(i<w); lawn=np.zeros(ok.shape,bool); lawn[ok]=mown[j[ok],i[ok]]
    lawn&=nd.distance_transform_edt(~raster(houses))<34
    # the road along the beaches keeps a verge: no bush within 4 m of its asphalt, no trunk within 1.8 m
    shore=LineString(big('shore')[0]); hard|=raster([shore.buffer(7.6)]); inside|=raster([shore.buffer(5.3)])
    v=np.where(inside,3,np.where(hard,2,np.where(lawn,1,0)))*green; out=struct.pack('<3I2i',0x314C434F,X1-X0,Z1-Z0,X0,Z0)+b''.join(np.packbits((v>>b&1).astype(bool),axis=1,bitorder='little').tobytes() for b in(0,1))
    f=WEB+'/public/outer/ground/clear.bin'; open(f,'wb').write(gzip.compress(out,9,mtime=0)); print('clear',{int(a):int(b) for a,b in zip(*np.unique(v,return_counts=True))},'m2',os.path.getsize(f),'bytes')
if __name__=='__main__': main()
