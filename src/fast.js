import { gpuMode } from './gpu-mode.js'
import { mobile } from './device.js'
import { bakedReflections } from './features.js'

// One switch for remedies that are still being compared on a phone. "?fast=1"
// in the address turns them on. Without it none of them runs: every one is
// written as `fast && ...` beside the code it replaces.
const params=new URLSearchParams(globalThis.location?.search), value=params.get('fast')
const asked=value!==null && value!=='0'
// The film through the houses always runs with them on a computer. Every house
// arrives while its camera moves, and without them each held up the picture for
// up to three seconds (2026-12-27).
const houses=value===null && params.get('demo')==='inside' && !mobile
// The remedies belong to the two node renderers. The original renderer ignores
// the switch, and its overlay does not claim it.
export const fast=(asked || houses) && gpuMode
// Whether every shader of the campus is made behind the loading screen
// (gpu-prepare.js). Not for the film: it meets few of them, and they are made
// beside it, before the mesh that needs them comes (gpu-gate.js).
export const whole=fast && asked

// Leaves and other plants that can discard are drawn after everything solid.
// The chip of a phone shades a pixel of such a shader as soon as it is drawn,
// also when a wall drawn later covers it. A computer's card prefers the order
// from front to back that three.js has.
export const leavesLast=fast && mobile

// A street tile that lies wholly inside the start of its distance fade is drawn
// with a copy of its material that lacks the fade's discard. Phones alone
// measure the exact box of a tile.
export const tilePairs=fast && mobile
// Only where the walker's own view is the only one: a live glass cube or a
// mirror has its own eye and its own distances. The owner can change this in
// the settings, so it is asked every frame.
export const solidTiles=()=>tilePairs && bakedReflections

// A reload that the page starts itself goes on with the same variant.
export function keepFast(query) {
  if (asked) query.set('fast','1')
  return query
}
