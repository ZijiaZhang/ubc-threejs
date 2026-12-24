"""Everything people built on the shore as a Blender file.

    blender -b --factory-startup -t 4 --python ShoreBuilt.py -- <scene.npz> <out.blend> [textures folder] [mural.webp]
    blender -b <out.blend> -t 4 --python ShoreBuilt.py -- --check <scene.npz>

scene.npz comes from build.py (the same corners, colours and rows the page's files are packed from). Collection SHORE_BUILT: one child per place with the near
forms, SHORE_BUILT_FAR with the far ones (hidden), SHORE_BUILT_PARTS with every part and its levels, SHORE_BUILT_ROWS with a linked object per row.
Web metres x east, y up, z south become Blender x, -z, y. Materials carry the names of section 3.1 of the plan and read the colour from the corner layer `ink`."""
import bpy,sys,os
import numpy as np
NAMES='driftwood bark cut timber rubble stone concrete painted rust metal plain rope canvas grit lamp weed'.split()
LOOK=dict(driftwood=('fine_grained_wood',.8,.75,.35),bark=('fine_grained_wood',.5,.9,.6),cut=('fine_grained_wood',.6,.85,.3),timber=('fine_grained_wood',.9,.8,.3),rubble=('gravel_concrete_02',2.4,.9,.45),stone=('gravel_concrete_02',1.2,.8,.3),concrete=('concrete_wall_007',2.2,.85,.4),painted=('concrete_wall_007',2.2,.6,.15),rust=('concrete_wall_008',1.2,.8,.3),metal=(None,0,.45,0),plain=(None,0,.7,0),rope=(None,0,.9,0),canvas=(None,0,.8,0),grit=('gravel_concrete_02',1.6,.95,.6),lamp=(None,0,.5,0),weed=(None,0,.9,0))
def b(v): v=np.asarray(v,dtype=np.float32); return np.stack([v[:,0],-v[:,2],v[:,1]],1)
def collection(name,parent=None):
    c=bpy.data.collections.get(name) or bpy.data.collections.new(name); parent=parent or bpy.context.scene.collection
    if c.name not in parent.children: parent.children.link(c)
    return c
def materials(folder,mural):
    out=[]
    for n in NAMES+['mural']:
        m=bpy.data.materials.new('SHORE_'+n); m.use_nodes=True; t=m.node_tree; p=t.nodes['Principled BSDF']; tex,size,rough,mixing=LOOK.get(n,(None,0,.7,0)); a=t.nodes.new('ShaderNodeVertexColor'); a.layer_name='ink'; p.inputs['Roughness'].default_value=rough; col=a.outputs[0]
        if n=='mural' and mural and os.path.exists(mural):
            i=t.nodes.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(os.path.abspath(mural)); i.image.pack(); t.links.new(i.outputs[0],p.inputs['Base Color']); out.append(m); continue
        f=folder and tex and size and next((os.path.join(folder,'Garden',tex,q) for q in sorted(os.listdir(os.path.join(folder,'Garden',tex))) if 'diff' in q.lower() and q.lower().endswith(('.jpg','.png'))),None) if folder and tex and os.path.isdir(os.path.join(folder or '','Garden',tex or '')) else None
        if f:
            i=t.nodes.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(f,check_existing=True); i.projection='BOX'; i.projection_blend=.3; c=t.nodes.new('ShaderNodeTexCoord'); v=t.nodes.new('ShaderNodeMapping'); v.inputs['Scale'].default_value=(1/size,)*3; t.links.new(c.outputs['Object'],v.inputs[0]); t.links.new(v.outputs[0],i.inputs[0]); g=t.nodes.new('ShaderNodeRGBToBW'); t.links.new(i.outputs[0],g.inputs[0]); r=t.nodes.new('ShaderNodeMapRange'); r.inputs['From Min'].default_value=.05; r.inputs['From Max'].default_value=.6; r.inputs['To Min'].default_value=1-mixing; r.inputs['To Max'].default_value=1+mixing; t.links.new(g.outputs[0],r.inputs[0]); x=t.nodes.new('ShaderNodeVectorMath'); x.operation='SCALE'; t.links.new(col,x.inputs[0]); t.links.new(r.outputs[0],x.inputs['Scale']); col=x.outputs[0]; bump=t.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.35; bump.inputs['Distance'].default_value=.01; t.links.new(g.outputs[0],bump.inputs['Height']); t.links.new(bump.outputs[0],p.inputs['Normal'])
        if n=='lamp': p.inputs['Emission Color'].default_value=(1,.8,.5,1); p.inputs['Emission Strength'].default_value=4
        if n=='metal': p.inputs['Metallic'].default_value=.2
        t.links.new(col,p.inputs['Base Color']); out.append(m)
    return out
