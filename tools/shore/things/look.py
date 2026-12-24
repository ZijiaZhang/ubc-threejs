# blender -b --factory-startup -t 4 --python look.py -- <what> <abs out.png> [view]
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy,numpy as np,kit,importlib,time
bpy.ops.wm.read_factory_settings(use_empty=True)
a=sys.argv[sys.argv.index('--')+1:]; what,out=a[:2]; view=a[2] if len(a)>2 else ''
m=importlib.import_module(what); t=time.time(); o=m.build(kit.collection('x')); print('built',round(time.time()-t,1))
idx=lambda q:(int(q.name.split('_')[2]),int(q.name[-1]))
if what=='rubble':
    for q in o:
        i,l=idx(q); i-=24; q.location=((i%4)*1.35-2.1+(i//4)*.3,-(i//4)*1.35+[-.6,2.6,5.][l],.27); q.rotation_euler=(.15*i,.1*(i%3),i*.8)
    kit.studio(o,out,(1700,1000),(0,-6.2,3.4),(0,.6,.1),42)
if what=='logs':
    if view=='root':
        for q in o:
            i,l=idx(q); q.hide_render=l!=0 or i not in(8,9,48); r=dict(((8,1.1),(9,1.75),(48,2.3))).get(i,0); x=dict(((8,-2.6),(9,.6),(48,3.2))).get(i,0); L=dict(((8,5.5),(9,4.5),(48,1.2))).get(i,0); q.location=(x+L*np.cos(r),L*np.sin(r),.45); q.rotation_euler=(0,0,r)
        kit.studio(o,out,(1700,1000),(-.2,-6.4,1.7),(.4,0,.45),34)
    elif view=='ends':      # both ends of the sawn, broken and worn ones, L0 in front, L1 behind
        import mathutils; put=[]
        for q in list(o):
            i,l=idx(q); q.hide_render=True
            if l>1 or i not in(2,3,4,6,7,51): continue
            for e in(0,1):
                c=q.copy(); c.hide_render=False; q.users_collection[0].objects.link(c); L=q.dimensions[0]/2; k=(2,3,4,6,7,51).index(i)*2+e; r=1.35 if e==0 else 1.35+np.pi; c.location=((k-5.5)*1.15+L*np.cos(1.35)*1,l*0+L*np.sin(1.35)+0,.45+l*1.3); c.rotation_euler=(0,0,r); put.append(c)
        kit.studio(put,out,(1900,900),(-.4,-9.5,2.1),(0,0,1.),36)
    elif view=='near':
        at={4:(1.6,-3.6,-.35),2:(3.2,2.6,3.4),6:(-2.6,-1.0,2.6),7:(-1.5,-3.2,.5),51:(3.6,-5.2,2.9),0:(-5.5,2.4,.15)}
        for q in o:
            i,l=idx(q); q.hide_render=l>0 or i not in at; p=at.get(i,(0,0,0)); q.location=(p[0],p[1],.24); q.rotation_euler=(0,0,p[2])
        kit.studio(o,out,(1700,1000),(-3.4,-7.4,1.9),(.2,-.6,.2),30)
    else:
        w=dict(l1=1,l2=2).get(view,0); keys=sorted({idx(q)[0] for q in o})
        for q in o:
            i,l=idx(q); k=keys.index(i); q.location=((-7.5 if k%2 else 6.5),(k//2)*2.3-5,.28); q.hide_render=l!=w
        kit.studio(o,out,(1800,1100),(0,-19,9.5),(0,0,.0),42)
if what in('poles','boulders','cobbles','wrack','heaps','bits'):
    n=len({idx(q)[0] for q in o}); first=min(idx(q)[0] for q in o); W=dict(poles=2.,boulders=1.9,cobbles=2.6,wrack=2.6,heaps=2.8,bits=.5)[what]
    for q in o: i,l=idx(q); i-=first; q.location=((i%4)*W-1.5*W,-(i//4)*W+l*W*(2 if n>4 else 1.1),float(a[3]) if len(a)>3 else 0.) if what!='poles' else (0,i*.7+l*6-3,.1)
    kit.studio(o,out,(1700,1000),(0,-3.4*W,1.9*W) if what!='poles' else (-3,-9,5),(0,.2*W,0) if what!='poles' else (0,1,0),40)
