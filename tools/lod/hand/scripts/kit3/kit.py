# Tools for far versions made by hand. Each hand/<CODE>/build.py runs in Blender:
#   blender -b --factory-startup -P hand/<CODE>/build.py
# It starts from the automatic far mesh (glb/<CODE>-far.glb), looks things up in the
# near one (glb/<CODE>-near.glb) and writes hand/<CODE>/<CODE>.glb.
# y is up here, as in the files; metres of the building.
import os,sys,json
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.stdout.reconfigure(line_buffering=True)
from glbio import read,flat,ink,rects
UP=np.array([0,1,0.])

class Mesh:
    def __init__(s,path):
        g=read(path); s.P=g['P']; s.N=g['N']; s.V=g['V']; s.names=list(g['names']); s.mat=g['mat'].copy(); s.live=np.ones(len(s.P),bool); s.new=[]; s.order=np.arange(len(s.P),dtype=float)
        s.g=g
    def material(s,name):
        if name not in s.names: s.names.append(name)
        return s.names.index(name)
    def classes(s,word): return np.array([word in n for n in s.names])[s.mat]
    def drop(s,mask): n=int((s.live&mask).sum()); s.live&=~mask; return n
    def poly(s,points,name,normal=None,at=None):
        """a flat convex polygon as a fan; the normal says which side is the front"""
        q=np.array(points,float); n=np.cross(q[1]-q[0],q[2]-q[0]); n/=np.linalg.norm(n) or 1
        if normal is not None and n@np.asarray(normal)<0: q=q[::-1]; n=-n
        s.new.append((q,n,s.material(name),s.order.max()+1+len(s.new) if at is None else at+len(s.new)*1e-7))
    def box(s,a,b,name,sides='xXyYzZ'):
        (x0,y0,z0),(x1,y1,z1)=a,b
        f={'x':[(x0,y0,z0),(x0,y0,z1),(x0,y1,z1),(x0,y1,z0)],'X':[(x1,y0,z0),(x1,y0,z1),(x1,y1,z1),(x1,y1,z0)],'y':[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],'Y':[(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)],'z':[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0)],'Z':[(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]}
        d={'x':(-1,0,0),'X':(1,0,0),'y':(0,-1,0),'Y':(0,1,0),'z':(0,0,-1),'Z':(0,0,1)}
        for k in sides: s.poly(f[k],name,d[k])
    def count(s): return int(s.live.sum())+sum(len(q)-2 for q,*_ in s.new)

def hexname(kind,rgb): return kind+' '+''.join('%02x'%int(max(0,min(255,round(float(c))))) for c in rgb)
lin=lambda c:(np.asarray(c,float)/255)**2.2
srgb=lambda c:255*np.asarray(c,float)**(1/2.2)

def upright(g,mask=None):
    t,n,q=rects(g,mask); k=np.abs(n[:,1])<.02; t,n,q=t[k],n[k],q[k]
    u=np.cross(UP,n); u/=np.maximum(np.linalg.norm(u,axis=1),1e-9)[:,None]
    x=np.einsum('ijk,ik->ij',q,u); y=q[:,:,1]
    return dict(t=t,n=n,u=u,x0=x.min(1),x1=x.max(1),y0=y.min(1),y1=y.max(1),at=np.einsum('ik,ik->i',q[:,0],n))

