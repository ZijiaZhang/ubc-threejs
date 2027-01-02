import { NodeMaterial, PhysicalLightingModel } from 'three/webgpu'
import {
  Fn, If, Loop, attribute, cameraPosition, diffuseColor, faceDirection, float, int, ivec2, mix, positionLocal,
  positionWorld, reflect, smoothstep, sRGBTransferEOTF, texture, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform, uniformArray, given } from './gpu-uniform.js'
import { SKYLIGHT } from './beaty.js'
import { museumSkin } from './gpu-museum-skins.js'

// The blue whale's fine pores are anchored in the exhibit's local coordinates.
// Fade each octave independently before its period falls below a pixel.
function fleck(point) {
  const q=point.mul(vec3(.1031,.1030,.0973)).fract().toVar()
  q.addAssign(q.dot(q.yzx.add(33.33)))
  return q.x.add(q.y).mul(q.z).fract()
}

function mottling(point,footprint,scale) {
  const value=float(0).toVar(), width=footprint.mul(scale)
  If(width.lessThan(1),()=>{
    const p=point.mul(scale), cell=p.floor().toVar(), f=p.fract().toVar()
    const t=f.pow2().mul(vec3(3).sub(f.mul(2))).toVar()
    const line=(y,z)=>mix(fleck(cell.add(vec3(0,y,z))),fleck(cell.add(vec3(1,y,z))),t.x)
    const slice=z=>mix(line(0,z),line(1,z),t.y)
    value.assign(mix(slice(0),slice(1),t.z).sub(.5).mul(smoothstep(.3,1,width).oneMinus()))
  })
  return value
}

// Reuse the imported 1 m fixture grid and the surveyed positions from
// beaty.js. The lower half of the texture addresses the underground floor.
function ceilingLights({cells,wash,falloff}) {
  const grid=texture(cells.value,ivec2(0))
  const sources=uniformArray(wash.value,'vec4'), ranges=uniformArray(falloff.value,'float')
  return function illuminate(point,n,v,gloss) {
    const floor=point.y.lessThan(-1.05).select(96,0)
    const cell=point.xz.add(vec2(10,36)).floor()
    const ids=grid.load(ivec2(cell.add(vec2(0,floor)))).mul(255).round().toVar()
    const diffuse=float(0).toVar(), spec=float(0).toVar()
    Loop(4,({i})=>{
      const lane=vec4(0,1,2,3).sub(float(i)).abs().oneMinus().max(0)
      const id=int(ids.dot(lane)).toVar()
      const source=sources.element(id), delta=source.xyz.sub(point)
      const d2=delta.dot(delta).max(.0001), light=delta.div(d2.sqrt())
      const cut=d2.mul(ranges.element(id)).oneMinus().max(0)
      const power=source.w.mul(cut.pow2()).div(d2.add(1.25))
      const nl=n.dot(light).max(0), h=light.add(v)
      diffuse.addAssign(power.mul(nl.mul(.86).add(.14)))
      spec.addAssign(power.mul(nl,n.dot(h.div(h.length().max(.00001))).max(0).pow(gloss)))
    })
    return {diffuse,spec}
  }
}

// With shadow maps disabled there is no roof test for the sun. Keep the
// campus ambient and baked light instead of shining through solid ceilings.
export class InteriorLighting extends PhysicalLightingModel {
  direct(input,builder) {
    const light=input.lightNode.light
    if (light?.isSunLight && (!light.castShadow || !builder.renderer.shadowMap.enabled)) return
    super.direct(input,builder)
  }
}

// Opaque exhibits use the campus PBR path. sceneMaterials applies the same
// sun, shadow, field and surface atlas as it does for the surrounding shell.
// Only light from the surveyed ceiling fixtures is added locally.
function exhibit(source,type,standard,lights) {
  const m=standard(source)
  const bone=type==='Bone', alloy=type==='Alloy'
  const night=uniform(0).onRenderUpdate(()=>source.uniforms.night.value)
  const point=positionLocal, ink=attribute('finish','vec4')
  const access=mix(bone?.43:.24,1,ink.a)
  // What the surfaces are made of, see beaty-skins.js. Phones at Low and Medium have the colours alone.
  const skin=!bone && source.uniforms.skinMap ? museumSkin(source) : null
  m.setupLightingModel=()=>new InteriorLighting()
  m.roughness=source.roughness
  m.metalness=source.metalness
  m.userData.plainShadow=true
  m.aoNode=access
  m.colorNode=Fn(()=>{
    const color=sRGBTransferEOTF(ink.rgb).toVar()
    if (bone) {
      const footprint=point.fwidth().length().toVar()
      const octave=scale=>mottling(point,footprint,scale)
      const patina=octave(13).mul(.27).add(octave(66).mul(.17),octave(340).mul(.26))
      color.mulAssign(vec3(.67,.9,1.15).mul(patina).add(1))
    }
    if (skin) color.mulAssign(skin.tint(point,attribute('normal','vec3').normalize(),color.dot(vec3(.2126,.7152,.0722))))
    return vec4(color,1)
  })()
  m.emissiveNode=Fn(()=>{
    const n=(skin ? skin.lean : attribute('normal','vec3').normalize()).mul(faceDirection)
    const v=cameraPosition.sub(positionWorld).normalize()
    const {diffuse,spec}=lights(point,n,v,skin ? skin.sharp : given(alloy?55:22))
    const warm=vec3(1,.755,.562).mul(night.mul(.32).oneMinus())
    const lit=diffuseColor.rgb.mul(diffuse,given(1-m.metalness)).add(spec.mul(skin ? skin.strong.mul(given(alloy?.34:.047)) : given(alloy?.34:.047)))
    return warm.mul(lit,access)
  })()
  return m
}

