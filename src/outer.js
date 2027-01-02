// The neighbourhood round the campus: homes, village, hedges, curbs and the
// woods behind them. Every part stands alone. A lost file costs its things,
// never the walk, and is asked for again.
import { stored } from './dawn.js'
import { mobile } from './device.js'
import * as codec from './shore-codec.js'
import { outerOn, outerIndex, outerLoad, outerUrl } from './outer-files.js'
import { outerWalk } from './outer-walk.js'
import { createOuterTiles } from './outer-tiles.js'
import { createOuterProps, SHINE, lanternKinds } from './outer-props.js'
import { createOuterGround, streetKind } from './outer-ground.js'
import { createOuterWoods } from './outer-woods.js'
import { offer } from './kinds.js'

const REACH=900
const PARTS={tiles:createOuterTiles,props:createOuterProps,ground:createOuterGround,woods:createOuterWoods}
// Nobody waits longer than this for a slow or lost file.
const PATIENCE=15000
const later=time=>new Promise(resolve=>setTimeout(resolve,time))

// {update, stream, setSky, floor, blocked, surface} for main.js and walk.js.
// createOuterX(scene, ctx) gives {update(point,distant), stream(camera,
// distant,turning), setSky(key)}; ctx is made in start().
export function createOuter(scene,state,{ground,trees,buildings,camera,renderer,attach,toScreen}) {
  const walk=outerWalk(), parts=new Map(), warned=new Set()
  const none={modules:{},walk,update:async()=>{},stream:()=>false,setSky(){},count:()=>({}),
    floor:()=>undefined,blocked:()=>false,surface:()=>undefined}
  if (!outerOn) return none
  offer('outer-street',()=>[streetKind(ground)])
  // By day the lanterns are dark. Asked again when the sky changes.
  offer('lantern',()=>SHINE[state.light] ? lanternKinds() : undefined,{once:true})
  let index, ctx, zone

  function warn(name,error) {
    if (warned.has(name)) return
    warned.add(name)
    console.warn('The outer map goes on without '+name,error)
  }
  // Boxes of the far blocks, which is where anything of ours may stand.
  function distance({x,z}) {
    let best=Infinity
    for (const [x0,z0,x1,z1] of zone)
      best=Math.min(best,Math.hypot(Math.max(0,x0-x,x-x1),Math.max(0,z0-z,z-z1)))
    return best
  }
  function start(name) {
    const part=parts.get(name) ?? {}
    parts.set(name,part)
    if (part.api) return part
    ctx??={index,walk,load:outerLoad,url:outerUrl,codec,state,camera,renderer,attach,toScreen,mobile,ground,trees,modules:{},
      height:(x,z)=>ground.shore?.height?.(x,z) ?? ground.sample(x,z)?.y,
      material:buildings.outerMaterial}
    part.api=ctx.modules[name]=PARTS[name](scene,{...ctx,manifest:index[name] ?? null})
    part.api.setSky(stored(state.light))
    return part
  }
  async function run(name,point) {
    try {
      const part=start(name)
      await part.api.update(point,state.distant)
      warned.delete(name)
    } catch (error) {warn(name,error)}
  }

  return {
    walk,floor:walk.floor,blocked:walk.blocked,surface:walk.surface,
    get modules() {return ctx?.modules ?? {}},
    async update(point) {
      try {index??=await Promise.race([outerIndex(),later(PATIENCE).then(()=>{throw Error('No answer in time')})])}
      catch (error) {return warn('its index',error)}
      if (!zone) {
        zone=[]
        for (const list of [index.near ?? [],index.far ?? []])
          for (let k=0;k<list.length;k+=9) zone.push(list.slice(k+5,k+9))
        // The park roads and their woods go on for miles behind the last house:
        // 900 m around this box is their own edge and a little more.
        zone.push([900,-836,1604,2538])
      }
      const near=distance(point)<REACH
      // Parts that exist hear of every step, so that they can let go again.
      const jobs=Object.keys(PARTS).filter(name=>near || parts.get(name)?.api).map(name=>run(name,point))
      if (near) jobs.push(walk.load(index.files).catch(error=>warn('hedges that stop anyone',error)))
      await Promise.race([Promise.all(jobs),later(PATIENCE)])
    },
    // True when something that casts a shadow came or went.
    stream(view,distant,turning) {
      let cast=false
      for (const [name,part] of parts) {
        if (!part.api) continue
        try {if (part.api.stream(view,distant,turning)) cast=true}
        catch (error) {warn(name,error)}
      }
      return cast
    },
    setSky(key) {
      key=stored(key)
      for (const [name,part] of parts) {
        try {part.api?.setSky(key)}
        catch (error) {warn(name,error)}
      }
    },
    count:()=>Object.fromEntries([...parts].map(([name,{api}])=>[name,api?.count?.()])),
  }
}