def frames(near,far,skip=(),depth=.3,least=.02,wide=.22,thick=.2,plate=True,strips=True,transoms=True,only=None,gap=.16,force=None,verbose=True,want_rooms=None):
    """Windows: panes drawn in to the inner edges of their frames, one plate in the colour of
    the frames behind all panes of a window, and one strip for each bar that crosses a pane."""
    gn=near.g; notglass=~near.classes('glass'); B=upright(gn,notglass)
    bw=np.minimum(B['x1']-B['x0'],B['y1']-B['y0']); bl=np.maximum(B['x1']-B['x0'],B['y1']-B['y0'])
    nameN=np.array(near.names); bname=nameN[near.mat[B['t']]]
    slim=(bw<wide)&(bw>.012)&(bl>.35)
    if only: slim&=np.isin(np.array([x.split()[1] for x in bname]),only)
    G=upright(dict(P=far.P,N=far.N,V=far.V,mat=far.mat),far.classes('glass')&far.live)
    gname=np.array([n.split()[1] for n in np.array(far.names)[far.mat[G['t']]]])
    use=~np.isin(gname,list(skip)); G={k:v[use] for k,v in G.items()}; n=len(G['t'])
    # near faces of any kind for what lies behind
    ins=np.stack([G['x0'],G['x1'],G['y0'],G['y1']],1); out=ins.copy(); bars=[set() for _ in range(n)]; edges=[set() for _ in range(n)]; back=np.full(n,9.)
    for i in range(n):
        x0,x1,y0,y1=[G[c][i] for c in('x0','x1','y0','y1')]; w,h=x1-x0,y1-y0
        k=(B['n']@G['n'][i]>.999)&(np.abs(B['u']@G['u'][i])>.999); off=B['at']-G['at'][i]
        cx,cy=(x0+x1)/2,(y0+y1)/2
        b=k&(off<-.001)&(off>-.3)&(B['x0']<cx)&(B['x1']>cx)&(B['y0']<cy)&(B['y1']>cy)
        if b.any(): back[i]=-off[b].max()
        f=np.flatnonzero(k&slim&(off>.0005)&(off<thick)&(B['x0']<x1+.03)&(B['x1']>x0-.03)&(B['y0']<y1+.03)&(B['y1']>y0-.03))
        for j in f:
            vert=(B['y1'][j]-B['y0'][j])>(B['x1'][j]-B['x0'][j]); d=depth*off[j]/2
            if vert:
                if min(B['y1'][j],y1)-max(B['y0'][j],y0)<.7*h: continue
                a,b_=B['x0'][j]-d,B['x1'][j]+d
                if B['x0'][j]<=x0+.012 and b_<x0+.3*w: ins[i,0]=max(ins[i,0],b_); out[i,0]=min(out[i,0],a); edges[i].add(j)
                elif B['x1'][j]>=x1-.012 and a>x1-.3*w: ins[i,1]=min(ins[i,1],a); out[i,1]=max(out[i,1],b_); edges[i].add(j)
                elif a>x0 and b_<x1: bars[i].add(j)
            else:
                if min(B['x1'][j],x1)-max(B['x0'][j],x0)<.7*w: continue
                a,b_=B['y0'][j]-d,B['y1'][j]+d
                if B['y0'][j]<=y0+.012 and b_<y0+.3*h: ins[i,2]=max(ins[i,2],b_); out[i,2]=min(out[i,2],a); edges[i].add(j)
                elif B['y1'][j]>=y1-.012 and a>y1-.3*h: ins[i,3]=min(ins[i,3],a); out[i,3]=max(out[i,3],b_); edges[i].add(j)
                elif a>y0 and b_<y1: bars[i].add(j)
    # windows: panes of one plane side by side
    boss=np.arange(n)
    def find(a):
        while boss[a]!=a: a=boss[a]
        return a
    order=np.lexsort((G['at'].round(2),)); key=np.round(np.c_[G['n'][:,0]*50,G['n'][:,2]*50]).astype(int)
    from collections import defaultdict
    cell=defaultdict(list)
    for i in range(n): cell[(key[i,0],key[i,1],int(round(G['at'][i]/.02)))].append(i)
    for (a,b,c),l in cell.items():
        l=l+[j for q in(-1,1) for j in cell.get((a,b,c+q),[])]
        for p in range(len(l)):
            i=l[p]
            for j in l[p+1:]:
                gx=max(G['x0'][i],G['x0'][j])-min(G['x1'][i],G['x1'][j]); gy=max(G['y0'][i],G['y0'][j])-min(G['y1'][i],G['y1'][j])
                if gx<gap and gy<gap and max(gx,gy)>-.02 and (abs(G['y0'][i]-G['y0'][j])<.05 and abs(G['y1'][i]-G['y1'][j])<.05 if gx>gy else abs(G['x0'][i]-G['x0'][j])<.05 and abs(G['x1'][i]-G['x1'][j])<.05): boss[find(i)]=find(j)
    wins=defaultdict(list)
    for i in range(n): wins[find(i)].append(i)
    st=dict(panes=n,windows=len(wins),plates=0,strips=0,inset=0,gone=0)
    done=set(); fl=far.live.copy(); C=far.P; notg=~far.classes('glass')
    areaB=bw*bl
    for w in wins.values():
        i0=w[0]; nrm,u=G['n'][i0],G['u'][i0]; at=G['at'][w].mean()
        E=set().union(*[edges[i] for i in w]); X=set().union(*[bars[i] for i in w])
        if not E and not X: continue
        R=[out[w,0].min(),out[w,1].max(),out[w,2].min(),out[w,3].max()]
        point=lambda x,y,a:x*u+y*UP+a*nrm
        # what the automatic version had there
        c=np.einsum('tkc,c->tk',C,nrm)-at; xx=np.einsum('tkc,c->tk',C,u); yy=C[:,:,1]
        zone=far.live&notg&(c>.0005).all(1)&(c<thick+.02).all(1)&(xx>R[0]-.05).all(1)&(xx<R[1]+.05).all(1)&(yy>R[2]-.05).all(1)&(yy<R[3]+.05).all(1)
        st['gone']+=far.drop(zone)
        names=[bname[j] for j in E|X]; tone=force or (hexname(names[0].split()[0],srgb(np.average([lin(ink(x)) for x in names],axis=0,weights=[areaB[j] for j in E|X]))) if names else None)
        # the glass goes to where the bars have their front, or the lines would lie wrong at a slant
        front=float(np.average([B['at'][j]-at for j in E|X],weights=[areaB[j] for j in E|X])); d=back[w].min()
        shift=max(front,.045-d) if front>.02 or d<.05 else 0.
        if want_rooms is not None:
            cell_=lambda sh:[tuple(np.floor((want_rooms+u*(G['x0'][i]+G['x1'][i])/2+UP*(G['y0'][i]+G['y1'][i])/2+nrm*(at+sh))/[4.6,2.65,4.6])) for i in w]
            c0=cell_(0.)
            while shift>.001 and cell_(shift)!=c0: shift*=.6
            if shift<=.001: shift=0.
        pa=at+shift-.03
        first=max(far.order[G['t'][i]+1] for i in w)+.2
        # Corners go on the grid as steps from the first corner of the window: windows of one
        # kind are then the same numbers again and again, which packs far better.
        exact=point(R[0],R[2],at); base_=np.round(exact*128)/128
        on=lambda p:base_+np.round((p-exact)*128)/128
        # glass one looks through, as in railings, has no plate behind it
        want='clear' not in far.names[far.mat[G['t'][i0]]] and plate and E and (R[1]-R[0])*(R[3]-R[2])-sum((ins[i,1]-ins[i,0])*(ins[i,3]-ins[i,2]) for i in w)>least
        if want:
            far.poly([on(point(R[0],R[2],pa)),on(point(R[1],R[2],pa)),on(point(R[1],R[3],pa)),on(point(R[0],R[3],pa))],tone,nrm,at=first); st['plates']+=1
        for i in w:
            t=G['t'][i]; ui,ni=G['u'][i],G['n'][i]
            for q in(t,t+1):
                for k in range(3):
                    x=far.P[q,k]@ui; y=far.P[q,k,1]
                    if want:
                        x=ins[i,0] if abs(x-G['x0'][i])<1e-3 else ins[i,1]; y=ins[i,2] if abs(y-G['y0'][i])<1e-3 else ins[i,3]
                    far.P[q,k]=on(x*ui+y*UP+(G['at'][i]+(shift if want else 0))*ni)
            st['inset']+=1 if want else 0
        if strips:
            for j in X:
                if j in done: continue
                vert=(B['y1'][j]-B['y0'][j])>(B['x1'][j]-B['x0'][j])
                if not vert and not transoms: continue
                done.add(j); off=max(at+shift+.025,B['at'][j]); dd=depth*(B['at'][j]-at)/2
                a=[B['x0'][j]-(dd if vert else 0),B['x1'][j]+(dd if vert else 0),B['y0'][j]-(0 if vert else dd),B['y1'][j]+(0 if vert else dd)]
                # a bar may go on over several windows, one strip for all
                far.poly([on(point(a[0],a[2],off)),on(point(a[1],a[2],off)),on(point(a[1],a[3],off)),on(point(a[0],a[3],off))],bname[j],nrm,at=first+.3); st['strips']+=1
    if verbose: print('frames',st)
    return st

