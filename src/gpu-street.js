import * as T from 'three/webgpu'
import {
  Fn, If, Loop, Break, Continue, attribute, cameraPosition, cameraProjectionMatrix,
  cameraViewMatrix, diffuseColor, float, ivec2, materialEmissive, mix, normalWorld,
  positionGeometry, positionView, positionWorld, select, smoothstep, texture,
  varying, vec2, vec3, vec4,
} from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { streetGrid, streetLighting } from './street-light.js'
import { mobile } from './device.js'

// Reuse the original instanced fixture positions and lens radii. All halos
// share a single depth-tested additive draw, including the distant globes.
function haloMaterial() {
  const m = new T.NodeMaterial()
  m.name = 'Street lamp halos'
  m.lights = false
  m.transparent = true
  m.blending = T.AdditiveBlending
  m.depthWrite = false
  m.fog = false
  const origin = attribute('origin','vec3'), profile = attribute('profile','vec2')
  m.positionNode = origin
  const eye = cameraViewMatrix.mul(vec4(origin,1)).xyz, d = eye.length().max(.01)
  const width = profile.x.mul(6.5).add(.15), size = width.max(d.mul(.013))
  const globe = profile.y.lessThan(.5).or(profile.y.greaterThan(3.5))
  const facing = smoothstep(-.09,.14,origin.y.sub(cameraPosition.y).div(d))
  const attenuation = smoothstep(120,290,d).oneMinus().mul(width.div(size),select(globe,1,facing))
  const offset = select(globe,profile.x.mul(1.02),.065)
  const center = eye.sub(eye.div(d).mul(offset))
  const xy = positionGeometry.xy
  const clip = cameraProjectionMatrix.mul(vec4(center.add(vec3(xy.mul(size),0)),1))
  m.vertexNode = select(attenuation.lessThan(.001),vec4(2,2,2,1),clip)
  const tint = select(profile.y.greaterThan(1.5).and(profile.y.lessThan(3.5)),vec3(1,.61,.28),vec3(1,.72,.41))
  const radius = varying(xy.mul(2)).length()
  const energy = radius.mul(-5).exp().mul(.135).add(radius.pow2().mul(-99).exp().mul(.35))
  // A raw fragment output bypasses NodeMaterial's MRT builder and fails
  // validation when temporal AA requests a second (motion) attachment.
  m.colorNode = vec4(varying(tint.mul(attenuation)).mul(energy,radius.oneMinus().max(0)),1)
  return m
}

// Avoid ANGLE emitting duplicate HLSL dynamic-index helpers for uniforms
// and locals. The channel is always an exact integer between zero and three.
const lane = index => vec4(0,1,2,3).sub(float(index)).abs().oneMinus().max(0)

const {north,rows}=streetGrid

// Four 128x128 downward depth projections share each RGBA tile. Filter
// visibility after the depth comparison so surfaces stay separated at edges.
function shadow(atlas,id,ray,distance,nl) {
  const denominator = ray.abs().dot(vec3(1)).max(.0001)
  const q = vec2(ray.x.add(ray.z),ray.z.sub(ray.x)).div(denominator).mul(64).add(63.5).toVar()
  const origin = vec2(id.div(4).floor().mod(8),id.div(32).floor()).mul(128).add(vec2(0,rows+3))
  const channel = lane(id.mod(4)), uv = q.floor(), f = q.fract()
  const bias = distance.mul(nl.oneMinus().mul(.04).add(.012)).add(.09)
  function tap(x,y) {
    const pos = origin.add(uv.add(vec2(x,y)).clamp(0,127))
    const t = atlas.load(ivec2(pos)).dot(channel)
    return smoothstep(distance.sub(bias),distance.sub(bias.mul(.05)),t.pow2().mul(24))
  }
  return mix(mix(tap(0,0),tap(1,0),f.x),mix(tap(0,1),tap(1,1),f.x),f.y)
}

const empty = new T.DataTexture(new Uint8Array(4),1,1)
empty.needsUpdate = true
const atlas = texture(empty,ivec2(0)), afterDark = uniform(0)

