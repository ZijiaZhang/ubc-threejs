import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1, see fast.js. For the shadow map three.js multiplies the
// opacity of a caster by the alpha of its colour, so the whole colour of a wall
// or a paving, with its textures and its baked light, is written into the
// shadow shader of every vertex layout and compiled with it, only to give 1.
// A material that says `userData.plainShadow` is opaque, cuts nothing out by
// alpha and discards nothing in the shadow pass (gpu-architecture.js): its
// shadow needs the place of its corners alone. The depth is the same.
export function plainShadows(renderer) {
  if (!r187 || !has(renderer,'_getShadowNodes')) return usual('the short shadow shader')
  const nodes=renderer._getShadowNodes
  renderer._getShadowNodes=function(material) {
    const found=nodes.call(this,material)
    // three.js keeps this answer for the material, so it stays short.
    if (found.colorNode && material.userData.plainShadow) found.colorNode=null
    return found
  }
  return true
}