def mesh(name,p,n,ink,uv,tri,mats,mural=False):
    m=bpy.data.meshes.new(name); m.vertices.add(len(p)); m.vertices.foreach_set('co',b(p).ravel()); m.loops.add(3*len(tri)); m.loops.foreach_set('vertex_index',tri.astype(np.int32).ravel()); m.polygons.add(len(tri)); m.polygons.foreach_set('loop_start',np.arange(0,3*len(tri),3,dtype=np.int32)); code=ink[:,3]&31; used=np.unique(code[tri[:,0]])
    for u in used: m.materials.append(mats[-1] if mural and NAMES[u]=='painted' else mats[u])
    m.polygons.foreach_set('material_index',np.searchsorted(used,code[tri[:,0]]).astype(np.int32)); m.polygons.foreach_set('use_smooth',np.ones(len(tri),bool)); m.update(calc_edges=True); a=m.color_attributes.new('ink','BYTE_COLOR','POINT'); c=np.ones((len(p),4),np.float32); c[:,:3]=ink[:,:3]/255.; a.data.foreach_set('color_srgb',c.ravel()); k=m.attributes.new('code','INT','POINT'); k.data.foreach_set('value',ink[:,3].astype(np.int32))
    if np.abs(uv).max()>0: l=m.uv_layers.new(name='grain'); q=uv[tri.reshape(-1)].astype(np.float32).copy(); q[:,1]=1-q[:,1] if mural else q[:,1]; l.data.foreach_set('uv',q.ravel())
    m.normals_split_custom_set_from_vertices(b(n)); return m
def main(a):
    z=np.load(a[0],allow_pickle=False); out=os.path.abspath(a[1]); bpy.ops.wm.read_factory_settings(use_empty=True); a=[os.path.abspath(q) for q in a]; mats=materials(a[2] if len(a)>2 else None,a[3] if len(a)>3 else None); top=collection('SHORE_BUILT'); far=collection('SHORE_BUILT_FAR',top); parts=collection('SHORE_BUILT_PARTS',top); rows=collection('SHORE_BUILT_ROWS',top); meta=[l.split('|') for l in str(z['names']).split('\n') if l]
    for key,file,name,level,kind in meta:
        g=lambda k:z[f'{key}_{k}']; m=mesh(f'{name} {level}',g('p'),g('n'),g('ink'),g('uv'),g('t'),mats,kind=='mural'); o=bpy.data.objects.new(f'SHORE {name} {level}' if file!='part' else f'SHORE_PART_{name}_{level}',m); o['key']=key; (parts if file=='part' else far if level=='far' else collection('SHORE_BUILT_'+file,top)).objects.link(o)
    names={int(n.split(' ')[0]):o for n,o in ((o.name[len('SHORE_PART_'):].split('_')[0]+' ',o) for o in parts.objects) if o.name.endswith('_L0')}
    r=z['row_part'],z['row_p'],z['row_m'],z['row_tint']; import mathutils
    C=np.array([[1,0,0],[0,0,-1],[0,1,0]],float); P=b(r[1]); M=np.einsum('ij,njk,lk->nil',C,r[2],C)
    for i in range(len(P)):
        q=names.get(int(r[0][i]))
        if q is None: continue
        o=bpy.data.objects.new('row',q.data); W=np.eye(4); W[:3,:3]=M[i]; W[:3,3]=P[i]; o.matrix_world=mathutils.Matrix(W.tolist()); o.color=(*[float(v) for v in r[3][i]],1); rows.objects.link(o)
    v=bpy.context.view_layer.layer_collection.children['SHORE_BUILT'].children; v['SHORE_BUILT_FAR'].hide_viewport=True; far.hide_render=True; v['SHORE_BUILT_PARTS'].hide_viewport=True; parts.hide_render=True
    print('objects',len(bpy.data.objects),'meshes',len(bpy.data.meshes),'rows',len(rows.objects)); bpy.ops.wm.save_as_mainfile(filepath=out,compress=True); print('saved',out,os.path.getsize(out))
def check(a):
    """The file holds the same corners as the page: every mesh is compared with scene.npz."""
    z=np.load(a[0]); worst=0; n=0
    for o in bpy.data.objects:
        k=o.get('key')
        if not k: continue
        p=np.empty(3*len(o.data.vertices),np.float32); o.data.vertices.foreach_get('co',p); worst=max(worst,float(np.abs(p.reshape(-1,3)-b(z[k+'_p'])).max())); n+=1
    print('checked',n,'meshes, largest difference',worst,'m')
if __name__=='__main__': a=sys.argv[sys.argv.index('--')+1:]; check(a[1:]) if a[0]=='--check' else main(a)
