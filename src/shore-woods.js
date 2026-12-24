// The woods of the cliffs: trees in three levels and far pictures, the dark
// inside of the canopy, and what grows on the ground below. Everything that
// belongs to a place comes from the manifest (tools/shore/woods/export.py), so
// a second area can use this module with a manifest of its own.
import * as T from 'three'
import { texture } from './assets.js'
import { gpuMode } from './gpu-mode.js'
import { levels as detail } from './lod.js'
import { plantUsage } from './plant-geometry.js'

const TREES=0x32544853, CANOPY=0x31435853, FLORA=0x31464853, LIGHT=0x314c4853, WAYS=0x31574653
const TILE=128, BIN=32, STRIDE=28, PATCH=16
// Metres from the root. mesh: the last metre of each level, 0 leaves it out.
const REACH={
  desktop:{mesh:[17,46,92],caster:56,shade:235,brush:[31,41],low:[8.5,28,74],patch:75},
  phone:{mesh:[0,16,52],caster:0,shade:120,brush:[10,13],low:[0,11,25],patch:26},
}
const FAR=300, AGAIN=48
const FIRST={sun:1,gold:4,night:7}, SUN={sun:10,gold:11,night:12}, COLUMNS=39 // light bytes of a row
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v))

function check(buffer,magic) {
  const view=new DataView(buffer)
  if (view.getUint32(0,true)!==magic) throw Error('Not a file of the woods')
  return view
}
// Planar bytes back to numbers, optionally as running differences.
function reader(buffer,offset=0) {
  const data=new Uint8Array(buffer)
  let at=offset
  const take=n=>data.subarray(at,at+=n)
  return {
    bytes:take,
    words(n,signed,delta) {
      const a=take(n), b=take(n), out=signed ? new Int16Array(n) : new Uint16Array(n)
      let v=0
      for (let i=0;i<n;i++) out[i]=v=delta ? v+(a[i]|b[i]<<8) : a[i]|b[i]<<8
      return out
    },
    longs(n,delta) {
      const p=[take(n),take(n),take(n),take(n)], out=new Uint32Array(n)
      let v=0
      for (let i=0;i<n;i++) {
        const w=p[0][i]|p[1][i]<<8|p[2][i]<<16|p[3][i]<<24
        out[i]=v=delta ? v+w : w
      }
      return out
    },
  }
}
function octahedron(a,b) {
  let x=(a<<24>>24)/127, z=(b<<24>>24)/127
  const y=1-Math.abs(x)-Math.abs(z)
  if (y<0) {
    const u=x
    x=(1-Math.abs(z))*(u<0?-1:1)
    z=(1-Math.abs(u))*(z<0?-1:1)
  }
  const l=1/(Math.hypot(x,y,z)||1)
  return [x*l,y*l,z*l]
}

