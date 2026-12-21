import { traffic } from './assets.js'
import { periods } from './display.js'
import { saveDebug, saveSample } from './debug-settings.js'
import { disabled } from './features.js'

const mib=bytes=>(bytes/1048576).toFixed(1)
const sum=values=>values.reduce((a,b)=>a+b,0)
const $=id=>document.getElementById(id)

export function monitor(renderer,readMemory,state,camera,display) {
  const stats=$('stats'), button=$('debug')
  let lastWrite=0, fps='–', timer
  let previousBytes=0, previousTime=performance.now(), speed=0
  const off=disabled(state.features).map(name=>$('feature-'+name).getAttribute('aria-label'))
  function sample(stage,rate) {
    if (rate!=null) fps=rate
    const {render,memory}=renderer.info
    const frame=fps+' fps · '+(render.triangles/1e6).toFixed(2)+' M △ · '+render.calls+' calls'
    if (!state.debug) {
      if (rate!=null) stats.textContent=frame
      return
    }
    const value=readMemory(), {width,height,aa}=display()
    const {active,waiting,decoded}=traffic(), {x,z}=camera.position
    const now=performance.now()
    if (now-previousTime>500) {
      speed=1000*(decoded-previousBytes)/(now-previousTime)
      previousTime=now
      previousBytes=decoded
    }
    const where=stage || $('local').textContent || '漫步'
    const lines=[
      where+' · '+(state.high?'精细':'流畅')+' · '+periods[state.light].label+' · '+width+'×'+height+' '+aa.toUpperCase(),
      frame,
      ...(value ? [
        'WebGL 估算 '+mib(value.total)+' MiB · 峰值 '+mib(value.peak),
        '模型 '+mib(value.buffers)+' · 纹理 '+mib(value.textures)+' · 渲染缓冲 '+mib(value.renderbuffers),
      ] : ['WebGL 占用不可用']),
      '几何 '+memory.geometries+' 个 · 纹理 '+memory.textures+' 张',
      '加载 '+sum(active)+' · 排队 '+sum(waiting)+' · 解压 '+mib(speed)+' MiB/s',
      'X '+x.toFixed(1)+'  Z '+z.toFixed(1)+' · '+(state.distant?'远景':'标准')+' · 间接光'+(state.baked?'开':'关'),
    ]
    stats.textContent=lines.join('\n')
    if (rate==null || now-lastWrite>=1000) {
      lastWrite=now
      saveSample(stats.textContent+(off.length?'\n已关 '+off.join('、'):'\n细节选项全部开启'))
    }
  }
  function sync() {
    stats.hidden=!state.debug
    button.textContent=state.debug?'已开启':'已关闭'
    button.classList.toggle('chosen',state.debug)
    button.setAttribute('aria-pressed',String(state.debug))
    previousTime=performance.now()
    previousBytes=traffic().decoded
    speed=0
    if (state.debug) sample(state.busy?'准备载入':null)
  }
  function loading(stage) {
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
  return {sample,sync,loading,done}
}
