"""Rows of the page as linked instances in ShoreThings.blend, 128 m tiles as collections.
blender -b ShoreThings.blend -t 4 --python PlaceThings.py -- <rows.npz> <out.blend>
Web x,y,z becomes Blender x,-z,y. Every instance shows the first level of its part."""
import bpy,sys,os,numpy as np
from mathutils import Matrix,Quaternion
a=sys.argv[sys.argv.index('--')+1:]; r=np.load(a[0]); out=os.path.abspath(a[1]); top=bpy.data.collections['SHORE_THINGS']
old=bpy.data.collections.get('SHORE_THINGS_PLACED')
if old:
    for c in list(old.children):
        bpy.data.batch_remove(list(c.objects))
        bpy.data.collections.remove(c)
    bpy.data.collections.remove(old)
placed=bpy.data.collections.new('SHORE_THINGS_PLACED'); top.children.link(placed); mesh={}
for o in bpy.data.objects:
    if o.name.startswith('SHORE_THING_') and o.name.endswith('_L0'): mesh[int(o.name.split('_')[2])]=o.data
tiles={}; C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1))); B=C.inverted()      # web to Blender
for i,(part,p,q,s) in enumerate(zip(r['part'],r['p'],r['q'],r['s'])):
    key=(int(p[0]//128),int(p[2]//128)); c=tiles.get(key)
    if c is None: c=tiles[key]=bpy.data.collections.new(f'THINGS_{key[0]}_{key[1]}'); placed.children.link(c)
    o=bpy.data.objects.new(f'thing_{i:05d}',mesh[int(part)]); c.objects.link(o)
    m=Matrix.Translation(p.tolist())@Quaternion((q[3],q[0],q[1],q[2])).to_matrix().to_4x4()@Matrix.Diagonal((*s.tolist(),1)); o.matrix_world=C@m@B
    t=r['tint'][i]; o.color=(*np.clip(t/2,0,1).tolist(),1)
# the tint of a row: object colour .5 = as painted
for m in bpy.data.materials:
    if not m.name.startswith('Shore ') or m.node_tree.nodes.get('Row tint'): continue
    n,l=m.node_tree.nodes,m.node_tree.links; b=n['Principled BSDF']; a=b.inputs['Base Color'].links[0].from_socket; i=n.new('ShaderNodeObjectInfo'); i.name='Row tint'; v=n.new('ShaderNodeVectorMath'); v.operation='MULTIPLY'; w=n.new('ShaderNodeVectorMath'); w.operation='SCALE'; w.inputs['Scale'].default_value=2
    l.new(a,v.inputs[0]); l.new(i.outputs['Color'],v.inputs[1]); l.new(v.outputs[0],w.inputs[0]); l.new(w.outputs[0],b.inputs['Base Color'])
for o in bpy.data.collections['SHORE_THINGS_PARTS'].all_objects: o.color=(.5,.5,.5,1)
q=bpy.data.collections['SHORE_THINGS_PARTS']; q.hide_render=q.hide_viewport=True
print('placed',len(r['part']),'in',len(tiles),'tiles'); bpy.ops.wm.save_as_mainfile(filepath=out,compress=True); print(os.path.getsize(out),'bytes')
