import { mobile } from './device.js'

// The view distance "Unlimited", only on computers: nothing of the campus is
// taken away with the distance, and the haze that hides the edge is gone.
// Details end further out, in lod.js.
export const ranges=mobile ? ['standard','long'] : ['standard','long','endless']
export const wide=({range,high})=>range==='auto' ? !!high : range==='long' || range==='endless'
let endless=false
export const setFar=range=>{ endless=!mobile && range==='endless' }
// How far something goes in metres, for the two usual distances
export const spanOf=(distant,long,standard)=>endless ? 9000 : distant ? long : standard
export const isEndless=()=>endless
// A phone cannot hold that much and is not offered it.
if (mobile && typeof document!=='undefined') for (const button of document.querySelectorAll('[data-distance=endless],[data-range=endless]')) button.remove()
