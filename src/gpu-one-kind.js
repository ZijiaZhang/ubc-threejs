// Fewer shaders on phones, where each takes about half a second behind the loading screen (user's wish, 2026-12-31).
import { Uint16BufferAttribute, DoubleSide } from 'three/webgpu'
import { mobile } from './device.js'
import { litLater } from './gpu-warmup.js'
import { has, r187, usual } from './gpu-internals.js'
import { startLook } from './tier.js'

// A wall or a piece of ground gets the coordinates of its detailed light while it is there already. Its layout changed with them, and so
// every such surface had two shaders. Here it has coordinates from the start: all zero, which means "no page" (gpu-atlas.js), out of one
// buffer for all meshes. That is one shader, and the picture is the same.
const MOST=262144      // corners; the limit of atlas-uv.js
let none=null, ready=false
export function shareEmpty(renderer) {
  const attributes=renderer._attributes
  if (!mobile) return
  if (!r187 || !has(attributes,'delete')) return usual('one shader for lit and unlit surfaces')
  const gone=attributes.delete
  // Whichever mesh goes, the others still use it.
  attributes.delete=function(a) {return a===none ? null : gone.call(this,a)}
  ready=true
}
// Low and Medium: small things throw no shadow of their own, the baked light has most of it.
const small=/^(Garden \||Planting \||Shrub \||Nest terrace seats|Bed hedges|Shore things)/
let light
export function oneKind(mesh) {
  if (!mobile) return
  if (Array.isArray(mesh.material)) mesh.material.forEach(onePass)
  else onePass(mesh.material)
  const {geometry}=mesh, {finish,atlasUV,position}=geometry.attributes
  if (ready && finish && !atlasUV && !mesh.userData.bare && position.count<=MOST && [mesh.material].flat().some(m=>litLater(geometry,m))) {
    none??=new Uint16BufferAttribute(new Uint16Array(3*MOST),3,true)
    geometry.setAttribute('atlasUV',none)
  }
  light??=['low','balanced'].includes(startLook()?.lod)
  if (light && mesh.castShadow && small.test(mesh.name)) mesh.castShadow=false
}
// Glass seen from both sides was drawn twice, first its far faces and then the near ones, each with a shader of its own.
function onePass(material) {
  if (mobile && material?.transparent && material.side===DoubleSide) material.forceSinglePass=true
}
