import * as T from 'three'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { FXAAShader } from 'three/addons/shaders/FXAAShader.js'
import { TemporalHistory, exposureMeter } from './atmosphere.js'
import { mobileAir } from './mobile-air.js'
import { mobileAO } from './mobile-ao.js'
import { mobileBloom } from './mobile-bloom.js'
import { features } from './features.js'
import { eyeShader } from './eyes.js'

// Measure contrast after approximate tone compression. Only the final sample
// gets the renderer's actual display curve and sRGB conversion.
const fxaa=exposure=>FXAAShader.fragmentShader
  .replace('return dot( Sample( tex2D, uv ).rgb, vec3( 0.3, 0.59, 0.11 ) );',`
    vec3 seen=${exposure?'openEye(Sample(tex2D,uv).rgb,texture2D(reading,vec2(.5)).r)':'Sample(tex2D,uv).rgb'};
    float y=max(0.,dot(seen,vec3(.3,.59,.11)))*toneMappingExposure;
    return sqrt(y/(1.+y));`)
  .replace('void main()', 'void fxaaMain()')

// Combine the selected layers in one pass. Compile out inactive samplers,
// including the scene depth sampler when only bloom or exposure is selected.
function composite(aa,air,ao,bloom,exposure) {
  const uniforms=T.UniformsUtils.clone(FXAAShader.uniforms)
  const depth=air || ao
  if (depth) uniforms.sceneDepth={value:null}
  if (exposure) uniforms.reading=exposure.reading
  for (const pass of [air,ao,bloom]) if (pass) Object.assign(uniforms,pass.uniforms)
  return new FullScreenQuad(new T.ShaderMaterial({
    uniforms,vertexShader:FXAAShader.vertexShader,
    fragmentShader:/* glsl */ `
      ${exposure?'uniform sampler2D reading;'+eyeShader:''}
      ${aa==='fxaa'?fxaa(exposure):'varying vec2 vUv; uniform sampler2D tDiffuse;'}
      ${depth?'uniform highp sampler2D sceneDepth;':''}
      ${air?.glsl??''}
      ${ao?.glsl??''}
      ${bloom?.glsl??''}
      void main() {
        ${aa==='fxaa'?'fxaaMain();':'gl_FragColor=texture2D(tDiffuse,vUv);'}
        ${depth?'float z=texture2D(sceneDepth,vUv).r;':''}
        ${ao?'gl_FragColor.rgb*=ambientVisibility(vUv,z);':''}
        ${air?'gl_FragColor.rgb+=airLight(vUv,z);':''}
        ${bloom?'gl_FragColor.rgb+=bloomLight(vUv);':''}
        ${exposure?'gl_FragColor.rgb=openEye(gl_FragColor.rgb,texture2D(reading,vec2(.5)).r);':''}
        gl_FragColor.a=1.;
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    depthTest:false,depthWrite:false,
  }))
}

function temporalLayers(air,ao) {
  return {
    uniforms:{...air?.uniforms,...ao?.uniforms},
    source:`
      ${air?.glsl??''}
      ${ao?.glsl??''}
      vec3 layerLight(vec2 uv,float z){return ${air?'airLight(uv,z)':'vec3(0.)'};}
      float layerVisibility(vec2 uv,float z){return ${ao?'ambientVisibility(uv,z)':'1.'};}
    `,
  }
}

// One HDR render of the campus serves all effects. Keep the direct path for
// AA-off without effects, and reserve full-resolution history for explicit TAA.
export function mobilePost(renderer,scene,camera,sun,floating) {
  let target,quad,history,air,ao,bloom,exposure
  let signature,lastTime=0
  const active={fog:false,ao:false,bloom:false,exposure:false}
  function reset() {
    history?.resetHistory()
    exposure?.reset()
  }
  function configure(high,aa,width,height) {
    const allow=high && floating
    const fog=allow && features.fog && sun.castShadow && !sun.userData.night
    Object.assign(active,{fog,ao:allow&&features.ao,bloom:allow&&features.bloom,exposure:allow&&features.exposure})
    const key=[aa,...Object.values(active)].join('/')
    const needed=aa!=='off' || Object.values(active).some(Boolean)
    const depth=!!(fog || active.ao || aa==='taa')
    if (target && (!needed || !!target.depthTexture!==depth)) {
      target.dispose()
      target=null
    }
    if (signature!==key) {
      signature=key
      const layersChanged=!!air!==fog || !!ao!==active.ao
      if (quad) {
        quad.material.dispose()
        quad.dispose()
        quad=null
      }
      if (!fog) { air?.dispose(); air=null }
      if (!active.ao) { ao?.dispose(); ao=null }
      if (!active.bloom) { bloom?.dispose(); bloom=null }
      if (!active.exposure) { exposure?.dispose(); exposure=null }
      if (aa!=='taa') { history?.dispose(); history=null }
      if (fog) air??=mobileAir(camera,sun)
      if (active.ao) ao??=mobileAO(camera)
      if (active.bloom) bloom??=mobileBloom()
      // Without TAA alpha is opacity, not depth. Use the same metering
      // weights for every AA choice so toggling AA doesn't change exposure.
      if (active.exposure) exposure??=exposureMeter({depthInAlpha:false})
      if (aa==='taa') {
        if (!history) history=new TemporalHistory(camera,{},temporalLayers(air,ao))
        else if (layersChanged) history.setLayers(temporalLayers(air,ao))
      }
      if (needed) quad=composite(aa,history?null:air,history?null:ao,bloom,exposure)
    }
    if (!needed) return active
    if (!target) {
      target=new T.WebGLRenderTarget(width,height,{
        type:T.HalfFloatType,depthTexture:depth ? new T.DepthTexture(width,height,T.UnsignedIntType) : null,
      })
    }
    target.setSize(width,height)
    if (history && (history.u.invSize.value.x!==1/width || history.u.invSize.value.y!==1/height))
      history.setSize(width,height)
    quad.material.uniforms.resolution.value.set(1/width,1/height)
    if (!history && (air || ao)) quad.material.uniforms.sceneDepth.value=target.depthTexture
    return active
  }
  function draw() {
    if (!target) return renderer.render(scene,camera)
    const {width,height,depthTexture}=target
    const now=performance.now()
    try {
      history?.start()
      renderer.setRenderTarget(target)
      renderer.render(scene,camera)
      let image=target.texture
      air?.render(renderer,depthTexture,width,height)
      ao?.render(renderer,depthTexture,width,height)
      if (history) {
        history.prepare(image,depthTexture)
        image=history.render(renderer)
      }
      bloom?.render(renderer,image,width,height,sun.userData.night)
      exposure?.render(renderer,image,(now-lastTime)*.001)
      lastTime=now
      quad.material.uniforms.tDiffuse.value=image
    } finally {
      renderer.setRenderTarget(null)
      if (history) camera.updateProjectionMatrix()
    }
    quad.render(renderer)
  }
  return {configure,draw,reset,temporal:()=>!!history}
}
