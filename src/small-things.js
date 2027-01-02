// The small things of the campus: racks, bollards, benches, lamps, bins, signs.
// Each kind is one model with up to five levels, stored once, and a list says
// where its copies stand (small-codec.js, made by tools/lod-small/pack.mjs).
// The two finest lie on one shared picture, see small-sheet.js.
//
// Drawn as instances every kind and level would be a draw call, thirty to sixty at
// a dense place, and instances need shaders of their own. So the wanted level of
// each thing is copied into one pool of corners, turned and set down in campus
// metres, in the very layout of the street tiles. A strip is a mesh that lists
// triangles of the pool: one for each square of the map, whatever kinds stand
// there. It has the material of the tiles, so light, finishes and evening are
// theirs, and there is no new shader: the four numbers that say to a paver how far
// its edges are say to a small thing where it lies on the shared picture. A thing that changes its level writes its
// own few hundred corners and nothing else. Turning the head writes nothing.
//
// Nothing jumps: the old level and the new one are drawn together for half a
// second, each in the pixels that the other leaves out (`fade`, see fader()).
import * as T from 'three'
import { json, unpack, inView } from './assets.js'
import { startLook } from './tier.js'
import { mobile } from './device.js'
import { levels } from './lod.js'
import { solidTiles, tilePairs } from './fast.js'
import { NONE, decodeLevels, decodePlaces, frame, lay, settle } from './small-codec.js'
import { stays } from './film-shelf.js'
import { inParts } from './gpu-parts.js'
import { askForSheet, sheet, showSheet } from './small-sheet.js'

const VERSION='?v=1', FOLDER='./props/small/'
// Squares of the map in metres: one draw call for each that is in view, and one
// in the shadow map. A phone has fewer and larger ones, so that the things cost it no more
// draw calls than they did inside the tiles, and draws a little more beside the view.
const CELL=mobile ? 192 : 64
// The model of a kind is asked for so many metres before its second level begins.
const LEAD=mobile ? 22 : 40
// The one for a hand's breadth away is large and has a file of its own, asked for
// so many metres before its first thing wants it, ten metres from it on a phone.
const CLOSE=5
// Only so many things at a time have it, the nearest in the picture. One that has it keeps
// it until another is nearer by HOLD metres; three beside one another do not take turns.
const MOST=mobile ? 3 : 8, HOLD=.8
// A coarser level comes that much later than the finer one goes, so nothing goes back and forth.
const KEEP=1.07
// Milliseconds of a change, the most corners written in one picture.
const FADE=480, WORK=mobile ? 9000 : 40000
const GATHER=8, STEP=.4, WALK=20

// How the distances of the two columns in index.json follow the settings: they
// are made for the default of a phone and of a computer.
function stretch(high) {
  const usual=mobile ? 64 : 118
  return Math.max(.5,Math.min(2.5,(levels?.things ?? levels?.bevel ?? (high ? 118 : 64))/usual))
}

// Room in a buffer: which of its places are free, in order.
class Room {
  constructor(size) {this.size=size;this.free=[[0,size]]}
  take(n) {
    for (let k=0;k<this.free.length;k++) {
      const gap=this.free[k]
      if (gap[1]<n) continue
      const at=gap[0]
      gap[0]+=n
      gap[1]-=n
      if (!gap[1]) this.free.splice(k,1)
      return at
    }
    return -1
  }
  give(at,n) {
    let k=0
    while (k<this.free.length && this.free[k][0]<at) k++
    this.free.splice(k,0,[at,n])
    for (const i of [k,k-1]) {
      const a=this.free[i], b=this.free[i+1]
      if (!a || !b || a[0]+a[1]!==b[0]) continue
      a[1]+=b[1]
      this.free.splice(i+1,1)
    }
  }
  grow(size) {
    const old=this.size
    this.size=size
    this.give(old,size-old)
  }
  // Behind the last place that is taken.
  get end() {
    const last=this.free.at(-1)
    return last && last[0]+last[1]===this.size ? last[0] : this.size
  }
}
// The next picture sends these numbers of a buffer to the card.
function touch(buffer,start,count) {
  const list=buffer.updateRanges
  if (list.length>16) {
    let a=start, b=start+count
    for (const r of list) {
      a=Math.min(a,r.start)
      b=Math.max(b,r.start+r.count)
    }
    buffer.clearUpdateRanges()
    buffer.addUpdateRange(a,b-a)
  } else buffer.addUpdateRange(start,count)
  buffer.needsUpdate=true
}

