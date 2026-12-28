// The ground of the shore: sand, bare cliff, the wood on the slope, the shallow
// sea and the land behind the northern beaches. It takes the place of whole old
// faces (faces.json), whose corners along the seam it keeps to the bit.
// Tools: tools/shore/ground (surface, zones, mesh, light, pack).
import * as THREE from 'three'
import { inView, json } from './assets.js'
import { mobile } from './device.js'
import { boundTerrain } from './terrain-fallback.js'
import { shoreOn, shoreIndex, shoreLoad, shoreUrl } from './shore-files.js'
import { eastCoast } from './shore-east.js'
import { stays, lanes } from './film-shelf.js'

const TILE=128, MAGIC=0x31474853, DEPTH=4
// Level 0 up to NEAR, level 1 as far as the old cells.
const NEAR=mobile ? 40 : 150, KEEP=mobile ? 58 : 190
const SKY={sun:0,gold:1,night:2}
const surfaces={0:'grass',1:'grass',2:'grass',5:'grass',10:'gravel',15:'asphalt'}

// Faces taken over by the shore collapse to a point. Their numbers stay, so
// that the light charts of the other faces still fit. ranges: [from,to,...] of
// source face numbers, ascending. Comes right after openGround.
export function closeFaces(data,ranges) {
  const {index,sources}=data, half=ranges.length/2
  const out=index.slice(), order=new Uint32Array(index.length/3)
  for (let t=0;t<order.length;t++) {
    const source=order[t]=sources ? sources[t] : t
    let a=0, b=half
    while (a<b) {
      const m=(a+b)>>1
      if (ranges[2*m+1]<=source) a=m+1
      else b=m
    }
    if (a<half && ranges[2*a]<=source) out[3*t+1]=out[3*t+2]=out[3*t]
  }
  data.index=out
  data.sources=order
}

// One piece of tools/shore/ground/pack.py. The light planes stay packed, one
// time of day at a time is unpacked for the renderer.
export function decodePiece(buffer,start=0) {
  const head=new DataView(buffer,start,24)
  if (head.getUint32(0,true)!==MAGIC) throw Error('Not a shore ground file')
  const [n,count,far,exact]=[4,8,12,16].map(at=>head.getUint32(at,true))
  const i=head.getInt16(20,true), j=head.getInt16(22,true), x0=i*TILE, z0=j*TILE
  let at=start+24
  const bytes=new Uint8Array(buffer)
  const xyz=new Float32Array(3*n)
  for (const [axis,scale,base] of [[0,.01,x0],[1,.005,0],[2,.01,z0]]) {
    for (let v=0,value=0;v<n;v++) {
      const code=bytes[at+v] | bytes[at+n+v]<<8
      value+=(code>>>1)^-(code&1)
      xyz[3*v+axis]=value*scale+base
    }
    at+=2*n
  }
  function plane(target,step,offset) {
    for (let v=0,value=0;v<n;v++) target[v*step+offset]=value=(value+bytes[at+v])&255
    at+=n
  }
  const ns=new Int8Array(3*n), finish=new Uint8Array(2*n), shore=new Uint8Array(4*n)
  plane(ns,3,0)
  plane(ns,3,2)
  for (let v=0;v<n;v++) ns[3*v+1]=Math.round(Math.sqrt(Math.max(0,16129-ns[3*v]**2-ns[3*v+2]**2)))
  plane(finish,2,0)
  plane(finish,2,1)
  for (let c=0;c<4;c++) plane(shore,4,c)
  const light=at
  at+=14*n
  at+=(start-at)&3
  const numbers=new Uint32Array(buffer.slice(at,at+4*exact))
  at+=4*exact
  const kept=new Float32Array(buffer.slice(at,at+12*exact))
  at+=12*exact
  for (let e=0;e<exact;e++) xyz.set(kept.subarray(3*e,3*e+3),3*numbers[e])
  const index=n<65536 ? new Uint16Array(count) : new Uint32Array(count)
  const faces=count/3, back=at+count
  for (let c=0,top=0,out=0;c<count;c++) {
    const code=bytes[at+(c%3)*faces+(c/3|0)]
    if (code===0) index[c]=top++
    else if (code<255) index[c]=index[c-code]
    else {
      index[c]=top-(bytes[back+out] | bytes[back+far+out]<<8)
      out++
    }
  }
  function sky(key) {
    const baked=new Uint8Array(4*n), shade=new Uint8Array(4*n)
    const read=(p,target,offset)=>{
      const from=light+p*n
      for (let v=0,value=0;v<n;v++) target[4*v+offset]=value=(value+bytes[from+v])&255
    }
    read(0,baked,3)
    // Red and blue are kept as differences to green.
    const p=1+3*SKY[key]
    read(p,baked,1)
    read(p+1,baked,0)
    read(p+2,baked,2)
    for (let v=0;v<4*n;v+=4) {
      baked[v]+=baked[v+1]
      baked[v+2]+=baked[v+1]
    }
    read(10+SKY[key],shade,0)
    read(13,shade,1)
    return {baked,shade}
  }
  return {i,j,n,xyz,ns,finish,shore,index,sky}
}

