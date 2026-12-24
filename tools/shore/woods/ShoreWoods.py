"""The cliff woods in Blender: every plant of tools/shore/woods/trees.py as a mesh with the page's leaf sheet, and the whole wood as
linked copies on their surveyed places. Collection SHORE_WOODS > SHORE_WOODS_PARTS (three levels each, hidden), Wood (17,000 linked
copies of level 1 near the trails and the beach, of level 2 elsewhere) and Undergrowth (points with a scatter modifier, within 14 m of the trails).
blender --background --factory-startup -t 4 --python ShoreWoods.py -- <out.blend>        needs e/models.npz, e/rows.npz, e/leaves.png
Blender axes: x east, y north, z up."""
import bpy,math,os,sys
import numpy as np
from pathlib import Path
WEB_=Path(__file__).resolve().parents[3]; SH=Path(os.environ.get('SHORE',WEB_.parent)); E=SH/'e'
out=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else SH/'blender/ShoreWoods.blend'
D=np.load(E/'models.npz'); rows=np.load(E/'rows.npz')
FORMS=['maple_a','maple_b','alder','bush','cedar_a','cedar_b','fir_a','fir_b','fir_c','snag','heap']
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
scene=bpy.context.scene; root=bpy.data.collections.new('SHORE_WOODS'); scene.collection.children.link(root)
plants=bpy.data.collections.new('SHORE_WOODS_PARTS'); wood=bpy.data.collections.new('SHORE_WOODS_WOOD'); root.children.link(plants); root.children.link(wood); low=bpy.data.collections.new('SHORE_WOODS_UNDERGROWTH'); root.children.link(low)
def material():
    im=bpy.data.images.load(str(E/'leaves.png')); im.scale(1024,1024); im.pack(); m=bpy.data.materials.new('SHORE Woods leaves and bark'); m.use_nodes=True; t=m.node_tree; b=t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.62; b.inputs['Specular IOR Level'].default_value=.3
    i=t.nodes.new('ShaderNodeTexImage'); i.image=im; a=t.nodes.new('ShaderNodeVertexColor'); a.layer_name='Tint'; x=t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs['Factor'].default_value=1
    t.links.new(i.outputs['Color'],x.inputs[6]); t.links.new(a.outputs['Color'],x.inputs[7]); t.links.new(x.outputs[2],b.inputs['Base Color']); t.links.new(i.outputs['Alpha'],b.inputs['Alpha'])
    # light through the blade
    tr=t.nodes.new('ShaderNodeBsdfTranslucent'); mx=t.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value=.22; tp=t.nodes.new('ShaderNodeBsdfTransparent'); mm=t.nodes.new('ShaderNodeMixShader'); t.links.new(x.outputs[2],tr.inputs['Color']); t.links.new(b.outputs[0],mx.inputs[1]); t.links.new(tr.outputs[0],mx.inputs[2]); t.links.new(i.outputs['Alpha'],mm.inputs[0]); t.links.new(tp.outputs[0],mm.inputs[1]); t.links.new(mx.outputs[0],mm.inputs[2]); t.links.new(mm.outputs[0],t.nodes['Material Output'].inputs['Surface']); return m
M=material()
def corners(q):
    s=np.cross(q['a'],q['n']); h=q['size'][:,None]*.5; w=(q['size']*q['width'])[:,None]*.5; c=q['c']; V=np.stack([c-q['a']*h-s*w,c-q['a']*h+s*w,c+q['a']*h+s*w,c+q['a']*h-s*w],1); x,y=q['cell'].astype(int)%4,q['cell'].astype(int)//4; sub=q['sub'].astype(int); half=sub&3; third=sub>>2
    u0=np.where(half==2,.5,0.); u1=np.where(half==1,.5,1.); v0=np.where(third>0,(third-1)/3,0.); v1=np.where(third>0,third/3,1.); e=.004; U=np.stack([np.stack([u0+e,1-v0-e],1),np.stack([u1-e,1-v0-e],1),np.stack([u1-e,1-v1+e],1),np.stack([u0+e,1-v1+e],1)],1); return V,(U+np.stack([x,y],1)[:,None])*.25
