// Parts of the layer fixhosp (Koerner Pavilion 305, 321, Brain Health 330, Cunningham 322, Woodward Library 320): a room behind glass, its lamps, dark glass.
import * as T from 'three/webgpu'
import { attribute, cameraPosition, float, mix, normalWorld, positionWorld, vec3 } from 'three/tsl'

const tone=()=>attribute('tone','vec4'), base=()=>tone().rgb.pow(2.2)
// The cafeteria: the map of the light is black inside a house, so the light is read before the north wall; tone holds the shade.
function hroom() {
  const m=new T.MeshStandardNodeMaterial({metalness:0,roughness:.85})
  m.colorNode=base()
  m.aoNode=float(.5)
  m.userData.lightShift=[-4.7,-8.8]
  return m
}
function hlamp() {
  const m=hroom()
  m.emissiveNode=base().mul(1.1)
  return m
}
// Glass of a front: the sky in it at a low angle, tone.rgb what shows behind, tone.a how much of it.
function hglass() {
  const m=new T.MeshStandardNodeMaterial({transparent:true,depthWrite:false,roughness:.07})
  const facing=positionWorld.sub(cameraPosition).normalize().dot(normalWorld).abs(), sky=facing.oneMinus().pow(5).mul(.86).add(.07), body=tone().a
  m.colorNode=vec3(.9,.95,.97).mul(sky).add(base().mul(body)).div(sky.add(body))
  m.metalnessNode=sky.mul(.93).div(sky.mul(.93).add(body.mul(.06)))
  m.opacityNode=sky.add(body).min(1)
  return m
}
export const wallsHosp={hroom,hlamp,hglass}
