import { vec4 } from 'three/tsl'
import { has, r187, usual } from './gpu-internals.js'

// Only with ?fast=1, see fast.js. For the shadow map three.js multiplies the
// opacity of a caster by the alpha of its colour, so the whole colour of a wall
// or a paving, with its textures and its baked light, is written into the
// shadow shader of every vertex layout and compiled with it, only to give 1.
// A material that says `userData.plainShadow` is opaque, cuts nothing out by
// alpha and discards nothing in the shadow pass (gpu-architecture.js): its
// shadow needs the place of its corners alone. The depth is the same.
//
// The leaves of a plant are cut out by the alpha of their picture.
// `userData.shadowAlpha` is that alpha (gpu-plants.js), and their shadow leaves
// the tint out. Their maskShadowNode, if there is one, lets everything through.
// A plant whose shadow fades with the distance has a maskNode for both passes
// and keeps the usual shader.
export function plainShadows(renderer) {
  if (!r187 || !has(renderer,'_getShadowNodes')) return usual('the short shadow shader')
  const nodes=renderer._getShadowNodes, short=new WeakSet()
  renderer._getShadowNodes=function(material) {
    const found=nodes.call(this,material)
    // three.js keeps this answer for the material, so once is enough.
    if (!found.colorNode || short.has(found)) return found
    short.add(found)
    const {plainShadow,shadowAlpha}=material.userData
    if (plainShadow) found.colorNode=null
    else if (shadowAlpha && (material.maskShadowNode || !material.maskNode)) found.colorNode=vec4(0,0,0,shadowAlpha)
    return found
  }
  return true
}