// Heights and materials under one piece, in squares of four metres.
const CELLS=TILE/4+2
function sampler(piece) {
  const {xyz,ns,finish,shore,index}=piece, x0=piece.i*TILE-4, z0=piece.j*TILE-4
  let starts, list
  function bins() {
    const at=(value,base)=>Math.max(0,Math.min(CELLS-1,Math.floor((value-base)/4)))
    starts=new Uint32Array(CELLS*CELLS+1)
    for (let pass=0;pass<2;pass++) {
      for (let t=0;t<index.length;t+=3) {
        const a=3*index[t], b=3*index[t+1], c=3*index[t+2]
        const i0=at(Math.min(xyz[a],xyz[b],xyz[c])-1e-3,x0), i1=at(Math.max(xyz[a],xyz[b],xyz[c])+1e-3,x0)
        const j0=at(Math.min(xyz[a+2],xyz[b+2],xyz[c+2])-1e-3,z0), j1=at(Math.max(xyz[a+2],xyz[b+2],xyz[c+2])+1e-3,z0)
        for (let j=j0;j<=j1;j++) for (let i=i0;i<=i1;i++) {
          if (pass) list[--starts[j*CELLS+i]]=t
          else starts[j*CELLS+i]++
        }
      }
      if (pass) break
      for (let k=1;k<starts.length;k++) starts[k]+=starts[k-1]
      list=new Uint32Array(starts[starts.length-1])
    }
  }
  return function sample(x,z) {
    const i=Math.floor((x-x0)/4), j=Math.floor((z-z0)/4)
    if (i<0 || j<0 || i>=CELLS || j>=CELLS) return null
    if (!starts) bins()
    for (let k=starts[j*CELLS+i],end=starts[j*CELLS+i+1];k<end;k++) {
      const t=list[k], a=3*index[t], b=3*index[t+1], c=3*index[t+2]
      const dx=x-xyz[a], dz=z-xyz[a+2]
      const abx=xyz[b]-xyz[a], abz=xyz[b+2]-xyz[a+2], acx=xyz[c]-xyz[a], acz=xyz[c+2]-xyz[a+2]
      const det=abx*acz-acx*abz
      if (Math.abs(det)<1e-9) continue
      const wb=(dx*acz-dz*acx)/det, wc=(dz*abx-dx*abz)/det, wa=1-wb-wc
      if (wb<-1e-5 || wc<-1e-5 || wa<-1e-5) continue
      const p=index[t], q=index[t+1], r=index[t+2], kind=finish[2*p]
      const weight=c=>shore[4*p+c]*wa+shore[4*q+c]*wb+shore[4*r+c]*wc
      const detail=(finish[2*p+1]*wa+finish[2*q+1]*wb+finish[2*r+1]*wc)/255
      let y=xyz[a+1]*wa+xyz[b+1]*wb+xyz[c+1]*wc, surface=surfaces[kind]
      if (kind===19) {
        // One wades on the bed under the sheet, which is flat but for the creek.
        const deep=DEPTH*weight(0)/255
        y-=deep
        surface=deep>.35 ? 'water' : weight(1)>150 ? 'gravel' : 'sand'
      } else if (kind===9) {
        surface=detail>.5 || weight(1)>140 ? 'gravel' : weight(0)>140 ? 'grass' : 'sand'
      }
      return {
        y,surface,kind,order:-1,edgeDistance:Infinity,verge:surface==='grass' && kind!==9 ? detail : 0,
        nx:(ns[a]*wa+ns[b]*wb+ns[c]*wc)/127,nz:(ns[a+2]*wa+ns[b+2]*wb+ns[c+2]*wc)/127,
      }
    }
    return null
  }
}

