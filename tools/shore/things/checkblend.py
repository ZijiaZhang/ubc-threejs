"""blender -b ShoreThings.blend --python checkblend.py : is the file fit to be joined?"""
import bpy,collections
c=bpy.data.collections['SHORE_THINGS']; o=list(c.all_objects); print('CHECK objects',len(o),'meshes',len({q.data.name for q in o if q.data}),'no material',sum(1 for q in o if q.type=='MESH' and not any(s.material for s in q.material_slots)),'types',collections.Counter(q.type for q in o))
p=bpy.data.collections['SHORE_THINGS_PARTS']; print('CHECK parts hidden',p.hide_render,p.hide_viewport,'children of scene',[x.name for x in bpy.context.scene.collection.children],'images',len([i for i in bpy.data.images if i.source=='FILE']),'libraries',len(bpy.data.libraries))
import numpy as np; q=np.array([x.matrix_world.translation for x in o]); print('CHECK from',q.min(0).round(1),'to',q.max(0).round(1),'faces drawn',sum(len(x.data.polygons) for x in o if x.type=='MESH' and x.name not in p.all_objects))
