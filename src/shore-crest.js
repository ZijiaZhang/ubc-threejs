// Who walks below the cliff cannot see the campus behind its crest, but whole
// avenues lie in the direction of the view. This keeps the skyline of the ground
// round the walker, so that trees and houses behind it need not be drawn in full.
// It only ever knows the ground of the shore: on the campus nothing is hidden.
const RAYS=96, STEP=1.24, NEAR=5, FAR=230, TURN=2*Math.PI/RAYS
// The eye may climb this much before the skyline is measured again, and the
// skyline counts this much lower than it is (a slope).
const CLIMB=1.6, SLACK=.012
const slope=new Float32Array(RAYS), reach=new Float32Array(RAYS)
const sin=Float32Array.from({length:RAYS},(_,k)=>Math.sin(k*TURN)), cos=Float32Array.from({length:RAYS},(_,k)=>Math.cos(k*TURN))
let height=null, eye={x:Infinity,y:0,z:0}, due=0, shade={x:0,y:0}

// on: something is hidden at all. version counts the changes.
export const crest={on:false,version:0}
export function crestHeights(f) { height=f }

// Called with the eye of every frame that sorts trees; returns the version.
// shadow: where the tip of a shadow falls, in metres for each metre of height.
export function lookAround({x,y,z},shadow) {
  if (!height) return crest.version
  shade=shadow
  const now=performance.now(), moved=Math.hypot(x-eye.x,y-eye.y,z-eye.z)
  // Finer ground can arrive while one stands still.
  if (moved<1.2 && now<due) return crest.version
  due=now+(moved<1.2 ? 4000 : 1200)
  eye={x,y,z}
  const was=crest.on
  crest.on=false
  let change=0
  if (height(x,z)!==undefined) for (let k=0;k<RAYS;k++) {
    let best=-1, at=0
    for (let r=NEAR;r<FAR;r*=STEP) {
      const h=height(x+r*sin[k],z+r*cos[k])
      if (h===undefined) continue
      const s=(h-y-CLIMB)/r
      if (s>best) { best=s; at=r }
    }
    change=Math.max(change,Math.abs(best-slope[k]),at===reach[k] ? 0 : .003)
    slope[k]=best
    reach[k]=at
    if (best>.04) crest.on=true
  }
  if (crest.on!==was || crest.on && change>.002) crest.version++
  return crest.version
}

// Nothing of it can fall into the view: it is far away, or its shadow falls the other way.
export function shadesNobody(x,z,wide) {
  const dx=eye.x-x, dz=eye.z-z, d=Math.hypot(dx,dz)
  return d>260+wide || d>40+wide && dx*shade.x+dz*shade.y<0
}

// Is a thing of this half width round x, z with its top at this height behind the ground?
export function behindCrest(x,z,top,wide) {
  if (!crest.on) return false
  const dx=x-eye.x, dz=z-eye.z, d=Math.hypot(dx,dz)
  if (d<30+wide) return false
  const lift=(top-eye.y-CLIMB)/(d-(top>eye.y+CLIMB ? wide : -wide))+SLACK, half=Math.atan(wide/d), mid=Math.atan2(dx,dz)
  for (let k=Math.floor((mid-half)/TURN);k<=Math.ceil((mid+half)/TURN);k++) {
    const i=(k%RAYS+RAYS)%RAYS
    if (slope[i]<lift || reach[i]>d-wide) return false
  }
  return true
}