export function createSmallThings(scene,{material,pane,attach,casters,nearby}) {
  const group=new T.Group()
  group.name='Small things'
  scene.add(group)
  const sun=scene.children.find(o=>o.isSunLight && o.castShadow)
  // Meshes on layer 1 throw shadows and are not seen, as the coarse shells of buildings.js.
  if (sun) for (const camera of [sun.shadow.camera,sun.shadow.getCamera?.(0),sun.shadow.getCamera?.(1)]) camera?.layers.enable(1)

  // now, cast: the level of each thing that is drawn, and the one that throws its shadow.
  let kinds=[], rows=null, far=[], opening, now, cast, near=new Int32Array(0)
  let at=null, grown=1, stale=true, clock=0, casting=null, crowd=false, looked=0
  const eye=new T.Vector3(Infinity,0,0), frames=new Map(), blocks=new Map(), cells=new Map(), stops=new Map()

  // ---- the pool
  const room=new Room(mobile ? 98304 : 262144)
  let position, finish, normal, normals, reach, place
  function pool(size) {
    const old=position && {p:position.array,f:finish.array,n:normals.array,q:place.array}
    position=new T.BufferAttribute(new Float32Array(3*size),3)
    finish=new T.BufferAttribute(new Uint8Array(4*size),4,true)
    // Four bytes for a normal of three: the card wants whole words, and three.js
    // would widen the whole pool for every change of it.
    normals=new T.InterleavedBuffer(new Int8Array(4*size),4)
    normal=new T.InterleavedBufferAttribute(normals,3,0,true)
    place=new T.BufferAttribute(new Uint16Array(4*size),4,true)
    // No fade with the distance here. The renderer reads one number of it.
    reach=new T.BufferAttribute(new Uint8Array(1).fill(255),1)
    if (!old) return
    position.array.set(old.p)
    finish.array.set(old.f)
    normals.array.set(old.n)
    place.array.set(old.q)
  }
  pool(room.size)
  // sheet: with the places on the picture. Shadows and clear panes have the corners of a plain tile.
  function dress(g,sheet) {
    g.setAttribute('position',position)
    g.setAttribute('finish',finish)
    g.setAttribute('normal',normal)
    g.setAttribute('siteRange',reach)
    if (sheet) g.setAttribute('paverEdge',place)
    // Or three.js would go through all corners of the pool for one.
    g.boundingSphere=new T.Sphere(new T.Vector3(),1e5)
    return g
  }
  const strips=new Set()
  function enlarge(n) {
    const size=room.size+Math.max(n,room.size>>1)
    pool(size)
    room.grow(size)
    // The old buffers go with the old geometries.
    for (const s of strips) s.renew(s.mesh.geometry.index,true)
  }

  // ---- strips
  // Triangles of the pool in one mesh. What is taken out leaves triangles without
  // area behind until something else takes their place.
  class Strip {
    constructor(name,source,{layer=0,box}={}) {
      this.items=new Map()
      this.live=0
      this.holes=0
      this.sheet=layer===0 && source!==pane
      this.room=new Room(3072)
      const g=dress(new T.BufferGeometry(),this.sheet)
      g.setIndex(new T.BufferAttribute(new Uint32Array(3072),1))
      this.mesh=new T.Mesh(g,source)
      this.mesh.name=name
      this.mesh.layers.set(layer)
      this.mesh.castShadow=layer===1
      this.mesh.receiveShadow=true
      this.mesh.userData.small=this.sheet
      this.mesh.matrixAutoUpdate=false
      this.mesh.visible=false
      this.box=box
      if (box) this.bound(g)
      else this.mesh.frustumCulled=false
      group.add(this.mesh)
      strips.add(this)
    }
    bound(g) {
      g.boundingBox=this.box
      g.boundingSphere=this.box.getBoundingSphere(new T.Sphere())
    }
    // Another index buffer, or with `all` another pool. three.js lets go of what
    // the old geometry still has when it is disposed. The mesh lets go first: the
    // renderer would delete the pool with a geometry that is still in use.
    renew(index,all=false) {
      const old=this.mesh.geometry, g=dress(new T.BufferGeometry(),this.sheet)
      g.setIndex(index)
      g.setDrawRange(0,this.room.end)
      if (this.box) this.bound(g)
      this.mesh.geometry=g
      this.mesh.dispatchEvent({type:'dispose'})
      if (all) old.index=null
      else old.attributes={}
      old.dispose()
    }
    put(key,index,from,to,start,holes=false) {
      const n=to-from
      if (!n) return
      // More gaps than triangles are not worth drawing.
      let a=this.mesh.geometry.index, at=this.room.end>2*(this.live+n)+30000 ? -1 : this.room.take(n)
      if (at<0) {
        // Close the gaps, in a larger buffer if it is still tight.
        const live=this.live+n, size=live*1.25>a.count ? Math.ceil(live*1.6/3)*3 : a.count
        const next=new T.BufferAttribute(new Uint32Array(size),1)
        this.room=new Room(size)
        for (const item of this.items.values()) {
          const to=this.room.take(item[1])
          next.array.set(a.array.subarray(item[0],item[0]+item[1]),to)
          item[0]=to
        }
        this.renew(a=next)
        at=this.room.take(n)
      }
      for (let i=from,j=at;i<to;i++,j++) a.array[j]=index[i]+start
      this.items.set(key,[at,n,holes])
      if (holes) this.holes++
      touch(a,at,n)
      this.live+=n
      this.show()
    }
    cut(key) {
      const item=this.items.get(key)
      if (!item) return
      this.items.delete(key)
      const [at,n,holes]=item, a=this.mesh.geometry.index
      if (holes) this.holes--
      this.live-=n
      this.room.give(at,n)
      if (at<this.room.end) {
        a.array.fill(0,at,at+n)
        touch(a,at,n)
      }
      this.show()
    }
    clear() {
      this.items.clear()
      this.live=this.holes=0
      this.room=new Room(this.room.size)
      this.show()
    }
    show() {
      this.mesh.visible=this.live>0
      this.mesh.geometry.setDrawRange(0,this.room.end)
    }
  }

  // ---- squares
  // On computers all squares of one sort share one mesh and one list of corners, and each is a part of it (gpu-parts.js):
  // ninety-five meshes at the garden of the clock tower, and three.js takes longer over a mesh than the card over its triangles.
  class Shelf {
    constructor(name,layer) {
      this.sheet=layer===0
      this.room=new Room(196608)
      this.squares=new Set()
      this.stale=false
      const g=dress(new T.BufferGeometry(),this.sheet)
      g.setIndex(new T.BufferAttribute(new Uint32Array(196608),1))
      // The second has the squares in which something has holes, or that may still fade with the distance.
      this.meshes=(layer===0 ? ['whole','open'] : ['shade']).map(sort=>{
        const mesh=new T.Mesh(g,material)
        mesh.name='Small things '+name+' '+sort
        mesh.layers.set(layer)
        mesh.castShadow=layer===1
        mesh.receiveShadow=true
        mesh.userData.small=this.sheet
        mesh.userData.parts=[]
        mesh.matrixAutoUpdate=false
        mesh.visible=false
        mesh.frustumCulled=false
        group.add(mesh)
        return mesh
      })
      this.mesh=this.meshes[0]
      strips.add(this)
    }
    // As in Strip.
    renew(index,all=false) {
      const old=this.mesh.geometry, g=dress(new T.BufferGeometry(),this.sheet)
      g.setIndex(index)
      for (const mesh of this.meshes) {
        mesh.geometry=g
        mesh.dispatchEvent({type:'dispose'})
      }
      if (all) old.index=null
      else old.attributes={}
      old.dispose()
    }
    take(n) {
      const at=this.room.take(n)
      if (at>=0) return at
      const size=this.room.size+Math.max(n,this.room.size>>1), a=this.mesh.geometry.index, next=new T.BufferAttribute(new Uint32Array(size),1)
      next.array.set(a.array)
      this.room.grow(size)
      this.renew(next)
      return this.room.take(n)
    }
    get index() {return this.mesh.geometry.index}
    get live() {
      let sum=0
      for (const s of this.squares) sum+=s.live
      return sum
    }
    // Which square is in which mesh.
    sort(solid) {
      if (this.meshes.length===2) {
        this.meshes[0].userData.solidSite=solid
        this.meshes[1].userData.solidSite=solid===undefined ? undefined : false
      }
      if (!this.stale && this.solid===solid) return
      this.stale=false
      this.solid=solid
      const lists=this.meshes.map(mesh=>mesh.userData.parts)
      for (const list of lists) list.length=0
      for (const s of this.squares) if (s.live) lists[lists.length===2 && (!solid || s.holes) ? 1 : 0].push(s.part)
      this.meshes.forEach((mesh,k)=>{mesh.visible=lists[k].length>0})
    }
  }
  class Square {
    constructor(shelf,box) {
      this.shelf=shelf
      this.items=new Map()
      this.live=this.holes=this.base=this.size=0
      this.room=null
      this.part=[0,1,0,0,true,box,undefined,{box}]
      shelf.squares.add(this)
    }
    put(key,index,from,to,start,holes=false) {
      const n=to-from, {shelf}=this
      if (!n) return
      let at=!this.room || this.room.end>2*(this.live+n)+30000 ? -1 : this.room.take(n)
      if (at<0) {
        // Close the gaps, in a larger place if it is still tight.
        const live=this.live+n, size=live*1.25>this.size ? Math.max(1536,Math.ceil(live*1.6/3)*3) : this.size
        const base=shelf.take(size), {array}=shelf.index
        const next=new Room(size)
        for (const item of this.items.values()) {
          const to=next.take(item[1])
          array.copyWithin(base+to,this.base+item[0],this.base+item[0]+item[1])
          item[0]=to
        }
        if (this.live) touch(shelf.index,base,next.end)
        if (this.size) shelf.room.give(this.base,this.size)
        this.room=next
        this.base=base
        this.size=size
        at=next.take(n)
      }
      const a=shelf.index
      for (let i=from,j=this.base+at;i<to;i++,j++) a.array[j]=index[i]+start
      this.items.set(key,[at,n,holes])
      if (holes) this.holes++
      touch(a,this.base+at,n)
      this.live+=n
      this.show()
    }
    cut(key) {
      const item=this.items.get(key)
      if (!item) return
      this.items.delete(key)
      const [at,n,holes]=item, a=this.shelf.index
      if (holes) this.holes--
      this.live-=n
      this.room.give(at,n)
      if (at<this.room.end) {
        a.array.fill(0,this.base+at,this.base+at+n)
        touch(a,this.base+at,n)
      }
      this.show()
    }
    show() {
      this.part[0]=this.live ? this.room.end : 0
      this.part[2]=this.base
      this.shelf.stale=true
    }
  }
  const shelves={}, shared=()=>!mobile && !casters && inParts()
  const shelf=(part,layer)=>shelves[part]??=new Shelf(part,layer)
  function sorted() {
    const solid=tilePairs ? solidTiles() : undefined
    for (const part in shelves) shelves[part].sort(solid)
  }

  // ---- fading
  // userData.fade: [t, side]. A pixel is drawn where the fixed screen pattern of the
  // street tiles is at least t, with side -1 where it is below. The two meshes of a
  // change share t: no pixel is empty and none is drawn twice.
  function fader(name,side) {
    const fade=new T.Vector2(1,side), strip=new Strip(name,material)
    strip.mesh.userData.fade=fade
    return strip
  }
  let coming, going, panes, change=null

  function cell(i) {
    const x=Math.floor(rows.at[3*i]/4096/CELL), z=Math.floor(rows.at[3*i+2]/4096/CELL), key=x+4096*z
    let c=cells.get(key)
    if (!c) cells.set(key,c={x,z,box:new T.Box3(),tall:new T.Box3(),low:new T.Box3()})
    return c
  }
  function strip(c,part) {
    if (c[part+'Strip']) return c[part+'Strip']
    if (shared()) return c[part+'Strip']=new Square(shelf(part,part==='main' ? 0 : 1),part==='main' ? c.box : c[part])
    const shade=part!=='main', s=new Strip('Small things '+part+' '+c.x+' '+c.z,material,{layer:shade ? 1 : 0,box:shade ? c[part] : c.box})
    if (shade) casters?.(s.mesh,s.box,part==='tall')
    return c[part+'Strip']=s
  }

  // ---- one thing at one level
  function model(i,l) {
    const kind=kinds[rows.kind[i]]
    return l<kind.close ? kind.fine : l<kind.own ? kind.models?.[l-kind.close] : far[kind.first+l-kind.own]
  }
  // The finest level that is here, from the wanted one on.
  function ready(i,l) {
    const kind=kinds[rows.kind[i]]
    if (l<kind.close && !kind.fine) l=1
    return l!==NONE && l>=kind.close && l<kind.own && !kind.models ? kind.own : l
  }
  function matrix(i) {
    let m=frames.get(i)
    if (!m) frames.set(i,m=frame(rows,i))
    return m
  }
  let written=0
  function hold(i,l) {
    const key=8*i+l, known=blocks.get(key)
    if (known) {
      known.uses++
      return known
    }
    const g=model(i,l), kind=kinds[rows.kind[i]]
    let start=room.take(g.n)
    if (start<0) {
      enlarge(g.n)
      start=room.take(g.n)
    }
    settle(g,matrix(i),kind.paint && {paints:kind.paint,made:kind.made,rows,i},position.array,normals.array,finish.array,start)
    // Ten racks in a row are not worn alike.
    lay(g,(i*.618034)%1,place.array,start)
    touch(place,4*start,4*g.n)
    touch(position,3*start,3*g.n)
    touch(normals,4*start,4*g.n)
    touch(finish,4*start,4*g.n)
    written+=g.n
    const block={start,uses:1,g}
    blocks.set(key,block)
    return block
  }
  function drop(i,l) {
    const key=8*i+l, block=blocks.get(key)
    if (--block.uses) return
    blocks.delete(key)
    room.give(block.start,block.g.n)
  }
  function draw(strip,i,block) {strip.put(i,block.g.index,0,block.g.solid,block.start,block.g.holes)}
  function appear(i,l,into) {
    const block=hold(i,l)
    draw(into,i,block)
    if (block.g.solid<block.g.m) (panes??=new Strip('Small things panes',pane)).put(i,block.g.index,block.g.solid,block.g.m,block.start)
  }
  function at_once(i,l) {
    const c=cell(i), old=now[i]
    if (old!==NONE) {
      strip(c,'main').cut(i)
      panes?.cut(i)
    }
    if (l!==NONE) appear(i,l,strip(c,'main'))
    if (old!==NONE) drop(i,old)
    now[i]=l
  }
  function shade(i,l) {
    const old=cast[i], c=cell(i), part=kinds[rows.kind[i]].tall ? 'tall' : 'low'
    if (old!==NONE) strip(c,part).cut(i)
    if (l!==NONE) draw(strip(c,part),i,hold(i,l))
    if (old!==NONE) drop(i,old)
    cast[i]=l
  }

  function begin(list) {
    coming??=fader('Small things coming',1)
    going??=fader('Small things going',-1)
    change={since:clock,list}
    for (const row of list) {
      const [i,l]=row, old=now[i]
      row.push(old)
      if (old!==NONE) {
        strip(cell(i),'main').cut(i)
        panes?.cut(i)
        draw(going,i,blocks.get(8*i+old))
      }
      if (l!==NONE) appear(i,l,coming)
      now[i]=l
    }
    progress(0)
  }
  function progress(share) {
    coming.mesh.userData.fade.x=going.mesh.userData.fade.x=1-share
  }
  function finished() {
    const {list}=change
    change=null
    coming.clear()
    going.clear()
    for (const [i,l,old] of list) {
      if (l!==NONE) draw(strip(cell(i),'main'),i,blocks.get(8*i+l))
      if (old!==NONE) drop(i,old)
    }
  }

  // ---- which level
  function limits(kind) {
    return kind.reach[mobile ? 0 : 1].map(d=>d*grown)
  }
  function away(i,x,y,z) {
    const kind=kinds[rows.kind[i]], foot=rows.at[3*i+1]/4096
    const flat=Math.max(0,Math.hypot(rows.at[3*i]/4096-x,rows.at[3*i+2]/4096-z)-kind.radius)
    return Math.hypot(flat,Math.max(0,foot-y,y-foot-kind.high))
  }
  // Which things have the level for a hand's breadth away.
  function choice(camera) {
    const {x,y,z}=camera.position, list=[]
    looked=camera.rotation.y
    crowd=false
    for (const i of near) {
      const kind=kinds[rows.kind[i]]
      if (!kind.close) continue
      const d=away(i,x,y,z), has=now[i]<kind.close, end=kind.limits[0]
      if (d<end+CLOSE && !(kind.again>clock)) fetchFine(kind,d<end+1 ? 1 : 2)
      if (d>end*(has ? KEEP : 1)) continue
      const px=rows.at[3*i]/4096, pz=rows.at[3*i+2]/4096, r=kind.radius
      list.push([d-(has ? HOLD : 0)+(inView(camera,px-r,pz-r,px+r,pz+r,.5) ? 0 : 1000),i])
    }
    if (list.length>MOST) {
      crowd=true
      list.sort((a,b)=>a[0]-b[0])
      list.length=MOST
    }
    return new Set(list.map(row=>row[1]))
  }
  function choose(camera,jump) {
    const {x,y,z}=camera.position, changes=[]
    written=0
    let left=false
    const finest=choice(camera)
    for (let k=0;k<near.length;k++) {
      const i=near[k], kind=kinds[rows.kind[i]], limit=kind.limits, d=away(i,x,y,z), old=now[i]
      let l=0
      while (l<limit.length && d>limit[l]*(l>=old ? KEEP : 1)) l++
      if (l<kind.close && !finest.has(i)) l=kind.close
      l=ready(i,l===limit.length ? NONE : l)
      if (l!==old) changes.push([d,i,l])
      // The shadow comes from the plainer level, close by too, and changes with the map of
      // the sun, which is drawn anew after every few steps anyway.
      let s=d>kind.cast*grown || !kind.shadow.length ? NONE : ready(i,d>limit[1+kind.close]*(cast[i]===kind.shadow[0] ? KEEP : 1) ? kind.shadow.at(-1) : kind.shadow[0])
      if (s!==cast[i]) {
        if (!jump && written>WORK) left=true
        else {
          casting={x,y,z,since:clock}
          shade(i,s)
        }
      }
    }
    changes.sort((a,b)=>a[0]-b[0])
    const soft=[], busy=change && new Set(change.list.map(row=>row[0]))
    let size=0
    for (const [,i,l] of changes) {
      if (busy?.has(i)) {left=true;continue}
      const kind=kinds[rows.kind[i]], px=rows.at[3*i]/4096, pz=rows.at[3*i+2]/4096, r=kind.radius
      if (!jump && written+size>WORK) {left=true;break}
      if (jump || !inView(camera,px-r,pz-r,px+r,pz+r,2)) at_once(i,l)
      else if (change) left=true
      else {
        soft.push([i,l])
        size+=l===NONE ? 0 : model(i,l).n
      }
    }
    if (soft.length) begin(soft)
    stale=left
  }

  // ---- the area
  function gather({x,z}) {
    const list=[], wide=GATHER+4
    const next=new Set()
    for (let i=0;i<rows.n;i++) {
      const kind=kinds[rows.kind[i]], limit=kind.limits
      const d=Math.hypot(rows.at[3*i]/4096-x,rows.at[3*i+2]/4096-z)-kind.radius
      if (d<=limit.at(-1)*KEEP+wide) {
        list.push(i)
        next.add(i)
      }
      if (kind.sheet) kind.beside=Math.min(kind.beside,d)
      if (kind.own && d<limit[kind.own-1]) kind.near=Math.min(kind.near,d)
      else if (kind.own && d<limit[kind.own-1]+LEAD) kind.near=Math.min(kind.near,d+1000)
      if (d<WALK && kind.walk>=0) stop(i)
      else if (stops.has(i)) free(i)
    }
    for (const i of near) if (!next.has(i)) {
      if (change?.list.some(row=>row[0]===i)) finished()
      if (now[i]!==NONE) at_once(i,NONE)
      if (cast[i]!==NONE) shade(i,NONE)
      frames.delete(i)
    }
    near=Int32Array.from(list)
    stale=true
  }
  function fetchKind(kind,priority) {
    if (kind.models) return null
    return kind.pending??=unpack(FOLDER+kind.id+'.bin'+VERSION,priority).then(buffer=>{
      kind.models=decodeLevels(buffer)
      stale=true
    },error=>later(kind,error)).finally(()=>{kind.pending=null})
  }
  function fetchFine(kind,priority) {
    if (kind.fine) return null
    return kind.coming??=unpack(FOLDER+kind.id+'.close.bin'+VERSION,priority).then(buffer=>{
      kind.fine=decodeLevels(buffer)[0]
      stale=true
    },error=>later(kind,error)).finally(()=>{kind.coming=null})
  }
  function later(kind,error) {
    console.warn('Could not load the small things. Retrying later.',kind.id,error)
    kind.again=performance.now()+15000
  }

  // ---- who walks into them
  // Like a street tile with the triangles of one thing, for collisions() in props.js. They are
  // made when somebody comes within a hand of it.
  function stop(i) {
    if (stops.has(i)) return
    const kind=kinds[rows.kind[i]], m=matrix(i), [x0,,z0,x1,,z1]=kind.box
    let left=Infinity, right=-Infinity, top=Infinity, bottom=-Infinity
    for (const [u,w] of [[x0,z0],[x1,z0],[x1,z1],[x0,z1]]) for (const v of [kind.box[1],kind.box[4]]) {
      const x=m[0]*u+m[3]*v+m[6]*w+m[9], z=m[2]*u+m[5]*v+m[8]*w+m[11]
      left=Math.min(left,x); right=Math.max(right,x)
      top=Math.min(top,z); bottom=Math.max(bottom,z)
    }
    const tile={tier:1,solid:false,left,top,right,bottom,cells:null,get collision() {
      const l=ready(i,Math.min(kind.walk,kind.own+kind.count-1)), g=model(i,l)
      const p=new Float32Array(3*g.n), q=new Int8Array(4*g.n), f=new Uint8Array(4*g.n), size=g.m
      settle(g,m,null,p,q,f,0)
      const out=new Float32Array(3*size), tags=new Uint8Array(size/3)
      for (let k=0;k<size;k++) for (let c=0;c<3;c++) out[3*k+c]=p[3*g.index[k]+c]
      for (let k=0;k<size;k+=3) tags[k/3]=f[4*g.index[k]+3]
      // The coarse shape until the model is there.
      if (l===kind.walk || kind.models) Object.defineProperty(tile,'collision',{value:{p:out,tags}})
      return {p:out,tags}
    }}
    stops.set(i,tile)
    nearby.add(tile)
  }
  function free(i) {
    nearby.delete(stops.get(i))
    stops.delete(i)
  }

  async function open() {
    const index=await json(FOLDER+'index.json'+VERSION)
    if (!index.kinds.length) return
    const [list,models]=await Promise.all([unpack(FOLDER+'places.bin?v=level5'),unpack(FOLDER+'far.bin'+VERSION)])
    far=decodeLevels(models)
    kinds=index.kinds
    rows=decodePlaces(list)
    now=new Uint8Array(rows.n).fill(NONE)
    cast=new Uint8Array(rows.n).fill(NONE)
    for (const kind of kinds) {
      kind.near=kind.beside=Infinity
      kind.close??=0
      kind.tall=kind.high>2.5
      kind.limits=limits(kind)
      // Low things have short shadows; on a phone they are only in the near half of the map.
      kind.cast=Math.max(mobile ? 38 : 60,Math.min(180,kind.high*(mobile ? 45 : 75)))
    }
    for (let i=0;i<rows.n;i++) {
      const kind=kinds[rows.kind[i]], c=cell(i), x=rows.at[3*i]/4096, y=rows.at[3*i+1]/4096, z=rows.at[3*i+2]/4096
      const box=new T.Box3(new T.Vector3(x-kind.radius,y-.3,z-kind.radius),new T.Vector3(x+kind.radius,y+kind.high,z+kind.radius))
      c.box.union(box)
      c[kind.tall ? 'tall' : 'low'].union(box)
    }
  }

  function picture(camera,jump) {
    clock=performance.now()
    showSheet(clock,jump)
    const solid=tilePairs ? solidTiles() : undefined
    for (const c of cells.values()) if (c.mainStrip?.mesh) c.mainStrip.mesh.userData.solidSite=solid && !c.mainStrip.holes
    if (change) {
      const share=(clock-change.since)/FADE
      if (jump || share>=1) finished()
      else progress(T.MathUtils.smootherstep(share,0,1))
    }
    const far=eye.distanceToSquared(camera.position)
    // More things beside one another than may have the finest level: who turns to others gives it to them.
    const turned=crowd && Math.abs(Math.sin((camera.rotation.y-looked)/2))>.12
    if (!stale && far<STEP*STEP && !turned) return
    eye.copy(camera.position)
    choose(camera,jump || far>24*24)
  }

  // For the loading screen of a phone (gpu-prepare.js): the squares come with the walk, and their shader then held up the picture.
  if (mobile) for (const layer of [0,1]) new Strip('Small things sample '+layer,material,{layer})
  // At High a square outgrows the shared empty light coordinates (gpu-one-kind.js) and has another layout: 1.3 s on an Android phone.
  if (mobile && !['low','balanced'].includes(startLook()?.lod)) new Strip('Small things sample bare',material).mesh.userData.bare=true
  return {
    group,
    // The models of what stands around a place. Awaited where a visitor arrives, not on his way.
    async update(point,better) {
      opening??=open().catch(error=>{
        console.warn('No small things',error)
        kinds=[]
      })
      await opening
      if (!rows) return
      const scale=stretch(better), jump=!at || Math.hypot(at.x-point.x,at.z-point.z)>24 || scale!==grown
      if (scale!==grown || !kinds[0].limits) {
        grown=scale
        for (const kind of kinds) kind.limits=limits(kind)
      }
      at={x:point.x,z:point.z}
      for (const kind of kinds) kind.near=kind.beside=Infinity
      gather(point)
      const first=[]
      for (const kind of kinds) {
        if (!kind.own || kind.again>performance.now()) continue
        if (kind.near===Infinity) {
          // Its things are far behind: the file stays in the browser's cache.
          if (kind.models && !stays() && !near.some(i=>kinds[rows.kind[i]]===kind && (now[i]<kind.own || cast[i]<kind.own))) kind.models=null
          continue
        }
        const job=fetchKind(kind,jump ? 0 : kind.near<1000 ? 1 : 2)
        if (jump && kind.near<1000) first.push(job)
        // On the way choice() asks for it. Here for somebody who arrives beside it.
        if (kind.close) {
          const far=kind.beside-kind.limits[0]
          if (jump && far<0) first.push(fetchFine(kind,0))
          else if (far>CLOSE+2*GATHER && !stays() && !near.some(i=>kinds[rows.kind[i]]===kind && now[i]===0)) kind.fine=null
        }
      }
      const beside=Math.min(...kinds.map(kind=>kind.beside))
      if (beside<sheet.gone+LEAD) {
        const job=askForSheet(jump ? 0 : beside<sheet.gone+8 ? 1 : 2)
        if (jump && beside<sheet.gone) first.push(job)
      }
      if (jump) {
        eye.set(Infinity,0,0)
        await Promise.all(first)
      }
    },
    // Before every picture. jump: behind the loading screen, or a view that nobody saw before.
    frame(camera,jump) {
      if (!rows) return
      picture(camera,jump)
      sorted()
    },
    // Whether the map of the sun lacks a shadow that is there now. It is drawn anew after
    // every metre of a walk in any case, so only for somebody who stands and waits.
    casting() {
      if (!casting || clock-casting.since<250) return false
      const answer=eye.distanceToSquared(casting)<1
      casting=null
      return answer
    },
    stats() {
      let triangles=0, draws=0, holes=0
      for (const s of strips) if (s.mesh.visible && s.mesh.layers.isEnabled(0)) {
        draws++
        triangles+=s.live/3
        holes+=(s.room.end-s.live)/3
      }
      const free=room.free.reduce((sum,[,n])=>sum+n,0), by=[0,0,0,0,0]
      if (rows) for (const i of near) if (now[i]!==NONE) by[now[i]]++
      return {rows:rows?.n ?? 0,near:near.length,levels:by,strips:strips.size,draws,triangles,holes,corners:room.size-free,pool:room.size,changing:change?.list.length ?? 0}
    },
  }
}
