// The trees of the cliffs and of the outer map: three levels and far pictures,
// the dark inside of the canopy, and what grows on the ground below. Everything
// that belongs to a place comes from its manifest (tools/shore/woods/export.py,
// tools/outer/woods/files.py). All places of a scene are one forest: they share
// models, pictures and batches, so a second place costs no second set of draws.
import * as T from 'three'
import { json, texture, unpack } from './assets.js'
import { outerIndex, outerLoad, outerOn, outerUrl } from './outer-files.js'
import { clearings } from './outer-clear.js'
import { crowded } from './nitobe-area.js'
import { shoreIndex, shoreOn } from './shore-files.js'
import { fast } from './fast.js'
import { levels as detail } from './lod.js'
import { plantUsage } from './plant-geometry.js'
import { offer, standIn } from './kinds.js'
import { sameLens, stays } from './film-shelf.js'
import { HUES, STANDIN, pool, pooled } from './wood-pool.js'
import { rowOf } from './season.js'

const TREES=0x32544853, CANOPY=0x31435853, FLORA=0x31464853, LIGHT=0x314c4853, EDGE=0x31454853, WAYS=0x31574653
const TILE=128, BIN=32, STRIDE=28, PATCH=16
// Seven fours of numbers make a row of a batch.
const ROW=['root','pose','more','low','mid','top','sunny']
// Metres from the root. mesh: the last metre of each level, 0 leaves it out.
const REACH={
  desktop:{mesh:[17,46,92],caster:56,shade:235,brush:[31,41],low:[8.5,28,74],patch:75},
  phone:{mesh:[0,16,52],caster:0,shade:120,brush:[10,13],low:[0,11,25],patch:26},
}
const FAR=300, AGAIN=48, INNER=170
// Up to here stand the trees of the campus themselves, beyond it their pictures (wood-pool.js).
// 113 and not more: there the trees are in the form the pictures were taken of (wood-pool.js, SOONER).
if (pooled) REACH.desktop.mesh[2]=+(new URLSearchParams(location.search).get('woodreach')||113)
const PARK='park '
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
// leaf = own open sky, tint, sway, 0 for wood (.16 for a bough that may be cut) and for leaves .5 and more: how
// high the lowest corner of the twig is.
// loose: steps between the numbers of twigs that hang in the air; they get no size.
function plantGeometry(buffer,plant,level,loose) {
  const n=level.quads?.[1] ?? 0, [woodAt,wn,wi]=level.wood ?? [0,0,0], total=4*n+wn, H=plant.height
  const position=new Float32Array(3*total), normal=new Int8Array(4*total)
  const uv=new Uint16Array(2*total), leaf=new Uint8Array(4*total)
  const index=new (total<65536 ? Uint16Array : Uint32Array)(6*n+wi)
  if (n) {
    const r=reader(buffer,level.quads[0])
    const c=[0,1,2].map(()=>r.words(n,true,true)), oct=Array.from({length:6},()=>r.bytes(n))
    const size=r.bytes(n), width=r.bytes(n), cell=r.bytes(n), tint=r.bytes(n), flex=r.bytes(n), low=r.bytes(n), high=r.bytes(n), none=new Set()
    loose?.reduce((a,b)=>{ none.add(a+b); return a+b },0)
    for (let i=0;i<n;i++) {
      const a=octahedron(oct[0][i],oct[1][i]), m=octahedron(oct[2][i],oct[3][i]), o=octahedron(oct[4][i],oct[5][i])
      const s=[a[1]*m[2]-a[2]*m[1],a[2]*m[0]-a[0]*m[2],a[0]*m[1]-a[1]*m[0]]
      const h=none.has(i) ? 0 : size[i]/160, w=h*width[i]/80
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
    // Boughs of the conifers get a mark in the last number: on a lone tree they end where their twigs were cut, not as bare rods.
    if (loose && /^(cedar|fir|spruce|column)/.test(plant.name)) for (let i=0,first=0,end=-1;i<=wi;i+=3) {
      const from=i<wi ? Math.min(f[i],f[i+1],f[i+2]) : wn
      if (from>end) {
        let low=Infinity
        for (let k=first;k<from;k++) low=Math.min(low,position[3*(base+k)+1])
        if (low>.02*H) for (let k=first;k<from;k++) leaf[4*(base+k)+3]=40
        first=from
      }
      if (i<wi) end=Math.max(end,f[i],f[i+1],f[i+2])
    }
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
    ROW.forEach((key,k)=>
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

// The library is that of the beaches, also where only the outer map is shown.
let raw
const plain=()=>raw??=json('./shore/index.json').catch(error=>{ raw=null; throw error })
async function library() {
  const [shore,outer]=await Promise.all([shoreOn ? shoreIndex() : plain(),outerIndex().catch(()=>null)])
  const url=async file=>{
    if (!shore.files[file]) throw Error('Not in the shore index: '+file)
    return './shore/'+file+'?v='+shore.files[file][1]
  }
  // The far pictures of the campus trees, taken by wood-shots.js.
  const ours=pooled ? await fetch('./nest/woods.json').then(a=>{ if (!a.ok) throw Error('woods.json '+a.status);return a.json() }) : null
  return {ours,shore:{manifest:shore.woods,url,load:async(file,priority)=>unpack(await url(file),priority)},
    outer:outer?.woods && {manifest:outer.woods,url:outerUrl,load:outerLoad}}
}

const sunOf=scene=>scene.children.find(o=>o.isSunLight) ?? scene.children.find(o=>o.isDirectionalLight)
// What the forest is made of, from the two manifests: its forms, its sorts, and
// the numbers of all sorts for the shaders.
function census(lib,mobile) {
  const {manifest}=lib.shore, outer=lib.outer?.manifest, {models}=manifest
  const byName=new Map(models.plants.map(p=>[p.name,p])), forms=[], sorts=[]
  const add=(name,plant,card)=>forms.push({name,height:plant?.height ?? 1.6,radius:plant?.radius ?? 2.6,card})-1
  for (const name of manifest.forms) sorts.push({name,form:add(name,byName.get(name)),card:models.cards[name],atlas:0})
  const heap=sorts.pop()
  if (outer) for (const p of outer.models.plants) add(p.name,p)
  for (const k of outer?.kindsOfTree ?? []) if (k.leaf) {
    // The new pictures stay away from a phone: a tree of the beaches in its colour stands for it.
    const form=forms.findIndex(f=>f.name===k.form), of=outer.models.plants.find(p=>p.name===k.form)
    if (mobile) {
      const other=byName.get(k.phone), c=models.cards[k.phone], sx=of.radius/other.radius, sy=of.height/other.height
      sorts.push({...k,form,atlas:0,tone:k.phoneTone,card:{...c,half:c.half*sx,low:c.low*sy,top:c.top*sy}})
    } else sorts.push({...k,form,atlas:1,card:outer.models.cards[k.picture]})
  }
  // The trees of the beaches as they stand in the park: same shape, own colour.
  for (const [name,leaf] of Object.entries(outer?.tones ?? {}))
    sorts.push({name:PARK+name,form:forms.findIndex(f=>f.name===name),leaf:[...leaf,.5],tone:leaf,card:models.cards[name],atlas:0})
  // A tree of the campus in the place of each, one row for every kind and colour that may stand there.
  const made=new Map()
  if (lib.ours) for (const sort of [...sorts]) {
    const rule=STANDIN[sort.name.replace(PARK,'')]
    if (!rule) continue
    const tint=typeof rule.at(-1)[0]==='number' && rule.at(-1).length===3 ? rule.at(-1) : [1,1,1]
    sort.as=rule.filter(q=>Array.isArray(q[1])).map(([to,kinds])=>[to,kinds.map(kind=>{
      const key=kind+tint
      if (!made.has(key)) {
        const o=lib.ours[kind]
        made.set(key,sorts.push({name:kind,formula:kind,tint,thick:o.trunk,cut:!/^f/.test(kind),form:forms.push({name:kind,height:o.height,radius:o.radius,formula:true})-1,
          tone:[...tint.map((v,i)=>v*(MEETS[kind] ?? MEETS.all)[i]),(MEETS[kind] ?? MEETS.all)[3]],card:o,atlas:2})-1)
      }
      return made.get(key)
    })])
    sort.hues=HUES[sort.name]?.map(([share,tint,full])=>[share,sort.as.map(([to,kinds])=>[to,kinds.map(one=>{
      const of=sorts[one], key=of.formula+tint
      if (!made.has(key)) made.set(key,sorts.push({...of,tint,full,tone:of.tone.map((v,i)=>i<3 ? v*tint[i] : v)})-1)
      return made.get(key)
    })])])
  }
  // The brush of manifest.more has the shape and picture of one of the trees and a green of its own.
  if (lib.ours) for (const {name,of,leaf} of manifest.more?.forms ?? []) if (of) {
    const like=sorts.find(s=>s.name===of)
    sorts.push({...like,name,leaf:[...leaf,0],tone:leaf})
  }
  sorts.push(heap)
  // Many sorts share a picture. A phone has room for few numbers in a shader.
  const cards=[...new Set(sorts.map(s=>s.card.cells))]
  return {byName,forms,sorts,looks:{cells:cards.flatMap(sides),spans:sorts.map(({card:c})=>new T.Vector4(c.half,c.low,c.top,c.cells.length+8*cards.indexOf(c.cells))),
    leafTones:sorts.map(s=>color(s.leaf)),barkTones:sorts.map(s=>color(s.bark)),seasonRows:sorts.map(s=>s.formula ? rowOf(s.formula) : 0),cardTones:sorts.map(s=>color(s.tone)),
    lowTone:outer?.lowTone,nightRange:manifest.nightRange ?? 1}}
}
// Colours of the far pictures, so that they meet the trees; measured side by side at the change (thin/woodmeet.mjs).
// The fourth number: how much more light of the sky.
const MEETS={all:[.93,.93,.93,2.8],
  dfir_a:[.92,.95,1,1.45],dfir_b:[.92,.95,1,1.5],dfir_c:[.95,.95,1,1.45],spruce_a:[.9,.92,.92,1.4],tsuga_a:[1,1.03,1.05,1.37],thuja_a:[.97,.97,1.02,1.65],thuja_b:[.97,.97,1.02,1.65],thuja_c:[.97,.97,1.02,1.65],column_a:[.97,.97,1.02,1.65],
  falder_a:[1.05,1.05,1.03,3.1],falder_b:[1.05,1.05,1.03,3.1],fash_b:[.92,.94,.94,3.1],fbirch_a:[1.05,1.05,1.05,3.3],fbvine_a:[.88,.90,.86,3],fnorway_a:[.88,.91,.95,3],fnorway_b:[.88,.91,.95,3],fbmaple_a:[.87,.87,.91,2.7],fbmaple_b:[.87,.87,.91,2.7]}
// The same green as in gpu-shore-woods.js, for the trees at hand.
const mixed=(a,b,t)=>a+(b-a)*t
const greenOf=(w,tint)=>{ const q=w*3.7%1, v=mixed(.84,1.13,tint);return [[.94,1.06],[1,1.01],[1.07,.94]].map(([a,b])=>(mixed(a,b,q)*v)**2.2) }
// Four sides of a far picture in the 2048 x 1024 of its sheet.
const sides=cells=>[0,1,2,3].map(k=>{
  const [a,b,w,q]=cells[k%cells.length]
  return new T.Vector4(a/2048,b/1024,w/2048,q/1024)
})
// The last number marks lone trees of streets and gardens, half of it those of the park.
const color=v=>new T.Vector4(...(v ?? [1,1,1]).slice(0,3),v ? v[3] ?? 1 : 0)

// With ?fast=1: how the forest looks, from its manifests alone, see kinds.js.
// Its files may never be needed on this visit.
export function offerForest(scene,{mobile,state}) {
  const picture=colour=>{
    const t=new T.Texture()
    t.flipY=false
    if (colour) t.colorSpace=T.SRGBColorSpace
    return t
  }
  let made
  async function make() {
    const lib=await library(), {looks}=census(lib,mobile), reach=REACH[mobile ? 'phone' : 'desktop']
    const {woodsSkins}=await import('./gpu-shore-woods.js')
    const skin=woodsSkins({...looks,leaves:picture(true),sun:sunOf(scene),state,mobile,sheet:2048})
    const plant={position:'f32x3',normal:'i8x4n',uv:'u16x2n',leaf:'u8x4n'}, quad={position:'f32x3',normal:'i8x4n',uv:'f32x2'}
    const list=[0,1,2].filter(k=>!mobile || k).map(k=>standIn('Tree '+k,skin.plant(k),plant,{row:ROW}))
    for (const k of [0,1,2]) if (reach.low[k]) list.push(standIn('Low plant '+k,skin.low(k),plant,{row:ROW}))
    if (reach.caster) list.push(standIn('Tree • sun',skin.caster,plant,{row:ROW,casts:true,receives:false,layer:1}))
    // The second sheet is that of the street trees, for computers alone.
    for (let k=0;k<(mobile || !lib.outer ? 1 : 2)+(lib.ours ? 1 : 0);k++) {
      const {card,sunCard}=skin.cards({pictures:picture(true),normals:picture(false),size:[2048,1024],ours:!!lib.ours && k===(mobile || !lib.outer ? 1 : 2)})
      list.push(standIn('Trees • distance',card,quad,{row:ROW,receives:!mobile}),
        standIn('Trees • sun',sunCard,quad,{row:ROW,casts:true,receives:false,layer:1}))
    }
    list.push(standIn('Woods canopy',skin.canopy,{position:'f32x3',shade:'f32x1',normal:'f32x3'},{receives:false}))
    return list
  }
  if (shoreOn || outerOn) offer('forest',()=>made??=make().catch(error=>{ made=null; throw error }))
}

const forests=new WeakMap()
export function createShoreWoods(scene,ctx) {
  let forest=forests.get(scene)
  if (!forest) forests.set(scene,forest=createForest(scene,ctx))
  return forest.place(ctx)
}

function createForest(scene,ctx) {
  const {mobile,renderer,state}=ctx
  const reach=REACH[mobile ? 'phone' : 'desktop']
  const group=new T.Group()
  group.name='Woods'
  let sky=FIRST[state?.light] ? state.light : 'sun', opening, ready=false, skin, resky=false, lib
  const places=[]
  const eye=new T.Vector3(Infinity,0,0), look=new T.Vector3(), lastLook=new T.Vector3(), cardEye=new T.Vector3(Infinity,0,0), farEye=new T.Vector3(Infinity,0,0)
  // Squares of trees beyond FAR metres, filled again only after a longer walk.
  let beyond=new Set()
  let lens=0, airy=1, tuned
  // ---- trees
  let n=0, x, y, z, h, r, form, turn, tint, leanX, leanZ, clear, light
  // inner: the wood away from every way, shown only to those who walk into it.
  const bins=new Map(), inner=new Map()
  let loose // rows whose root still waits for the exact ground
  // sorts: what a row is, a form in one colour with a far picture. The last is a heap of brush.
  let forms, sorts, near=[], casters=[], atlases=[]
  // ---- the ground below
  let low=[], grids=[]
  const patches=new Map(), rows={x:[],y:[],z:[],plant:[],scale:[],turn:[],tint:[],tone:[],park:[],gx:[],gz:[],light:[]}
  let spare=[]

  // Room for m more rows; gives the number of the first.
  function grow(m) {
    const more=(a,T_)=>{ const b=new T_(n+m); if (a) b.set(a); return b }
    x=more(x,Float32Array); y=more(y,Float32Array); z=more(z,Float32Array); h=more(h,Float32Array); r=more(r,Float32Array)
    form=more(form,Uint8Array); turn=more(turn,Uint8Array); tint=more(tint,Uint8Array); clear=more(clear,Uint8Array); leanX=more(leanX,Float32Array); leanZ=more(leanZ,Float32Array)
    loose=more(loose,Uint8Array)
    const all=new Uint8Array(COLUMNS*(n+m))
    if (light) all.set(light)
    light=all
    return n
  }
  function readTrees(buffer,names,taken=null) {
    const view=check(buffer,TREES), m=view.getUint32(4,true), tiles=view.getUint32(8,true), base=n
    const r_=reader(buffer,16+12*tiles)
    const ux=r_.words(m), uz=r_.words(m), uy=r_.words(m,true,true), hh=r_.bytes(m), rr=r_.bytes(m), ff=r_.bytes(m), tt=r_.bytes(m), cc=r_.bytes(m), ll=r_.bytes(m), free=r_.bytes(m), li=r_.bytes(COLUMNS*m)
    grow(m)
    for (let t=0;t<tiles;t++) {
      const at=16+12*t, i=view.getInt16(at,true)*TILE, j=view.getInt16(at+2,true)*TILE, from=view.getUint32(at+4,true)
      for (let a=from,end=from+view.getUint32(at+8,true);a<end;a++) {
        const k=base+a, lean=(ll[a]>>4)/15*.45, way=(ll[a]&15)/16*2*Math.PI
        x[k]=i+ux[a]*.002; z[k]=j+uz[a]*.002; y[k]=uy[a]*.005
        h[k]=hh[a]*.25; r[k]=rr[a]*.1; form[k]=names[ff[a]]; turn[k]=tt[a]; tint[k]=cc[a]; clear[k]=free[a]
        leanX[k]=Math.cos(way)*lean; leanZ[k]=Math.sin(way)*lean
        // light: heights low, middle, top; each sky, day, evening, night, share of the sun at the three times
        for (let c=0;c<13;c++) for (let q=0;q<3;q++) light[COLUMNS*k+13*q+c]=li[(3*c+q)*m+a]
        // The beach was planted before the houses: see outer-clear.js.
        const there=taken ? taken(x[k],z[k]) : 0
        if ((there<2 || there===2 && h[k]>4.5) && !(h[k]>3 && crowded(x[k],z[k]))) plant(k)
      }
    }
    n+=m
  }
  // Which campus tree stands for a tree: always the same one for the same place.
  function standFor(k) {
    const sort=sorts[form[k]], {hues}=sort
    let as=sort.as
    if (hues) {
      let at=Math.abs(Math.sin(x[k]*3.91+z[k]*9.17)*5231.77)%1
      // Elsewhere on the cliffs only a few crowns differ.
      if (x[k]>-400 || z[k]<60) at*=3
      for (const [share,list] of hues) { if (at<share) { as=list;break } at-=share }
    }
    if (!as) return
    const list=as.find(([to])=>h[k]<to)[1]
    form[k]=list[Math.floor(Math.abs(Math.sin(x[k]*7.13+z[k]*3.7)*9137.31)%1*list.length)]
  }
  function plant(k,to=bins) {
    standFor(k)
    const key=Math.floor(x[k]/BIN)*4096+Math.floor(z[k]/BIN)
    if (!to.has(key)) to.set(key,[])
    to.get(key).push(k)
  }
  // Bushes and brush along the edges, and the trees deep in the wood, need no
  // rows of their own: the grid of the undergrowth says where they stand,
  // always the same ones. rise and tall: ground and canopy on a coarser grid.
  function readEdge(buffer,grid,{edge,deep}) {
    const v=check(buffer,EDGE), w=v.getUint32(4,true), h_=v.getUint32(8,true), step=v.getFloat32(24,true)
    const r_=reader(buffer,32), rise=r_.words(w*h_,true,true), tall=r_.bytes(w*h_), list=[]
    const ground=(u,q)=>{
      const a=clamp((u-grid.x0)/step,0,w-1.001), b=clamp((q-grid.z0)/step,0,h_-1.001), i=Math.floor(a), j=Math.floor(b), p=j*w+i, f=a-i, g=b-j
      return ((rise[p]*(1-f)+rise[p+1]*f)*(1-g)+(rise[p+w]*(1-f)+rise[p+w+1]*f)*g)*.05
    }
    const names=new Map(sorts.map((s,i)=>[s.name.replace(PARK,''),i])), many=mobile ? .45 : 1
    for (let j=0;j<grid.h;j++) for (let i=0;i<grid.w;i++) {
      const what=edge[grid.kind[j*grid.w+i]&127]
      if (!what) continue
      const next=seed(i*3+7,j*3+1)
      for (const [name,often,small,big,wide,wider] of what) for (let c=Math.floor(often*many+next());c>0;c--) {
        const u=grid.x0+(i+next())*grid.step, q=grid.z0+(j+next())*grid.step, high=small+(big-small)*next()
        list.push([u,q,high,high*(wide+(wider-wide)*next()),names.get(name),next(),next(),false])
      }
    }
    for (let j=0;j<grid.h-2;j+=3) for (let i=0;i<grid.w-2;i+=3) {
      const next=seed(i*5+3,j*7+11), a=i+3*next(), b=j+3*next()
      const at=Math.floor(b)*grid.w+Math.floor(a)
      if ((fast ? grid.kind[at]<128 : !grid.deep[at]) || next()>(mobile ? .4 : .78)) continue
      const u=grid.x0+a*grid.step, q=grid.z0+b*grid.step, over=tall[Math.round((q-grid.z0)/step)*w+Math.round((u-grid.x0)/step)]*.5
      if (over<5 || crowded(u,q)) continue
      const high=over*(.60+.45*next()), kinds=deep.find(d=>high<d[0])[1], sort=names.get(kinds[Math.floor(next()*kinds.length)]), f=forms[sorts[sort].form]
      list.push([u,q,high,f.radius*(.35+.65*high/f.height)*(.9+.25*next()),sort,next(),next(),true])
    }
    const m=list.length, base=grow(m)
    list.forEach(([u,q,high,wide,sort,a,b,far],e)=>{
      const k=base+e, p=Math.floor((q-grid.z0)/grid.lstep)*grid.lw+Math.floor((u-grid.x0)/grid.lstep), page=grid.lw*grid.lh, open=far ? .16 : grid.light[p]/255
      x[k]=u; z[k]=q; y[k]=ground(u,q)-.2-.06*Math.min(high,4); h[k]=high; r[k]=wide; form[k]=sort; turn[k]=a*256; tint[k]=70+b*130; loose[k]=1
      if (far) clear[k]=20+10*b
      for (let f=0;f<3;f++) {
        const more=(far ? [0,.25,.8] : [0,.12,.26])[f], at=COLUMNS*k+13*f, up=open+more*(1-open)
        light[at]=255*up
        for (let c=1;c<10;c++) light[at+c]=far ? 255*Math.sqrt(up*[0,.16,.19,.09,.10,.11,.05,.02,.025,.015][c]) : grid.light[p+c*page]
        for (let c=10;c<13;c++) light[at+c]=255*clamp(1.2*up-.14,0,1)
      }
      plant(k,far ? inner : bins)
    })
    n+=m
  }
  // The widths of the crowns were measured where they touch: a campus tree is drawn out to them only so far.
  const wideOf=(k,f)=>f.formula ? clamp(r[k]/f.radius,.75*h[k]/f.height,1.35*h[k]/f.height) : r[k]/f.radius
  let ends=0
  function readTree(k) {
    const sort=sorts[form[k]], f=forms[sort.form], w=(k*.61803399)%1, rgb=greenOf(w,tint[k]/255), v=q=>.08+.92*light[COLUMNS*k+13*q]/255
    return {kind:sort.formula,full:sort.full,x:x[k],y:y[k],z:z[k],sx:wideOf(k,f),sy:h[k]/f.height,turn:turn[k]/256*2*Math.PI,rgb:rgb.map((c,i)=>c*sort.tint[i]),seed:w,leanX:leanX[k],leanZ:leanZ[k],
      wide:1+.14*((k*.7549)%1-.5),shape:sort.cut ? 0 : .3*((k*.5698)%1-.5),cut:Math.min(.45,clear[k]*.1/h[k]),sky:[0,1,2].map(q=>Math.min(1,1.08*v(q)**.62)),end:ends}
  }
  function writeTree(k,out,at) {
    const f=forms[sorts[form[k]].form], a=turn[k]/256*2*Math.PI, sx=wideOf(k,f), sy=h[k]/f.height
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

  function readCanopy(buffer,mark=0) {
    const view=check(buffer,CANOPY), m=view.getUint32(4,true), count=view.getUint32(8,true)
    const [x0,z0,step,unit]=[16,20,24,28].map(at=>view.getFloat32(at,true)), r_=reader(buffer,32)
    const u=r_.words(m,false,true), v=r_.words(m,false,true), w=r_.words(m,true,true), shade=r_.bytes(m), f=r_.longs(count,true)
    const position=new Float32Array(3*m)
    for (let i=0;i<m;i++) { position[3*i]=x0+u[i]*step; position[3*i+1]=w[i]*unit; position[3*i+2]=z0+v[i]*step }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.BufferAttribute(position,3))
    // Corners on the rim: an edge there has one triangle only.
    const inside=new Uint8Array(m).fill(1), edges=mark ? new Map() : null
    if (mark) {
      for (let i=0;i<count;i+=3) for (let q=0;q<3;q++) { const a=f[i+q], b=f[i+(q+1)%3], key=Math.min(a,b)*65536+Math.max(a,b); edges.set(key,(edges.get(key) ?? 0)+1) }
      for (const [key,many] of edges) if (many===1) inside[Math.floor(key/65536)]=inside[key%65536]=0
    }
    g.setAttribute('shade',new T.BufferAttribute(Float32Array.from(shade,(v,i)=>mark ? mark+inside[i] : v/255),1))
    g.setIndex(new T.BufferAttribute(m<65536 ? Uint16Array.from(f) : f,1))
    g.computeVertexNormals()
    const mesh=new T.Mesh(g,skin.canopy)
    mesh.name='Woods canopy'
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
  function readGrid(buffer,lightBuffer,kinds,ways,taken=null) {
    const v=check(buffer,FLORA), l=check(lightBuffer,LIGHT)
    // Bit 7: the deep wood. The page itself mixes thickets and fallen trunks into the floor.
    // With ?fast=1 the bit stays where it is and every reader masks it, so no
    // second grid of the same size is made. Without it the bit moves into `deep`
    // as before, and the masks at the readers change nothing.
    const kind=new Uint8Array(buffer,32), deep=fast ? null : kind.map(k=>k>>7)
    if (!fast) for (let i=0;i<kind.length;i++) kind[i]&=127
    const grid={kinds,deep,taken,ways:ways && readWays(ways),w:v.getUint32(4,true),h:v.getUint32(8,true),x0:v.getFloat32(16,true),z0:v.getFloat32(20,true),step:v.getFloat32(24,true),
      kind,lw:l.getUint32(4,true),lh:l.getUint32(8,true),lstep:l.getFloat32(24,true),light:new Uint8Array(lightBuffer,32)}
    grids.push(grid)
    return grid
  }

  async function map(url,file,colour,priority=0) {
    const t=await texture(await url(file),priority,true)
    t.flipY=false
    t.colorSpace=colour ? T.SRGBColorSpace : T.NoColorSpace
    t.anisotropy=Math.min(mobile ? 2 : 4,renderer.capabilities.getMaxAnisotropy())
    t.userData.whole=true      // read by numbers of its small copies
    t.needsUpdate=true
    return t
  }

  let quad
  function addAtlas(k,pictures,normals) {
    const full=2048/pictures.image.width, skins=skin.cards({pictures,normals,ours:k===2,size:[pictures.image.width*full,pictures.image.height*full]})
    // On a phone the pictures stand close and cut each other along straight
    // lines in the shadow map: they take the traced share of the sun instead.
    atlases[k]={cards:new Batch(group,quad,skins.card,'Trees • distance '+k,{plain:mobile}),
      farCards:new Batch(group,quad,skins.card,'Trees • far distance '+k,{plain:mobile}),
      sunCards:new Batch(group,quad,skins.sunCard,'Trees • sun '+k,{layer:1,cast:true})}
  }
  function addForm(i,buffer,plant) {
    if (lib.ours && STANDIN[plant.name]) return      // nobody sees it any more
    forms[i].plant=plant
    const loose=lib.outer?.manifest.loose?.[buffer.byteLength]?.[plant.name]
    const g=plant.levels.map((l,k)=>!mobile||k ? plantGeometry(buffer,plant,l,loose?.[k]) : null)
    near[i]=g.map((g_,k)=>g_ && new Batch(group,g_,skin.plant(k),'Tree '+plant.name+' '+k))
    if (reach.caster) casters[i]=new Batch(group,g[2],skin.caster,'Tree '+plant.name+' • sun',{layer:1,cast:true})
  }

  async function open() {
    lib=await library()
    const {manifest,url,load}=lib.shore, pick=files=>files[mobile ? 1 : 0]
    const {models,textures}=manifest, mats=import('./gpu-shore-woods.js')
    const [buffer,leaves,pictures,normals,make]=await Promise.all([
      load(models.file,0),map(url,pick(textures.leaves),true),map(url,pick(textures.cards),true),map(url,pick(textures.normals),false),mats])
    const {byName,looks,...all}=census(lib,mobile), sun=sunOf(scene)
    skin=make.woodsSkins({...looks,leaves,sun,state,mobile,sheet:leaves.image.width*2048/leaves.image.width})
    forms=all.forms
    sorts=all.sorts
    // Depth cameras look at layer 1 as well: whole trees for the shadow only.
    if (sun?.shadow) for (const c of [sun.shadow.camera,sun.shadow.getCamera?.(0),sun.shadow.getCamera?.(1)]) if (c?.layers.isEnabled(0)) c.layers.enable(1)
    quad=new T.BufferGeometry()
    quad.setAttribute('position',new T.BufferAttribute(new Float32Array([-1,0,0, 1,0,0, 1,1,0, -1,1,0]),3))
    quad.setAttribute('normal',new T.BufferAttribute(new Int8Array([0,0,127,0, 0,0,127,0, 0,0,127,0, 0,0,127,0]),4,true))
    quad.setAttribute('uv',new T.BufferAttribute(new Float32Array([0,1, 1,1, 1,0, 0,0]),2))
    quad.setIndex([0,1,2,0,2,3])
    forms.forEach((f,i)=>{ if (byName.has(f.name)) addForm(i,buffer,byName.get(f.name)) })
    addAtlas(0,pictures,normals)
    if (lib.ours) {
      const own=file=>'./nest/'+file
      addAtlas(2,...await Promise.all([map(own,'woods.webp',true),map(own,'woods-n.webp',false)]))
    }
    models.plants.filter(p=>p.set==='low').forEach((p,i)=>{
      const g=p.levels.map((l,k)=>reach.low[k] && l.triangles ? plantGeometry(buffer,p,l) : null)
      low[i]={plant:p,batches:g.map((g_,k)=>g_ && new Batch(group,g_,skin.low(k),'Plant '+p.name+' '+k))}
    })
    scene.add(group)
  }
  // Every tree of one kind, as trees or as pictures: for thin/woodmeet.mjs.
  if (pooled && new URLSearchParams(location.search).has('inspect')) globalThis.woodTest=(kind,metres)=>{
    const one=sorts.findIndex(s=>s.formula===kind && s.tint.every(v=>v===1)), any=one<0 ? sorts.findIndex(s=>s.formula===kind) : one
    for (let k=0;k<n;k++) if (sorts[form[k]].formula) form[k]=any
    reach.mesh[2]=metres
    tuned=null
    resky=true
  }
  // The street trees come with the outer map only.
  let streets
  async function openStreets({manifest,url,load}) {
    const {models,textures}=manifest
    const [buffer,pictures,normals]=await Promise.all([load(models.file,0),...mobile ? [] : [map(url,textures.cards,true),map(url,textures.normals,false)]])
    for (const p of models.plants) addForm(forms.findIndex(f=>f.name===p.name),buffer,p)
    if (pictures) addAtlas(1,pictures,normals)
  }
  // Trunks as posts for the walker, in the form decodeWalk gives.
  function posts(from,to,trunks) {
    const thick=sorts.map(s=>s.formula ? 0 : trunks[s.name.replace(PARK,'')] ?? 0), ids=[], wide=k=>{ const s=sorts[form[k]];return s.formula ? s.thick*wideOf(k,forms[s.form]) : thick[form[k]]*h[k] }
    for (let k=from;k<to;k++) if (wide(k)>.05) ids.push(k)
    const key=k=>Math.floor(x[k]/TILE)*4096+Math.floor(z[k]/TILE)
    ids.sort((a,b)=>key(a)-key(b))
    const m=ids.length, line=new Float32Array(6*m), rr=new Float32Array(m), tiles=[]
    ids.forEach((k,i)=>{
      line.set([x[k],z[k],y[k]-.3,x[k],z[k],y[k]+3],6*i)
      rr[i]=Math.min(1.2,wide(k))
      const a=Math.floor(x[k]/TILE), b=Math.floor(z[k]/TILE), last=tiles.at(-1)
      if (last?.i===a && last.j===b) last.count++
      else tiles.push({i:a,j:b,first:i,count:1})
    })
    return {n:m,tiles,type:new Uint8Array(m),floor:new Uint8Array(m),line,r:rr,h:new Float32Array(m).fill(3)}
  }
  // The rows of one place, then its ground when the trees stand.
  async function settle({manifest,load,url,walk}) {
    const outer=!!manifest.kindsOfTree
    await (opening??=open().catch(error=>{ opening=null; throw error }))
    if (outer) await (streets??=openStreets({manifest,url,load}).catch(error=>{ streets=null; throw error }))
    const names=(manifest.kindsOfTree?.map(k=>k.name) ?? manifest.forms).map(name=>sorts.findIndex(s=>s.name===(manifest.tones?.[name] ? PARK+name : name)))
    const [taken,...files]=await Promise.all([outer ? null : clearings(),...[...manifest.trees,...mobile ? [] : manifest.far ?? []].map(f=>load(f,0))])
    const from=n
    for (const f of files) readTrees(f,names,taken)
    // Brush between the crowns, for computers alone.
    if (lib.ours && manifest.more) {
      const at=manifest.more.forms.map(f=>sorts.findIndex(s=>s.name===f.name))
      await load(manifest.more.file,1).then(b=>readTrees(b,at,taken)).catch(error=>console.warn('No brush on the slope',error))
    }
    if (outer) walk?.add(posts(from,n,manifest.trunks))
    ready=true
    tuned=null
    const sheets=outer ? (manifest.canopies ?? []).slice(mobile ? 1 : 0).slice(0,1) : manifest.canopies
    const flora=outer ? manifest.flora ? [{grid:manifest.flora[0],light:manifest.flora[1],edge:manifest.flora[2]}] : [] : manifest.flora
    const ground=async()=>{
      for (const b of await Promise.all(sheets.map(f=>load(f,1)))) readCanopy(b,outer ? 0 : 2)
      const kinds=new Map(Object.entries(manifest.kinds ?? lib.shore.manifest.kinds).map(([kind,list])=>[Number(kind),list.map(([name,...rest])=>[low.findIndex(l=>l.plant.name===name),...rest])]))
      if (manifest.mix) {
        // Patches of twelve metres: ferns with fallen trunks, ferns, thickets.
        const lump=(a,b)=>seed(a*7+1,b*13+5)(), ease=t=>t*t*(3-2*t)
        kinds.mix=(kind,px,pz)=>{
          if (kind!==1) return kind
          const a=px/12, b=pz/12, i=Math.floor(a), j=Math.floor(b), f=ease(a-i), g=ease(b-j)
          const v=(lump(i,j)*(1-f)+lump(i+1,j)*f)*(1-g)+(lump(i,j+1)*(1-f)+lump(i+1,j+1)*f)*g
          return manifest.mix.find(([to])=>v<to)[1]
        }
      }
      for (const f of flora) {
        const [a,b,edge,ways]=await Promise.all([load(f.grid,1),load(f.light,1),f.edge && load(f.edge,1),f.ways && load(f.ways,1)]), grid=readGrid(a,b,kinds,ways,taken)
        if (edge) {
          const from=n
          readEdge(edge,grid,manifest)
          walk?.add(posts(from,n,manifest.trunks))
        }
      }
      tuned=null
    }
    ground().catch(error=>console.warn('The woods go on without their ground',error))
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
        const what=g.kinds.get(g.kinds.mix ? g.kinds.mix(g.kind[j*g.w+i]&127,g.x0+i*g.step,g.z0+j*g.step) : g.kind[j*g.w+i]&127)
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
            if (g.taken?.(u,v)) continue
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
            rows.x[id]=u; rows.y[id]=ground-.05*size; rows.z[id]=v; rows.plant[id]=plant; rows.scale[id]=size; rows.turn[id]=a*2*Math.PI; rows.tint[id]=t; rows.tone[id]=tone; rows.park[id]=g.kinds.mix ? 1 : 0; rows.gx[id]=gx*flat; rows.gz[id]=gz*flat
            const lx=clamp((u-g.x0)/g.lstep-.5,0,g.lw-1.001), lz=clamp((v-g.z0)/g.lstep-.5,0,g.lh-1.001), li=Math.floor(lx), lj=Math.floor(lz), fx=lx-li, fz=lz-lj, k=lj*g.lw+li, page=g.lw*g.lh
            const bytes=rows.light[id] ??= new Uint8Array(10)
            if (!g.light[k]) for (let b=0;b<10;b++) bytes[b]=[44,40,44,28,30,32,20,14,16,12][b] // the deep wood
            else for (let b=0;b<10;b++) { const p=b*page+k; bytes[b]=(g.light[p]*(1-fx)+g.light[p+1]*fx)*(1-fz)+(g.light[p+g.lw]*(1-fx)+g.light[p+g.lw+1]*fx)*fz }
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
    out[at+8]=.12*Math.cos(t*40); out[at+9]=.12*Math.sin(t*40); out[at+10]=1/p.height; out[at+11]=rows.park[id]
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
    const moved=(e.x-eye.x)**2+(e.z-eye.z)**2>(stays() ? 7 : 1.44)
    if (!force && !moved && tuned===key && sameLens(lens,p0) && lastLook.dot(look)>.9965) return false
    const jump=tuned!==key || force
    tuned=key; lens=p0; lastLook.copy(look)
    if (moved) eye.copy(e)
    const refill=jump || (e.x-cardEye.x)**2+(e.z-cardEye.z)**2>36
    // Between gardens few trees stand near: a phone can show more of them in full.
    if (mobile && refill) {
      let many=0
      const i=Math.floor(e.x/BIN), j=Math.floor(e.z/BIN)
      for (let b=i-1;b<=i+1;b++) for (let c=j-1;c<=j+1;c++) for (const k of bins.get(b*4096+c) ?? []) if (h[k]>2.6 && Math.hypot(x[k]-e.x,z[k]-e.z)<42) many++
      const aim=1+.75*clamp((95-many)/60,0,1)
      airy=jump ? aim : clamp(aim,airy-.07,airy+.07)
    }
    const mesh=reach.mesh.map(v=>v*scale*airy), far=mobile ? 760 : distant ? 1600 : 1100
    skin.reach(mesh,reach.brush,reach.low,far)
    const sin=1/Math.hypot(1,p0), cos=p0*sin
    const edge=(dx,dz)=>Math.abs(dx*look.z-dz*look.x)*cos-(dx*look.x+dz*look.z)*sin
    const picks=forms.map(()=>[[],[],[]]), dark=forms.map(()=>[]), sunny=atlases.map(()=>[]), M=1.6
    const limit=Math.max(mesh[2]*1.06+M+8,reach.shade), want=[]
    const b0=Math.floor((e.x-limit)/BIN), b1=Math.floor((e.x+limit)/BIN), c0=Math.floor((e.z-limit)/BIN), c1=Math.floor((e.z+limit)/BIN)
    for (let b=b0;b<=b1;b++) for (let c=c0;c<=c1;c++) {
      for (const bin of [bins.get(b*4096+c),inner.get(b*4096+c)]) if (bin) for (const k of bin) {
        const dx=x[k]-e.x, dz=z[k]-e.z, d=Math.hypot(dx,dz), sort=sorts[form[k]], f=sort.form, side=edge(dx,dz)-r[k]
        if (loose[k] && d<mesh[1]) {
          // The grid is coarse. Whoever comes close finds the root in the ground.
          const ground=ctx.height(x[k],z[k])
          if (Number.isFinite(ground)) { y[k]=ground-.12; loose[k]=0; if (sort.formula) pool.lift(k,y[k]) }
        }
        if (sort.formula) {
          // A few metres ahead, or a tree would be missing until it has its place.
          if (d<mesh[2]*1.025+8) want.push([d,k])
          if (d>mesh[2]*.97 && d<reach.shade && (d<70 || side<34)) sunny[sort.atlas].push(k)
          continue
        }
        if (near[f] && d<mesh[2]*1.06+M && (d<15 || side<2+.15*d)) {
          const [a0,a1]=mesh
          if (a0 && d<a0*1.03+M) picks[f][0].push(k)
          if (d<a1*1.03+M && d>a0*.96-M) picks[f][1].push(k)
          if (d>a1*.90-M) picks[f][2].push(k)
        }
        if (casters[f] && d<reach.caster) { if (d<34 || side<16) dark[f].push(k) }
        else if (d<reach.shade && (d<70 || side<34)) sunny[sort.atlas].push(k)
      }
    }
    if (lib.ours && pool.table && (moved || jump)) {
      const again=ends!==mesh[2]
      ends=mesh[2]
      pool.renderer=renderer
      pool.fill(want.sort((a,b)=>a[0]-b[0]).map(q=>q[1]),readTree,again)
    }
    let cast=false
    forms.forEach((_,f)=>{
      near[f]?.forEach((batch,k)=>batch?.fill(picks[f][k],writeTree,force))
      if (casters[f]?.fill(dark[f],writeTree,force)) cast=true
    })
    atlases.forEach((a,i)=>a.sunCards.fill(sunny[i],writeTree,force))
    if (refill) {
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
      const i0=Math.floor((e.x-INNER)/BIN), j0=Math.floor((e.z-INNER)/BIN), more=Math.ceil(2*INNER/BIN)
      for (let i=i0;i<=i0+more;i++) for (let j=j0;j<=j0+more;j++) {
        const bin=inner.get(i*4096+j), d=Math.hypot((i+.5)*BIN-e.x,(j+.5)*BIN-e.z)
        if (bin && d<INNER*(mobile ? .5 : 1)) order.push([d,bin,false])
      }
      order.sort((a,b)=>a[0]-b[0])
      const list=atlases.map(()=>[]), rest=atlases.map(()=>[]), brush=reach.brush[0]-7.5, first=mesh[2]*.90-7.5
      for (const [d,bin,behind] of order) if (behind) { if (again) for (const k of bin) rest[sorts[form[k]].atlas].push(k) }
      else for (const k of bin) {
        const sort=sorts[form[k]], from=near[sort.form] || sort.formula ? first : brush
        if (d>from+BIN || Math.hypot(x[k]-e.x,z[k]-e.z)>from) list[sort.atlas].push(k)
      }
      atlases.forEach((a,i)=>{
        a.cards.fill(list[i],writeTree,force)
        if (again) a.farCards.fill(rest[i],writeTree,force)
      })
    }
    ground(e,edge,force)
    return cast
  }
  // The ground of a tile gets finer when one comes near: what stood on the
  // coarse one has to be planted again.
  const feet=(a,b)=>[[3,3],[13,5],[8,8],[4,12],[12,13]].map(([u,v])=>ctx.height(a*PATCH+u,b*PATCH+v) ?? -99)
  let felt=0
  function replant(now) {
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

  function stream(camera,distant) {
    const now=performance.now()
    if (!ready) return false
    skin.tick?.(now*.001)
    replant(now)
    const force=resky
    resky=false
    return choose(camera,distant,force)
  }
  function count() {
    const all=[...near.flat(),...low.flatMap(p=>p.batches),...atlases.flatMap(a=>[a.cards,a.farCards])].filter(b=>b?.count), dark=[...casters,...atlases.map(a=>a.sunCards)].filter(b=>b?.count)
    const sum=list=>list.reduce((s,b)=>s+b.count*b.triangles,0), total=key=>atlases.reduce((s,a)=>s+a[key].count,0)
    return {rows:n,draws:all.length+group.children.filter(o=>o.name==='Woods canopy').length,triangles:sum(all),shadowDraws:dark.length,shadowTriangles:sum(dark),cards:total('cards')+total('farCards'),sunCards:total('sunCards'),plants:rows.x.length-spare.length,
      batches:all.map(b=>[b.name,b.count,Math.round(b.count*b.triangles)])}
  }

  // One part of the forest for one part of the page. The first place chooses
  // for all of them once per frame.
  return {place(ctx) {
    const {manifest}=ctx, me={live:false}
    let settling
    places.push(me)
    return {
      group,count,
      async update() {
        if (!manifest) return
        settling??=settle(ctx).catch(error=>{ settling=null; throw error })
        me.live=true
        await settling
      },
      stream:(camera,distant)=>places.find(p=>p.live)===me && stream(camera,distant),
      setSky(key) {
        if (!FIRST[key] || key===sky) return
        sky=key
        resky=true
      },
    }
  }}
}
