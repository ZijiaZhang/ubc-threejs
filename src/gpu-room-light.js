import { If, attribute, cross, int, mix, select, texture, varying, vec2, vec3, vec4 } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { LAYERS } from './room-light.js'

// A texture node that follows a uniform of the original renderer at once. The
// render update of a node comes too late for compileAsync(), which would bring
// a released texture back.
const nodes=new WeakMap()
export function liveTexture(source,spare) {
  if (nodes.has(source)) return nodes.get(source)
  let value=source.value
  const node=texture(value ?? spare)
  Object.defineProperty(source,'value',{
    get:()=>value,
    set(next) {
      value=next
      if (next ?? spare) node.value=next ?? spare
    },
  })
  nodes.set(source,node)
  return node
}

// The TSL twin of the shaders in room-light.js.
export function pageNodes(source) {
  const {pageMap,pageKey}=source.uniforms
  const map=liveTexture(pageMap)
  const key=uniform(0).onRenderUpdate(()=>pageKey.value)
  const place=attribute('pagePlace','vec4'), range=attribute('pageGain','vec4').mul(15.9375).sub(15.9375).exp2()
  const page=varying(vec3(place.xy,place.z.mul(65535)))
  const gain=varying(vec2(select(key.lessThan(.5),range.x,select(key.lessThan(1.5),range.y,range.z)),range.w))
  const read=layer=>map.sample(page.xy).depth(layer).level(0)
  const lean=(tilt,t1,t2,turn,relief)=>{
    const by=tilt.sub(.5).mul(3)
    return mix(1,turn.dot(t1.mul(by.x).add(t2.mul(by.y))).add(1).clamp(.35,2.2),relief)
  }
  return function light(wall,turn,relief,day,own,open) {
    const layer=int(page.z.add(.5)).mul(LAYERS).toVar()
    const a=read(layer).toVar(), b=read(layer.add(1)).toVar()
    day.assign(vec4(a.rgb.pow2().mul(gain.x,.25),a.a.pow2()))
    own.assign(b.rgb.pow2().mul(gain.y))
    open.assign(b.a)
    if (LAYERS>2) If(relief.greaterThan(0),()=>{
      const tilt=read(layer.add(2)).toVar()
      const t1=select(wall.z.abs().greaterThan(.7),vec3(1,0,0).sub(wall.mul(wall.x)),vec3(wall.y.negate(),wall.x,0)).normalize().toVar()
      const t2=cross(wall,t1).toVar()
      day.rgb.mulAssign(lean(tilt.xy,t1,t2,turn,relief))
      own.mulAssign(lean(tilt.zw,t1,t2,turn,relief))
    })
  }
}
