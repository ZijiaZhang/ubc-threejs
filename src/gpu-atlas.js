import { DataArrayTexture, LinearFilter, Vector4 } from 'three/webgpu'
import {
  Fn, If, attribute, float, int, positionView, select, smoothstep, step,
  texture, uniform, uniformArray, varying, vec2, vec3, vec4,
} from 'three/tsl'
import { atlasLight, atlasUniforms } from './atlas-light.js'
import { mobile } from './device.js'
import { features } from './features.js'

// Use the same index, WebP requests, eviction order and fades in both
// comparison renderers. The original mobile upload shortcut is specific
// to WebGLRenderer. Both WebGPURenderer backends support layer updates.
export function gpuAtlas(scene,renderer,field) {
  const pages=features.atlas ? atlasLight() : null
  const {atlasMap,atlasActive,atlasPages}=atlasUniforms
  const empty=new DataArrayTexture(new Uint8Array(4),1,1,1)
  // WGSL chooses textureLoad or filtered sampling at compile time.
  empty.minFilter=empty.magFilter=LinearFilter
  empty.needsUpdate=true
  const map=texture(empty,vec2(0)), active=uniform(0)
  const rows=Array.from({length:atlasPages.value?.length/4 || 0},()=>new Vector4())
  const table=pages && uniformArray(rows,'vec4')
  function bind() {
    active.value=atlasActive.value
    map.value=atlasMap.value ?? empty
    for (let i=0;i<rows.length;i++) rows[i].fromArray(atlasPages.value,i*4)
  }

  // A cached material can draw a distant proxy, a newly arrived mesh and
  // a charted mesh. Compile the sampler only for the third geometry layout.
  const lookup=Fn(builder=>{
    if (!builder.hasGeometryAttribute('atlasUV')) return vec4(0)
    const uv=attribute('atlasUV','vec3')
    const raw=mobile ? uv.mul(65535).round() : uv
    const coord=varying(vec3(mobile ? raw.xy.mul(.25) : raw.xy,step(.5,raw.z)))
    const base=varying(mobile ? raw.z.sub(1).mul(416).add(1) : raw.z).setInterpolation('flat')
    const page=base.add(coord.xy.div(640).floor().dot(vec2(1,16))).toVar()
    const pos=int(0).toVar()
    for (let jump=rows.length/2;jump>=1;jump/=2) {
      const next=pos.add(int(jump))
      pos.assign(select(table.element(next).x.lessThanEqual(page),next,pos))
    }
    const pair=table.element(pos).toVar()
    const entry=select(pair.x.equal(page),pair.y,select(pair.z.equal(page),pair.w,float(-1))).toVar()
    const valid=active.mul(step(.5,base),step(.99999,coord.z))
    const fade=smoothstep(65,95,positionView.length()).oneMinus()
    const weight=entry.fract().mul(2,valid,fade)
    return vec4(coord.xy.mod(640).add(1).div(642),entry.max(0).floor(),weight)
  },'vec4')().toVar()
  const incident=Fn(builder=>{
    if (!builder.hasGeometryAttribute('atlasUV')) return vec4(0)
    const texel=vec4(0).toVar()
    If(lookup.w.greaterThan(0),()=>{
      texel.assign(map.sample(lookup.xy).depth(int(lookup.z)).level(0))
    })
    return texel
  },'vec4')()
  const surface={incident,weight:lookup.w}
  function sample(material,source=material) {
    const data=source?.userData
    return pages && (data?.atlasLight || data?.surfaceLight || /^Beaty (Surface|Alloy|Bone)$/.test(source?.name))
      ? surface : null
  }
  field?.setAtlas(sample)
  return {
    sample, bind,
    select(key,point) {pages?.select(key,point); bind()},
    update(point) {pages?.near(point)},
    enabled(value) {pages?.enabled(value); bind()},
    stream(camera) {
      if (!pages?.stream(camera)) return false
      bind()
      return true
    },
  }
}
