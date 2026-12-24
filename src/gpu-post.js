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
//
// A chain is the scene's pass with the effects and the filter behind it. During
// a walk a new one is made ready beside the one in use, which stays in the
// picture until then. `aside` starts a compilation of the scene and `trial`
// draws once while the browser makes the missing pipelines (WebGPU only).
export function gpuPost(renderer,scene,camera,sun,{aside,trial,changed}) {
  const current=uniform(new Matrix4()), prior=uniform(new Matrix4())
  // Instanced trees already use most of the 16 vertex attributes. The
  // campus is fixed in world space, so reproject the final vertex with
  // two stable camera transforms instead of a second instance matrix.
  const ndc=matrix=>{
    const clip=matrix.mul(vec4(positionWorld,1))
    return clip.xy.div(clip.w.max(.00001))
  }
  // Three writes the shaders of the whole scene once for each description of the
  // attachments. Another object with the same content counts as a new one.
  const moving=mrt({output,motion:ndc(current).sub(ndc(prior))}), views={}
  let shown, next, history=false
  function scenePass(kind) {
    if (!views[kind]) {
      views[kind]=pass(scene,camera)
      if (kind==='moving') views[kind].setMRT(moving)
    }
    return views[kind]
  }
  function build(key,aa,active) {
    const owned=new Set(), chain={key,aa,active}
    function retain(node) {owned.add(node);return node}
    function image(node) {
      const result=convertToTexture(node)
      if (result!==node && result.isRTTNode) retain(result)
      return result
    }
    chain.done=new Promise(resolve=>{chain.settle=resolve})
    chain.dispose=()=>{
      chain.pipeline?.dispose()
      chain.layers?.dispose?.()
      for (const node of owned) node.dispose()
      chain.settle()
    }
    const effects=Object.values(active).some(Boolean)
    if (aa==='off' && !effects) return chain
    const view=chain.view=scenePass(aa.startsWith('taa') ? 'moving' : 'plain')
    const color=view.getTextureNode('output')
    const depth=view.getTextureNode('depth')
    if (effects) chain.layers=gpuEffects({color,depth,camera,sun,active,scene})
    let result=chain.layers?.output ?? color
    if (aa.startsWith('taa')) {
      chain.temporal=retain(traa(image(result),depth,view.getTextureNode('motion'),camera))
      result=chain.temporal.getTextureNode()
    }
    if (aa.endsWith('smaa')) {
      // Without the meter the room's gain comes after this filter. Show the
      // filter the brighter picture, or it finds no edges in a dim room.
      const gain=active.exposure ? null : uniform(1).onRenderUpdate(()=>Math.max(1,eyes.gain))
      const seen=retain(smaa(image(gain ? result.mul(vec4(gain,gain,gain,1)) : result)))
      result=gain ? seen.div(vec4(gain,gain,gain,1)) : seen
    }
    const pipeline=chain.pipeline=new RenderPipeline(renderer)
    if (aa==='fxaa') {
      pipeline.outputColorTransform=false
      result=retain(fxaa(image(renderOutput(result,renderer.toneMapping,renderer.outputColorSpace))))
    }
    pipeline.outputNode=result
    return chain
  }
  function restart() {
    history=false
    shown?.temporal?.setSize(1,1)
    shown?.layers?.reset?.()
  }
  // The scene's pass keeps its shaders for the way back, but not its pictures.
  function drop(chain) {
    chain.dispose()
    if (chain.view && chain.view!==shown?.view && chain.view!==next?.view) chain.view.setSize(1,1)
  }
  function forget() {
    const chain=next
    next=undefined
    if (chain) drop(chain)
  }
  function swap() {
    const old=shown
    shown=next
    next=undefined
    if (old) drop(old)
    restart()
    shown.settle()
  }
  async function prepare(chain) {
    try {
      if (chain.view!==shown.view) {
        chain.job=aside(()=>{
          if (!chain.view) return
          chain.view.setSize(1,1)
          renderer.setRenderTarget(chain.view.renderTarget)
          renderer.setMRT(chain.view.getMRT())
        })
        await chain.job
      }
      if (chain!==next) return
      if (trial) {
        await new Promise(resolve=>{chain.audition=resolve})
        if (chain!==next) return
      }
    } catch (error) {
      if (chain!==next) return
      console.warn('Preparing the picture filter',error)
    }
    swap()
    changed()
  }
  function configure(mode,display,walking=false) {
    const aa=displayMode(mode,true)
    const rich=mobile || features.post
    const active={
      fog:rich && features.fog!==false && sun.castShadow && !sun.userData.night,
      bloom:rich && features.bloom!==false,
      ao:rich && features.ao!==false,
      exposure:rich && features.exposure!==false,
    }
    active.volume=active.fog && camera.coordinateSystem===WebGPUCoordinateSystem && features.volume!==false
    const key=[aa,...Object.values(active)].join('/')
    if (key===shown?.key) forget()
    else if (key!==next?.key) {
      forget()
      next=build(key,aa,active)
      if (walking && shown) prepare(next)
      else swap()
    }
    Object.assign(display,{aa:shown.aa,volume:shown.active.volume,effects:{...shown.active,farShadows:display.farShadows},
      effectsSupported:true,changing:next?.aa})
    return next?.done
  }
  function render({pipeline}) {
    if (pipeline) pipeline.render()
    else renderer.render(scene,camera)
  }
  return {
    configure,
    async compile() {
      // Behind the loading screen nothing has to wait for a frame.
      if (next) {
        await next.job?.catch(()=>{})
        if (next) {
          swap()
          changed()
        }
      }
      return shown.view ? shown.view.compileAsync(renderer) : renderer.compileAsync(scene,camera)
    },
    reset:restart,
    draw(){
      const audition=next?.audition
      if (shown.temporal || audition && next.temporal) {
        camera.updateMatrixWorld()
        prior.value.copy(current.value)
        current.value.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
        if (!history) prior.value.copy(current.value)
        history=true
      }
      if (audition) {
        // The chain in use draws over it before anyone sees this picture.
        next.audition=null
        // What came to the campus since the compilation is made here.
        trial(()=>render(next),next.view!==shown.view && next.view?.renderTarget).then(audition)
      }
      render(shown)
    }
  }
}
