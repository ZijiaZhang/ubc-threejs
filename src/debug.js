import { traffic } from './assets.js'
import { periods } from './display.js'
import { saveDebug, saveSample } from './debug-settings.js'
import { bakedReflections, disabled, enabledEffects, featureVisible } from './features.js'
import { mobile } from './device.js'
import { onAtlasStep, renderStats } from './capture-budget.js'
import { atlasTraffic } from './atlas-source.js'
import { materialCompression } from './astc-textures.js'
import { frameTiming } from './frame-timing.js'
import { drawHistory } from './frame-history.js'
import { gpuTime } from './gpu-time.js'
import { lodLabel } from './lod.js'
import { currentPreset } from './graphics-presets.js'
import { fast } from './fast.js'
import { notes } from './frame-notes.js'

const mib=bytes=>(bytes/1048576).toFixed(1)
const sum=values=>values.reduce((a,b)=>a+b,0)
const $=id=>document.getElementById(id)

export function monitor(renderer,readMemory,state,camera,display) {
  const stats=$('stats'), button=$('debug'), [text,curve]=stats.children
  // The comparison renderer owns its context. Reuse the CPU timers without
  // probing WebGL fences, even when Three falls back to its WebGL 2 backend.
  const comparison=!!renderer.backend
  // For the lines about the slowest pictures: what three.js counts on the card,
  // and with WebGPU the moment the card is done with what a picture sent.
  const timing=frameTiming(comparison ? {} : renderer.getContext(),gpuTime(renderer),{
    memory:()=>renderer.info.memory,
    done:()=>renderer.backend?.device?.queue?.onSubmittedWorkDone?.(),
  })
  document.addEventListener('visibilitychange',timing.reset)
  const {history}=timing
  // The text can be written in the middle of a frame. The curve is drawn only with
  // the timed refresh, and shown only once it has been drawn for this stay.
  function write(lines,draw) {
    text.textContent=lines.filter(Boolean).join('\n')
    if (!history.elapsed) curve.hidden=true
    else if (draw) {
      curve.hidden=false
      drawHistory(curve,history)
    }
  }
  let lastWrite=0, fps='–', timer
  let previousBytes=0, previousTime=performance.now(), speed=0
  const label=name=>$('feature-'+name).getAttribute('aria-label')
  function record(now,rate,effects,lastFrame) {
    if (rate!=null && now-lastWrite<700) return
    lastWrite=now
    const inactive=enabledEffects(state.features).filter(name=>!effects?.[name])
    const off=disabled(state.features).filter(name=>featureVisible(name)).map(label)
    saveSample(stats.textContent+(lastFrame?'\nLast lighting or reflection task · '+lastFrame:'')+
      (off.length?'\nDisabled · '+off.join(', '):'\nAll details enabled')+
      (inactive.length?'\nSelected but inactive · '+inactive.map(label).join(', '):''))
  }
  function sample(stage,rate) {
    if (rate!=null) fps=rate
    const {render,memory}=renderer.info
    // WebGPURenderer's render.calls accumulates across frames.
    const calls=comparison ? render.drawCalls : render.calls
    let frame=fps+' fps · '+(render.triangles/1e6).toFixed(2)+' M △ · '+calls+' calls'
    if (!state.debug) {
      if (rate!=null) text.textContent=frame
      return
    }
    if (rate!=null) timing.report(' · '+(render.triangles/1e6).toFixed(2)+' M △ · Geometries '+memory.geometries+' · Textures '+memory.textures)
    const {width,height,aa,shadow,effects,triangles,glassWalls,lod,farShadows,volume}=display()
    if (state.features.shadows) frame+=' · Shadow map '+shadow
    const {active,waiting,decoded}=traffic(), {x,z}=camera.position
    const requests=atlasTraffic()
    const now=performance.now()
    if (now-previousTime>500) {
      speed=1000*(decoded-previousBytes)/(now-previousTime)
      previousTime=now
      previousBytes=decoded
    }
    const where=stage || $('local').textContent || $('name').textContent || 'Campus walk'
    const quality=comparison ? ({low:'Low',medium:'Medium',high:'High'}[currentPreset(state)]??'Custom') : state.high?'Quality':'Performance'
    const view=where+' · '+quality+' · '+periods[state.light].label+' · '+width+'×'+height+' '+aa.toUpperCase()
    const resources='Geometries '+memory.geometries+' · Textures '+memory.textures
    const network='Loading '+(sum(active)+requests.active)+' · Queued '+(sum(waiting)+requests.waiting)+' · Decode '+mib(speed)+' MiB/s'
    const position='X '+x.toFixed(1)+'  Z '+z.toFixed(1)+' · '+(state.distant?'Long':'Standard')
    const {water,glass,waterMap,glassMap,pages,phase,lastFrame}=renderStats()
    const atlas=state.features.atlas && state.baked ? (phase || 'waiting')+' '+pages+(pages===1?' page':' pages') : 'off'
    const map=(feature,loaded)=>!comparison && !state.high || !state.features[feature]?'off':loaded?'baked':'idle'
    const reflection=bakedReflections ? 'Glass '+map('glass',glassMap)+' · Water '+map('water',waterMap)
      : 'Live · Glass '+glass+' faces · Water '+water+' frames'
    const lighting='WebP '+atlas+' · '+reflection+(glassWalls?' · Walls '+glassWalls:'')
    const bake=state.baked?'GI on':'GI off'
    const passes=triangles && 'Main '+(triangles.main/1e6).toFixed(2)+' · Shadows '+(triangles.shadow/1e6).toFixed(2)+
      ' · Reflections '+(triangles.reflection/1e6).toFixed(2)+' M'
    if (comparison) {
      const backend=renderer.backend
      const api=backend.isWebGPUBackend?'WebGPU':backend.isWebGLBackend?'WebGL 2':'Starting'
      const warm=backend.isWebGPUBackend ? (display().prewarmed?' · Preloaded':' · Not preloaded') : ''
      const lines=[api+' · LOD '+lodLabel(lod??state.lod)+warm+(fast?' · Fast':''),view,frame,history.line]
      if (passes) lines.push(passes)
      if (timing.lines.length) lines.push(timing.lines[0],timing.lines[1])
      if (timing.slow) lines.push(timing.slow)
      lines.push(...timing.slowest)
      if (timing.lines[4]) lines.push(timing.lines[4])
      const extra=['fog','bloom','ao','exposure'].filter(name=>effects?.[name])
        .map(name=>name==='fog'?volume?'Volumetric · 24 steps':'Screen-space shafts':label(name)).join(', ')
      const shading=[position,bake,farShadows?'2 cascades':state.features.shadows?'Near shadows':'Shadows off']
      write([...lines,resources,network,lighting,shading.join(' · '),extra],rate!=null)
      record(now,rate,effects,lastFrame)
      return
    }
    const value=readMemory()
    const lines=[
      view,
      frame,
      history.line,
      ...timing.lines,
      ...timing.slowest,
      ...(passes ? [passes] : []),
      ...(value ? [
        'WebGL estimate '+mib(value.total)+' MiB · Peak '+mib(value.peak),
        'Buffers '+mib(value.buffers)+' · Textures '+mib(value.textures)+' · Renderbuffers '+mib(value.renderbuffers),
      ] : ['WebGL memory unavailable']),
      resources+' · '+materialCompression(),
      network,
      lighting,
      position+' · '+bake,
    ]
    if (mobile) lines.push('Effects · '+(enabledEffects(effects??{}).map(label).join(', ') || 'off'))
    write(lines,rate!=null)
    record(now,rate,effects,lastFrame)
  }
  function sync() {
    timing.reset()
    timing.fresh()
    history.reset()
    stats.hidden=!state.debug
    notes.watched=state.debug
    button.textContent=state.debug?'On':'Off'
    button.classList.toggle('chosen',state.debug)
    button.setAttribute('aria-pressed',String(state.debug))
    previousTime=performance.now()
    previousBytes=traffic().decoded
    speed=0
    // If iOS terminates the tab before the next FPS sample, keep the last
    // UV, decode or upload that was about to run. Never write per frame.
    onAtlasStep(state.debug && !comparison ? ()=>sample() : null)
    if (state.debug) sample(state.busy?'Preparing':null)
  }
  function loading(stage) {
    timing.reset()
    // Average and curve belong to one stay: they begin again after each loading screen.
    timing.fresh()
    history.reset(2000)
    clearInterval(timer)
    if (!state.debug) return
    fps='–'
    sample(stage)
    timer=setInterval(()=>sample(stage),1200)
  }
  function done(stage) {
    clearInterval(timer)
    sample(stage)
  }
  button.onclick=()=>{
    if (state.busy) return
    state.debug=!state.debug
    $('preferences').hidden=true
    saveDebug(state.debug)
    sync()
  }
  sync()
  return {sample,sync,loading,done,timing}
}
