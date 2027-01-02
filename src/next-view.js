import { inView } from './assets.js'

// Film only: what the camera comes to after the next cuts, while it is still elsewhere. Each look is
// as much of a camera as inView() asks for, with the seconds until then. The loaders that go by
// what is in view fetch for these looks too, behind what the picture itself needs. Empty on a walk.
export let looks=[]
export const setLooks=list=>{looks=list ?? []}
export const peeked=(x0,z0,x1,z1,pad=0)=>looks.length>0 && looks.some(c=>inView(c,x0,z0,x1,z1,pad))
// Metres from the nearest of them to a box, Infinity without a film.
export function peekDistance(x0,z0,x1,z1) {
  let best=Infinity
  for (const {position:{x,z}} of looks) best=Math.min(best,Math.hypot(Math.max(0,x0-x,x-x1),Math.max(0,z0-z,z-z1)))
  return best
}
