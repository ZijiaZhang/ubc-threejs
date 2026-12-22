import { traffic } from './assets.js'
import { periods } from './display.js'
import { saveDebug, saveSample } from './debug-settings.js'
import { bakedReflections, disabled, enabledEffects, featureVisible } from './features.js'
import { mobile } from './device.js'
import { onAtlasStep, renderStats } from './capture-budget.js'
import { atlasTraffic } from './atlas-source.js'
import { materialCompression } from './astc-textures.js'
import { frameTiming } from './frame-timing.js'

const mib=bytes=>(bytes/1048576).toFixed(1)
const sum=values=>values.reduce((a,b)=>a+b,0)
const $=id=>document.getElementById(id)

export function monitor(renderer,readMemory,state,camera,display) {
  const stats=$('stats'), button=$('debug')
  // The comparison renderer owns its context. Reuse the CPU timers without
  // probing WebGL fences, even when Three falls back to its WebGL 2 backend.
  const comparison=!!renderer.backend
  const timing=frameTiming(comparison ? {} : renderer.getContext())
  document.addEventListener('visibilitychange',timing.reset)
  let lastWrite=0, fps='–', timer
  let previousBytes=0, previousTime=performance.now(), speed=0
  const label=name=>$('feature-'+name).getAttribute('aria-label')
  function record(now,rate,effects,lastFrame) {
    if (rate!=null && now-lastWrite<700) return
    lastWrite=now
    const inactive=enabledEffects(state.features).filter(name=>!effects?.[name])
    const off=disabled(state.features).filter(name=>featureVisible(name)).map(label)
    saveSample(stats.textContent+(lastFrame?'\n最近的光照或反射操作 · '+lastFrame:'')+
      (off.length?'\n已关 '+off.join('、'):'\n细节选项全部开启')+
      (inactive.length?'\n已选但未生效 '+inactive.map(label).join('、'):''))
  }
  function sample(stage,rate) {
    if (rate!=null) fps=rate
    const {render,memory}=renderer.info
    // WebGPURenderer's render.calls accumulates across frames.
    const calls=comparison ? render.drawCalls : render.calls
    const frame=fps+' fps · '+(render.triangles/1e6).toFixed(2)+' M △ · '+calls+' calls'
    if (!state.debug) {
      if (rate!=null) stats.textContent=frame
      return
    }
    if (rate!=null) timing.report()
    const {width,height,aa,effects,triangles,glassWalls,lod,farShadows,volume}=display()
    const {active,waiting,decoded}=traffic(), {x,z}=camera.position
    const requests=atlasTraffic()
    const now=performance.now()
    if (now-previousTime>500) {
      speed=1000*(decoded-previousBytes)/(now-previousTime)
      previousTime=now
      previousBytes=decoded
    }
    const where=stage || $('local').textContent || '漫步'
    const view=where+' · '+(state.high?'精细':'流畅')+' · '+periods[state.light].label+' · '+width+'×'+height+' '+aa.toUpperCase()
    const resources='几何 '+memory.geometries+' 个 · 纹理 '+memory.textures+' 张'
    const network='加载 '+(sum(active)+requests.active)+' · 排队 '+(sum(waiting)+requests.waiting)+' · 解压 '+mib(speed)+' MiB/s'
    const position='X '+x.toFixed(1)+'  Z '+z.toFixed(1)+' · '+(state.distant?'远景':'标准')
    const {water,glass,waterMap,glassMap,pages,phase,lastFrame}=renderStats()
    const atlas=state.features.atlas && state.baked ? (phase || '等待')+' '+pages+' 页' : '关'
    const map=(feature,loaded)=>!state.high || !state.features[feature]?'关':loaded?'预制':'待命'
    const reflection=bakedReflections ? '玻璃'+map('glass',glassMap)+' · 水面'+map('water',waterMap)
      : '实时 · 玻璃 '+glass+' 面 · 水面 '+water+' 帧'
    const lighting='WebP '+atlas+' · '+reflection+(glassWalls?' · 墙 '+glassWalls:'')
    if (comparison) {
      const backend=renderer.backend
      const api=backend.isWebGPUBackend?'WebGPU':backend.isWebGLBackend?'WebGL 2':'初始化中'
      const warm=backend.isWebGPUBackend ? (display().prewarmed?' · 已预热':' · 未预热') : ''
      const adjusted=Object.keys(lod??state.lod??{}).length
      const lines=[api+' · LOD '+(adjusted?'调整 '+adjusted+' 项':'默认')+warm,view,frame]
      if (triangles) lines.push('主画面 '+(triangles.main/1e6).toFixed(2)+
        ' M · 阴影 '+(triangles.shadow/1e6).toFixed(2)+' · 倒影 '+(triangles.reflection/1e6).toFixed(2))
      if (timing.lines.length) lines.push(timing.lines[0])
      if (timing.slow) lines.push(timing.slow)
      if (timing.lines[3]) lines.push(timing.lines[3])
      const bake=state.baked?'间接光开':'间接光关'
      const extra=['fog','bloom','ao','exposure'].filter(name=>effects?.[name])
        .map(name=>name==='fog'?volume?'体积光 24 步':'屏幕光束':label(name)).join('、')
      const shading=[position,bake,farShadows?'两级阴影':state.features.shadows?'近景阴影':'阴影关']
      stats.textContent=[...lines,resources,network,lighting,shading.join(' · '),extra].filter(Boolean).join('\n')
      record(now,rate,effects,lastFrame)
      return
    }
    const value=readMemory()
    const lines=[
      view,
      frame,
      ...timing.lines,
      ...(triangles ? ['主画面 '+(triangles.main/1e6).toFixed(2)+' · 阴影 '+(triangles.shadow/1e6).toFixed(2)+
        ' · 倒影 '+(triangles.reflection/1e6).toFixed(2)+' M'] : []),
      ...(value ? [
        'WebGL 估算 '+mib(value.total)+' MiB · 峰值 '+mib(value.peak),
        '模型 '+mib(value.buffers)+' · 纹理 '+mib(value.textures)+' · 渲染缓冲 '+mib(value.renderbuffers),
      ] : ['WebGL 占用不可用']),
      resources+' · '+materialCompression(),
      network,
      lighting,
      position+' · 间接光'+(state.baked?'开':'关'),
    ]
    if (mobile) lines.push('高级效果 · '+(enabledEffects(effects??{}).map(label).join('、') || '未启用'))
    stats.textContent=lines.join('\n')
    record(now,rate,effects,lastFrame)
  }
  function sync() {
    timing.reset()
    stats.hidden=!state.debug
    button.textContent=state.debug?'已开启':'已关闭'
    button.classList.toggle('chosen',state.debug)
    button.setAttribute('aria-pressed',String(state.debug))
    previousTime=performance.now()
    previousBytes=traffic().decoded
    speed=0
    // If iOS terminates the tab before the next FPS sample, keep the last
    // UV, decode or upload that was about to run. Never write per frame.
    onAtlasStep(state.debug && !comparison ? ()=>sample() : null)
    if (state.debug) sample(state.busy?'准备载入':null)
  }
  function loading(stage) {
    timing.reset()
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
