"""blender -b ShoreThings.blend --python export.py -- <out folder>: every part and level as arrays in web axes"""
import bpy,sys,os,numpy as np
MAT='driftwood bark cut timber rubble stone concrete painted rust metal plain rope canvas grit lamp weed'.split()
out=sys.argv[sys.argv.index('--')+1]; os.makedirs(out,exist_ok=True)
def coded(c): c=np.clip(c,0,1); return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)
for o in bpy.data.objects:
    if not o.name.startswith('SHORE_THING_') or o.name.count('.'): continue
    d=o.data; m=len(d.polygons); assert len(d.loops)==3*m,o.name
    get=lambda a,k,n,t=float:(lambda v:(a.foreach_get(k,v),v)[1])(np.empty(n,t))
    v=get(d.loops,'vertex_index',3*m,int); p=get(d.vertices,'co',3*len(d.vertices)).reshape(-1,3)[v]
    n=np.array([q.vector for q in d.corner_normals]); c=get(d.color_attributes['Ink'].data,'color',12*m).reshape(-1,4)[:,:3]
    mat=np.array([MAT.index(q.name.split('.')[0][6:]) for q in d.materials])[get(d.polygons,'material_index',m,int)]
    axis=get(d.attributes['axis'].data,'value',m,int); moss=get(d.attributes['moss'].data,'value',m,int)
    web=lambda q:np.stack([q[:,0],q[:,2],-q[:,1]],1); r=dict(position=web(p),normal=web(n),rgb=coded(c)*255,code=np.repeat(mat|axis<<5|moss<<7,3))
    if d.uv_layers: r['uv']=get(d.uv_layers[0].data,'uv',6*m).reshape(-1,2)
    np.savez(os.path.join(out,o.name[12:]+'.npz'),**r)
print('exported')
