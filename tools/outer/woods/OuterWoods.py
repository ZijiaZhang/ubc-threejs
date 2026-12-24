"""The trees of the outer map in Blender: every kind of src/outer-woods.js as a mesh with its own tones, and all rows on their places.
Collection OUTER_WOODS > OUTER_WOODS_PARTS (three levels each, hidden), _STREETS (street, garden and village trees, one linked copy each, to
be moved by hand), _FOREST (forest, park rows and low storey) and _EDGES (bushes, brush and deep trees that the page grows from its grid),
both as points with a scatter modifier. The sheet under the canopy and the ferns are the page's own and not here.
blender --background --factory-startup -t 4 --python OuterWoods.py -- <out.blend>      needs b/models.npz, b/rows.npz, b/flora.npz and shore/e
Blender axes: x east, y north, z up."""
import bpy,json,math,os,sys,struct,gzip
import mathutils
import numpy as np
from pathlib import Path
S=Path(os.environ.get('SCRATCH',str(Path(__file__).resolve().parents[5]))); B=S/'outer/b'; E=S/'shore/e'; LEAVES=E/'leaves.png'; HERE=Path(__file__).resolve().parent
out=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else B/'blender/OuterWoods.blend'
R=np.load(B/'rows.npz'); KINDS=[str(k) for k in R['kinds']]; TONES=json.loads((HERE/'kinds.json').read_text('utf-8')); man=json.loads((S/'outer/web/public/outer/woods/manifest.json').read_text('utf-8')); TONES.update({k:dict(leaf=v) for k,v in man['tones'].items()})
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
scene=bpy.context.scene; root=bpy.data.collections.new('OUTER_WOODS'); scene.collection.children.link(root)
def group(name): c=bpy.data.collections.new('OUTER_WOODS_'+name); root.children.link(c); return c
plants,streets,forest,edges=(group(n) for n in('PARTS','STREETS','FOREST','EDGES'))
def material():
    im=bpy.data.images.load(str(LEAVES)); im.scale(1024,1024); im.pack(); m=bpy.data.materials.new('OUTER Woods leaves and bark'); m.use_nodes=True; t=m.node_tree; b=t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.62; b.inputs['Specular IOR Level'].default_value=.3
    i=t.nodes.new('ShaderNodeTexImage'); i.image=im; a=t.nodes.new('ShaderNodeVertexColor'); a.layer_name='Tint'; x=t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs['Factor'].default_value=1
    t.links.new(i.outputs['Color'],x.inputs[6]); t.links.new(a.outputs['Color'],x.inputs[7]); t.links.new(x.outputs[2],b.inputs['Base Color']); t.links.new(i.outputs['Alpha'],b.inputs['Alpha'])
    # light through the blade
    tr=t.nodes.new('ShaderNodeBsdfTranslucent'); mx=t.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value=.22; tp=t.nodes.new('ShaderNodeBsdfTransparent'); mm=t.nodes.new('ShaderNodeMixShader'); t.links.new(x.outputs[2],tr.inputs['Color']); t.links.new(b.outputs[0],mx.inputs[1]); t.links.new(tr.outputs[0],mx.inputs[2]); t.links.new(i.outputs['Alpha'],mm.inputs[0]); t.links.new(tp.outputs[0],mm.inputs[1]); t.links.new(mx.outputs[0],mm.inputs[2]); t.links.new(mm.outputs[0],t.nodes['Material Output'].inputs['Surface']); return m
M=material()
def corners(q):
    s=np.cross(q['a'],q['n']); h=q['size'][:,None]*.5; w=(q['size']*q['width'])[:,None]*.5; c=q['c']; V=np.stack([c-q['a']*h-s*w,c-q['a']*h+s*w,c+q['a']*h+s*w,c+q['a']*h-s*w],1); x,y=q['cell'].astype(int)%4,q['cell'].astype(int)//4; sub=q['sub'].astype(int); half=sub&3; third=sub>>2
    u0=np.where(half==2,.5,0.); u1=np.where(half==1,.5,1.); v0=np.where(third>0,(third-1)/3,0.); v1=np.where(third>0,third/3,1.); e=.004; U=np.stack([np.stack([u0+e,1-v0-e],1),np.stack([u1-e,1-v0-e],1),np.stack([u1-e,1-v1+e],1),np.stack([u0+e,1-v1+e],1)],1); return V,(U+np.stack([x,y],1)[:,None])*.25