// The lanterns of the outer streets on the leaves of a crown. Leaves hang at
// every angle and let light through, so the whole near side glows; one value
// for each corner of a leaf is enough. No leaf beside the glass burns out. `at` and `normal` in the world.
export const lanternOnLeaves = (at,normal) => varying(Fn(()=>{
  const result = vec3(0).toVar(), p = vec3(at).toVar(), n = vec3(normal).normalize().toVar()
  const bytes = uv => atlas.load(ivec2(uv)).mul(255).add(.5).floor()
  const record = index => bytes(vec2(index.mod(1024),index.div(1024).floor().add(rows)))
  If(afterDark.greaterThan(.5).and(cameraPosition.sub(p).length().lessThan(260)),()=>{
    const cell = p.xz.add(vec2(640,north)).div(6).floor().toVar()
    If(cell.x.greaterThanEqual(0).and(cell.y.greaterThanEqual(0)).and(cell.x.lessThan(512)).and(cell.y.lessThan(rows)),()=>{
      const uv = cell.mul(vec2(2,1)), ids = bytes(uv).add(bytes(uv.add(vec2(1,0))).mul(256)).sub(1).toVar()
      Loop(4,({i})=>{
        const id = ids.dot(lane(i)).toVar()
        If(id.lessThan(0),()=>{ Break() })
        const index = id.mul(3), e = record(index.add(2)).toVar()
        If(e.x.lessThan(3.5),()=>{ Continue() })
        const a = record(index).toVar(), b = record(index.add(1)).toVar()
        const center = vec3(a.x.add(a.y.mul(256)).div(24).sub(640),
          a.z.add(a.w.mul(256)).div(512),b.x.add(b.y.mul(256),e.y.mul(65536)).div(20).sub(north))
        const delta = center.sub(p).toVar(), d2 = delta.dot(delta).toVar(), distance = d2.max(.0001).sqrt().toVar(), L = delta.div(distance).toVar()
        const h = b.z.div(28), reach = h.mul(3).add(3).min(24)
        const beam = smoothstep(-.75,-.25,L.y).mul(L.y.max(0).mul(-.95).add(1.5))
        const side = n.dot(L).mul(.5).add(.5)
        const power = h.pow2().mul(.55,e.z.mul(.01)), cutoff = smoothstep(reach.mul(.4),reach,distance).oneMinus()
        result.addAssign(vec3(1,.678,.37).mul(power.mul(beam,cutoff).div(d2.add(3.5)).mul(side.mul(side).mul(.5))))
      })
    })
  })
  return result
})())

