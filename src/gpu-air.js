// air.js. Same functions, same numbers.
import { Fn, cameraViewMatrix, float, mix, output, positionView, reference, renderGroup, smoothstep, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { seaHaze } from './far-sea.js'
import { CLEAR, EVEN, air } from './air.js'
import { features } from './features.js'

const shared=value=>uniform(value).setGroup(renderGroup)
const sun=shared(air.sun), away=shared(air.away), toward=shared(air.toward), haze=shared(seaHaze)
const thin=shared(0).onRenderUpdate(()=>features.haze===false ? 0 : air.thin)

// ray and sun: unit vectors in the same axes
const tint=(ray,sun)=>mix(away,toward,ray.dot(sun).mul(.5).add(.5).pow3())
// For the sky and the ridges, whose place says nothing: a direction in the world.
export const hazeAlong=ray=>haze.mul(tint(ray,sun))
const metres=positionView.length(), here=tint(positionView.div(metres),cameraViewMatrix.transformDirection(sun))
// The colour of the haze in the direction of this pixel, and how much of what is
// behind it still comes through.
export const airHaze=haze.mul(here)
const beyond=metres.sub(CLEAR).max(0)
export const airClear=thin.mul(beyond,beyond).div(beyond.add(EVEN)).negate().exp()

let edge
// keep: the share of the colour that the fog at the end of the streamed campus
// leaves alone.
export function throughAir(color,keep=0) {
  return mix(airHaze,mix(color,edge.color.mul(here),edge.cover.mul(1-keep)),airClear)
}
// In place of three's own node for scene.fog. It is part of the key of every
// shader: set it once, before the first material is built.
export function airNode(fog) {
  const read=(name,type)=>reference(name,type,fog).setGroup(renderGroup)
  edge={color:read('color','color'),cover:smoothstep(read('near','float'),read('far','float'),positionView.z.negate())}
  return Fn(()=>vec4(throughAir(output.rgb),output.a))()
}
