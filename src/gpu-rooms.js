import {
  Fn, If, attribute, cameraPosition, cameraViewMatrix, diffuseColor, faceDirection, fwidth, mix, positionLocal, positionWorld,
  property, reflect, sRGBTransferEOTF, smoothstep, specularColor, specularColorBlended, specularF90, vec3, vec4,
} from 'three/tsl'
import { InteriorLighting, panesAndFixtures } from './gpu-museum.js'
import { skinNodes } from './gpu-room-skins.js'
import { roomNodes } from './gpu-room-views.js'
import { floorNodes } from './gpu-room-mirror.js'
import { pageNodes } from './gpu-room-light.js'
import { waterNodes, wetNodes } from './gpu-room-pool.js'
import { given, uniform } from './gpu-uniform.js'

// The room itself is what shows in its floors and handrails, not the sky. moon:
// the share of the direct light that a room gets at this hour.
class RoomLighting extends InteriorLighting {
  constructor(moon) {
    super()
    this.moon=moon
  }
  direct(input,builder) {
    super.direct({...input,lightColor:input.lightColor.mul(this.moon)},builder)
  }
  indirectSpecular(builder) {
    builder.context.radiance.assign(vec3(0))
    super.indirectSpecular(builder)
  }
}

// The ground floors of rooms.js. Sky, bounce and lamps are baked.
// Only the sun and its shadows are live, so a patch of sun crosses the floor.
function surface(source,type,standard) {
  const m=standard(source)
  // A floor that casts its own shadow is striped by it.
  m.shadowSide=source.shadowSide
  m.userData.plainShadow=true
  const room=roomNodes(source), {skin,f0,sheen}=skinNodes(source), floor=floorNodes(source), alloy=type==='Alloy'
  const ink=attribute('finish','vec4'), pool=source.userData.pool, water=pool==='water' && waterNodes(), wet=pool==='deck' && wetNodes()
  // The colour runs first and leaves the relief and the gloss for the rest.
  const facing=property('vec3','roomNormal'), rough=property('float','roomRoughness')
  const gloss=property('float','roomGloss'), relief=property('float','roomRelief'), feet=property('float','roomFeet')
  const page=source.userData.paged && pageNodes(source), day=property('vec4','roomDay'), own=property('vec3','roomOwn')
  if (page) m.pageLight=day
  // Beside its lamps nobody sees the moon in a room, see rooms.js.
  const moon=uniform(1).onRenderUpdate(()=>1-.75*source.uniforms.night.value)
  m.setupLightingModel=()=>new RoomLighting(moon)
  // The skin has split a metal into what it mirrors and a dark rest. Only the
  // sun sees the former, see rooms.js.
  m.metalness=0
  m.setupSpecular=()=>{
    specularColor.assign(vec3(.04))
    specularColorBlended.assign(f0)
    specularF90.assign(1)
  }
  m.colorNode=Fn(()=>{
    const color=sRGBTransferEOTF(ink.rgb).toVar(), rise=vec3(0).toVar(), n=attribute('normal','vec3').normalize().toVar()
    const at=room.axes(positionLocal).toVar(), wall=room.axes(n).toVar(), span=fwidth(positionLocal).length()
    const eye=room.axes(cameraPosition.sub(positionWorld).normalize()).toVar()
    if (water) {
      const up=vec3(0,0,1).toVar()
      water(at,eye,color,up)
      facing.assign(room.world(up))
      rough.assign(.08)
      gloss.assign(1)
      f0.assign(vec3(.02))
      sheen.assign(vec3(0))
      page(wall,vec3(0),0,day,own,feet)
      return vec4(color,1)
    }
    // Metal fittings and the rest share one shader with ?fast=1.
    skin(at,wall,eye,given(+alloy),color,rise,rough,gloss,relief)
    wet && wet(at,color,rise,rough,gloss,f0)
    facing.assign(n.sub(room.world(rise)).normalize().mul(faceDirection))
    relief.mulAssign(smoothstep(.003,.012,span).oneMinus())
    if (page) {
      page(wall,wall.sub(rise).normalize().sub(wall),relief,day,own,feet)
      return vec4(color,1)
    }
    feet.assign(room.contact(at,wall.z.abs()))
    color.mulAssign(feet)
    // The light of a vertex has no direction. Close up, the relief takes it
    // from the brightness of the room around.
    If(relief.greaterThan(0),()=>{
      color.mulAssign(mix(1,room.relief(at,wall.mul(faceDirection),wall.sub(rise).normalize().mul(faceDirection)),relief))
    })
    return vec4(color,1)
  })()
  m.roughnessNode=rough
  m.normalNode=cameraViewMatrix.transformDirection(facing)
  m.emissiveNode=Fn(()=>{
    const light=diffuseColor.rgb.mul(page ? own : ink.a.pow2(),room.lamps,vec3(1,.80,.60)).toVar()
    If(gloss.greaterThan(0),()=>{
      const v=cameraPosition.sub(positionWorld).normalize().toVar(), eye=room.axes(v).toVar(), n=room.axes(facing).toVar()
      const at=room.axes(positionLocal).toVar(), ray=reflect(v.negate(),facing).toVar(), image=vec4(0).toVar(), seen=vec3(0).toVar()
      if (floor) If(floor.on(at,attribute('normal','vec3').normalize().mul(faceDirection).y),()=>{
        // Waves throw the picture about more than the joints of a floor do.
        const flat=reflect(v.negate(),vec3(0,1,0))
        image.assign(floor.image(positionLocal,water ? flat.add(ray.sub(flat).mul(2.3)) : ray,flat,cameraPosition.sub(positionWorld).length(),rough))
      })
      // Close to other things the panorama would shine through them.
      If(image.a.lessThan(1),()=>{
        seen.assign(room.seen(at,room.axes(ray),rough).mul(feet,feet))
      })
      light.addAssign(room.share(n,eye,f0,sheen,rough,gloss).mul(mix(seen,image.rgb.mul(mix(1,feet,.5)),image.a)))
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
    m.name='GPU Room '+type+(source.userData.pool ?? '')
    // The mirror in the floor hands each mesh its own numbers in every picture
    // (gpu-room-mirror.js): never drawn from a record, see gpu-steady.js.
    m.userData.restless=true
    cache.set(source,m)
    source.addEventListener('dispose',function release() {
      source.removeEventListener('dispose',release)
      cache.delete(source)
      m.dispose()
    })
    return m
  }
}
