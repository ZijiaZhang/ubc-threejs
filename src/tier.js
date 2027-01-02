// What a walk starts with. Some things are made once, while it loads: the form of the trees and, on phones, the room for detailed light.
// entry.js says the settings before it fetches the walk; the address alone would be wrong when the visitor chose others in the menu.
import { mobile } from './device.js'
import { resolved } from './choices.js'

let first
export const startWith=options=>{first={...options}}
export const startLook=()=>first
// Low on a phone is for the phones with little memory: half as many pages of detailed light (25 MB less).
export const sparing=settings=>mobile && settings?.lod==='low'
// Low on a phone may look worse (user, 2026-12-31): everything that is given up for it asks this. ?rough=0: as before.
export const rough=()=>sparing(first) && new URLSearchParams(globalThis.location?.search).get('rough')!=='0'
// Low on a phone has no blades of grass at all, only the picture of it on the ground (user, 2026-12-31): the few it could afford looked worse than
// none. Whoever picks a grass density in the menu still gets them.
const noBlades=settings=>sparing(settings) && (settings.turf??'auto')==='auto'
export const bare=()=>rough() && noBlades(first)
export const needsFresh=(settings,was=first)=>!!was && (resolved(settings,'leaves')!==resolved(was,'leaves') || sparing(settings)!==sparing(was) || noBlades(settings)!==noBlades(was))