def mesh(D,key,name,leaf=(1,1,1),bark=(1,1,1)):
    V=[];F=[];U=[];C=[];n=0; faces=[]
    if key+'c' in D:
        q={a:D[key+a] for a in('c','a','n','size','width','cell','sub','tint')}; v,u=corners(q); k=len(v); V.append(v.reshape(-1,3)); F.append(np.arange(4*k).reshape(-1,4)); U.append(u.reshape(-1,2)); t=q['tint'][:,None]; c=((1-t)*[.62,.70,.74]+t*[1.08,1.06,1.02])**2.2*np.array(leaf); C.append(np.repeat(c,4,0)); n=4*k
    loops=[f.reshape(-1) for f in F]; sizes=[np.full(len(f),4) for f in F]; uv=list(U); col=list(C)
    if key+'wv' in D:
        w=D[key+'wv']; f=D[key+'wf']; V.append(w); loops.append(f.reshape(-1)+n); sizes.append(np.full(len(f),3)); uv.append(D[key+'wuv'][f.reshape(-1)]); col.append(np.ones((f.size,3))*np.array(bark))
    V=np.concatenate(V); V=np.c_[V[:,0],-V[:,2],V[:,1]]; loops=np.concatenate(loops); sizes=np.concatenate(sizes); uv=np.concatenate(uv); col=np.concatenate(col); me=bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set('co',V.astype('f4').ravel()); me.loops.add(len(loops)); me.loops.foreach_set('vertex_index',loops.astype('i4')); me.polygons.add(len(sizes)); me.polygons.foreach_set('loop_start',np.r_[0,np.cumsum(sizes)[:-1]].astype('i4')); me.polygons.foreach_set('loop_total',sizes.astype('i4')); me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.c_[uv[:,0],1-uv[:,1]].astype('f4').ravel()); me.color_attributes.new('Tint','FLOAT_COLOR','CORNER').data.foreach_set('color',np.c_[col,np.ones(len(col))].astype('f4').ravel()); me.update(calc_edges=True); me.validate(); me.materials.append(M); return me
first={}; part={}; size={}
for lib in(B/'models.npz',E/'models.npz'):
    D=np.load(lib); forms={str(n):i for i,n in enumerate(D['t_names'])}
    for name in KINDS:
        tone=TONES.get(name,{}); form=tone.get('form',name)
        if form not in forms or (name,2) in first: continue
        i=forms[form]; size[name]=D['t_size'][i]
        for lev in range(3):
            if f't{i}_{lev}_c' not in D: continue
            me=mesh(D,f't{i}_{lev}_',f'OUTER_WOODS_{name}_L{lev}',tone.get('leaf',(1,1,1)),tone.get('bark',(1,1,1))); o=bpy.data.objects.new(me.name,me); plants.objects.link(o); o.location=(-1100+14*KINDS.index(name),980-60*lev,0); first[name,lev]=me; part[name,lev]=o
rng=np.random.default_rng(3); made=0; clouds={}
def put(name,x,y,z,h,r,a,lx,lz,where):
    if (name,2) in first: clouds.setdefault((where,name),[]).append((x,-z,y,-lz,lx,a,r/size[name][1],h/size[name][0]))
for k in range(len(R['x'])):
    n=KINDS[R['kind'][k]]; x,y,z,h,r,lx,lz=(float(R[q][k]) for q in('x','y','z','h','r','lx','lz')); a=rng.uniform(0,2*math.pi)
    if (n,2) not in first: continue
    made+=1
    if R['src'][k] in(0,1,2,7,8,9):                                   # beside streets, in gardens and in the village
        o=bpy.data.objects.new(f'Tree {n}',first[n,1]); sx=r/size[n][1]; sy=h/size[n][0]; c,s=math.cos(a)*sx,math.sin(a)*sx; o.matrix_world=mathutils.Matrix(((c,-s,lx*sy*size[n][0]/h if h else 0,x),(s,c,-lz*sy*size[n][0]/h if h else 0,-z),(0,0,sy,y),(0,0,0,1))); streets.objects.link(o)
    else: put(n,x,y,z,h,r,a,lx,lz,'forest')
# what the page grows from the grid, drawn from the same seeds (src/shore-woods.js, readEdge)
F=np.load(B/'flora.npz'); K=F['K']; deep=F['deep']; x0,z0=float(F['x0']),float(F['z0'])
raw=gzip.decompress((S/'outer/web/public/outer/woods/edge.bin').read_bytes()); w,hh=struct.unpack_from('<2I',raw,4); step=struct.unpack_from('<f',raw,24)[0]; n_=w*hh; u=np.frombuffer(raw,'u1',2*n_,32).astype('i4'); rise=np.cumsum((u[:n_]+256*u[n_:]).astype('u2'),dtype='u2').astype('<i2').reshape(hh,w); tall=np.frombuffer(raw,'u1',n_,32+2*n_).reshape(hh,w)
def ground(a,b):
    i,j=min(max((a-x0)/step,0),w-1.001),min(max((b-z0)/step,0),hh-1.001); f,g=i%1,j%1; i,j=int(i),int(j); return ((rise[j,i]*(1-f)+rise[j,i+1]*f)*(1-g)+(rise[j+1,i]*(1-f)+rise[j+1,i+1]*f)*g)*.05
