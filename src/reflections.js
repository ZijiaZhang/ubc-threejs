import { bakedReflections } from './features.js'
import { panoramaBank, panoramaShader } from './reflection-maps.js'
import * as T from 'three'
import { mobile } from './device.js'
import { renderCapture } from './atlas-light.js'

// A single complete probe stays visible while all six faces of the next one
// are captured. Only glass and polished surfaces need the second sampler.
export const reflectionShader = bakedReflections ? panoramaShader : /* glsl */ `
  uniform samplerCube localReflection, priorReflection;
  uniform float hasReflection, probeMix;
  vec3 localEnvironment(vec3 ray, float lod, vec3 fallback) {
    vec3 color = fallback;
    if (hasReflection>0.) {
      vec3 nextColor = textureLod(localReflection,ray,lod).rgb;
      if (probeMix<1.) nextColor = mix(textureLod(priorReflection,ray,lod).rgb,nextColor,probeMix);
      color = mix(fallback,nextColor,hasReflection);
    }
    return color;
  }
`

export function reflectionBank(renderer,scene,camera,floating) {
  if (bakedReflections) return panoramaBank(camera)
  const targets=Array.from({length:2},()=>new T.WebGLCubeRenderTarget(mobile ? 128 : 256,{
    type:floating ? T.HalfFloatType : T.UnsignedByteType,
    generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,
  }))
  const cube=new T.CubeCamera(.55,275,targets[0])
  if (mobile) cube.layers.set(2)
  cube.coordinateSystem=renderer.coordinateSystem
  cube.updateCoordinateSystem()
  const localReflection={value:null}, priorReflection={value:null}
  const hasReflection={value:0}, probeMix={value:1}
  const uniforms={localReflection,priorReflection,hasReflection,probeMix}
  let wanted=true, face=0, next=0, fade=1, last=0, lastFace=0, indoors=false
  const eye=new T.Vector3()
  function reset(dispose=false) {
    localReflection.value=priorReflection.value=null
    hasReflection.value=0
    probeMix.value=fade=1
    face=next=0
    wanted=true
    if(dispose)for(const target of targets) target.dispose()
  }
  function capture(target) {
    const previous=renderer.getRenderTarget()
    const side=renderer.getActiveCubeFace(), level=renderer.getActiveMipmapLevel()
    const current=localReflection.value, ready=hasReflection.value
    // Do not sample the attachment or recursively brighten the glazing.
    localReflection.value=null
    hasReflection.value=0
    try {
      target.texture.mipmapsAutoUpdate=face===5
      renderer.setRenderTarget(target,face)
      renderCapture(renderer,scene,cube.children[face])
    } finally {
      target.texture.mipmapsAutoUpdate=true
      renderer.setRenderTarget(previous,side,level)
      localReflection.value=current
      hasReflection.value=ready
    }
  }
  function update(updatingShadows) {
    const now=performance.now()
    const travel=cube.position.distanceToSquared(camera.position)
    // Within a ground floor the last cube from outdoors stays, see gpu-reflections.js.
    if ((indoors ? eye.distanceToSquared(camera.position) : travel)>35*35 && (face || localReflection.value)) reset()
    eye.copy(camera.position)
    if (fade<1) {
      // Bound the per-frame step even on a slow frame or after tab resume.
      fade=Math.min(1,fade+Math.min(.13,(now-last)/420))
      last=now
      const amount=T.MathUtils.smoothstep(fade,0,1)
      if (priorReflection.value) probeMix.value=amount
      else hasReflection.value=amount
      if (fade===1) priorReflection.value=null
      return
    }
    if(!face && !wanted && travel<7*7)return
    if(mobile && (updatingShadows || now-lastFace<95))return
    if(!face) {
      if(indoors)return
      // A turn or a late geometry packet can refresh the scene without
      // moving the reflection origin to the other side of a nearby pane.
      if(!localReflection.value || travel>2*2) cube.position.copy(camera.position)
      cube.updateMatrixWorld()
      wanted=false
    }
    lastFace=now
    capture(targets[next])
    if(++face<6)return true
    face=0
    priorReflection.value=localReflection.value
    localReflection.value=targets[next].texture
    next=1-next
    probeMix.value=priorReflection.value ? 0 : 1
    last=performance.now()
    fade=0
    return true
  }
  return {uniforms,reset,update,request(){wanted=true},within(room){indoors=room}}
}