def mesh(key,name):
    V=[];F=[];U=[];C=[];n=0; faces=[]
    if key+'c' in D:
        q={a:D[key+a] for a in('c','a','n','size','width','cell','sub','tint')}; v,u=corners(q); k=len(v); V.append(v.reshape(-1,3)); F.append(np.arange(4*k).reshape(-1,4)); U.append(u.reshape(-1,2)); t=q['tint'][:,None]; c=((1-t)*[.62,.70,.74]+t*[1.22,1.14,.92])**2.2; C.append(np.repeat(c,4,0)); n=4*k
    loops=[f.reshape(-1) for f in F]; sizes=[np.full(len(f),4) for f in F]; uv=list(U); col=list(C)
    if key+'wv' in D:
        w=D[key+'wv']; f=D[key+'wf']; V.append(w); loops.append(f.reshape(-1)+n); sizes.append(np.full(len(f),3)); uv.append(D[key+'wuv'][f.reshape(-1)]); col.append(np.ones((f.size,3)))
    V=np.concatenate(V); V=np.c_[V[:,0],-V[:,2],V[:,1]]; loops=np.concatenate(loops); sizes=np.concatenate(sizes); uv=np.concatenate(uv); col=np.concatenate(col); me=bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set('co',V.astype('f4').ravel()); me.loops.add(len(loops)); me.loops.foreach_set('vertex_index',loops.astype('i4')); me.polygons.add(len(sizes)); me.polygons.foreach_set('loop_start',np.r_[0,np.cumsum(sizes)[:-1]].astype('i4')); me.polygons.foreach_set('loop_total',sizes.astype('i4')); me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.c_[uv[:,0],1-uv[:,1]].astype('f4').ravel()); me.color_attributes.new('Tint','FLOAT_COLOR','CORNER').data.foreach_set('color',np.c_[col,np.ones(len(col))].astype('f4').ravel()); me.update(calc_edges=True); me.validate(); me.materials.append(M); return me
first={}; part={}
for g in 'tu':
    for i,n in enumerate(D[g+'_names']):
        for lev in range(3):
            if f'{g}{i}_{lev}_c' not in D: continue
            nm=f'SHORE_WOODS_{n}{"_b" if g=="u" and i==1 else ""}_L{lev}'; me=mesh(f'{g}{i}_{lev}_',nm); o=bpy.data.objects.new(nm,me); plants.objects.link(o); o.location=(-1100+14*i,900-(0 if g=='t' else 40)-60*lev,0)
            part[(str(n)+('_b' if g=='u' and i==1 else ''),lev)]=o
            if g=='t' and lev>0: first[(str(n),lev)]=me
size={str(n):D['t_size'][i] for i,n in enumerate(D['t_names'])}; rng=np.random.default_rng(3); turn=np.frombuffer(rows['head'].tobytes(),'u1')
X,Y,Z,H,R,F,lx,lz=(rows[k] for k in('x','y','z','h','r','form','lx','lz')); made=0
import mathutils
trail=np.load(E/'trail.npy',mmap_mode='r'); at=lambda x,z:(np.rint(np.asarray(z)+1536).astype(int).clip(0,4864),np.rint(np.asarray(x)+1280).astype(int).clip(0,3584)); close=np.asarray(trail[at(X,Z)])<30
for k in range(len(X)):
    n=FORMS[F[k]]
    if (n,2) not in first: continue
    o=bpy.data.objects.new(f'Wood {n}',first[n,1 if close[k] else 2]); h,r=size[n]; a=rng.uniform(0,2*math.pi); sx=R[k]/r; sy=H[k]/h; c,s=math.cos(a)*sx,math.sin(a)*sx; o.matrix_world=mathutils.Matrix(((c,-s,lx[k]*sy,X[k]),(s,c,-lz[k]*sy,-Z[k]),(0,0,sy,Y[k]),(0,0,0,1))); wood.objects.link(o); made+=1