// Match streetShader in street-light.js. The grid, records and shadows
// all use integer texel loads from the same texture. At most four fixtures
// affect a point, independently of the number of lamps in the scene.
function streetNode() {
  const bytes = uv => atlas.load(ivec2(uv)).mul(255).add(.5).floor()
  const record = index => bytes(vec2(index.mod(1024),index.div(1024).floor().add(rows)))
  return Fn(()=>{
    const result = vec3(0).toVar(), range = positionView.length()
    // Evaluate normal-map derivatives outside any divergent grid branches.
    const p = positionWorld, n = normalWorld.toVar(), base = diffuseColor.rgb
    If(afterDark.greaterThan(.5).and(range.lessThan(340)),()=>{
      const cell = p.xz.add(vec2(640,north)).div(6).floor().toVar()
      const valid = cell.x.greaterThanEqual(0).and(cell.y.greaterThanEqual(0))
        .and(cell.x.lessThan(512)).and(cell.y.lessThan(rows))
      If(valid,()=>{
        const uv = cell.mul(vec2(2,1))
        const ids = bytes(uv).add(bytes(uv.add(vec2(1,0))).mul(256)).sub(1).toVar()
        Loop(4,({i})=>{
          const id = ids.dot(lane(i)).toVar()
          If(id.lessThan(0),()=>{ Break() })
          const index = id.mul(3), a = record(index).toVar(), b = record(index.add(1)).toVar(), e = record(index.add(2)).toVar()
          const center = vec3(a.x.add(a.y.mul(256)).div(24).sub(640),
            a.z.add(a.w.mul(256)).div(512),b.x.add(b.y.mul(256),e.y.mul(65536)).div(20).sub(north))
          const delta = center.sub(p).toVar(), d2 = delta.dot(delta)
          const h = b.z.div(28), radius = b.w.div(500), reach = h.mul(3).add(3).min(24)
          If(d2.greaterThan(reach.pow2()),()=>{ Continue() })
          const type = e.x
          const globe = type.lessThan(.5), post = type.greaterThan(2.5).and(type.lessThan(3.5))
          // 4: a lantern on a street. Its glass throws most of the light sideways,
          // and some up into the crowns, until its lid ends it.
          const lantern = type.greaterThan(3.5)
          const rgb = select(type.greaterThan(1.5).and(type.lessThan(3.5)),vec3(1,.555,.234),vec3(1,.678,.37))
          const distance = d2.max(.0001).sqrt(), L = delta.div(distance)
          const radial = delta.xz.length(), dy = delta.y
          const atGlobe = radial.lessThan(radius.add(.028)).and(dy.abs().lessThan(radius.add(.035)))
          const atHead = radial.lessThan(radius.add(.03)).and(dy.abs().lessThan(.072)).and(n.y.lessThan(-.28))
          const atPost = post.and(radius.greaterThan(.12)).and(radial.lessThan(radius.add(.03)))
            .and(dy.lessThan(.04)).and(dy.greaterThan(-1.72))
          If(select(globe,atGlobe,atHead).or(atPost),()=>{
            result.addAssign(rgb.mul(select(globe,2.15,4.25)))
          })
          If(distance.lessThan(radius),()=>{ Continue() })
          const beam = select(globe,L.y.max(0).mul(.59).add(.41),
            select(post,smoothstep(-.2,.44,L.y).mul(.65).add(.35),
              select(lantern,smoothstep(-.75,-.25,L.y).mul(L.y.max(0).mul(-.95).add(1.5)),smoothstep(.025,.49,L.y))))
          If(beam.lessThanEqual(0),()=>{ Continue() })
          const nl = n.dot(L).max(0), visibility = float(1).toVar()
          If(dy.greaterThan(.02),()=>{
            visibility.assign(shadow(atlas,id,delta.negate(),distance,nl))
          })
          const power = select(globe.or(lantern),.55,select(post,.44,.82)).mul(h.pow2(),e.z.mul(.01))
          const cutoff = smoothstep(reach.mul(.4),reach,distance).oneMinus()
          const energy = power.mul(beam,cutoff).div(d2.add(.24))
          const halfway = L.add(cameraPosition.sub(p).normalize())
          const sheen = halfway.div(halfway.length().max(.0001)).dot(n).max(0).pow(22).mul(.044)
          result.addAssign(rgb.mul(energy,base.add(sheen).mul(visibility,nl).add(base.mul(.034))))
        })
      })
    })
    return result.mul(smoothstep(235,340,range).oneMinus())
  })()
}

export function gpuStreet(scene) {
  // Let the original loader own the survey, depth atlas and mobile eviction.
  // Only its shader material is specific to WebGLRenderer.
  const lights = streetLighting({add(mesh) {
    mesh.material.dispose()
    mesh.material = haloMaterial()
    scene.add(mesh)
  }})
  const direct = streetNode()
  const patched = new WeakSet()
  let loading, night = false
  async function selectSky(key) {
    night = key === 'night'
    if (night) {
      loading ??= lights.select(true).finally(()=>{ loading=null })
      await loading
    }
    if (!night) {
      const previous = atlas.value
      await lights.select(false)
      // TextureNode.load() retains its original texture even after rebinding.
      // Drop the retired 11 MB CPU buffer only after mobile GPU disposal.
      if (mobile && previous !== empty) previous.image.data = null
    }
    atlas.value = lights.uniforms.streets.value ?? empty
    afterDark.value = lights.uniforms.afterDark.value
  }
  function apply(material,source) {
    if (!material?.isNodeMaterial || !material.emissive || !material.lights ||
        material.fragmentNode || patched.has(material)) return material
    patched.add(material)
    // The streamed field supplies indirect light. Add only the direct term
    // and the lens, preserving the existing window, exhibit and GI nodes.
    material.emissiveNode = (material.emissiveNode ?? materialEmissive).add(direct)
    return material
  }
  // The atlas covers the whole campus. Walking requires no light uploads.
  return {select:selectSky,update(){},apply}
}