def lines(near,far,colours,least=.012,slim=.2,merge=.05,widen=0.,box=None,most=10**6,every=1,upright_=False,out=0.):
    """Front faces of thin near boxes that the far version lacks, each as one quad, those first
    of which one sees most per triangle."""
    g=near.g; t,n,q=rects(g); names=np.array([x.split()[1] for x in near.names])[near.mat[t]]
    seen=near.seen[t]+near.seen[t+1]; e1=np.linalg.norm(q[:,1]-q[:,0],axis=1); e2=np.linalg.norm(q[:,3]-q[:,0],axis=1)
    k=np.isin(names,colours)&(np.minimum(e1,e2)<slim)&(seen/2>=least)
    c=q.mean(1)
    if upright_: k&=abs(n[:,1])<.05
    if box is not None:
        b=np.array(box,float).reshape(-1,6); k&=np.any([(c>x[:3]).all(1)&(c<x[3:]).all(1) for x in b],0)
    # already there
    tf,nf,qf=rects(dict(P=far.P,N=far.N,V=far.V,mat=far.mat),far.live); have={tuple(np.round(x*20).astype(int)) for x in qf.mean(1)}
    idx=[i for i in np.flatnonzero(k) if tuple(np.round(c[i]*20).astype(int)) not in have]; idx.sort(key=lambda i:-seen[i]); idx=sorted(idx[:most],key=lambda i:t[i])[::every]
    for i in idx:
        p=q[i]+n[i]*out
        if widen:
            a=(p[1]-p[0]) if e1[i]<e2[i] else (p[3]-p[0]); a/=np.linalg.norm(a); w=widen/2
            if e1[i]<e2[i]: p[0]-=a*w;p[3]-=a*w;p[1]+=a*w;p[2]+=a*w
            else: p[0]-=a*w;p[1]-=a*w;p[3]+=a*w;p[2]+=a*w
        b0=np.round(p[0]*64)/64; p=b0+np.round((p-p[0])*64)/64
        far.poly(p,near.names[near.mat[t[i]]],n[i])
    print('lines',colours,len(idx),'of',int(np.isin(names,colours).sum()),'%.1f m2'%seen[idx].sum() if idx else ''); return len(idx)