# the undergrowth of the page, drawn from the same seeds (src/shore-woods.js, patch)
man=__import__('json').loads((SH/'web/public/shore/woods/manifest.json').read_text()); fl=np.load(E/'flora.npz'); K=fl['K']; x0,z0=int(fl['x0']),int(fl['z0']); height=np.load(SH/'a/height.npy',mmap_mode='r'); rows_={}
def seed(a,b):
    M_=0xffffffff; s=((a*374761393)&M_)^((b*668265263)&M_)
    while True: s=((s^s>>15)*2246822519)&M_; s=((s^s>>13)*3266489917)&M_; s^=s>>16; yield s/4294967296
jj,ii=np.nonzero(K); m=np.asarray(trail[at(x0+2*ii+1,z0+2*jj+1)])<14; jj,ii=jj[m],ii[m]
for j,i in zip(jj.tolist(),ii.tolist()):
    q=seed(i+x0,j+z0); nx=lambda:next(q)
    for name,many,small,big,*lie in man['kinds'].get(str(K[j,i]),[]):
        for _ in range(int(many+nx())):
            x=x0+(i+nx())*2; z=z0+(j+nx())*2; sz=small+(big-small)*nx(); nx(); a=nx(); y=float(height[at(x,z)])
            if lie:
                gx=float(height[at(x+1,z)]-height[at(x-1,z)]); gz=float(height[at(x,z+1)]-height[at(x,z-1)])
                if gx*gx+gz*gz>.04: a=math.atan2(-gx,-gz)/(2*math.pi)
            if y==y: rows_.setdefault(name,[]).append((x,-z,y-.05*sz,a*2*math.pi,sz))
ng=bpy.data.node_groups.new('SHORE Woods scatter','GeometryNodeTree'); ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('Plant',in_out='INPUT',socket_type='NodeSocketObject'); ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry'); N=ng.nodes; L=ng.links; gi,go=N.new('NodeGroupInput'),N.new('NodeGroupOutput'); inst=N.new('GeometryNodeInstanceOnPoints'); info=N.new('GeometryNodeObjectInfo'); turn_,size_=N.new('GeometryNodeInputNamedAttribute'),N.new('GeometryNodeInputNamedAttribute'); xyz=N.new('ShaderNodeCombineXYZ'); rot=N.new('FunctionNodeEulerToRotation')
turn_.data_type=size_.data_type='FLOAT'; turn_.inputs['Name'].default_value='turn'; size_.inputs['Name'].default_value='size'; info.inputs['As Instance'].default_value=True
L.new(gi.outputs[0],inst.inputs['Points']); L.new(gi.outputs[1],info.inputs['Object']); L.new(info.outputs['Geometry'],inst.inputs['Instance']); L.new(turn_.outputs['Attribute'],xyz.inputs['Z']); L.new(xyz.outputs[0],rot.inputs[0]); L.new(rot.outputs[0],inst.inputs['Rotation']); L.new(size_.outputs['Attribute'],inst.inputs['Scale']); L.new(inst.outputs[0],go.inputs[0]); count=0
for name,p in rows_.items():
    p=np.array(p,'f4'); me=bpy.data.meshes.new('SHORE_WOODS points '+name); me.vertices.add(len(p)); me.vertices.foreach_set('co',p[:,:3].ravel()); me.attributes.new('turn','FLOAT','POINT').data.foreach_set('value',p[:,3]); me.attributes.new('size','FLOAT','POINT').data.foreach_set('value',p[:,4]); me.materials.append(M); o=bpy.data.objects.new('SHORE_WOODS undergrowth '+name,me); low.objects.link(o); mo=o.modifiers.new('Scatter','NODES'); mo.node_group=ng; mo[ng.interface.items_tree['Plant'].identifier]=part[(name,1)]; count+=len(p)
print('undergrowth',count)
plants.hide_viewport=True; plants.hide_render=True; print('SHORE_WOODS',made,'trees and bushes',sum(len(m.polygons) for m in bpy.data.meshes),'faces in the library')
out.parent.mkdir(parents=True,exist_ok=True); bpy.context.preferences.filepaths.save_version=0; bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True); print(out,out.stat().st_size)
