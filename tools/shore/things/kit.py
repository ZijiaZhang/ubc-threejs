"""Blender side of the shore things: meshes with ink, uv, material, grain; decimation; look-dev render."""
import bpy, numpy as np
from mathutils.kdtree import KDTree
import forms as F
MATERIALS='driftwood bark cut timber rubble stone concrete painted rust metal plain rope canvas grit lamp weed'.split()

def collection(name,parent=None):
    c=bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [x.name for x in (parent or bpy.context.scene.collection).children]: (parent or bpy.context.scene.collection).children.link(c)
    return c
def material(name):
    m=bpy.data.materials.get('Shore '+name)
    if m: return m
    m=bpy.data.materials.new('Shore '+name); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']
    a=n.new('ShaderNodeVertexColor'); a.layer_name='Ink'; l.new(a.outputs['Color'],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.86
    if name in('driftwood','bark','cut','timber'):
        t=n.new('ShaderNodeTexCoord'); g=n.new('ShaderNodeMapping'); g.inputs['Scale'].default_value=(1.2,26,26); w=n.new('ShaderNodeTexNoise'); w.inputs['Scale'].default_value=1.6; w.inputs['Detail'].default_value=6; k=n.new('ShaderNodeBump'); k.inputs['Strength'].default_value=.35; k.inputs['Distance'].default_value=.02
        l.new(t.outputs['Object'],g.inputs[0]); l.new(g.outputs[0],w.inputs['Vector']); l.new(w.outputs['Fac'],k.inputs['Height']); l.new(k.outputs[0],b.inputs['Normal'])
    return m

def corner_normals(p,f,angle):
    """One normal per face corner; faces that meet flatter than the angle are smoothed together"""
    a=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]); n=F.unit(a); area=np.linalg.norm(a,axis=1); c=np.cos(np.radians(angle))
    use=[[] for _ in range(len(p))]
    for i,t in enumerate(f):
        for v in t: use[v].append(i)
    out=np.zeros((len(f),3,3))
    for v,q in enumerate(use):
        if not q: continue
        q=np.array(q); m=n[q]; w=(m@m.T>c)*area[q][None]
        s=F.unit(w@m)
        for k,i in enumerate(q): out[i,np.flatnonzero(f[i]==v)[0]]=s[k]
    return out

def mesh(name,p,f,ink,mat,axis=0,moss=False,uv=None,angle=40,normal=None,where=None):
    """p n x 3, f m x 3; ink per vertex or per corner, sRGB 0..1; mat and axis per face or one value; positions in Blender axes (z up)"""
    p=np.asarray(p,float); f=np.asarray(f,int); m=len(f)
    d=bpy.data.meshes.new(name); d.from_pydata(p.tolist(),[],f.tolist()); d.validate(); d.update()
    if len(d.polygons)!=m: print('!!',name,'lost faces',m-len(d.polygons)); f=np.array([list(q.vertices) for q in d.polygons]); m=len(f); 
    ink=np.asarray(ink,float); ink=ink if ink.ndim==3 else ink[f]
    a=d.color_attributes.new('Ink','FLOAT_COLOR','CORNER'); c=np.ones((m*3,4)); c[:,:3]=F.linear(ink.reshape(-1,3)); a.data.foreach_set('color',c.ravel())
    mat=np.broadcast_to(np.asarray(mat),(m,)); ids=[]
    for k in mat:
        if k not in ids: ids.append(k)
    for k in ids: d.materials.append(material(MATERIALS[k]))
    d.polygons.foreach_set('material_index',[ids.index(k) for k in mat])
    for key,v in (('axis',axis),('moss',moss)):
        a=d.attributes.new(key,'INT','FACE'); a.data.foreach_set('value',np.broadcast_to(np.asarray(v),(m,)).astype(int))
    if uv is not None:
        uv=np.asarray(uv,float); uv=uv if uv.ndim==3 else uv[f]; u=d.uv_layers.new(name='UVMap'); u.data.foreach_set('uv',uv.reshape(-1))
    n=corner_normals(p,f,angle) if normal is None else normal
    d.polygons.foreach_set('use_smooth',[True]*m); d.normals_split_custom_set(n.reshape(-1,3).tolist())
    o=bpy.data.objects.new(name,d); (where or bpy.context.scene.collection).objects.link(o); return o

def decimate(p,f,count):
    d=bpy.data.meshes.new('t'); d.from_pydata(p.tolist(),[],f.tolist()); d.update(); o=bpy.data.objects.new('t',d); bpy.context.scene.collection.objects.link(o)
    m=o.modifiers.new('d','DECIMATE'); m.ratio=count/len(f); m.use_collapse_triangulate=True
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); q=e.to_mesh(); q.calc_loop_triangles()
    P=np.empty(len(q.vertices)*3); q.vertices.foreach_get('co',P); T=np.empty(len(q.loop_triangles)*3,int); q.loop_triangles.foreach_get('vertices',T)
    e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(d); return P.reshape(-1,3),T.reshape(-1,3)
def nearest(p,q):
    k=KDTree(len(p))
    for i,v in enumerate(p): k.insert(v,i)
    k.balance(); return np.array([k.find(v)[1] for v in q])

def studio(objects,out,size=(1600,900),eye=(6,-9,4),at=(0,0,.4),lens=50,samples=48,sun=(50,0,40),ground=True,strength=3.4):
    """A quick look at the raw shapes"""
    s=bpy.context.scene; s.render.engine='BLENDER_EEVEE_NEXT'; s.eevee.taa_render_samples=samples; s.eevee.use_raytracing=True; s.eevee.use_shadows=True
    s.render.resolution_x,s.render.resolution_y=size; s.view_settings.view_transform='Standard'
    from mathutils import Vector
    c=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); s.collection.objects.link(c); c.location=eye; c.data.lens=lens
    c.rotation_euler=(Vector(at)-Vector(eye)).to_track_quat('-Z','Y').to_euler(); s.camera=c
    l=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); s.collection.objects.link(l); l.data.energy=strength; l.data.angle=.01; l.rotation_euler=[np.radians(v) for v in sun]; l.data.color=(1,.93,.82)
    w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.55,.68,.85,1); w.node_tree.nodes['Background'].inputs[1].default_value=.55
    if ground:
        d=bpy.data.meshes.new('g'); d.from_pydata([(-60,-60,0),(60,-60,0),(60,60,0),(-60,60,0)],[],[(0,1,2,3)]); g=bpy.data.objects.new('g',d); s.collection.objects.link(g)
        m=bpy.data.materials.new('sand'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value=(*F.linear(F.srgb('#A89B8A')),1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.95; d.materials.append(m)
    import os; s.render.filepath=os.path.abspath(str(out)); bpy.ops.render.render(write_still=True)
