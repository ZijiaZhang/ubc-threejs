import { Matrix4, RenderPipeline, WebGPUCoordinateSystem } from 'three/webgpu'
import { pass, output, positionWorld, vec2, vec4, mrt, renderOutput, convertToTexture, screenCoordinate, fract, dot } from 'three/tsl'
import { uniform } from './gpu-uniform.js'
import { seenBy } from './season-fx.js'
import { traa } from 'three/addons/tsl/display/TRAANode.js'
import { fxaa } from 'three/addons/tsl/display/FXAANode.js'
import { smaa } from 'three/addons/tsl/display/SMAANode.js'
import { sharpen } from 'three/addons/tsl/display/SharpenNode.js'
import { chosen } from './choices.js'
import { displayMode } from './display.js'
import { mobile } from './device.js'
import { features } from './features.js'
import { gpuEffects } from './gpu-effects.js'
import { eyes } from './eyes.js'
import { fast } from './fast.js'
import { has, r187, usual } from './gpu-internals.js'

// Half a step of a screen's 256 greys, in a fixed pattern: a clear sky and a dim wall show no bands. ?dither=0 without.
const dithered=new URLSearchParams(location.search).get('dither')!=='0'
const dither=node=>{
  if (!dithered) return node
  const grain=fract(fract(dot(screenCoordinate.xy,vec2(.06711056,.00583715))).mul(52.9829189)).sub(.5).div(255)
  return vec4(node.rgb.add(grain),node.a)
}
// How far the contrast between neighbours is raised after the filter: 0 most, 2 none.
const crisp={soft:.9,strong:.25}

// Share the scene depth between the effects. Only temporal AA needs a
// velocity attachment; avoid both history and MRT on the direct path.
//
// A chain is the scene's pass with the effects and the filter behind it. When an
// effect is switched during a walk, the new one is made ready beside the one in
// use, which stays in the picture until then. `trial` draws it once while the
// browser makes the missing pipelines (WebGPU only). Another filter can need the
// shaders of the whole scene. It comes behind the loading screen.
export function gpuPost(renderer,scene,camera,sun,{trial,changed}) {
  const current=uniform(new Matrix4()), prior=uniform(new Matrix4())
  // Instanced trees already use most of the 16 vertex attributes. The
  // campus is fixed in world space, so reproject the final vertex with
  // two stable camera transforms instead of a second instance matrix.
  seenBy(current,prior)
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
  function build(key,aa,active,sharp) {
    const owned=new Set(), chain={key,aa,active}
    function retain(node) {owned.add(node);return node}
    function image(node) {
      // With ?fast=1: a flat picture needs no depth buffer of the size of the screen.
      const result=fast ? convertToTexture(node,null,null,{depthBuffer:false}) : convertToTexture(node)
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
    if (aa==='off' && !effects && !sharp) return chain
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
    pipeline.outputColorTransform=false
    result=renderOutput(result,renderer.toneMapping,renderer.outputColorSpace)
    if (aa==='fxaa') result=retain(fxaa(image(result)))
    if (sharp) result=retain(sharpen(image(result),crisp[sharp]))
    result=dither(result)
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
      if (trial) await new Promise(resolve=>{chain.audition=resolve})
      if (chain!==next) return
    } catch (error) {
      if (chain!==next) return
      console.warn('Preparing the effects',error)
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
    const sharp=crisp[chosen('sharpen')] ? chosen('sharpen') : ''
    const key=[aa,...Object.values(active),sharp].join('/')
    if (key===shown?.key) forget()
    else if (key!==next?.key) {
      forget()
      next=build(key,aa,active,sharp)
      if (walking && shown) prepare(next)
      else swap()
    }
    Object.assign(display,{aa:shown.aa,volume:shown.active.volume,effects:{...shown.active,farShadows:display.farShadows},
      effectsSupported:true,changing:next?.aa})
    return next?.done
  }
  // With ?fast=1 and WebGPU. The scene's pass has a depth buffer of its own.
  // With effects the last step draws one flat rectangle on the canvas, which
  // needs no second one. Three r187 keeps the description of the canvas, so it
  // has to go when this changes. Where three is another one, the canvas keeps
  // its depth buffer.
  let flat=false, lean
  function canvasDepth(on) {
    const {backend}=renderer
    lean??=r187 && has(renderer,'getCanvasTarget') && has(backend,'get','_getDefaultRenderPassDescriptor') &&
      renderer.depth===true || usual('the canvas without a depth buffer')
    if (!lean) return
    const kept=backend.get(renderer.getCanvasTarget())
    if (!kept) return
    renderer.depth=on
    if (flat===!on) return
    flat=!on
    kept.descriptor=undefined
  }
  function settle() {
    if (!next) return
    swap()
    changed()
  }
  function render({pipeline}) {
    if (!fast) {
      if (pipeline) pipeline.render()
      else renderer.render(scene,camera)
      return
    }
    canvasDepth(!pipeline)
    try {
      if (pipeline) pipeline.render()
      else renderer.render(scene,camera)
    } finally {
      if (lean) renderer.depth=true
    }
  }
  return {
    configure,
    async compile() {
      // Behind the loading screen nothing has to wait for a frame.
      settle()
      // With ?fast=1 a compile beside the walk may have left its target current,
      // see draw() in gpu-renderer.js. This one is for the walker's own view.
      if (fast && renderer.getRenderTarget()) renderer.setRenderTarget(null)
      return shown.view ? shown.view.compileAsync(renderer) : renderer.compileAsync(scene,camera)
    },
    reset:restart,
    // For gpu-hidden.js: the depth picture of the scene that was just drawn.
    depth:()=>shown?.view?.getTextureNode('depth').value,
    // For gpu-prepare.js. settle: which view it is stands from here on. kind: the
    // shaders of the scene are written once for each. view: draws the scene
    // alone, without the effects and the filter behind it.
    settle,
    kind:()=>Object.keys(views).find(kind=>views[kind]===shown.view) ?? 'canvas',
    view() {
      if (shown.view) shown.view.updateBefore({renderer})
      else render(shown)
    },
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
        trial(()=>render(next)).then(audition)
      }
      render(shown)
    }
  }
}