def behind(far,gap=.022,near_=.012,most=14.):
    """Plates that lie right behind a pane, or by the width of a hair before it, go back a little:
    on the grid of the file they would cover the pane."""
    g=dict(P=far.P,N=far.N,V=far.V,mat=far.mat); glass=far.classes('glass'); G=upright(g,glass&far.live); R=upright(g,~glass&far.live); m=0
    for i in np.flatnonzero((R['x1']-R['x0'])*(R['y1']-R['y0'])<most):
        n,u=R['n'][i],R['u'][i]; k=np.flatnonzero((G['n']@n>.999)&(G['u']@u>.999)); off=R['at'][i]-G['at'][k]; k=k[np.abs(off)<near_]
        x,y=(G['x0'][k]+G['x1'][k])/2,(G['y0'][k]+G['y1'][k])/2; k=k[(x>R['x0'][i])&(x<R['x1'][i])&(y>R['y0'][i])&(y<R['y1'][i])]
        if len(k): t=R['t'][i]; far.P[t:t+2]-=n*(gap+R['at'][i]-G['at'][k].min()); m+=1
    return m

def save(far,path,grid=64):
    import bpy
    print('plates put back',behind(far))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # The site keeps the corners of far versions on a grid of 1/128 m; every second line of it packs an
    # eighth smaller and is still finer than a pixel from 40 m. Panes would stay finer in the file,
    # so they are put on it here.
    far.P=np.round(far.P*grid)/grid
    far.new=[(np.round(q*grid)/grid,n,m,o) for q,n,m,o in far.new]
    # what the grid pressed flat goes
    far.live&=flat(far.P)[1]>1e-6
    # The order of the triangles stays, the packed file is a third smaller for it. So a material
    # for each class only and the colours at the corners.
    items=[(o,0,i) for i,o in zip(np.flatnonzero(far.live),far.order[far.live])]+[(it[3],1,i) for i,it in enumerate(far.new)]; items.sort()
    co=[];ids={};tri=[];nor=[];col=[];cls=[]
    names=[n.split() for n in far.names]; kinds=[' '.join([n[0]]+n[2:]) for n in names]; colour=[lin(ink(n)) for n in far.names]
    def corner(key,p,m):
        if key not in ids: ids[key]=len(co); co.append(p); col.append(colour[m])
        return ids[key]
    for o,new,i in items:
        if new:
            q,n,m,_=far.new[i]; v=[corner((1,i,k),q[k],m) for k in range(len(q))]
            for k in range(2,len(q)): tri.append((v[0],v[k-1],v[k])); nor.append((n,n,n) if n.ndim==1 else (n[0],n[k-1],n[k])); cls.append(kinds[m])
        else:
            m=far.mat[i]; tri.append([corner((0,far.V[i,k],*far.P[i,k]),far.P[i,k],m) for k in range(3)]); nor.append(far.N[i]); cls.append(kinds[m])
    co=np.array(co);tri=np.array(tri);nor=np.array(nor).reshape(-1,3);col=np.array(col); used=sorted(set(cls))
    z=lambda a:np.c_[a[:,0],-a[:,2],a[:,1]]
    me=bpy.data.meshes.new('far'); me.vertices.add(len(co)); me.vertices.foreach_set('co',z(co).astype(np.float32).ravel())
    me.loops.add(3*len(tri)); me.loops.foreach_set('vertex_index',tri.astype(np.int32).ravel())
    me.polygons.add(len(tri)); me.polygons.foreach_set('loop_start',np.arange(0,3*len(tri),3,dtype=np.int32))
    for name in used:
        a=bpy.data.materials.new(name); a.use_nodes=True; tree=a.node_tree; b=tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=.1 if 'glass' in name else .8
        c=tree.nodes.new('ShaderNodeVertexColor'); c.layer_name='ink'; tree.links.new(c.outputs['Color'],b.inputs['Base Color'])
        me.materials.append(a)
    me.polygons.foreach_set('material_index',np.array([used.index(c) for c in cls],np.int32))
    a=me.color_attributes.new('ink','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[col,np.ones(len(col))].astype(np.float32).ravel()); me.color_attributes.active_color=a; me.color_attributes.render_color_index=0
    me.polygons.foreach_set('use_smooth',np.ones(len(tri),bool)); me.update(calc_edges=True)
    me.normals_split_custom_set(z(nor).astype(np.float32))
    ob=bpy.data.objects.new('far',me); bpy.context.scene.collection.objects.link(ob)
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',export_yup=True,export_normals=True,export_materials='EXPORT',export_texcoords=False,export_vertex_color='ACTIVE',export_all_vertex_colors=False)
    print('saved',path,len(tri),'triangles')

def start(code,base=None):
    root=os.path.dirname(HERE); glb=os.environ.get('START',os.path.join(HERE,'glb'))
    near=Mesh(os.path.join(glb,code+'-near.glb')); far=Mesh(base or os.path.join(glb,code+'-far.glb'))
    far.order=np.fromfile(os.path.join(glb,code+'-far.i32'),np.int32).astype(float) if base is None else far.order
    near.seen=np.fromfile(os.path.join(glb,code+'-seen.f32'),np.float32)
    row=[r for r in json.load(open(os.environ.get('DATA','public')+'/buildings/index.json')) if r['code']==code][0]; near.origin=np.array(row['origin'],float)
    print(code,len(near.P),'near',len(far.P),'far'); return near,far,os.path.join(root,code,code+'.glb')