export function panesAndFixtures(source,type,reflections,room) {
  const m=new NodeMaterial()
  m.side=source.side
  m.transparent=source.transparent
  m.depthWrite=source.depthWrite
  m.lights=false
  m.userData.plainShadow=!source.transparent
  const night=uniform(0).onRenderUpdate(()=>source.uniforms.night.value)
  const sunset=uniform(0).onRenderUpdate(()=>source.uniforms.sunset.value)
  const lens=uniform(0).onRenderUpdate(()=>source.uniforms.lens.value)
  m.colorNode=Fn(()=>{
    const n=attribute('normal','vec3').normalize().mul(faceDirection)
    const v=cameraPosition.sub(positionWorld).normalize()
    function environment(lod) {
      const ray=reflect(v.negate(),n)
      const sky=mix(vec3(.30,.46,.70),vec3(.58,.36,.21),sunset)
      const backdrop=mix(vec3(.065,.055,.043),sky,smoothstep(-.16,.23,ray.y)).mul(night.mul(.94).oneMinus())
      return reflections.environment(ray,lod,backdrop)
    }
    if (type==='Proxy') {
      const day=mix(vec3(.023,.035,.045),vec3(.087,.062,.046),sunset)
      return vec4(mix(day,vec3(.115,.078,.044),night).add(environment(1.2).mul(.22)),1)
    }
    const ink=attribute('finish','vec4'), color=sRGBTransferEOTF(ink.rgb).toVar()
    if (type==='Glass') {
      const f=n.dot(v).saturate().oneMinus().pow(5)
      const env=environment(1.2).toVar(), film=vec3(.11).toVar(), mirror=float(.81).toVar()
      // Partitions mirror the room and are no brighter than it, the panes of
      // the facade mirror the campus. A picture taken in the middle of the
      // room does not fit the wall behind the glass, so a partition keeps it
      // soft and faint even where glass would mirror all.
      if (room) If(ink.a.lessThan(.5),()=>{
        const at=room.axes(positionLocal).toVar()
        env.assign(room.view(at,room.axes(reflect(v.negate(),n)),float(2)))
        mirror.assign(.3)
        film.assign(room.view(at,room.axes(n),float(5)).mul(.3))
      })
      return vec4(mix(color.mul(film),env,f.mul(.38).add(.61)),mix(.105,mirror,f))
    }
    const light=vec3(lens).toVar(), {skylight}=source.uniforms
    if (skylight) If(varying(attribute('grain','vec4').x.mul(255).round().mod(32)).sub(skylight.value).abs().lessThan(.5),()=>{
      const [day,dusk,dark]=SKYLIGHT.map(c=>vec3(...c))
      light.assign(mix(mix(day,dusk,sunset),dark,night))
    })
    return vec4(color.mul(light),1)
  })()
  return m
}

export function gpuMuseum(reflections,standard) {
  // A return trip creates a new light grid. Tie material lifetime to the
  // loader's source so no node retains a disposed texture after eviction.
  const cache=new WeakMap(), grids=new WeakMap()
  return function convert(source,type) {
    if (cache.has(source)) return cache.get(source)
    const grid=source.uniforms.cells?.value
    if (grid && !grids.has(grid)) grids.set(grid,ceilingLights(source.uniforms))
    const m=type==='Glass' || type==='Proxy' || type==='Lamp'
      ? panesAndFixtures(source,type,reflections)
      : exhibit(source,type,standard,grids.get(grid))
    m.name='GPU Beaty '+type
    cache.set(source,m)
    source.addEventListener('dispose',function release() {
      source.removeEventListener('dispose',release)
      cache.delete(source)
      m.dispose()
    })
    return m
  }
}
