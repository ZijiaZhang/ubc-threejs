"""Masks of the outer woods on the 2 m grid of the height survey (x=-1280+2i, z=-1536+2j) -> b/domain.npz."""
import os; os.environ.setdefault('OMP_NUM_THREADS','4')
import json,gzip
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from places import *
W,H=1792,2432; GX,GZ=-1280,-1536
cell=lambda x,z:(((np.asarray(z)-GZ)/2).astype(int).clip(0,H-1),((np.asarray(x)-GX)/2).astype(int).clip(0,W-1))
def ras(polys,grow=0):
    im=Image.new('L',(W,H)); d=ImageDraw.Draw(im)
    for p in polys: d.polygon([((x-GX)/2,(z-GZ)/2) for x,z in p],fill=1)
    m=np.array(im)>0; return nd.binary_dilation(m,iterations=grow) if grow else m
def along(l,step=1.):
    l=np.array(l,float)[:,:2]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(l,axis=0).T))]; t=np.arange(0,s[-1]+step,step).clip(0,s[-1]); return np.c_[np.interp(t,s,l[:,0]),np.interp(t,s,l[:,1])]
places=json.load(open(PAGE+'places.json',encoding='utf8'))
BLOCKF=[[(1205,75),(1330,160),(1385,225),(1300,300),(1262,300),(1205,190)],[(1320,385),(1395,362),(1450,380),(1590,300),(1590,372),(1530,425),(1455,480),(1400,490),(1350,455)]]
def main():
    c=np.load(S+'edge/chm.npz'); chm=np.where(c['ok']&(c['chm']<70)&(c['chm']>-1),c['chm'],0).astype('f4'); t=np.load(S+'edge/survey/trees.npz'); zn=list(t['zones'])
    xx,zz=np.meshgrid(np.arange(W)*2+GX+1.,np.arange(H)*2+GZ+1.)
    lab=t['zone'][cKDTree(np.c_[t['x'],t['z']]).query(np.c_[xx.ravel(),zz.ravel()],workers=4)[1]].reshape(H,W); village=(xx>690)&(xx<1185)&(zz>-20)&(zz<430); homes=(xx>285)&(xx<1130)&(zz<-20)
    mine=(lab!=zn.index('campus'))|village; mine&=xx>250
    # what the beach job covers with its own wood stays with it
    s=np.load(S+'shore/e/crowns.npz'); d=cKDTree(np.c_[s['x'],s['z']]).query(np.c_[xx.ravel(),zz.ravel()],distance_upper_bound=60,workers=4)[0].reshape(H,W); shore=(d<9); mine&=~shore
    solid=ras([r for b in places['buildings'] for r in b['polygons'][:1]],2)
    for f in('homes','village'): solid|=ras(json.load(open(S+f'outer/parts/{f}/solid.json'))['outlines'],1)
    solid|=ras([o['ring'] if isinstance(o,dict) and 'ring' in o else o for o in []]) if False else False
    blockf=ras(BLOCKF)
    g=np.load(OUT+'ground.npz')['kind']; way1=np.isin(g,(11,12,13,14,15,16,17,18,21,22,23)); way=np.zeros((H,W),bool); w2=way1.reshape(NZ//2,2,NX//2,2).any((1,3)); way[:,(X0-GX)//2:(X0-GX)//2+NX//2]=w2
    line=np.ones((H,W),bool); road=np.ones((H,W),bool)
    tr=[[p[:2] for p in f['geometry']['coordinates']] for f in []]
    for l in places['roads']: q=along(l); line[cell(q[:,0],q[:,1])]=False; road[cell(q[:,0],q[:,1])]=False
    for l in places['paths']: q=along(l); line[cell(q[:,0],q[:,1])]=False
    # the woods north and east of the gardens are no gardens
    k1=np.zeros((H,W),bool); k1[:,(X0-GX)//2:(X0-GX)//2+NX//2]=(g==1).reshape(NZ//2,2,NX//2,2).mean((1,3))>.5; k1=nd.binary_opening(nd.binary_closing(k1,iterations=4),iterations=6); homes&=~k1
    dl=nd.distance_transform_edt(line)*2; dr=nd.distance_transform_edt(road)*2
    can=(nd.gaussian_filter(np.where(solid|way&(chm<7),0,chm),1.)>4.5)&~solid; wood=can&mine&~homes&~village&~blockf
    # open: rooms without crowns at least 20 m wide, seen from the outside or walked on
    op=nd.binary_opening(~can,np.hypot(*np.mgrid[-5:6,-5:6])<=5); de=nd.distance_transform_edt(~op)*2
    np.savez_compressed(OUT+'domain.npz',chm=chm,lab=lab,mine=mine,homes=homes,village=village,solid=solid,blockf=blockf,way=way,dl=dl.astype('f4'),dr=dr.astype('f4'),can=can,wood=wood,open=de.astype('f4'),shore=shore,dshore=np.minimum(d,60).astype('f4'))
    print('wood ha',wood.sum()*4e-4,'within 40 m of a line',(wood&(dl<40)).sum()*4e-4,'25',(wood&(dl<25)).sum()*4e-4,'edge 14',(wood&(de<14)).sum()*4e-4,'edge or 40',(wood&((de<14)|(dl<40))).sum()*4e-4)
    m=~t['hedge']&(t['h']>3); q=cell(t['x'],t['z']); w=m&wood[q]; print('crowns in the wood',w.sum(),'dl<40',(w&(dl[q]<40)).sum(),'dl<25',(w&(dl[q]<25)).sum(),'or edge',(w&((dl[q]<40)|(de[q]<14))).sum(),'homes',(m&homes[q]&mine[q]).sum(),'village',(m&village[q]).sum())
    im=np.zeros((H,W,3),'u1')+230; im[can]=(150,190,150); im[wood]=(40,120,40); im[wood&(dl<40)]=(200,200,60); im[wood&(de<14)]=(220,120,40); im[shore]=(120,120,220); im[solid]=(90,30,30); im[way]=(60,60,60); im[blockf]=(200,60,200); Image.fromarray(im[:,700:]).save(OUT+'domain.png')
if __name__=='__main__': main()
