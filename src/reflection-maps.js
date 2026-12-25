import * as T from 'three'
import { fast } from './fast.js'
import { onceUploaded } from './gpu-release.js'
import { unpack } from './assets.js'
import { features } from './features.js'
import { holdCapture, setReflectionMaps } from './capture-budget.js'

// One local panorama serves both the glazing and the pool. The bake is
// linear radiance encoded as sqrt(L/(1+L)), south pole first.
export const panoramaShader = /* glsl */ `
  uniform highp sampler2D reflectionMap;
  uniform float hasReflection;
  vec3 panoramaRadiance(vec3 ray, float lod) {
    vec2 uv = vec2(atan(ray.z,ray.x)*.1591549431, asin(clamp(ray.y,-1.,1.))*.3183098862)+.5;
    vec3 q = textureLod(reflectionMap,uv,lod).rgb;
    return q*q/max(vec3(.0078),vec3(1.)-q*q);
  }
  vec3 localEnvironment(vec3 ray, float lod, vec3 fallback) {
    if (hasReflection<=0.) return fallback;
    return mix(fallback,panoramaRadiance(ray,lod),hasReflection);
  }
`

// For the demo film only (main.js hands all three on); a walk calls none.
// holdPanorama({x,z}) chooses the map as for a visitor at that point for as
// long as it is held, so a camera move of a few metres cannot change maps in
// the middle of a stretch. holdPanorama(null) gives the choice back to the camera.
// keepPanorama(true): a change from one map to another keeps the old one on
// the glass until the next is read, and then puts the next in its place at
// once. A walk fades the old one out first, and has neither while it reads.
// panoramaState() says whether the chosen map is on the glass in full.
let held=null, keep=false, report=null
export function holdPanorama(point) {
  held=point ? {x:point.x,z:point.z} : null
}
export function keepPanorama(on) {
  keep=!!on
}
export const panoramaState=()=>report?.() ?? null

// Select on position only. A turn or new geometry arriving at the same
// location must not invalidate the map or start a new scene capture.
export function panoramaBank(camera) {
  const reflectionMap={value:null}, hasReflection={value:0}, basinWeight={value:0}
  const uniforms={reflectionMap,hasReflection,basinWeight}
  let current=-1, wanted=-1, queued, loading=false, generation=0
  let last=0, fade=0, retry=0
  report=()=>({wanted,current,fade,loading:loading || !!queued,failed:retry>performance.now()})
  function reset() {
    generation++
    current=wanted=-1
    queued=null
    retry=fade=last=hasReflection.value=basinWeight.value=0
    reflectionMap.value?.dispose()
    reflectionMap.value=null
    setReflectionMaps(false,false)
  }
  async function read(id,key) {
    const ticket=generation
    loading=true
    try {
      const bytes=await unpack('./finishes/reflections/'+id+'-'+key+'.bin',1)
      if (ticket!==generation || id!==wanted) return
      const width=id===1?1024:512
      if (bytes.byteLength!==width*width*3/2) throw Error('Invalid reflection map size')
      queued={id,width,bytes}
    } catch(error) {
      if (ticket===generation && id===wanted) {
        console.warn('Temporarily using sky reflections',error)
        retry=performance.now()+15000
      }
    } finally {loading=false}
  }
  function updateMaps(key,places) {
    const {x,z}=camera.position, now=performance.now()
    const pool=Math.hypot(x-29.683,z+45.451)
    // Chosen from the camera, or from the point the film holds.
    const sx=held ? held.x : x, sz=held ? held.z : z
    let nearest=-1, distance=240
    if (features.glass) for (let i=0;i<places.length;i++) {
      const p=places[i], d=Math.hypot(sx-p.x,sz-p.z)
      if (d-(i===wanted?10:0)<distance) {
        nearest=i
        distance=d-(i===wanted?10:0)
      }
    }
    // Stay on the exact pool probe throughout the visible water footprint.
    if (features.water && (held ? Math.hypot(sx-29.683,sz+45.451) : pool)<78) nearest=1
    // The strength of a held map still follows the camera.
    if (held && places[nearest]) distance=Math.hypot(x-places[nearest].x,z-places[nearest].z)
    if (nearest!==wanted) {
      wanted=nearest
      queued=null
      retry=0
    }
    const step=Math.min(.18,(now-last)/320)
    last=now
    if (current!==wanted) {
      if (wanted>=0 && !queued && !loading && now>=retry) read(wanted,key)
      // Fade through the base environment before freeing the old GPU image.
      // For the film the old image stays, in full, until the next one is here.
      const direct=keep && current>=0 && wanted>=0
      fade=direct ? Math.min(1,fade+step) : Math.max(0,fade-step)
      if ((direct ? queued : !fade && (queued || wanted<0)) && !holdCapture()) {
        reflectionMap.value?.dispose()
        reflectionMap.value=null
        current=wanted
        if (queued) {
          const {width,bytes}=queued
          const tex=new T.DataTexture(new Uint8Array(bytes),width,width/2,T.RGBFormat)
          tex.internalFormat='RGB8'
          tex.wrapS=T.RepeatWrapping
          tex.minFilter=T.LinearMipmapLinearFilter
          tex.magFilter=T.LinearFilter
          tex.generateMipmaps=true
          if (fast) onceUploaded(tex)
          else tex.onUpdate=()=>{tex.image.data=null}
          tex.needsUpdate=true
          reflectionMap.value=tex
          queued=null
        }
      }
    } else if (current>=0) fade=Math.min(1,fade+step)
    const weight=T.MathUtils.smoothstep(fade,0,1)
    hasReflection.value=features.glass ? weight*(1-T.MathUtils.smoothstep(distance,135,230)) : 0
    basinWeight.value=features.water && current===1 ? weight*(1-T.MathUtils.smoothstep(pool,48,78)) : 0
    setReflectionMaps(hasReflection.value>0,basinWeight.value>0)
  }
  return {uniforms,reset,updateMaps,request(){}}
}
