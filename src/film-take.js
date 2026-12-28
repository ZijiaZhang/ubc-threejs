// What every film's data (film-shots.js, film-inside.js) needs worked out: the
// heights of its keys, the one free speed, and the figures the result gives of a
// part. No three.js and no page, like film-rail.js: the tools run it in node.
import {speedAt,railLength} from './film-rail.js'

// Heights of the keys become heights in the world. `level` gives the ground at a
// datum, or nothing while that ground is not loaded. The rail is laid out again
// when a level changes. Returns what pose() takes as base. A key is [x, z, metres
// above the level, which level]; the level under each key is kept as well, for
// standing() of film-rail.js.
export function settle(shot,level=()=>null) {
  const levels=shot.datums.map(datum=>datum.fixed ? datum.y : level(datum) ?? datum.y)
  if (!shot.levels || levels.some((y,i)=>y!==shot.levels[i])) {
    const ground=w=>{
      const i=Math.max(0,Math.min(levels.length-2,Math.floor(w)))
      return levels.length<2 ? levels[0] : levels[i]+(levels[i+1]-levels[i])*(w-i)
    }
    shot.levels=levels
    shot.path=shot.keys.map(([x,z,h,w])=>[x,ground(w)+h,z])
    shot.floors=shot.keys.map(key=>ground(key[3]))
    shot.rail=undefined
  }
  return 0
}

// paces(v) is a list of [second, metres a second] with one speed left open. It is
// chosen so that the way made good is the length of the rail.
export function setPace(take,paces) {
  const made=v=>{
    const list=paces(v)
    return list.slice(1).reduce((sum,[t,speed],i)=>sum+(t-list[i][0])*(speed+list[i][1])/2,0)
  }
  take.speed=paces((railLength(take)-made(0))/(made(1)-made(0)))
  take.rail=undefined
}

// What the result says of each part: how long, how far and how fast at most.
export function measured(take,part) {
  const i=take.parts.indexOf(part), to=take.parts[i+1]?.from ?? take.seconds
  let top=0, metres=0
  for (let s=part.from;s<to-1e-9;s+=.05) {
    const v=speedAt(take,s+.025)
    top=Math.max(top,v)
    metres+=v*Math.min(.05,to-s)
  }
  return {seconds:to-part.from,metres,top}
}
