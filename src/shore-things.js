// Everything loose on the shore: driftwood, boulders, cobbles, wrack. Also the
// instancer that the built things use for their stones, benches and rafts.
import { beside } from './beside.js'
import * as T from 'three'
import { thingsMaterial } from './shore-skins.js'
import { plantUsage } from './plant-geometry.js'
import { inView } from './assets.js'
import { sandDrifts } from './shore-drifts.js'

const NONE=255, MARGIN=12, PAD=22, FIRST={sun:1,gold:4,night:7}

// parts: [{id, radius, half, file, levels:[{record:[offset,bytes],desktop,phone}], cast}]
//   levels may name another part to be drawn instead: as:[id,[x,y,z]],
//          few the same for phones
//   half   half length of a long part along its own x, for the distance to its
//          nearest end; cast is the number of levels that throw a shadow.
// rows:   an SHI1 file, or rows that are already decoded.
// Fills one InstancedMesh per part and level with what is near and in view.
export function instancer(scene,ctx,{name,parts,rows:source,cast=2}) {
  const {codec,mobile,load}=ctx, wear=thingsMaterial({instanced:true})
  const group=new T.Group(), slots=[], byPart=new Map()
  group.name=name
  scene.add(group)
  let rows, level, near=new Int32Array(0), count=0, sky='sun', dirty=true, opening, reach=0, sized
  const eye=new T.Vector3(Infinity), look=new T.Quaternion()

  for (const part of parts) {
    const levels=part.levels.map((l,k)=>({limit:mobile ? l.phone : l.desktop,k})).filter(l=>l.limit>0)
    if (!levels.length) continue
    const mine=levels.map(({limit,k})=>{
      const slot={part,k,fits:new Map(),record:part.levels[k].record,limit,ids:new Int32Array(0),next:[],mesh:null,data:null,
        cast:k<(part.cast ?? cast)}
      slots.push(slot)
      return slot
    })
    byPart.set(part.id,mine)
    reach=Math.max(reach,...levels.map(l=>l.limit))
  }
  // Far away one shape stands for all of its kind: as=[part, scale of its axes].
  // The other part may itself be drawn as a third.
  for (const [id,mine] of byPart) for (const slot of mine) {
    let to=slot, fit=[1,1,1]
    for (let n=0;n<4;n++) {
      const l=to.part.levels[slot.k], [other,scale]=(mobile && l.few || l.as) ?? []
      const next=byPart.get(other)?.find(s=>s.k===slot.k)
      if (!next || next===to) break
      fit=fit.map((v,c)=>v*scale[c])
      to=next
    }
    slot.to=to
    if (to!==slot) to.fits.set(id,fit)
  }

  async function open(priority) {
    // Decode a file once, however many of its parts are in use.
    const files=[...new Set(parts.map(p=>p.file))]
    const [table,...buffers]=await Promise.all([
      typeof source==='string' ? load(source,priority).then(async buffer=>{
        // The worker takes the packet with it, so give it a copy: the rows are 2 MB at most.
        try {return await (beside('rows',{buffer:buffer.slice(0)}) ?? codec.decodeRows(buffer))} catch {return codec.decodeRows(buffer)}
      }) : source,
      ...files.map(f=>load(f,priority))])
    const packets=new Map(files.map((f,i)=>[f,buffers[i]]))
    for (const s of slots) if (s.to===s) s.data=codec.decodeMesh(packets.get(s.part.file),s.record[0])
    rows=table
    level=new Uint8Array(rows.n).fill(NONE)
    // Half axis of long things on the map; the rest is a circle.
    sized=new Float32Array(3*rows.n)
    const m=new Float32Array(16)
    for (let i=0;i<rows.n;i++) {
      const part=byPart.get(rows.part[i])?.[0].part
      if (!part) continue
      const s=rows.scale, half=part.half ?? 0
      if (half) {
        codec.rowMatrix(rows,i,m)
        sized[3*i]=m[0]*half
        sized[3*i+1]=m[2]*half
        sized[3*i+2]=.3
      } else sized[3*i+2]=part.radius*Math.max(s[3*i],s[3*i+1],s[3*i+2])
    }
  }
  // Metres on the map from the eye to the nearest point of a thing.
  function away(i,x,z) {
    let dx=x-rows.x[i], dz=z-rows.z[i]
    const ax=sized[3*i], az=sized[3*i+1], l=ax*ax+az*az
    if (l>0) {
      const t=Math.max(-1,Math.min(1,(dx*ax+dz*az)/l))
      dx-=t*ax
      dz-=t*az
    }
    return Math.max(0,Math.hypot(dx,dz)-sized[3*i+2])
  }
  const share=flags=>{const v=flags>>3&3;return v===0 ? 1 : v===1 ? .5 : .25}

  // The rows within reach of the next steps. Called every eight metres.
  function gather(point) {
    const found=[]
    for (const t of rows.tiles) {
      const x0=t.i*codec.TILE, z0=t.j*codec.TILE
      if (Math.hypot(Math.max(0,x0-point.x,point.x-x0-codec.TILE),Math.max(0,z0-point.z,point.z-z0-codec.TILE))>reach+MARGIN+12) continue
      for (let i=t.first;i<t.first+t.count;i++) {
        const mine=byPart.get(rows.part[i])
        if (mine && away(i,point.x,point.z)<mine.at(-1).limit*share(rows.flags[i])+MARGIN) found.push(i)
      }
    }
    const kept=new Set(found)
    for (let k=0;k<count;k++) if (!kept.has(near[k])) level[near[k]]=NONE
    near=Int32Array.from(found)
    count=near.length
    dirty=true
  }
  function grow(slot,size) {
    const old=slot.mesh, {data}=slot, capacity=Math.max(16,2**Math.ceil(Math.log2(size*1.25)))
    const g=new T.BufferGeometry()
    const from=old?.geometry.attributes
    g.setAttribute('position',from?.position ?? new T.BufferAttribute(data.position,3))
    g.setAttribute('normal',from?.normal ?? new T.BufferAttribute(data.normal,4,true))
    g.setAttribute('ink',from?.ink ?? new T.BufferAttribute(data.ink,4,true))
    if (data.uv) g.setAttribute('uv',from?.uv ?? new T.BufferAttribute(data.uv,2))
    g.setIndex(old?.geometry.index ?? new T.BufferAttribute(data.index,1))
    for (const key of ['bakedLight','tint'])
      g.setAttribute(key,new T.InstancedBufferAttribute(new Uint8Array(4*capacity),4,true).setUsage(plantUsage))
    const mesh=new T.InstancedMesh(g,old?.material ?? wear,capacity)
    mesh.instanceMatrix.setUsage(plantUsage)
    mesh.name=name+' '+slot.part.id
    mesh.castShadow=slot.cast
    mesh.receiveShadow=true
    mesh.boundingSphere=new T.Sphere()
    g.boundingSphere=new T.Sphere(new T.Vector3(),slot.part.radius)
    group.add(mesh)
    if (old) {
      group.remove(old)
      old.geometry.dispose()
      old.dispose()
    }
    slot.mesh=mesh
    slot.ids=new Int32Array(0)
  }
  function fill(slot) {
    const {next,ids}=slot, n=next.length
    let same=n===ids.length
    for (let k=0;same && k<n;k++) same=next[k]===ids[k]
    if (same) return false
    if (n && (!slot.mesh || slot.mesh.instanceMatrix.count<n)) grow(slot,n)
    slot.ids=Int32Array.from(next)
    const {mesh}=slot
    if (!mesh) return false
    mesh.count=n
    mesh.visible=n>0
    if (!n) return slot.cast
    const matrix=mesh.instanceMatrix, light=mesh.geometry.attributes.bakedLight, tint=mesh.geometry.attributes.tint
    let x0=Infinity,y0=Infinity,z0=Infinity,x1=-Infinity,y1=-Infinity,z1=-Infinity,r=0
    for (let k=0;k<n;k++) {
      const i=next[k], s=rows.scale
      codec.rowMatrix(rows,i,matrix.array,16*k)
      const fit=slot.fits.get(rows.part[i])
      if (fit) for (let c=0;c<12;c++) matrix.array[16*k+c]*=fit[c>>2]
      tint.array[4*k]=rows.tint[3*i]
      tint.array[4*k+1]=rows.tint[3*i+1]
      tint.array[4*k+2]=rows.tint[3*i+2]
      tint.array[4*k+3]=i*37&255
      x0=Math.min(x0,rows.x[i]); x1=Math.max(x1,rows.x[i])
      y0=Math.min(y0,rows.y[i]); y1=Math.max(y1,rows.y[i])
      z0=Math.min(z0,rows.z[i]); z1=Math.max(z1,rows.z[i])
      r=Math.max(r,slot.part.radius*Math.max(s[3*i],s[3*i+1],s[3*i+2]))
    }
    mesh.boundingSphere.center.set((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)
    mesh.boundingSphere.radius=Math.hypot(x1-x0,y1-y0,z1-z0)/2+r
    shine(slot)
    for (const a of [matrix,tint]) {
      a.clearUpdateRanges()
      a.addUpdateRange(0,n*a.itemSize)
      a.needsUpdate=true
    }
    return slot.cast
  }
  function shine(slot) {
    if (!slot.mesh || !slot.ids.length) return
    const a=slot.mesh.geometry.attributes.bakedLight, from=rows.light, start=FIRST[sky] ?? 1
    slot.ids.forEach((i,k)=>{
      a.array[4*k]=from[10*i+start]
      a.array[4*k+1]=from[10*i+start+1]
      a.array[4*k+2]=from[10*i+start+2]
      a.array[4*k+3]=from[10*i]
    })
    a.clearUpdateRanges()
    a.addUpdateRange(0,4*slot.ids.length)
    a.needsUpdate=true
  }
  let casting=[], thrown=[]
  function choose(camera) {
    const {x,z}=camera.position
    for (const s of slots) s.next.length=0
    casting.length=0
    for (let k=0;k<count;k++) {
      const i=near[k], mine=byPart.get(rows.part[i]), size=share(rows.flags[i]), d=away(i,x,z), old=level[i]
      let l=0
      // A level lasts four per cent beyond its distance, so that it does not
      // flicker between two while one sways on the spot.
      while (l<mine.length && d>mine[l].limit*size*(l===old ? 1.04 : 1)) l++
      if (l===mine.length) {level[i]=NONE;continue}
      level[i]=l
      const rx=Math.abs(sized[3*i])+sized[3*i+2], rz=Math.abs(sized[3*i+1])+sized[3*i+2]
      const seen=pad=>inView(camera,rows.x[i]-rx,rows.z[i]-rz,rows.x[i]+rx,rows.z[i]+rz,pad)
      const slot=mine[l]
      if (!slot.cast) {
        if (seen(3)) slot.to.next.push(i)
        continue
      }
      // A low thing throws a short shadow, also when it lies on others.
      if (!seen(Math.min(PAD,8+5*(slot.part.high ?? PAD)*rows.scale[3*i+1]))) continue
      // Beside the view only the shadow of a thing can show, and for that
      // its next coarser shape will do.
      const plain=mine[l+1]
      ;(plain?.cast && !seen(3) ? plain : slot).to.next.push(i)
      // Beyond the reach of the sun's map (240 m) a thing that comes or goes changes nothing in it.
      if (d<260) casting.push(i)
    }
    for (const s of slots) fill(s)
    // New shadows only when other things throw them, not for each new shape.
    let changed=casting.length!==thrown.length
    for (let k=0;!changed && k<casting.length;k++) changed=casting[k]!==thrown[k]
    ;[casting,thrown]=[thrown,casting]
    return changed
  }
  return {
    group,
    get rows() { return rows },
    get near() { return near },
    async update(point,priority=0) {
      if (!rows) {
        opening??=open(priority).catch(error=>{opening=null;throw error})
        await opening
      }
      gather(point)
    },
    stream(camera) {
      if (!rows) return false
      // Half a metre or two degrees since the last choice.
      if (!dirty && eye.distanceToSquared(camera.position)<.25 && look.angleTo(camera.quaternion)<.035) return false
      dirty=false
      eye.copy(camera.position)
      look.copy(camera.quaternion)
      return choose(camera)
    },
    setSky(key) {
      sky=key
      if (rows) for (const s of slots) shine(s)
    },
    count:()=>slots.reduce((sum,s)=>{
      const n=s.mesh?.visible ? s.mesh.count : 0
      return {draws:sum.draws+(n>0),triangles:sum.triangles+n*(s.data?.index.length ?? 0)/3,rows:sum.rows+n}
    },{draws:0,triangles:0,rows:0}),
  }
}

export function createShoreThings(scene,ctx) {
  const {manifest}=ctx
  if (!manifest?.parts || !ctx.index.files['things/rows.bin'])
    return {async update() {},stream:()=>false,setSky() {}}
  const things=instancer(scene,ctx,{name:'Shore things',rows:'things/rows.bin',
    // A log, a pole or a stone as far off as the sun's map reaches throws its shadow too. With the sun at 7.5 degrees that of a log is 6 m long, and
    // from the air nearly every log was of the third shape, which threw none.
    parts:manifest.parts.map(p=>({...p,file:manifest.file,cast:!ctx.mobile && p.levels.length>2 ? 3 : 2}))})
  const trunks=new Map(manifest.parts.filter(p=>p.trunk).map(p=>[p.id,p.trunk]))
  const sand=trunks.size && ctx.ground?.shore ? sandDrifts(scene,ctx,trunks) : null
  return {
    things,sand,parts:manifest.parts,
    update:point=>things.update(point),
    stream(camera) {
      const cast=things.stream(camera)
      if (things.rows) sand?.stream(things.rows,things.near,camera)
      return cast
    },
    setSky(key) {
      things.setSky(key)
      sand?.refresh()
    },
  }
}
