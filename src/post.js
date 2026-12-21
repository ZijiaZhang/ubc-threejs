import * as T from 'three'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { FXAAPass } from 'three/addons/postprocessing/FXAAPass.js'
import { FXAAShader } from 'three/addons/shaders/FXAAShader.js'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { N8AOPass } from 'n8ao'
import { Atmosphere } from './atmosphere.js'
import { mobile } from './device.js'
import { features } from './features.js'

// One scene target, no ping-pong or temporal history on iOS. Estimate
// display contrast from HDR luminance for edge detection, then apply the
// renderer's actual tone curve and output transfer once to the final sample.
function mobilePost(renderer,scene,camera) {
  let target,quad
  function configure(high,aa,width,height) {
    if (aa==='off') {
      target?.dispose()
      target=null
      if (quad) quad.material.uniforms.tDiffuse.value=null
      return
    }
    target??=new T.WebGLRenderTarget(width,height,{type:T.HalfFloatType})
    target.setSize(width,height)
    if (!quad) {
      const fxaa=FXAAShader.fragmentShader
        .replace('return dot( Sample( tex2D, uv ).rgb, vec3( 0.3, 0.59, 0.11 ) );',`
          float y = max(0., dot(Sample(tex2D,uv).rgb, vec3(.3,.59,.11))) * toneMappingExposure;
          return sqrt(y / (1. + y));`)
        .replace('void main()', 'void fxaaMain()')
      quad=new FullScreenQuad(new T.ShaderMaterial({
        uniforms:T.UniformsUtils.clone(FXAAShader.uniforms),
        vertexShader:FXAAShader.vertexShader,
        fragmentShader:fxaa+`
          void main() {
            fxaaMain();
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
        depthTest:false,depthWrite:false,
      }))
    }
    quad.material.uniforms.tDiffuse.value=target.texture
    quad.material.uniforms.resolution.value.set(1/width,1/height)
  }
  return {
    configure,reset(){},
    draw() {
      if (!target) return renderer.render(scene,camera)
      renderer.setRenderTarget(target)
      try {renderer.render(scene,camera)} finally {renderer.setRenderTarget(null)}
      quad.render(renderer)
    }
  }
}

// A single pair of HDR buffers is shared when switching quality. Keep the
// unprocessed low preset on the direct path until a filter is requested.
export function postProcessing(renderer,scene,camera,sun,floating) {
  if (mobile) return mobilePost(renderer,scene,camera)
  let composer, daylight, simple, atmosphere, smaa, fxaa, advanced, direct
  let mode, w, h
  // Fit the shadow cascades to the walking camera, independent of the
  // temporal sample that happened to trigger a shadow update.
  const stableView=Object.create(camera)
  stableView.projectionMatrixInverse=new T.Matrix4()
  const fit=sun.shadow.updateMatrices
  sun.shadow.updateMatrices=function(light,view) {
    const jittered=view===camera && advanced && atmosphere?.temporal
    return fit.call(this,light,jittered ? stableView : view)
  }
  function configure(high,aa,width,height) {
    const rich=high && floating && features.post
    if (mode===aa && advanced===rich && w===width && h===height) return
    const changed=mode!==aa || advanced!==rich
    w=width
    h=height
    mode=aa
    advanced=rich
    direct=!rich && aa==='off'
    if (direct && !composer) return
    if (!composer) {
      const buffer=new T.WebGLRenderTarget(2,2,{type:floating?T.HalfFloatType:T.UnsignedByteType})
      composer=new EffectComposer(renderer,buffer)
      // Passes, history buffers and AA texel offsets all use integer pixels.
      composer.setPixelRatio(1)
    }
    if (changed) {
      for (const pass of [...composer.passes]) composer.removePass(pass)
      if (!rich && daylight) for (const pass of daylight) pass.setSize(64,64)
      if (!aa.endsWith('smaa')) smaa?.setSize(1,1)
    }
    if (direct) {composer.setSize(2,2); return}
    composer.setSize(width,height)
    if (!changed) return
    if (rich && !daylight) {
      const ao=new N8AOPass(scene,camera,width,height)
      ao.setQualityMode('Medium')
      Object.assign(ao.configuration,{gammaCorrection:false,halfRes:true,aoRadius:2.2,
        distanceFalloff:1,intensity:2.2,aoSamples:12,denoiseSamples:8})
      const output=new OutputPass()
      atmosphere=new Atmosphere(camera,sun,ao,output)
      daylight=[ao,atmosphere,new UnrealBloomPass(new T.Vector2(width,height),.079,.60,1.44),output]
    }
    if (!rich && !simple) simple=[new RenderPass(scene,camera),new OutputPass()]
    if (rich) atmosphere.temporal=aa.startsWith('taa')
    const chain=rich ? daylight : simple
    for (const pass of chain.slice(0,-1)) composer.addPass(pass)
    // SMAA works on linear light, FXAA on the display-referred image.
    if (aa.endsWith('smaa')) composer.addPass(smaa??=new SMAAPass())
    composer.addPass(chain.at(-1))
    if (aa==='fxaa') composer.addPass(fxaa??=new FXAAPass())
  }
  return {
    configure,
    reset(){atmosphere?.reset()},
    draw() {
      if (direct) return renderer.render(scene,camera)
      if (!advanced) return composer.render()
      if (atmosphere.temporal) stableView.projectionMatrixInverse.copy(camera.projectionMatrixInverse)
      atmosphere.start()
      try {composer.render()} finally {camera.updateProjectionMatrix()}
    },
  }
}