// One plant at one level. Leaves are stored as quads, wood as a small mesh.
// leaf = own open sky, tint, sway, 0 for wood and for leaves .5 and more: how
// high the lowest corner of the twig is.
function plantGeometry(buffer,plant,level) {
  const n=level.quads?.[1] ?? 0, [woodAt,wn,wi]=level.wood ?? [0,0,0], total=4*n+wn, H=plant.height
  const position=new Float32Array(3*total), normal=new Int8Array(4*total)
  const uv=new Uint16Array(2*total), leaf=new Uint8Array(4*total)
  const index=new (total<65536 ? Uint16Array : Uint32Array)(6*n+wi)
  if (n) {
    const r=reader(buffer,level.quads[0])
    const c=[0,1,2].map(()=>r.words(n,true,true)), oct=Array.from({length:6},()=>r.bytes(n))
    const size=r.bytes(n), width=r.bytes(n), cell=r.bytes(n), tint=r.bytes(n), flex=r.bytes(n), low=r.bytes(n), high=r.bytes(n)
    for (let i=0;i<n;i++) {
      const a=octahedron(oct[0][i],oct[1][i]), m=octahedron(oct[2][i],oct[3][i]), o=octahedron(oct[4][i],oct[5][i])
      const s=[a[1]*m[2]-a[2]*m[1],a[2]*m[0]-a[0]*m[2],a[0]*m[1]-a[1]*m[0]]
      const h=size[i]/160, w=h*width[i]/80
      const face=(m[0]*o[0]+m[1]*o[1]+m[2]*o[2])<0 ? -.40 : .40
      const k=cell[i]&15, half=cell[i]>>4&3, third=cell[i]>>6, e=.004
      const u0=half===2 ? .5 : 0, u1=half===1 ? .5 : 1
      const v0=third ? (third-1)/3 : 0, v1=third ? third/3 : 1
      for (let q=0;q<4;q++) {
        const side=q===1||q===2 ? 1 : -1, tip=q>1 ? 1 : -1, j=4*i+q
        for (let d=0;d<3;d++) {
          position[3*j+d]=c[d][i]*plant.unit+a[d]*h*tip+s[d]*w*side
          normal[4*j+d]=0
        }
        const v=[0,1,2].map(d=>o[d]*.86+m[d]*face+s[d]*side*.30+a[d]*tip*.16)
        const l=127/Math.hypot(...v)
        for (let d=0;d<3;d++) normal[4*j+d]=Math.round(v[d]*l)
        const x=side>0 ? u1-e : u0+e, y=1-(tip>0 ? v1-e : v0+e)
        uv[2*j]=Math.round((k%4+x)*.25*65535)
        uv[2*j+1]=Math.round(((k>>2)+y)*.25*65535)
        leaf[4*j]=tip>0 ? high[i] : low[i]
        leaf[4*j+1]=tint[i]
        leaf[4*j+2]=flex[i]*(tip>0 ? 1 : .45)
      }
      const j=4*i, t=6*i
      // A twig is left out whole as well, else it ends in a straight line.
      const foot=128+Math.round(127*clamp(Math.min(position[3*j+1],position[3*j+4],position[3*j+7],position[3*j+10])/H,0,1))
      for (let q=0;q<4;q++) leaf[4*(j+q)+3]=foot
      index[t]=j; index[t+1]=j+1; index[t+2]=j+2; index[t+3]=j; index[t+4]=j+2; index[t+5]=j+3
    }
  }
  if (wn) {
    const r=reader(buffer,woodAt), base=4*n
    const c=[0,1,2].map(()=>r.words(wn,true,true)), a=r.bytes(wn), b=r.bytes(wn)
    const u=r.words(wn,false,true), v=r.words(wn,false,true), sky=r.bytes(wn), reach=r.bytes(wn), f=r.words(wi,false,true)
    for (let i=0;i<wn;i++) {
      const j=base+i, o=octahedron(a[i],b[i])
      for (let d=0;d<3;d++) {
        position[3*j+d]=c[d][i]*plant.unit
        normal[4*j+d]=Math.round(o[d]*127)
      }
      uv[2*j]=u[i]; uv[2*j+1]=v[i]
      leaf[4*j]=sky[i]
      leaf[4*j+1]=reach[i] // how high the bough goes: one that ends below the cut is left out whole
      leaf[4*j+2]=Math.round(60*clamp(position[3*j+1]/H,0,1)**2)
    }
    for (let i=0;i<wi;i++) index[6*n+i]=base+f[i]
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(position,3))
  g.setAttribute('normal',new T.BufferAttribute(normal,4,true))
  g.setAttribute('uv',new T.BufferAttribute(uv,2,true))
  g.setAttribute('leaf',new T.BufferAttribute(leaf,4,true))
  g.setIndex(new T.BufferAttribute(index,1))
  return g
}

// Rows of plants in one buffer: root xyz and a number of its own; turn times
// width, height, tint; lean, 1/height of the model, form; light at three heights;
// share of the sun at three heights and the metres kept free of twigs above a way.
class Batch {
  constructor(group,geometry,material,name,{layer=0,cast=false,order=0,plain=false}={}) {
    this.plain=plain // takes no shadow from the map
    this.group=group
    this.source=geometry
    this.material=material
    this.name=name
    this.layer=layer
    this.cast=cast
    this.order=order
    this.ids=new Int32Array(0)
    this.count=0
    this.triangles=geometry.index.count/3
  }
  grow(n) {
    const size=Math.max(16,2**Math.ceil(Math.log2(n*1.2))), old=this.mesh
    const g=new T.InstancedBufferGeometry()
    for (const [key,a] of Object.entries(this.source.attributes)) g.setAttribute(key,a)
    g.setIndex(this.source.index)
    this.data=new T.InstancedInterleavedBuffer(new Float32Array(STRIDE*size),STRIDE,1)
    this.data.setUsage(plantUsage)
    ;['root','pose','more','low','mid','top','sunny'].forEach((key,k)=>
      g.setAttribute(key,new T.InterleavedBufferAttribute(this.data,4,4*k)))
    g.boundingSphere=new T.Sphere(new T.Vector3(),1e6)
    const mesh=this.mesh=new T.Mesh(g,this.material)
    mesh.name=this.name
    mesh.frustumCulled=false
    mesh.castShadow=this.cast
    mesh.receiveShadow=!this.cast && !this.plain
    mesh.renderOrder=this.order
    mesh.matrixAutoUpdate=false
    if (this.layer) mesh.layers.set(this.layer)
    if (this.material.depth) mesh.customDepthMaterial=this.material.depth
    this.group.add(mesh)
    if (old) {
      this.group.remove(old)
      old.geometry.dispose()
    }
    this.size=size
    this.ids=new Int32Array(0)
  }
  // Uploads only when other rows were chosen. write(id, array, offset).
  fill(list,write,force=false) {
    const n=list.length, {ids}=this
    let same=n===ids.length && !force
    for (let i=0;same && i<n;i++) if (ids[i]!==list[i]) same=false
    if (same) return false
    if (n && !(n<=this.size)) this.grow(n)
    this.ids=Int32Array.from(list)
    this.count=n
    if (!this.mesh) return true
    this.mesh.visible=n>0
    this.mesh.geometry.instanceCount=n
    if (!n) return true
    const array=this.data.array
    for (let i=0;i<n;i++) write(list[i],array,i*STRIDE)
    this.data.clearUpdateRanges()
    this.data.addUpdateRange(0,n*STRIDE)
    this.data.needsUpdate=true
    return true
  }
}

