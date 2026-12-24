"""Builds ShoreThings.blend: driftwood, stones, wrack. Every part is one collection with its levels L0..L2.
blender -b --factory-startup -t 4 --python ShoreThings.py -- <out.blend> [rubble logs poles boulders cobbles wrack heaps bits]
With names given, only those are built again and the rest of an existing file is kept."""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy,importlib,kit
a=sys.argv[sys.argv.index('--')+1:]; out=os.path.abspath(a[0]); what=a[1:]
if what and os.path.exists(out): bpy.ops.wm.open_mainfile(filepath=out)
else: bpy.ops.wm.read_factory_settings(use_empty=True)
top=kit.collection('SHORE_THINGS'); parts=kit.collection('SHORE_THINGS_PARTS',top)
for k in what or 'rubble logs poles boulders cobbles wrack heaps bits'.split():
    c=kit.collection('PART_'+k,parts)
    for o in list(c.objects): d=o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    importlib.import_module(k).build(c); print('built',k,flush=True)
parts.hide_render=parts.hide_viewport=True
bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=out,compress=True)
