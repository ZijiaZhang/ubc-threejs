import { Matrix4, RenderPipeline, WebGPUCoordinateSystem } from 'three/webgpu'
import { pass, output, positionWorld, vec4, uniform, mrt, renderOutput, convertToTexture } from 'three/tsl'
import { traa } from 'three/addons/tsl/display/TRAANode.js'
import { fxaa } from 'three/addons/tsl/display/FXAANode.js'
import { smaa } from 'three/addons/tsl/display/SMAANode.js'
import { displayMode } from './display.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { gpuEffects } from './gpu-effects.js'
import { eyes } from './eyes.js'

// Share the scene depth between the effects. Only temporal AA needs a
// velocity attachment; avoid both history and MRT on the direct path.
export function gpuPost(renderer,scene,camera,sun) {
  let pipeline, temporal, layers, key, beauty
  const current=uniform(new Matrix4()), prior=uniform(new Matrix4())
  let history=false
  const owned=new Set()
  function retain(node) {owned.add(node);return node}
  function image(node) {
    const result=convertToTexture(node)
    if (result!==node && result.isRTTNode) retain(result)
    return result
  }
  function release() {
    pipeline?.dispose()
    layers?.dispose?.()
    for (const node of owned) node.dispose()
    owned.clear()
    pipeline=temporal=layers=beauty=undefined
    history=false
  }
  function configure(mode,display) {
    const aa=displayMode(mode,true)
    const rich=mobile || features.post
    const active={
      fog:rich && features.fog!==false && sun.castShadow && !sun.userData.night,
      bloom:rich && features.bloom!==false,
      ao:rich && features.ao!==false,
      exposure:rich && features.exposure!==false,
    }
    active.volume=active.fog && camera.coordinateSystem===WebGPUCoordinateSystem && features.volume!==false
    Object.assign(display,{aa,volume:active.volume,effects:{...active,farShadows:display.farShadows},effectsSupported:true})
    const next=[aa,...Object.values(active)].join('/')
    if (next===key) return
    release()
    key=next
    const effects=Object.values(active).some(Boolean)
    if (aa==='off' && !effects) return
    beauty=retain(pass(scene,camera))
    const color=beauty.getTextureNode('output')
    const depth=beauty.getTextureNode('depth')
    if (effects) layers=gpuEffects({color,depth,camera,sun,active,scene})
    let result=layers?.output ?? color
    if (aa.startsWith('taa')) {
      // Instanced trees already use most of the 16 vertex attributes. The
      // campus is fixed in world space, so reproject the final vertex with
      // two stable camera transforms instead of a second instance matrix.
      const ndc=matrix=>{
        const clip=matrix.mul(vec4(positionWorld,1))
        return clip.xy.div(clip.w.max(.00001))
      }
      beauty.setMRT(mrt({output,motion:ndc(current).sub(ndc(prior))}))
      temporal=retain(traa(image(result),depth,beauty.getTextureNode('motion'),camera))
      result=temporal.getTextureNode()
    }
    if (aa.endsWith('smaa')) {
      // Without the meter the room's gain comes after this filter. Show the
      // filter the brighter picture, or it finds no edges in a dim room.
      const gain=active.exposure ? null : uniform(1).onRenderUpdate(()=>Math.max(1,eyes.gain))
      const seen=retain(smaa(image(gain ? result.mul(vec4(gain,gain,gain,1)) : result)))
      result=gain ? seen.div(vec4(gain,gain,gain,1)) : seen
    }
    pipeline=new RenderPipeline(renderer)
    if (aa==='fxaa') {
      pipeline.outputColorTransform=false
      result=retain(fxaa(image(renderOutput(result,renderer.toneMapping,renderer.outputColorSpace))))
    }
    pipeline.outputNode=result
  }
  return {
    configure,
    compile(){return beauty ? beauty.compileAsync(renderer) : renderer.compileAsync(scene,camera)},
    reset(){history=false;temporal?.setSize(1,1);layers?.reset?.()},
    draw(){
      if (temporal) {
        camera.updateMatrixWorld()
        prior.value.copy(current.value)
        current.value.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
        if (!history) prior.value.copy(current.value)
        history=true
      }
      if (pipeline) pipeline.render()
      else renderer.render(scene,camera)
    }
  }
}