function writeLight(bytes,at,step,first,out,to) {
  // Bytes to light once, here: bounce squares, the sky keeps a floor.
  for (let c=0;c<3;c++) { const v=bytes[at+(first+c)*step]/255; out[to+c]=.25*v*v }
  out[to+3]=.08+.92*bytes[at]/255
}

export function createShoreWoods(scene,ctx) {
  const {manifest,mobile,load,url,renderer,state}=ctx
  const reach=REACH[mobile ? 'phone' : 'desktop']
  const group=new T.Group()
  group.name='Shore woods'+(manifest?.name ? ' '+manifest.name : '')
  let sky=FIRST[state?.light] ? state.light : 'sun', opening, ready=false, skin, resky=false
  const eye=new T.Vector3(Infinity,0,0), look=new T.Vector3(), lastLook=new T.Vector3(), cardEye=new T.Vector3(Infinity,0,0), farEye=new T.Vector3(Infinity,0,0)
  // Squares of trees beyond FAR metres, filled again only after a longer walk.
  let beyond=new Set()
  let lens=0, tuned
  // ---- trees
  let n=0, x, y, z, h, r, form, turn, tint, leanX, leanZ, clear, light
  const bins=new Map()
  let forms, cells, near=[], casters=[], cards, farCards, sunCards
  // ---- the ground below
  let low=[], grids=[], kinds
  const patches=new Map(), rows={x:[],y:[],z:[],plant:[],scale:[],turn:[],tint:[],tone:[],gx:[],gz:[],light:[]}
  let spare=[]

  function readTrees(buffer) {
    const view=check(buffer,TREES), m=view.getUint32(4,true), tiles=view.getUint32(8,true), base=n
    const r_=reader(buffer,16+12*tiles)
    const ux=r_.words(m), uz=r_.words(m), uy=r_.words(m,true,true), hh=r_.bytes(m), rr=r_.bytes(m), ff=r_.bytes(m), tt=r_.bytes(m), cc=r_.bytes(m), ll=r_.bytes(m), free=r_.bytes(m), li=r_.bytes(COLUMNS*m)
    const more=(a,T_)=>{ const b=new T_(n+m); if (a) b.set(a); return b }
    x=more(x,Float32Array); y=more(y,Float32Array); z=more(z,Float32Array); h=more(h,Float32Array); r=more(r,Float32Array)
    form=more(form,Uint8Array); turn=more(turn,Uint8Array); tint=more(tint,Uint8Array); clear=more(clear,Uint8Array); leanX=more(leanX,Float32Array); leanZ=more(leanZ,Float32Array)
    const all=new Uint8Array(COLUMNS*(n+m))
    if (light) all.set(light)
    light=all
    for (let t=0;t<tiles;t++) {
      const at=16+12*t, i=view.getInt16(at,true)*TILE, j=view.getInt16(at+2,true)*TILE, from=view.getUint32(at+4,true)
      for (let a=from,end=from+view.getUint32(at+8,true);a<end;a++) {
        const k=base+a, lean=(ll[a]>>4)/15*.45, way=(ll[a]&15)/16*2*Math.PI
        x[k]=i+ux[a]*.002; z[k]=j+uz[a]*.002; y[k]=uy[a]*.005
        h[k]=hh[a]*.25; r[k]=rr[a]*.1; form[k]=ff[a]; turn[k]=tt[a]; tint[k]=cc[a]; clear[k]=free[a]
        leanX[k]=Math.cos(way)*lean; leanZ[k]=Math.sin(way)*lean
        // light: heights low, middle, top; each sky, day, evening, night, share of the sun at the three times
        for (let c=0;c<13;c++) for (let q=0;q<3;q++) light[COLUMNS*k+13*q+c]=li[(3*c+q)*m+a]
        const key=Math.floor(x[k]/BIN)*4096+Math.floor(z[k]/BIN)
        if (!bins.has(key)) bins.set(key,[])
        bins.get(key).push(k)
      }
    }
    n+=m
  }
  function writeTree(k,out,at) {
    const f=forms[form[k]], a=turn[k]/256*2*Math.PI, sx=r[k]/f.radius, sy=h[k]/f.height
    out[at]=x[k]; out[at+1]=y[k]; out[at+2]=z[k]; out[at+3]=(k*.61803399)%1
    out[at+4]=Math.cos(a)*sx; out[at+5]=Math.sin(a)*sx; out[at+6]=sy; out[at+7]=tint[k]/255
    out[at+8]=leanX[k]; out[at+9]=leanZ[k]; out[at+10]=1/f.height; out[at+11]=form[k]
    const first=FIRST[sky]
    for (let q=0;q<3;q++) {
      writeLight(light,COLUMNS*k+13*q,1,first,out,at+12+4*q)
      out[at+24+q]=light[COLUMNS*k+13*q+SUN[sky]]/255
    }
    out[at+27]=clear[k]*.1
  }

  function readCanopy(buffer) {
    const view=check(buffer,CANOPY), m=view.getUint32(4,true), count=view.getUint32(8,true)
    const [x0,z0,step,unit]=[16,20,24,28].map(at=>view.getFloat32(at,true)), r_=reader(buffer,32)
    const u=r_.words(m,false,true), v=r_.words(m,false,true), w=r_.words(m,true,true), shade=r_.bytes(m), f=r_.longs(count,true)
    const position=new Float32Array(3*m)
    for (let i=0;i<m;i++) { position[3*i]=x0+u[i]*step; position[3*i+1]=w[i]*unit; position[3*i+2]=z0+v[i]*step }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.BufferAttribute(position,3))
    g.setAttribute('shade',new T.BufferAttribute(Float32Array.from(shade,v=>v/255),1))
    g.setIndex(new T.BufferAttribute(m<65536 ? Uint16Array.from(f) : f,1))
    g.computeVertexNormals()
    const mesh=new T.Mesh(g,skin.canopy)
    mesh.name='Shore woods canopy'
    mesh.matrixAutoUpdate=false
    mesh.renderOrder=1
    group.add(mesh)
  }

  // The middle of every trail and stair with half its width, about a metre from
  // point to point, in squares of 4 m: plants stand up to the edge, none in the way.
  function readWays(buffer) {
    const v=check(buffer,WAYS), m=v.getUint32(4,true), x0=v.getFloat32(8,true), z0=v.getFloat32(12,true), unit=v.getFloat32(16,true), r_=reader(buffer,20)
    const a=r_.words(m,false,true), b=r_.words(m,false,true), half=r_.bytes(m), at=new Map()
    for (let i=0;i<m;i++) {
      const p=[x0+a[i]*unit,z0+b[i]*unit,half[i]*.02], i0=Math.floor(p[0]/4), j0=Math.floor(p[1]/4)
      for (let di=-1;di<2;di++) for (let dj=-1;dj<2;dj++) {
        const key=(i0+di)*8192+j0+dj
        if (!at.has(key)) at.set(key,[])
        at.get(key).push(p)
      }
    }
    // Metres from the edge of the nearest way, 9 where none is near.
    return (x,z)=>{
      let best=9
      for (const p of at.get(Math.floor(x/4)*8192+Math.floor(z/4)) ?? []) best=Math.min(best,Math.hypot(x-p[0],z-p[1])-p[2])
      return best
    }
  }
  function readGrid(buffer,lightBuffer,ways) {
    const v=check(buffer,FLORA), l=check(lightBuffer,LIGHT)
    grids.push({w:v.getUint32(4,true),h:v.getUint32(8,true),x0:v.getFloat32(16,true),z0:v.getFloat32(20,true),step:v.getFloat32(24,true),
      ways:ways && readWays(ways),kind:new Uint8Array(buffer,32),lw:l.getUint32(4,true),lh:l.getUint32(8,true),lstep:l.getFloat32(24,true),light:new Uint8Array(lightBuffer,32)})
  }

  async function map(files,colour,priority=0) {
    const file=mobile ? files[1] : files[0], t=await texture(await url(file),priority,true)
    t.flipY=false
    t.colorSpace=colour ? T.SRGBColorSpace : T.NoColorSpace
    t.anisotropy=Math.min(mobile ? 2 : 4,renderer.capabilities.getMaxAnisotropy())
    t.needsUpdate=true
    return t
  }

  async function open() {
    const {models,textures}=manifest, mats=import(gpuMode ? './gpu-shore-woods.js' : './shore-woods-gl.js')
    const [library,leaves,pictures,normals,make,...files]=await Promise.all([
      load(models.file,0),map(textures.leaves,true),map(textures.cards,true),map(textures.normals,false),mats,
      ...manifest.trees.map(f=>load(f,0))])
    const later=Promise.all([...manifest.canopies.map(f=>load(f,1)),...manifest.flora.flatMap(f=>[load(f.grid,1),load(f.light,1),f.ways ? load(f.ways,1) : null])])
    const byName=new Map(models.plants.map(p=>[p.name,p]))
    // Atlas places of the far pictures, four sides a form.
    const wide=pictures.image.width, tall=pictures.image.height, full=2048/wide
    cells=[]
    forms=manifest.forms.map(name=>{
      const plant=byName.get(name), c=models.cards[name]
      for (let k=0;k<4;k++) {
        const [a,b,w,q]=c.cells[k%c.cells.length]
        cells.push(new T.Vector4(a/2048,b/1024,w/2048,q/1024))
      }
      return {name,plant,sides:c.cells.length,height:plant?.height ?? 1.6,radius:plant?.radius ?? 2.6,half:c.half,low:c.low,top:c.top}
    })
    const spans=forms.map(f=>new T.Vector4(f.half,f.low,f.top,f.sides))
    const sun=scene.children.find(o=>o.isSunLight) ?? scene.children.find(o=>o.isDirectionalLight)
    skin=make.woodsSkins({leaves,pictures,normals,cells,spans,sun,state,mobile,nightRange:manifest.nightRange ?? 1,size:[wide*full,tall*full]})
    for (const f of files) readTrees(f)
    // Depth cameras look at layer 1 as well: whole trees for the shadow only.
    if (sun?.shadow) for (const c of [sun.shadow.camera,sun.shadow.getCamera?.(0),sun.shadow.getCamera?.(1)]) if (c?.layers.mask) c.layers.enable(1)
    forms.forEach((f,i)=>{
      if (!f.plant) return
      const g=f.plant.levels.map((l,k)=>!mobile||k ? plantGeometry(library,f.plant,l) : null)
      near[i]=g.map((g_,k)=>g_ && new Batch(group,g_,skin.plant(k),'Shore tree '+f.name+' '+k))
      if (reach.caster) casters[i]=new Batch(group,g[2],skin.caster,'Shore tree '+f.name+' • sun',{layer:1,cast:true})
    })
    const quad=new T.BufferGeometry()
    quad.setAttribute('position',new T.BufferAttribute(new Float32Array([-1,0,0, 1,0,0, 1,1,0, -1,1,0]),3))
    quad.setAttribute('normal',new T.BufferAttribute(new Int8Array([0,0,127,0, 0,0,127,0, 0,0,127,0, 0,0,127,0]),4,true))
    quad.setAttribute('uv',new T.BufferAttribute(new Float32Array([0,1, 1,1, 1,0, 0,0]),2))
    quad.setIndex([0,1,2,0,2,3])
    // On a phone the pictures stand close and cut each other along straight
    // lines in the shadow map: they take the traced share of the sun instead.
    cards=new Batch(group,quad,skin.card,'Shore trees • distance',{plain:mobile})
    farCards=new Batch(group,quad,skin.card,'Shore trees • far distance',{plain:mobile})
    sunCards=new Batch(group,quad,skin.sunCard,'Shore trees • sun',{layer:1,cast:true})
    kinds=new Map()
    models.plants.filter(p=>p.set==='low').forEach((p,i)=>{
      const g=p.levels.map((l,k)=>reach.low[k] && l.triangles ? plantGeometry(library,p,l) : null)
      low[i]={plant:p,batches:g.map((g_,k)=>g_ && new Batch(group,g_,skin.low(k),'Shore plant '+p.name+' '+k))}
      p.slot=i
    })
    for (const [kind,list] of Object.entries(manifest.kinds)) kinds.set(Number(kind),list.map(([name,...rest])=>[byName.get(name).slot,...rest]))
    if (!gpuMode) for (const m of new Set([0,1,2].map(skin.plant).concat([0,1,2].map(skin.low),skin.caster,skin.card,skin.sunCard,skin.canopy))) {
      // The old renderer lights every material it finds in the scene.
      const carrier=new T.Mesh(new T.BufferGeometry(),m)
      carrier.visible=false
      group.add(carrier)
    }
    scene.add(group)
    ready=true
    later.then(all=>{
      const c=manifest.canopies.length
      all.slice(0,c).forEach(readCanopy)
      for (let k=c;k<all.length;k+=3) readGrid(all[k],all[k+1],all[k+2])
      tuned=null
    }).catch(error=>console.warn('The woods go on without their ground',error))
  }

  // ---- what grows on 16 m of ground, always the same from the same seed
  function seed(a,b) {
    let s=Math.imul(a,374761393)^Math.imul(b,668265263)
    return ()=>{
      s=Math.imul(s^s>>>15,2246822519)
      s=Math.imul(s^s>>>13,3266489917)
      s^=s>>>16
      return (s>>>0)/4294967296
    }
  }
  function patch(px,pz) {
    const list=[]
    for (const g of grids) {
      const i0=Math.round((px-g.x0)/g.step), j0=Math.round((pz-g.z0)/g.step), m=PATCH/g.step
      for (let j=Math.max(0,j0);j<Math.min(g.h,j0+m);j++) for (let i=Math.max(0,i0);i<Math.min(g.w,i0+m);i++) {
        const what=kinds.get(g.kind[j*g.w+i])
        if (!what) continue
        const next=seed(i+Math.round(g.x0),j+Math.round(g.z0))
        // A steep square metre of the map is more than one of the bank.
        const mx=g.x0+(i+.5)*g.step, mz=g.z0+(j+.5)*g.step, my=ctx.height(mx,mz), more=Math.min(3,Math.hypot(1,ctx.height(mx+1,mz)-my,ctx.height(mx,mz+1)-my)) || 1
        // lie: a fallen trunk. tone: colour of the plant, below 0 greener than its picture, 2 dead leaves, 3 dry stalks, 4 straw.
        for (const [plant,many,small,big,lie,tone] of what) {
          for (let c=Math.floor(many*more*(mobile ? .7 : 1)+next());c>0;c--) {
            const u=g.x0+(i+next())*g.step, v=g.z0+(j+next())*g.step, t=next()
            let size=small+(big-small)*next(), a=next()
            // Leaves hang a hand's breadth over the edge of a path, the root stays off it.
            if (g.ways) {
              const room=g.ways(u,v), radius=low[plant].plant.radius
              if (room<(lie ? .9 : .10)) continue
              if (!lie) size=Math.min(size,(room+.42)/(.78*radius))
              if (size<small*.55) continue
            }
            const ground=ctx.height(u,v)
            if (!Number.isFinite(ground)) continue
            // Low plants spread along the slope, a fallen trunk comes to rest across it.
            const gx=clamp((ctx.height(u+.7,v)-ground)/.7,-1.3,1.3) || 0, gz=clamp((ctx.height(u,v+.7)-ground)/.7,-1.3,1.3) || 0
            if (lie) {
              if (gx*gx+gz*gz>.01) a=Math.atan2(-gx,-gz)/(2*Math.PI)
            }
            // On a steep bank a plant stands up and does not lie on it like a paper on a wall.
            const steep=Math.hypot(gx,gz), flat=lie ? 1 : 1-.55*clamp((steep-.35)/.6,0,1)
            const id=spare.length ? spare.pop() : rows.x.length
            rows.x[id]=u; rows.y[id]=ground-.05*size; rows.z[id]=v; rows.plant[id]=plant; rows.scale[id]=size; rows.turn[id]=a*2*Math.PI; rows.tint[id]=t; rows.tone[id]=tone; rows.gx[id]=gx*flat; rows.gz[id]=gz*flat
            const lx=clamp((u-g.x0)/g.lstep-.5,0,g.lw-1.001), lz=clamp((v-g.z0)/g.lstep-.5,0,g.lh-1.001), li=Math.floor(lx), lj=Math.floor(lz), fx=lx-li, fz=lz-lj, k=lj*g.lw+li, page=g.lw*g.lh
            const bytes=rows.light[id] ??= new Uint8Array(10)
            for (let b=0;b<10;b++) { const p=b*page+k; bytes[b]=(g.light[p]*(1-fx)+g.light[p+1]*fx)*(1-fz)+(g.light[p+g.lw]*(1-fx)+g.light[p+g.lw+1]*fx)*fz }
            list.push(id)
          }
        }
      }
    }
    return list
  }
  function writeLow(id,out,at) {
    const p=low[rows.plant[id]].plant, s=rows.scale[id], a=rows.turn[id], t=rows.tint[id]
    out[at]=rows.x[id]; out[at+1]=rows.y[id]; out[at+2]=rows.z[id]; out[at+3]=t
    out[at+4]=Math.cos(a)*s; out[at+5]=Math.sin(a)*s; out[at+6]=s*(.88+.24*t); out[at+7]=(rows.tone[id] ?? .32)+.36*((t*7.31)%1)
    out[at+8]=.12*Math.cos(t*40); out[at+9]=.12*Math.sin(t*40); out[at+10]=1/p.height; out[at+11]=0
    for (let q=0;q<3;q++) {
      writeLight(rows.light[id],0,1,FIRST[sky],out,at+12+4*q)
    }
    out[at+24]=rows.gx[id]; out[at+25]=rows.gz[id]; out[at+26]=0; out[at+27]=0
  }

  // ---- what to draw from here
  function choose(camera,distant,force) {
    const e=camera.position
    camera.getWorldDirection(look)
    look.y=0
    look.normalize()
    const p0=camera.projectionMatrix.elements[0], scale=!mobile && detail ? clamp(detail.tree/52,.62,1.5) : 1
    const key=[distant,scale,grids.length].join()
    const moved=(e.x-eye.x)**2+(e.z-eye.z)**2>1.44
    if (!force && !moved && tuned===key && lens===p0 && lastLook.dot(look)>.9965) return false
    const jump=tuned!==key || force
    tuned=key; lens=p0; lastLook.copy(look)
    if (moved) eye.copy(e)
    const mesh=reach.mesh.map(v=>v*scale), far=mobile ? 760 : distant ? 1600 : 1100
    skin.reach(mesh,reach.brush,reach.low,far)
    const sin=1/Math.hypot(1,p0), cos=p0*sin
    const edge=(dx,dz)=>Math.abs(dx*look.z-dz*look.x)*cos-(dx*look.x+dz*look.z)*sin
    const picks=forms.map(()=>[[],[],[]]), dark=forms.map(()=>[]), sunny=[], M=1.6
    const limit=Math.max(mesh[2]*1.06+M,reach.shade)
    const b0=Math.floor((e.x-limit)/BIN), b1=Math.floor((e.x+limit)/BIN), c0=Math.floor((e.z-limit)/BIN), c1=Math.floor((e.z+limit)/BIN)
    for (let b=b0;b<=b1;b++) for (let c=c0;c<=c1;c++) {
      const bin=bins.get(b*4096+c)
      if (!bin) continue
      for (const k of bin) {
        const dx=x[k]-e.x, dz=z[k]-e.z, d=Math.hypot(dx,dz), f=form[k], side=edge(dx,dz)-r[k]
        if (near[f] && d<mesh[2]*1.06+M && (d<15 || side<2+.15*d)) {
          const [a0,a1]=mesh
          if (a0 && d<a0*1.03+M) picks[f][0].push(k)
          if (d<a1*1.03+M && d>a0*.96-M) picks[f][1].push(k)
          if (d>a1*.90-M) picks[f][2].push(k)
        }
        if (casters[f] && d<reach.caster) { if (d<34 || side<16) dark[f].push(k) }
        else if (d<reach.shade && (d<70 || side<34)) sunny.push(k)
      }
    }
    let cast=false
    forms.forEach((_,f)=>{
      near[f]?.forEach((batch,k)=>batch?.fill(picks[f][k],writeTree,force))
      if (casters[f]?.fill(dark[f],writeTree,force)) cast=true
    })
    sunCards.fill(sunny,writeTree,force)
    if (jump || (e.x-cardEye.x)**2+(e.z-cardEye.z)**2>36) {
      cardEye.copy(e)
      const again=jump || (e.x-farEye.x)**2+(e.z-farEye.z)**2>AGAIN**2
      if (again) { farEye.copy(e); beyond=new Set() }
      // Nearest squares first, so that the wood in front hides what is behind.
      const order=[]
      for (const [q,bin] of bins) {
        const i=Math.round(q/4096), j=q-i*4096, d=Math.hypot((i+.5)*BIN-e.x,(j+.5)*BIN-e.z)
        if (again && d>FAR+AGAIN) beyond.add(q)
        if (d<far+BIN) order.push([d,bin,beyond.has(q)])
      }
      order.sort((a,b)=>a[0]-b[0])
      const list=[], rest=[], brush=reach.brush[0]-7.5, first=mesh[2]*.90-7.5
      for (const [d,bin,behind] of order) if (behind) again && rest.push(...bin)
      else for (const k of bin) {
        const from=near[form[k]] ? first : brush
        if (d>from+BIN || Math.hypot(x[k]-e.x,z[k]-e.z)>from) list.push(k)
      }
      cards.fill(list,writeTree,force)
      if (again) farCards.fill(rest,writeTree,force)
    }
    ground(e,edge,force)
    return cast
  }
  // The ground of a tile gets finer when one comes near: what stood on the
  // coarse one has to be planted again.
  const feet=(a,b)=>[[3,3],[13,5],[8,8],[4,12],[12,13]].map(([u,v])=>ctx.height(a*PATCH+u,b*PATCH+v) ?? -99)
  let felt=0
  function settle(now) {
    if (now-felt<400) return
    felt=now
    for (const [key,square] of patches) {
      const a=Math.round(key/4096), b=key-a*4096
      if (!square.old && feet(a,b).some((y,i)=>Math.abs(y-square.feet[i])>.04)) {
        square.old=true
        tuned=null
      }
    }
  }
  function ground(e,edge,force) {
    if (!grids.length) return
    const reachable=reach.patch, a0=Math.floor((e.x-reachable)/PATCH), a1=Math.floor((e.x+reachable)/PATCH), b0=Math.floor((e.z-reachable)/PATCH), b1=Math.floor((e.z+reachable)/PATCH)
    const picks=low.map(()=>[[],[],[]]), [l0,l1,l2]=reach.low, squares=[], began=performance.now()
    for (let a=a0;a<=a1;a++) for (let b=b0;b<=b1;b++) {
      const cx=(a+.5)*PATCH-e.x, cz=(b+.5)*PATCH-e.z, d=Math.hypot(cx,cz)
      if (d<reachable+12) squares.push([d,a,b,cx,cz])
    }
    // The nearest first, and a few milliseconds of planting at a time.
    squares.sort((p,q)=>p[0]-q[0])
    for (const [d,a,b,cx,cz] of squares) {
      const key=a*4096+b
      let square=patches.get(key)
      if (!square || square.old) {
        if (d>14 && performance.now()-began>4) tuned=null
        else {
          if (square) spare.push(...square.list)
          patches.set(key,square={list:patch(a*PATCH,b*PATCH),feet:feet(a,b),old:false})
        }
      }
      if (!square || d>14 && edge(cx,cz)>14+.15*d) continue
      for (const id of square.list) {
        const dx=rows.x[id]-e.x, dz=rows.z[id]-e.z, q=Math.hypot(dx,dz)
        if (q>l2+1.3 || (q>4 && edge(dx,dz)>1.6+.15*q)) continue
        const p=picks[rows.plant[id]]
        if (l0 && q<l0*1.06+1.3) p[0].push(id)
        if (q>l0*.82-1.3 && q<l1*1.05+1.3) p[1].push(id)
        if (q>l1*.86-1.3) p[2].push(id)
      }
    }
    if (patches.size>170) for (const [key,{list}] of patches) {
      const a=Math.round(key/4096), b=key-a*4096
      if (Math.hypot((a+.5)*PATCH-e.x,(b+.5)*PATCH-e.z)>reachable+48) { spare.push(...list); patches.delete(key) }
    }
    low.forEach((p,i)=>p.batches.forEach((batch,k)=>batch?.fill(picks[i][k],writeLow,force)))
  }

  return {
    group,
    async update() {
      if (!manifest) return
      opening??=open().catch(error=>{ opening=null; throw error })
      await opening
    },
    stream(camera,distant) {
      if (!ready) return false
      skin.tick?.(performance.now()*.001)
      settle(performance.now())
      const force=resky
      resky=false
      return choose(camera,distant,force)
    },
    setSky(key) {
      if (!FIRST[key] || key===sky) return
      sky=key
      resky=true
    },
    // For tests: what is drawn now.
    count() {
      const all=[...near.flat(),...low.flatMap(p=>p.batches),cards,farCards].filter(b=>b?.count), dark=[...casters,sunCards].filter(b=>b?.count)
      const sum=list=>list.reduce((s,b)=>s+b.count*b.triangles,0)
      return {rows:n,draws:all.length+1,triangles:sum(all),shadowDraws:dark.length,shadowTriangles:sum(dark),cards:cards?.count+farCards?.count,sunCards:sunCards?.count,plants:rows.x.length-spare.length,
        batches:all.map(b=>[b.name,b.count,Math.round(b.count*b.triangles)])}
    },
  }
}
