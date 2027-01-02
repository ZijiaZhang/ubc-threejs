import { mobile } from './device.js'
import { tiled } from './power.js'
import { bakedReflections } from './features.js'
import { keepLight } from './light-version.js'

// One switch for the remedies of loading, stutter and memory. They are on since
// 2026-12-27. "?fast=0" in the address turns all of them off, for comparing:
// every one is written as `fast && ...` beside the code it replaces. Comments
// elsewhere that say "with ?fast=1" mean: unless the address says fast=0.
const params=new URLSearchParams(globalThis.location?.search)
export const fast=params.get('fast')!=='0'
// Whether every shader of the campus is made behind the loading screen
// (gpu-prepare.js). Not on a page opened for the film through the houses: it
// meets few of them, and they are made beside it, before the mesh that needs
// them comes (gpu-gate.js).
export let whole=fast && params.get('demo')!=='inside'
// The same for a page that has opened nothing yet and is asked for that film from the menu.
export const forFilm=()=>{whole=false}

// Leaves and other plants that can discard are drawn after everything solid.
// The chip of a phone or a Mac shades a pixel of such a shader as soon as it is drawn,
// also when a wall drawn later covers it. A computer's card prefers the order
// from front to back that three.js has.
export const leavesLast=fast && tiled && params.get('leaves')!=='mixed'

// A street tile that lies wholly inside the start of its distance fade is drawn
// with a copy of its material that lacks the fade's discard. Phones alone
// measure the exact box of a tile.
// So does a Mac (user's M1 Pro, 2026-12-30: the street 11.6 of 39.6 ms); ?tiles=masked: as before.
export const tilePairs=fast && tiled && params.get('tiles')!=='masked'
// Only where the walker's own view is the only one: a live glass cube or a
// mirror has its own eye and its own distances. The owner can change this in
// the settings, so it is asked every frame.
// On a Mac a tile without the fade may show whole in a live glass cube, where it would have been fading.
export const solidTiles=()=>tilePairs && (bakedReflections || !mobile)

// A reload that the page starts itself goes on with the same variant.
export function keepFast(query) {
  if (!fast) query.set('fast','0')
  // The local trials: a page that loads again keeps its trees.
  const now=new URLSearchParams(location.search)
  for (const key of ['trees','nitobe','game','phone','season','slider']) if (now.has(key)) query.set(key,now.get(key))
  return keepLight(query)
}
