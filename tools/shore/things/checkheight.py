"""python checkheight.py: do the drawn ground tiles (level 0) agree with height.npy? Differences at the corners of the mesh"""
import os,gzip,glob,struct,numpy as np
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from home import home
H=home(); G=np.load(H+'/a/height.npy'); D=[]
for f in glob.glob(H+'/web/public/shore/ground/0/*.bin'):
    b=open(f,'rb').read(); b=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b; n=struct.unpack_from('<I',b,4)[0]; i,j=struct.unpack_from('<hh',b,20); at=24; q=[]
    for s,o in((.01,i*128),(.005,0),(.01,j*128)):
        c=np.frombuffer(b,np.uint8,2*n,at).reshape(2,n).astype(int); c=c[0]|c[1]<<8; q.append(np.cumsum((c>>1)^-(c&1))*s+o); at+=2*n
    x,y,z=q; fin=None; u=x+1280; v=z+1536; k=(u>1)&(v>1)&(u<G.shape[1]-2)&(v<G.shape[0]-2); u,v,y=u[k],v[k],y[k]; a=u.astype(int); e=v.astype(int); s=u-a; t=v-e; h=G[e,a]*(1-s)*(1-t)+G[e,a+1]*s*(1-t)+G[e+1,a]*(1-s)*t+G[e+1,a+1]*s*t; m=y>.02
    D.append(np.stack([(y-h)[m],x[k][m],z[k][m],y[m]],1))
D=np.concatenate(D); e=np.abs(D[:,0]); print(len(D),'corners above the sea; median',np.median(e).round(3),'95 %',np.percentile(e,95).round(3),'max',e.max().round(2)); 
b=(D[:,3]<4.2); print('beach below 4.2 m: 95 %',np.percentile(e[b],95).round(3),'99 %',np.percentile(e[b],99).round(3)); o=np.argsort(-e*b)[:8]; print(D[o].round(2))
