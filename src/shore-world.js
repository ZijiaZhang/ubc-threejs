// The shore of Point Grey: driftwood, stairs, towers, breakwater and cliff
// woods. The ground itself belongs to terrain-cells.js and shore-ground.js.
// Every module stands alone. A lost file costs its things, never the walk.
import { stored } from './dawn.js'
import { mobile } from './device.js'
import * as codec from './shore-codec.js'
import { shoreOn, shoreIndex, shoreLoad, shoreUrl, shoreCoast } from './shore-files.js'
import { shoreWalk } from './shore-walk.js'
import { createShoreThings } from './shore-things.js'
import { createShoreBuilt } from './shore-built.js'
import { createShoreWoods, offerForest } from './shore-woods.js'
import { crestHeights } from './shore-crest.js'

const TILE=codec.TILE
// Metres from the strip at which a part is made. The wood shows over the roofs as
// far as the air is clear. What lies on the beach is hidden behind the cliff.
const REACH={woods:760,things:300,built:300}, PATHS=300
const PARTS={things:createShoreThings,built:createShoreBuilt,woods:createShoreWoods}
// Nobody waits longer than this for a slow or lost file.
const PATIENCE=15000
const later=time=>new Promise(resolve=>setTimeout(resolve,time))

// {update, stream, setSky, floor, blocked, surface, perch, sea} for main.js and walk.js.
// createShoreX(scene, ctx) gives {update(point,distant), stream(camera,distant,
// turning), setSky(key)}; ctx is made in start().
export function createShore(scene,state,{ground,trees,camera,renderer}) {
  const walk=shoreWalk(), parts=new Map(), warned=new Set()
  const none={modules:{},walk,update:async()=>{},stream:()=>false,setSky(){},
    floor:()=>undefined,blocked:()=>false,surface:()=>undefined,perch:()=>false,sea:()=>undefined}
  offerForest(scene,{mobile,state})
  if (!shoreOn) return none
  crestHeights((x,z)=>ground.shore?.height?.(x,z))
  let index, ctx

  function warn(name,error) {
    if (warned.has(name)) return
    warned.add(name)
    console.warn('The shore goes on without '+name,error)
  }
  // The nearest place on the waterline and how far it is, for the sound.
  let line, water={x:Infinity,z:0}
  function sea(x,z) {
    if (!line) {
      line=[]
      shoreCoast().then(coast=>{
        line=coast.sea.map(([x0,z0,...steps])=>{
          const points=[[x0,z0]]
          for (let k=0;k<steps.length;k+=2) points.push([points.at(-1)[0]+steps[k],points.at(-1)[1]+steps[k+1]])
          return points
        })
        water={x:Infinity,z:0}
      }).catch(error=>warn('the sound of the sea',error))
    }
    if (Math.hypot(x-water.x,z-water.z)<.5) return water.to
    let to, best=Infinity
    for (const points of line) for (let i=0;i<points.length;i++) {
      const [ax,az]=points[i], [bx,bz]=points[(i+1)%points.length], dx=bx-ax, dz=bz-az
      const t=Math.min(1,Math.max(0,((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz || 1)))
      const distance=Math.hypot(ax+t*dx-x,az+t*dz-z)
      if (distance<best) { best=distance; to={x:ax+t*dx,z:az+t*dz,distance} }
    }
    water={x,z,to}
    return to
  }
  // Tiles of the strip as [i, j, i, j, ...] of 128 m.
  function distance({x,z}) {
    let best=Infinity
    for (let k=0;k<index.strip.length;k+=2) {
      const x0=index.strip[k]*TILE, z0=index.strip[k+1]*TILE
      best=Math.min(best,Math.hypot(Math.max(0,x0-x,x-x0-TILE),Math.max(0,z0-z,z-z0-TILE)))
    }
    return best
  }
  function height(x,z) {
    return ground.shore?.height?.(x,z) ?? ground.sample(x,z)?.y
  }
  function start(name) {
    const part=parts.get(name) ?? {}
    parts.set(name,part)
    if (part.api) return part
    ctx??={index,load:shoreLoad,url:shoreUrl,height,codec,state,camera,renderer,mobile,ground,trees,modules:{}}
    part.api=ctx.modules[name]=PARTS[name](scene,{...ctx,manifest:index[name] ?? null})
    part.api.setSky(stored(state.light))
    return part
  }
  async function run(name,point) {
    try {
      const part=start(name)
      await part.api.update(point,state.distant)
      part.ready=true
      warned.delete(name)
    } catch (error) { warn(name,error) }
  }
  // Steps and rails. Asked for again after the next eight metres if they fail.
  const files=new Map()
  function paths() {
    return Promise.all(Object.keys(PARTS).map(async name=>{
      const file=name+'/walk.bin'
      if (!index.files[file] || files.get(file)) return
      files.set(file,true)
      try { walk.add({...codec.decodeWalk(await shoreLoad(file,0)),loose:name!=='built'}) }
      catch (error) {
        files.delete(file)
        warn('the walking rows of '+name,error)
      }
    }))
  }

  return {
    walk,floor:walk.floor,blocked:walk.blocked,surface:walk.surface,perch:walk.perch,sea,
    get modules() { return ctx?.modules ?? {} },
    async update(point) {
      try { index??=await shoreIndex() }
      catch (error) { return warn('its index',error) }
      if (!index.strip) return
      const away=distance(point)
      // Modules that exist hear of every step, so that they can let go again.
      const jobs=Object.keys(PARTS).filter(name=>away<REACH[name] || parts.get(name)?.api).map(name=>run(name,point))
      if (away<PATHS) jobs.push(paths())
      await Promise.race([Promise.all(jobs),later(PATIENCE)])
    },
    // Film only: the parts of the beach that are not there yet begin before the camera comes.
    async early(point) {
      if (!index?.strip) return
      const away=distance(point)
      await Promise.all(Object.keys(PARTS).filter(name=>away<REACH[name] && !parts.get(name)?.api).map(name=>run(name,point)))
    },
    // True when something that casts a shadow came or went.
    stream(view,distant,turning) {
      let cast=false
      for (const [name,part] of parts) {
        if (!part.api) continue
        try { if (part.api.stream(view,distant,turning)) cast=true }
        catch (error) { warn(name,error) }
      }
      return cast
    },
    setSky(key) {
      key=stored(key)
      for (const [name,part] of parts) {
        try { part.api?.setSky(key) }
        catch (error) { warn(name,error) }
      }
    },
  }
}
