import {
  Fn, If, attribute, cameraPosition, cameraViewMatrix, diffuseColor, faceDirection, fwidth, mix, positionLocal, positionWorld,
  property, reflect, sRGBTransferEOTF, smoothstep, vec3, vec4,
} from 'three/tsl'
import { InteriorLighting, panesAndFixtures } from './gpu-museum.js'
import { skinNodes } from './gpu-room-skins.js'
import { roomNodes } from './gpu-room-views.js'

// The room itself is what shows in its floors and handrails, not the sky.
class RoomLighting extends InteriorLighting {
  indirectSpecular(builder) {
    builder.context.radiance.assign(vec3(0))
    super.indirectSpecular(builder)
  }
}

// The ground floors of rooms.js. Sky, bounce and lamps are baked per vertex.
// Only the sun and its shadows are live, so a patch of sun crosses the floor.
function surface(source,type,standard) {
  const m=standard(source)
  // A floor that casts its own shadow is striped by it.
  m.shadowSide=source.shadowSide
  const room=roomNodes(source), skin=skinNodes(source), alloy=type==='Alloy'
  const ink=attribute('finish','vec4')
  // The colour runs first and leaves the relief and the gloss for the rest.
  const facing=property('vec3','roomNormal'), rough=property('float','roomRoughness')
  const gloss=property('float','roomGloss'), relief=property('float','roomRelief')
  m.setupLightingModel=()=>new RoomLighting()
  m.metalness=alloy ? .6 : 0
  m.colorNode=Fn(()=>{
    const color=sRGBTransferEOTF(ink.rgb).toVar(), rise=vec3(0).toVar(), n=attribute('normal','vec3').normalize().toVar()
    const at=room.axes(positionLocal).toVar(), wall=room.axes(n).toVar(), span=fwidth(positionLocal).length()
    skin(at,wall,color,rise,rough,gloss,relief)
    facing.assign(n.sub(room.world(rise)).normalize().mul(faceDirection))
    const feet=room.contact(at,wall.z.abs()).toVar()
    gloss.mulAssign(feet.mul(feet))
    color.mulAssign(feet)
    // The baked light has no direction. Close up, the relief takes it from the
    // brightness of the room around.
    relief.mulAssign(smoothstep(.002,.007,span).oneMinus())
    If(relief.greaterThan(0),()=>{
      color.mulAssign(mix(1,room.relief(at,wall.mul(faceDirection),wall.sub(rise).normalize().mul(faceDirection)),relief))
    })
    return vec4(color,1)
  })()
  m.roughnessNode=rough
  m.normalNode=cameraViewMatrix.transformDirection(facing)
  m.emissiveNode=Fn(()=>{
    const light=diffuseColor.rgb.mul(ink.a.pow2(),room.lamps,vec3(1,.80,.60)).toVar()
    If(gloss.greaterThan(0),()=>{
      const v=cameraPosition.sub(positionWorld).normalize(), f0=mix(vec3(.04),diffuseColor.rgb,m.metalness)
      light.addAssign(room.mirrored(f0,rough,facing.dot(v).saturate())
        .mul(gloss,room.view(room.axes(positionLocal),room.axes(reflect(v.negate(),facing)),rough.mul(7).sub(.4).max(0))))
    })
    return light
  })()
  return m
}

export function gpuRooms(reflections,standard) {
  const cache=new WeakMap()
  return function convert(source,type) {
    if (cache.has(source)) return cache.get(source)
    const m=type==='Glass' || type==='Lamp'
      ? panesAndFixtures(source,type,reflections,type==='Glass' && roomNodes(source)) : surface(source,type,standard)
    m.name='GPU Room '+type
    cache.set(source,m)
    source.addEventListener('dispose',function release() {
      source.removeEventListener('dispose',release)
      cache.delete(source)
      m.dispose()
    })
    return m
  }
}
