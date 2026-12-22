import {
  Fn, attribute, positionLocal, sRGBTransferEOTF, step, uniform, vec3, vec4,
} from 'three/tsl'
import { InteriorLighting, panesAndFixtures } from './gpu-museum.js'

// The ground floors of rooms.js. Sky, bounce and lamps are baked per vertex.
// Only the sun and its shadows are live, so a patch of sun crosses the floor.
function surface(source,type,standard) {
  const m=standard(source)
  const lamps=uniform(1).onRenderUpdate(()=>source.uniforms.lamps.value)
  const ink=attribute('finish','vec4'), n=attribute('normal','vec3')
  m.setupLightingModel=()=>new InteriorLighting()
  // Polished concrete underfoot, at every level of the building.
  const polish=type==='Surface' ? step(.95,n.y).mul(step(positionLocal.y.abs(),.012)) : 0
  m.roughnessNode=type==='Surface' ? polish.mul(-.42).add(.8) : m.roughnessNode
  if (type==='Alloy') m.roughness=.36
  m.metalness=type==='Alloy' ? .4 : 0
  m.colorNode=Fn(()=>vec4(sRGBTransferEOTF(ink.rgb),1))()
  m.emissiveNode=sRGBTransferEOTF(ink.rgb).mul(ink.a.pow2(),lamps,vec3(1,.80,.60))
  return m
}

export function gpuRooms(reflections,standard) {
  const cache=new WeakMap()
  return function convert(source,type) {
    if (cache.has(source)) return cache.get(source)
    const m=type==='Glass' || type==='Lamp'
      ? panesAndFixtures(source,type,reflections) : surface(source,type,standard)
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
