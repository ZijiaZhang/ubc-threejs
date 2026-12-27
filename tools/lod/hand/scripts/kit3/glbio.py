import json,struct,numpy as np
def read(path):
    """Triangles of a GLB written by tools/lod/glb.mjs: P (T,3,3), N (T,3,3), mat (T,) index, names, V (T,3) vertex ids (global)"""
    d=open(path,'rb').read(); n=struct.unpack_from('<I',d,12)[0]; js=json.loads(d[20:20+n]); b=d[28+n:]
    ty={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}; w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
    def acc(i):
        a=js['accessors'][i]; v=js['bufferViews'][a['bufferView']]
        return np.frombuffer(b,ty[a['componentType']],a['count']*w[a['type']],v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w[a['type']])
    P=[];N=[];M=[];V=[];off=0
    for me in js['meshes']:
        for p in me['primitives']:
            q=acc(p['attributes']['POSITION']); m=acc(p['attributes']['NORMAL']); i=acc(p['indices']).reshape(-1,3).astype(np.int64)
            P.append(q[i]);N.append(m[i]);V.append(i+off);off+=len(q);M.append(np.full(len(i),p['material']))
    return dict(P=np.concatenate(P).astype(np.float64),N=np.concatenate(N).astype(np.float64),V=np.concatenate(V),mat=np.concatenate(M),names=[m['name'] for m in js['materials']])
def flat(P):
    c=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); l=np.linalg.norm(c,axis=1); return c/np.maximum(l,1e-12)[:,None],l/2
def ink(name): h=name.split()[1]; return np.array([int(h[i:i+2],16) for i in (0,2,4)])
def rects(g,mask=None):
    """Pairs of triangles (a,b,c),(a,c,d) forming an upright rectangle: index of first, n (outward by normals), u, centre, w, h"""
    P=g['P'];V=g['V'];T=len(P);t=np.arange(T-1)
    ok=(V[t,0]==V[t+1,0])&(V[t,2]==V[t+1,1])&(g['mat'][t]==g['mat'][t+1])
    if mask is not None: ok&=mask[t]
    t=t[ok]; n,_=flat(P); a=P[t,0];b=P[t,1];c=P[t,2];d=P[t+1,2]
    para=np.linalg.norm(a+c-b-d,axis=1)<.01
    right=np.abs(np.einsum('ij,ij->i',b-a,d-a))<1e-3*np.linalg.norm(b-a,axis=1)*np.linalg.norm(d-a,axis=1)+1e-5
    k=para&right; t=t[k]; nn=n[t]; s=np.sign(np.einsum('ij,ij->i',nn,g['N'][t].mean(1))); s[s==0]=1
    return t,nn*s[:,None],np.stack([a[k],b[k],c[k],d[k]],1)
