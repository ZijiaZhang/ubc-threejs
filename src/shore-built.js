// Everything people built on the shore: stairs, towers, breakwater, groynes,
// toilets, tables, piles, rafts and ships. Unique things are meshes with a near
// and a far form, one file per place. All that repeats goes through the instancer.
import * as T from 'three'
import { thingsMaterial } from './shore-skins.js'
import { instancer } from './shore-things.js'
import { texture } from './assets.js'

// Files are fetched this much earlier than their things appear, and the things
// are kept this much longer than they show.
const AHEAD=110, KEEP=160, AT_HAND=60
// Blocks are seen one by one a long way along the breakwater. Further off a
// skin of facets stands for them.
const RUBBLE={desktop:[9,30,150],phone:[0,8,45]}

export function createShoreBuilt(scene,ctx) {
  const {manifest,codec,mobile,load}=ctx
  if (!manifest?.pieces) return {async update() {},stream:()=>false,setSky() {}}
  const group=new T.Group(), files=new Map(), things=ctx.index.things
  group.name='Shore built'
  scene.add(group)
  let sky='sun', mural

  const parts=(manifest.parts ?? []).map(p=>({...p,file:'built/parts.bin'}))
  if (things?.parts) for (const p of things.parts) {
    if (p.id<24 || p.id>31) continue
    parts.push({...p,file:things.file,cast:1,levels:p.levels.map((l,k)=>({...l,
      as:manifest.stones?.[p.id]?.[k] ?? l.as,
      desktop:RUBBLE.desktop[k] ?? 0,phone:RUBBLE.phone[k] ?? 0}))})
  }
  const many=ctx.index.files['built/rows.bin'] && parts.length
    ? instancer(scene,ctx,{name:'Shore built things',rows:'built/rows.bin',parts}) : null

  const pieces=manifest.pieces.map(p=>({...p,shown:null,levels:['near','far'].filter(k=>p[k])
    .map(k=>({key:k,limit:mobile ? p[k].phone : p[k].desktop,record:p[k].record,mesh:null}))
    .filter(l=>l.limit>0),start:(mobile ? p.start?.phone : p.start?.desktop) ?? 0})).filter(p=>p.levels.length)
  for (const p of pieces) p.reach=Math.max(...p.levels.map(l=>l.limit))

  // Metres on the map to the box around a piece.
  const away=(p,x,z)=>Math.hypot(Math.max(0,Math.abs(x-p.at[0])-p.half[0]),Math.max(0,Math.abs(z-p.at[2])-p.half[2]))
  function file(name,priority) {
    let f=files.get(name)
    if (!f) {
      f={data:null}
      f.wait=load(name,priority).then(data=>{f.data=data}).catch(error=>{
        files.delete(name)
        throw error
      })
      files.set(name,f)
    }
    return f.wait
  }
  function material(p) {
    if (p.kind==='ship') return thingsMaterial({far:true})
    if (p.kind!=='mural') return thingsMaterial()
    if (!mural) {
      // The wall is there before its paint.
      mural=new T.Texture()
      mural.colorSpace=T.SRGBColorSpace
      ctx.url(mobile ? 'built/mural-s.webp' : 'built/mural.webp').then(url=>texture(url,1,true)).then(map=>{
        mural.image=map.image
        mural.flipY=false
        mural.generateMipmaps=true
        mural.minFilter=T.LinearMipmapLinearFilter
        mural.anisotropy=ctx.renderer.capabilities.getMaxAnisotropy()
        mural.needsUpdate=true
        for (const q of pieces) if (q.kind==='mural') for (const l of q.levels) if (l.mesh) l.mesh.material=thingsMaterial({picture:mural})
      }).catch(error=>console.warn('The towers stay without paint',error))
    }
    return mural.image ? thingsMaterial({picture:mural}) : thingsMaterial()
  }
  function open(p,level) {
    const data=files.get(p.file)?.data
    if (!data) return null
    const g=codec.meshGeometry(codec.decodeMesh(data,level.record[0]),sky)
    const mesh=new T.Mesh(g,material(p)), ship=p.kind==='ship'
    mesh.name='Shore '+p.name+' '+level.key
    mesh.castShadow=!ship && p.cast!==false && level.key==='near'
    mesh.receiveShadow=!ship
    if (ship) {
      mesh.renderOrder=901
      mesh.frustumCulled=false
    }
    mesh.matrixAutoUpdate=false
    mesh.visible=false
    group.add(mesh)
    return level.mesh=mesh
  }
  function close(level) {
    group.remove(level.mesh)
    level.mesh.geometry.dispose()
    level.mesh=null
  }
  function choose(x,z) {
    let cast=false
    for (const p of pieces) {
      const d=away(p,x,z)
      let k=0
      while (k<p.levels.length && d>p.levels[k].limit*(p.shown===p.levels[k] ? 1.05 : 1)) k++
      let next=d<p.start*(p.shown ? .95 : 1) || p.sky && p.sky!==sky ? null : p.levels[k] ?? null
      // Until its own file is there, a place keeps what it showed before.
      if (next && !next.mesh && !open(p,next)) next=p.shown
      if (next!==p.shown) {
        if (p.shown) p.shown.mesh.visible=false
        if (next) next.mesh.visible=true
        if (p.shown?.mesh.castShadow || next?.mesh.castShadow) cast=true
        p.shown=next
      }
      for (const l of p.levels) if (l.mesh && l!==p.shown && d>l.limit+KEEP) close(l)
    }
    return cast
  }

  return {
    group,pieces,many,
    async update(point) {
      const near=new Map()
      for (const p of pieces) {
        const d=away(p,point.x,point.z)
        if (d<p.reach+AHEAD) near.set(p.file,Math.min(near.get(p.file) ?? Infinity,d))
      }
      for (const name of [...files.keys()]) if (!near.has(name) && files.get(name).data) files.delete(name)
      const wait=[many?.update(point)]
      for (const [name,d] of near) {
        const job=file(name,d<AT_HAND ? 0 : d<300 ? 1 : 2)
        if (d<AT_HAND) wait.push(job)
        else job.catch(error=>console.warn('Shore: later once more',error))
      }
      await Promise.all(wait)
      choose(point.x,point.z)
    },
    stream(camera) {
      const cast=choose(camera.position.x,camera.position.z)
      return many?.stream(camera) || cast
    },
    setSky(key) {
      if (key===sky) return
      sky=key
      many?.setSky(key)
      for (const p of pieces) for (const l of p.levels) l.mesh?.geometry.userData.setSky?.(key)
    },
    count() {
      const shown=pieces.filter(p=>p.shown?.mesh).map(p=>p.shown.mesh)
      const sum=many?.count() ?? {draws:0,triangles:0,rows:0}
      return {draws:sum.draws+shown.length,triangles:sum.triangles+shown.reduce((s,m)=>s+m.geometry.index.count/3,0),rows:sum.rows}
    },
  }
}