def seed(a,b):
    M_=0xffffffff; s=((a*374761393)&M_)^((b*668265263)&M_)
    while True: s=((s^s>>15)*2246822519)&M_; s=((s^s>>13)*3266489917)&M_; s^=s>>16; yield s/4294967296
for kind,what in man['edge'].items():
    for j,i in np.argwhere(K==int(kind)).tolist():
        q=seed(i*3+7,j*3+1); nx=lambda:next(q)
        for name,often,small,big,wide,wider in what:
            for _ in range(int(often+nx())): a=x0+(i+nx())*2; b=z0+(j+nx())*2; high=small+(big-small)*nx(); put(name,a,ground(a,b)-.2,b,high,high*(wide+(wider-wide)*nx()),nx()*2*math.pi,0,0,'edges'); nx()
for j in range(0,K.shape[0]-2,3):
    for i in range(0,K.shape[1]-2,3):
        q=seed(i*5+3,j*7+11); nx=lambda:next(q); a=i+3*nx(); b=j+3*nx()
        if not deep[int(b),int(a)] or nx()>.78: continue
        a=x0+a*2; b=z0+b*2; over=tall[min(hh-1,int((b-z0)/step+.5)),min(w-1,int((a-x0)/step+.5))]*.5
        if over<5: continue
        high=over*(.60+.45*nx()); kinds=next(d for d in man['deep'] if high<d[0])[1]; name=kinds[int(nx()*len(kinds))]; H,W=size[name]; put(name,a,ground(a,b)-.5,b,high,W*(.35+.65*high/H)*(.9+.25*nx()),nx()*2*math.pi,0,0,'edges')
ng=bpy.data.node_groups.new('OUTER Woods scatter','GeometryNodeTree'); ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('Plant',in_out='INPUT',socket_type='NodeSocketObject'); ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry'); N=ng.nodes; L=ng.links; gi,go=N.new('NodeGroupInput'),N.new('NodeGroupOutput'); inst=N.new('GeometryNodeInstanceOnPoints'); info=N.new('GeometryNodeObjectInfo'); turn_,size_=N.new('GeometryNodeInputNamedAttribute'),N.new('GeometryNodeInputNamedAttribute'); rot=N.new('FunctionNodeEulerToRotation')
turn_.data_type=size_.data_type='FLOAT_VECTOR'; turn_.inputs['Name'].default_value='turn'; size_.inputs['Name'].default_value='size'; info.inputs['As Instance'].default_value=True
L.new(gi.outputs[0],inst.inputs['Points']); L.new(gi.outputs[1],info.inputs['Object']); L.new(info.outputs['Geometry'],inst.inputs['Instance']); L.new(turn_.outputs['Attribute'],rot.inputs[0]); L.new(rot.outputs[0],inst.inputs['Rotation']); L.new(size_.outputs['Attribute'],inst.inputs['Scale']); L.new(inst.outputs[0],go.inputs[0]); count=0
for (where,name),p in clouds.items():
    p=np.array(p,'f4'); me=bpy.data.meshes.new(f'OUTER_WOODS points {name}'); me.vertices.add(len(p)); me.vertices.foreach_set('co',p[:,:3].ravel()); me.attributes.new('turn','FLOAT_VECTOR','POINT').data.foreach_set('vector',p[:,3:6].ravel()); me.attributes.new('size','FLOAT_VECTOR','POINT').data.foreach_set('vector',p[:,[6,6,7]].ravel()); me.materials.append(M); o=bpy.data.objects.new(f'OUTER_WOODS {where} {name}',me); (forest if where=='forest' else edges).objects.link(o); mo=o.modifiers.new('Scatter','NODES'); mo.node_group=ng; mo[ng.interface.items_tree['Plant'].identifier]=part[name,2 if (name,2) in part else 1]; count+=len(p)
plants.hide_viewport=True; plants.hide_render=True; print('OUTER_WOODS',made,'rows,',len(streets.objects),'of them as objects,',count,'points,',sum(len(m.polygons) for m in bpy.data.meshes),'faces in the library')
out.parent.mkdir(parents=True,exist_ok=True); bpy.context.preferences.filepaths.save_version=0; bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True); print(out,out.stat().st_size)