export function shoreGround(scene,material) {
  if (!shoreOn) return null
  let sky='sun', eye=null, dirty=false, known, faces
  const tiles=new Map(), blocks=new Map(), old=new Set()
  const east=eastCoast(scene,material)
  const name=(i,j)=>i+'_'+j
  const distance=(t,x,z)=>Math.hypot(Math.max(0,t.x0-x,x-t.x1),Math.max(0,t.z0-z,z-t.z1))

  function list() {
    return known??=shoreIndex().then(index=>{
      const {ground}=index
      if (!ground?.tiles) throw Error('The shore index has no ground')
      for (const [i,j,x0,y0,z0,x1,y1,z1,detail] of ground.tiles)
        tiles.set(name(i,j),{i,j,x0,y0,z0,x1,y1,z1,detail,cells:[],mesh:[null,null],piece:[null,null],retry:0})
      for (const [cell,at] of Object.entries(ground.cells))
        for (const [i,j] of at) tiles.get(name(i,j)).cells.push(cell)
      return ground
    }).catch(error=>{
      known=null
      throw error
    })
  }

  function meshFor(tile,level) {
    const piece=tile.piece[level], g=new THREE.BufferGeometry(), light=piece.sky(sky)
    const set=(key,array,size,normalised)=>g.setAttribute(key,new THREE.BufferAttribute(array,size,normalised))
    set('position',piece.xyz,3)
    set('normal',piece.ns,3,true)
    set('finish',piece.finish,2)
    set('shore',piece.shore,4,true)
    set('bakedLight',light.baked,4,true)
    set('shade',light.shade,4,true)
    g.setIndex(new THREE.BufferAttribute(piece.index,1))
    g.computeBoundingSphere()
    const mesh=new THREE.Mesh(g,material)
    if (mobile) boundTerrain(mesh)
    mesh.name='Shore '+tile.i+' '+tile.j+' '+level
    mesh.receiveShadow=true
    mesh.matrixAutoUpdate=false
    mesh.visible=false
    scene.add(mesh)
    return mesh
  }
  function drop(tile,level) {
    const mesh=tile.mesh[level]
    tile.piece[level]=null
    if (level===0) tile.sample0=null
    else tile.sample1=null
    if (!mesh) return
    scene.remove(mesh)
    mesh.geometry.dispose()
    mesh.dispose?.()
    tile.mesh[level]=null
  }

  // All tiles of a 512 m block come together, coarse.
  function block(id,priority) {
    let b=blocks.get(id)
    if (!b) blocks.set(id,b={})
    if (b.ready) return b.ready
    return b.ready=shoreLoad('ground/1/'+id+'.bin',priority).then(buffer=>{
      const head=new Uint32Array(buffer,0,1+2*new Uint32Array(buffer,0,1)[0])
      for (let k=0;k<head[0];k++) {
        const piece=decodePiece(buffer,head[1+2*k]), tile=tiles.get(name(piece.i,piece.j))
        tile.piece[1]=piece
        tile.sample1=sampler(piece)
        tile.mesh[1]=meshFor(tile,1)
      }
      if (id==='4_-3') east.build([-12,-11,-10,-9].map(j=>tiles.get(name(17,j)).piece[1]),sky)
      show()
      dirty=true
    }).catch(error=>{
      b.ready=null
      throw error
    })
  }
  const blockOf=tile=>name(tile.i>>2,tile.j>>2)

  function fine(tile,priority) {
    if (tile.piece[0] || !tile.detail) return Promise.resolve()
    return tile.request??=shoreLoad('ground/0/'+name(tile.i,tile.j)+'.bin',priority).then(buffer=>{
      if (!eye || distance(tile,eye.x,eye.z)>KEEP) return
      tile.piece[0]=decodePiece(buffer)
      tile.sample0=sampler(tile.piece[0])
      tile.mesh[0]=meshFor(tile,0)
      show()
      dirty=true
    }).finally(()=>{ tile.request=null })
  }

  // The rims of both levels are equal, so tiles change over one by one. A tile
  // waits until none of its cells still shows its own old faces.
  function show() {
    east.show(eye)
    for (const tile of tiles.values()) {
      const [near,far]=tile.mesh
      if (!near && !far) continue
      const free=!tile.cells.length || !tile.cells.every(cell=>old.has(cell))
      const reach=!eye || distance(tile,eye.x,eye.z)<=(eye.distant ? 790 : 585)+48
      const d=eye ? distance(tile,eye.x,eye.z) : Infinity
      tile.close=!!near && d<=(tile.close ? NEAR*1.08 : NEAR)
      if (near) near.visible=free && tile.close
      if (far) far.visible=free && reach && !tile.close
    }
  }

  // Ranges of old faces to switch off in a cell, once its new ground is there.
  // null: the cell keeps its old ground. There is never a hole.
  async function ready(cell) {
    try {
      const ground=await list()
      const at=ground.cells[cell]
      if (!at) return null
      faces??=shoreUrl('ground/faces.json').then(url=>json(url,0)).catch(error=>{
        faces=null
        throw error
      })
      const needed=new Set(at.map(([i,j])=>blockOf(tiles.get(name(i,j)))))
      const [ranges]=await Promise.all([faces,...[...needed].map(id=>block(id,0))])
      old.delete(cell)
      show()
      return ranges[cell].ranges
    } catch (error) {
      console.warn('The shore keeps its old ground in '+cell,error)
      old.add(cell)
      show()
      return null
    }
  }

  function find(x,z) {
    let best=null
    // Whole old faces moved over, so a tile can reach over its line.
    for (const [dx,dz] of [[0,0],[-6,0],[6,0],[0,-6],[0,6]]) {
      const tile=tiles.get(name(Math.floor((x+dx)/TILE),Math.floor((z+dz)/TILE)))
      if (!tile || tile===best || x<tile.x0 || x>tile.x1 || z<tile.z0 || z>tile.z1) continue
      best=tile
      if (!(tile.mesh[0]?.visible || tile.mesh[1]?.visible)) continue
      const hit=(tile.sample0 ?? tile.sample1)?.(x,z)
      if (hit) return hit
    }
    return null
  }
  const sample=(x,z)=>find(x,z) ?? undefined

  async function update({x,z},distant=true) {
    eye={x,z,distant}
    try { await list() } catch { return }
    show()
    const close=[...tiles.values()].filter(tile=>distance(tile,x,z)<=Math.min(NEAR,44))
    for (const tile of tiles.values()) {
      if (tile.mesh[0] && distance(tile,x,z)>KEEP && !stays()) drop(tile,0)
    }
    // A lost file leaves the coarse tile in place.
    await Promise.all(close.map(tile=>fine(tile,0).catch(error=>console.warn('Coarse shore ground',tile.i,tile.j,error))))
    show()
  }

  let pending=0
  function stream(camera,distant=true,turning=false) {
    if (!eye) return false
    const {x,z}=camera.position, now=performance.now()
    eye={x,z,distant}
    if (!turning && known) {
      let best=null, cost=Infinity
      for (const tile of tiles.values()) {
        if (!tile.detail || tile.piece[0] || tile.request || now<tile.retry) continue
        const d=distance(tile,x,z)
        if (d>NEAR) continue
        const value=d+(inView(camera,tile.x0,tile.z0,tile.x1,tile.z1,10) ? 0 : 60)
        if (value<cost) {
          best=tile
          cost=value
        }
      }
      if (best && pending<lanes(2)) {
        pending++
        fine(best,1).catch(error=>{
          best.retry=performance.now()+5000
          console.warn('Shore ground will retry',best.i,best.j,error)
        }).finally(()=>{ pending-- })
      }
    }
    show()
    const changed=dirty
    dirty=false
    return changed
  }

  function setSky(key) {
    if (key===sky || !(key in SKY)) return
    sky=key
    east.setSky(key)
    for (const tile of tiles.values()) for (const level of [0,1]) {
      const mesh=tile.mesh[level]
      if (!mesh) continue
      const light=tile.piece[level].sky(sky), {bakedLight,shade}=mesh.geometry.attributes
      bakedLight.array.set(light.baked)
      shade.array.set(light.shade)
      bakedLight.needsUpdate=shade.needsUpdate=true
    }
  }

  const height=(x,z)=>find(x,z)?.y
  return {ready,sample,update,stream,setSky,height,tiles}
}
