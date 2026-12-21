import { NodeMaterial } from 'three/webgpu'
import {
  Fn, If, Loop, attribute, cameraPosition, faceDirection, float, int, ivec2, mix,
  positionLocal, positionWorld, reflect, smoothstep, sRGBTransferEOTF, texture,
  uniform, uniformArray, vec2, vec3, vec4,
} from 'three/tsl'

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

function exhibit(source,type,reflections,atlas,field,lights) {
  const m=new NodeMaterial()
  m.name='GPU Beaty '+type
  m.side=source.side
  m.transparent=source.transparent
  m.depthWrite=source.depthWrite
  // The exhibit has its own directional sky term and local light rig. Avoid
  // applying the outdoor sun, street lamps or ambient probes a second time.
  m.lights=false
  const night=uniform(0).onRenderUpdate(()=>source.uniforms.night.value)
  const sunset=uniform(0).onRenderUpdate(()=>source.uniforms.sunset.value)
  const chart=atlas.sample(m,source)
  const bone=type==='Bone', alloy=type==='Alloy'
  m.colorNode=Fn(()=>{
    const point=positionLocal, n=attribute('normal','vec3').normalize().mul(faceDirection)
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
      return vec4(mix(color.mul(.11),environment(1.2),f.mul(.38).add(.61)),mix(.105,.81,f))
    }
    if (type==='Lamp') return vec4(color.mul(mix(3.6,1.85,night)),1)
    const gallery=smoothstep(-2.2,.5,point.y)
    const day=mix(vec3(.34,.40,.49),vec3(.48,.29,.18),sunset)
    const sky=mix(day,vec3(.013,.021,.047),night).mul(gallery)
    const access=mix(bone?.43:.24,1,ink.a)
    if (bone) {
      const footprint=point.fwidth().length().toVar()
      const octave=scale=>mottling(point,footprint,scale)
      const patina=octave(13).mul(.27).add(octave(66).mul(.17),octave(340).mul(.26))
      color.mulAssign(vec3(.67,.9,1.15).mul(patina).add(1))
    }
    const side=n.dot(vec3(-.883,0,.469)).abs()
    let ambient=vec3(.156,.131,.107).add(sky.mul(n.y.mul(.3).add(.68,side.mul(.27)))).mul(access)
    if (chart) {
      const {incident,weight}=chart
      const baked=sky.mul(incident.a.mul(.92).add(.08)).add(incident.rgb.pow2().mul(.25,field.bounce))
      ambient=mix(ambient,baked,weight.mul(field.amount))
    }
    const {diffuse,spec}=lights(point,n,v,alloy?55:22)
    const warm=vec3(1,.755,.562).mul(night.mul(.32).oneMinus())
    let reflected=warm.mul(spec,alloy?.34:.047)
    if (alloy) {
      reflected=reflected.add(environment(3).mul(.23,color)).toVar()
      color.mulAssign(.69)
    }
    return vec4(ambient.add(warm.mul(diffuse,access)).mul(color).add(reflected.mul(access)),1)
  })()
  return m
}

export function gpuMuseum(reflections,atlas,field) {
  // A return trip creates a new light grid. Tie material lifetime to the
  // loader's source so no node retains a disposed texture after eviction.
  const cache=new WeakMap(), grids=new WeakMap()
  return function convert(source,type) {
    if (cache.has(source)) return cache.get(source)
    const grid=source.uniforms.cells?.value
    if (grid && !grids.has(grid)) grids.set(grid,ceilingLights(source.uniforms))
    const m=exhibit(source,type,reflections,atlas,field,grids.get(grid))
    cache.set(source,m)
    source.addEventListener('dispose',function release() {
      source.removeEventListener('dispose',release)
      cache.delete(source)
      m.dispose()
    })
    return m
  }
}
